"""Google OAuth 凭证生成服务 - 一键获取功能

支持 CLI 和 Antigravity 两种凭证类型的一键获取
- CLI: 使用 cloudaicompanion.googleapis.com API，使用 CLI OAuth 凭据
- Antigravity: 使用 cloudcode-pa.googleapis.com API，使用 IDE OAuth 凭据

Requirements: 6.1, 6.2, 6.3, 6.4, 7.1, 7.2, 7.3, 7.4
"""
import asyncio
import secrets
import time
import random
import string
import httpx
from typing import Optional, Dict, Any, Tuple
from urllib.parse import urlencode

from config import get_settings

GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"
GOOGLE_AUTH_URI = "https://accounts.google.com/o/oauth2/auth"
GOOGLE_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/cloud-platform",
    "https://www.googleapis.com/auth/userinfo.profile"
]

# 存储待处理的 state（包含凭证类型信息）
# 格式: {state: {"valid": True, "credential_type": "cli" | "anti"}}
pending_google_states: Dict[str, Dict[str, Any]] = {}

# 存储生成的凭证（临时存储，用于前端获取）
# 格式: {credential_id: {"credential": {...}, "created_at": timestamp}}
generated_credentials: Dict[str, Dict[str, Any]] = {}


def get_oauth_credentials(credential_type: str) -> Tuple[str, str]:
    """根据凭证类型获取对应的 OAuth 凭据

    Args:
        credential_type: 凭证类型，'cli' 或 'anti'

    Returns:
        Tuple[str, str]: (client_id, client_secret)
    """
    settings = get_settings()
    if credential_type == "anti":
        return settings.GOOGLE_ANTI_CLIENT_ID, settings.GOOGLE_ANTI_CLIENT_SECRET
    return settings.GOOGLE_CLI_CLIENT_ID, settings.GOOGLE_CLI_CLIENT_SECRET


def generate_google_auth_url(redirect_uri: str, credential_type: str = "cli") -> Tuple[str, str]:
    """生成 Google OAuth 授权 URL
    
    Args:
        redirect_uri: OAuth 回调地址
        credential_type: 凭证类型，'cli' 或 'anti'
        
    Returns:
        Tuple[str, str]: (授权 URL, state 参数)
        
    Requirements: 6.1, 7.1 - 重定向用户到 Google OAuth 授权页面
    """
    state = secrets.token_urlsafe(32)
    
    # 存储 state 和凭证类型信息
    pending_google_states[state] = {
        "valid": True,
        "credential_type": credential_type,
        "created_at": time.time()
    }
    
    # 清理超过 10 分钟的旧 state
    _cleanup_expired_states()
    
    # 根据凭证类型选择对应的 OAuth 凭据
    client_id, _ = get_oauth_credentials(credential_type)
    
    params = {
        'client_id': client_id,
        'redirect_uri': redirect_uri,
        'response_type': 'code',
        'scope': ' '.join(GOOGLE_SCOPES),
        'access_type': 'offline',
        'prompt': 'consent',
        'state': state,
    }
    
    auth_url = f"{GOOGLE_AUTH_URI}?{urlencode(params)}"
    return auth_url, state


def verify_google_state(state: str) -> bool:
    """验证 Google OAuth state 参数
    
    验证后会将 state 标记为已使用（但不删除，保留类型信息）
    
    Args:
        state: OAuth state 参数
        
    Returns:
        bool: state 是否有效
    """
    state_data = pending_google_states.get(state)
    if state_data and state_data.get("valid"):
        # 标记为已使用
        pending_google_states[state]["valid"] = False
        return True
    return False


def get_state_credential_type(state: str) -> Optional[str]:
    """获取 state 对应的凭证类型
    
    Args:
        state: OAuth state 参数
        
    Returns:
        Optional[str]: 凭证类型 ('cli' 或 'anti')，无效 state 返回 None
    """
    state_data = pending_google_states.get(state)
    if state_data:
        return state_data.get("credential_type")
    return None


def _cleanup_expired_states():
    """清理超过 10 分钟的旧 state"""
    current_time = time.time()
    expired_keys = [
        k for k, v in pending_google_states.items()
        if current_time - v.get("created_at", 0) > 600
    ]
    for k in expired_keys:
        del pending_google_states[k]


async def exchange_google_code_for_tokens(
    code: str, 
    redirect_uri: str,
    credential_type: str = "cli"
) -> Optional[Dict[str, Any]]:
    """使用授权码交换 Google 令牌
    
    Args:
        code: Google 授权码
        redirect_uri: OAuth 回调地址（必须与授权时一致）
        credential_type: 凭证类型，'cli' 或 'anti'
        
    Returns:
        Optional[Dict[str, Any]]: 包含 access_token 和 refresh_token 的响应
        
    Requirements: 6.2, 7.2 - 使用授权码交换访问令牌
    """
    # 根据凭证类型选择对应的 OAuth 凭据
    client_id, client_secret = get_oauth_credentials(credential_type)
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                GOOGLE_TOKEN_URI,
                data={
                    'client_id': client_id,
                    'client_secret': client_secret,
                    'code': code,
                    'redirect_uri': redirect_uri,
                    'grant_type': 'authorization_code'
                },
                headers={'Content-Type': 'application/x-www-form-urlencoded'}
            )
            
            data = response.json()
            if 'access_token' in data:
                return data
            else:
                error_msg = data.get('error_description', data.get('error', 'Unknown error'))
                print(f"❌ 交换授权码失败: {error_msg}")
                return None
    except Exception as e:
        print(f"❌ 交换授权码时出错: {e}")
        return None


async def get_google_user_info(access_token: str) -> Optional[Dict[str, Any]]:
    """获取 Google 用户信息
    
    Args:
        access_token: Google 访问令牌
        
    Returns:
        Optional[Dict[str, Any]]: 用户信息
    """
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                "https://www.googleapis.com/oauth2/v2/userinfo",
                headers={'Authorization': f'Bearer {access_token}'}
            )
            return response.json()
    except Exception as e:
        print(f"❌ 获取用户信息失败: {e}")
        return None


async def create_project_and_enable_apis(
    access_token: str, 
    credential_type: str = "cli",
    max_retries: int = 3
) -> Optional[str]:
    """为账号动态创建项目并启用所需 API
    
    Args:
        access_token: Google 访问令牌
        credential_type: 凭证类型，'cli' 或 'anti'
        max_retries: 最大重试次数
        
    Returns:
        Optional[str]: 创建成功的项目 ID，失败返回 None
        
    Requirements: 6.3, 7.3 - 自动创建 Google Cloud 项目并启用 API
    """
    # 根据凭证类型使用不同的项目前缀
    prefix = "csp-cli" if credential_type == "cli" else "csp-anti"
    
    for attempt in range(max_retries):
        timestamp = int(time.time())
        random_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=2))
        project_id = f"{prefix}-{timestamp}-{random_suffix}-{attempt}"
        print(f"   - [第 {attempt + 1}/{max_retries} 次尝试] 创建项目: {project_id}")
        
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                headers = {
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json"
                }
                
                # 1. 创建项目
                create_response = await client.post(
                    "https://cloudresourcemanager.googleapis.com/v3/projects",
                    json={"projectId": project_id},
                    headers=headers
                )
                
                if create_response.status_code == 409:
                    print(f"   - ⚠️ 项目ID {project_id} 冲突，立即重试...")
                    continue
                    
                if create_response.status_code not in [200, 201]:
                    print(f"   - ❌ 创建项目失败: {create_response.status_code} {create_response.text}")
                    await asyncio.sleep(5)
                    continue
                
                print(f"   - ✅ 项目 {project_id} 创建成功，等待资源就绪...")
                await asyncio.sleep(15)
                
                # 2. 启用 cloudaicompanion.googleapis.com API（CLI 和 Antigravity 都需要）
                print(f"   - 为项目 {project_id} 启用 cloudaicompanion.googleapis.com API...")
                enable_response = await client.post(
                    f"https://serviceusage.googleapis.com/v1/projects/{project_id}/services/cloudaicompanion.googleapis.com:enable",
                    json={},
                    headers=headers
                )
                
                if enable_response.status_code in [200, 201]:
                    print(f"   - ✅ API 启用成功！")
                    return project_id
                else:
                    print(f"   - ❌ 启用API失败: {enable_response.status_code} {enable_response.text}")
                    continue
                    
        except Exception as e:
            print(f"   - ❌ 创建项目过程中发生异常: {e}")
            await asyncio.sleep(5)
    
    print("❌ 在所有尝试结束后，未能成功创建并配置一个项目。")
    return None


async def complete_oauth_and_generate_credential(
    code: str, 
    redirect_uri: str,
    credential_type: str = "cli"
) -> Optional[Dict[str, Any]]:
    """完成 OAuth 流程并生成凭证
    
    完整流程：
    1. 使用授权码交换访问令牌（使用对应类型的 OAuth 凭据）
    2. 获取用户信息（可选）
    3. 创建 Google Cloud 项目
    4. 启用所需 API
    5. 生成包含 refresh_token、project_id、access_token 的凭证
    
    Args:
        code: Google 授权码
        redirect_uri: OAuth 回调地址
        credential_type: 凭证类型，'cli' 或 'anti'
        
    Returns:
        Optional[Dict[str, Any]]: 生成的凭证，包含 refresh_token、project_id、access_token
        
    Requirements: 6.4, 7.4 - 生成包含必要字段的凭证 JSON
    """
    type_name = "CLI" if credential_type == "cli" else "Antigravity"
    
    # 1. 交换令牌 (Requirements 6.2, 7.2) - 使用对应类型的 OAuth 凭据
    print(f"🚀 [{type_name}] 开始交换授权码...")
    tokens = await exchange_google_code_for_tokens(code, redirect_uri, credential_type)
    if not tokens:
        return None
    
    access_token = tokens.get('access_token')
    refresh_token = tokens.get('refresh_token')
    
    if not access_token:
        print("❌ 交换到的令牌中不包含 access_token。")
        return None
    
    if not refresh_token:
        print("⚠️ 交换到的令牌中不包含 refresh_token，凭证可能无法长期使用。")
    
    # 2. 获取用户信息（用于日志记录）
    print(f"📧 [{type_name}] 获取用户信息...")
    user_info = await get_google_user_info(access_token)
    user_email = user_info.get('email', 'unknown') if user_info else 'unknown'
    print(f"   - 用户邮箱: {user_email}")
    
    # 3. 创建项目并启用 API (Requirements 6.3, 7.3)
    print(f"🔧 [{type_name}] 开始创建项目并启用API...")
    project_id = await create_project_and_enable_apis(access_token, credential_type)
    
    if not project_id:
        print("❌ 未能创建项目，但仍可使用现有令牌")
        # 即使没有创建项目，也返回基本凭证（用户可能需要手动配置）
    
    # 4. 构建凭证 JSON（只保留三个必要字段）(Requirements 6.4, 7.4)
    credential = {
        "refresh_token": refresh_token,
        "project_id": project_id,
        "access_token": access_token
    }
    
    print(f"🎉 [{type_name}] 成功生成凭证！项目ID: {project_id}")
    return credential


def store_credential(credential_id: str, credential: Dict[str, Any]) -> None:
    """临时存储生成的凭证
    
    凭证存储后可通过 get_stored_credential 或 pop_stored_credential 获取
    超过 10 分钟的凭证会被自动清理
    
    Args:
        credential_id: 凭证唯一标识
        credential: 凭证数据
    """
    generated_credentials[credential_id] = {
        "credential": credential,
        "created_at": time.time()
    }
    
    # 清理超过 10 分钟的旧凭证
    _cleanup_expired_credentials()


def _cleanup_expired_credentials():
    """清理超过 10 分钟的旧凭证"""
    current_time = time.time()
    expired_keys = [
        k for k, v in generated_credentials.items()
        if current_time - v.get("created_at", 0) > 600
    ]
    for k in expired_keys:
        del generated_credentials[k]


def get_stored_credential(credential_id: str) -> Optional[Dict[str, Any]]:
    """获取存储的凭证（不删除）
    
    Args:
        credential_id: 凭证唯一标识
        
    Returns:
        Optional[Dict[str, Any]]: 凭证数据，不存在返回 None
    """
    data = generated_credentials.get(credential_id)
    if data:
        return data.get("credential")
    return None


def pop_stored_credential(credential_id: str) -> Optional[Dict[str, Any]]:
    """获取并删除存储的凭证
    
    获取凭证后会从存储中删除，适用于一次性获取场景
    
    Args:
        credential_id: 凭证唯一标识
        
    Returns:
        Optional[Dict[str, Any]]: 凭证数据，不存在返回 None
    """
    data = generated_credentials.pop(credential_id, None)
    if data:
        return data.get("credential")
    return None
