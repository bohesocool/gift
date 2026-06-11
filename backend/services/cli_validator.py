"""CLI 验证服务 - 薄荷双模式凭证共享池

CLI 凭证使用 cloudcode-pa.googleapis.com API 进行验证
通过 streamGenerateContent 接口测试凭证活性
"""
import httpx
import secrets
import string
import asyncio
from typing import Dict, Any, Optional, Tuple

from config import get_settings

# CLI API 基础 URL
CLI_API_BASE_URL = "https://cloudcode-pa.googleapis.com"


def generate_project_id() -> str:
    """生成唯一的项目ID
    
    Returns:
        str: 格式为 bohe-cli-{8位随机字符} 的项目ID
    """
    suffix = ''.join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(8))
    return f"bohe-cli-{suffix}"


async def refresh_access_token(key_data: Dict[str, Any]) -> Optional[str]:
    """通过 refresh_token 获取新的 access_token
    
    优先使用凭证自带的 client_id/client_secret，否则使用默认值
    
    Args:
        key_data: 包含 refresh_token 的凭证数据
        
    Returns:
        Optional[str]: 新的 access_token，失败返回 None
    """
    refresh_token = key_data.get("refresh_token")
    
    if not refresh_token:
        print("凭证缺少必要字段: refresh_token")
        return None
    
    # 优先使用凭证自带的，否则使用配置中的默认值
    settings = get_settings()
    client_id = key_data.get("client_id") or settings.GOOGLE_CLI_CLIENT_ID
    client_secret = key_data.get("client_secret") or settings.GOOGLE_CLI_CLIENT_SECRET
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token"
                },
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "*/*"
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get("access_token")
            else:
                print(f"刷新token失败: HTTP {response.status_code}, {response.text}")
            return None
        except Exception as e:
            print(f"刷新token失败: {e}")
            return None


async def create_project(access_token: str, project_id: str) -> bool:
    """创建 Google Cloud 项目
    
    Args:
        access_token: 有效的访问令牌
        project_id: 要创建的项目ID
        
    Returns:
        bool: 创建成功返回 True（包括项目已存在的情况）
    """
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            response = await client.post(
                "https://cloudresourcemanager.googleapis.com/v3/projects",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                    "Accept": "*/*"
                },
                json={"projectId": project_id}
            )
            
            # 200、201 表示创建成功，409 表示项目已存在（也算成功）
            return response.status_code in [200, 201, 409]
        except Exception as e:
            print(f"创建项目失败: {e}")
            return False


async def enable_cli_api(access_token: str, project_id: str) -> bool:
    """启用 cloudaicompanion.googleapis.com API
    
    Args:
        access_token: 有效的访问令牌
        project_id: 项目ID
        
    Returns:
        bool: 启用成功返回 True
    """
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            response = await client.post(
                f"https://serviceusage.googleapis.com/v1/projects/{project_id}/services/cloudaicompanion.googleapis.com:enable",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                    "Accept": "*/*"
                },
                json={}
            )
            
            return response.status_code in [200, 201]
        except Exception as e:
            print(f"启用 CLI API 失败: {e}")
            return False


async def test_model(access_token: str, project_id: str, model: str) -> bool:
    """测试指定模型是否可用
    
    通过调用 streamGenerateContent API 测试凭证是否可用
    
    Args:
        access_token: 有效的访问令牌
        project_id: 项目ID
        model: 模型名称（如 gemini-3-pro-preview 或 gemini-2.5-flash）
        
    Returns:
        bool: 模型可用返回 True
    """
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            print(f"🔄 测试模型: {model}")
            response = await client.post(
                f"{CLI_API_BASE_URL}/v1internal:streamGenerateContent?alt=sse",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                    "x-goog-api-client": "gl-node/20.13.1"
                },
                json={
                    "model": model,
                    "project": project_id,
                    "request": {
                        "contents": [
                            {
                                "role": "user",
                                "parts": [
                                    {"text": "hello"}
                                ]
                            }
                        ]
                    }
                }
            )
            
            print(f"   模型 {model} 响应状态: {response.status_code}")
            
            # 200 表示成功
            if response.status_code == 200:
                print(f"✅ 模型 {model} 测试成功")
                return True
            else:
                print(f"❌ 模型 {model} 测试失败: {response.text[:200] if response.text else 'no response'}")
                return False
                
        except Exception as e:
            print(f"❌ 测试模型 {model} 失败: {e}")
            return False


async def test_cli_key_alive(access_token: str, project_id: str) -> Tuple[bool, int]:
    """测试 CLI 凭证活性，返回应该上传到哪个号池
    
    验证逻辑：
    1. 先测试 gemini-3-pro-preview，成功则上传到 groupId=4
    2. 失败则测试 gemini-2.5-flash，成功则上传到 groupId=1
    3. 都失败则验证不通过
    
    Args:
        access_token: 有效的访问令牌
        project_id: 项目ID
        
    Returns:
        Tuple[bool, int]: (是否有效, 目标 groupId)
            - (True, 4): gemini-3-pro-preview 可用
            - (True, 1): gemini-2.5-flash 可用
            - (False, 0): 验证失败
    """
    # 先测试 gemini-3-pro-preview
    if await test_model(access_token, project_id, "gemini-3-pro-preview"):
        print("🎉 支持 gemini-3-pro-preview，将上传到 groupId=4")
        return True, 4
    
    # 失败则测试 gemini-2.5-flash
    if await test_model(access_token, project_id, "gemini-2.5-flash"):
        print("✅ 支持 gemini-2.5-flash，将上传到 groupId=1")
        return True, 1
    
    # 都失败
    print("❌ 两个模型都测试失败，凭证无效")
    return False, 0


async def validate_cli_key(key_data: Dict[str, Any]) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]], int]:
    """验证 CLI 凭证的完整流程
    
    验证流程：
    1. 使用 refresh_token 刷新获取新的 access_token
    2. 如果没有 project_id，创建新项目并启用 API
    3. 测试 gemini-3-pro-preview，成功则返回 groupId=4
    4. 失败则测试 gemini-2.5-flash，成功则返回 groupId=1
    5. 都失败则验证不通过
    
    Args:
        key_data: 凭证数据，包含 refresh_token，可选 project_id
        
    Returns:
        Tuple[bool, Optional[str], Optional[Dict[str, Any]], int]:
            - 是否有效
            - 项目ID（验证成功时）
            - 更新后的凭证数据（包含新的 access_token 和 project_id）
            - 目标 groupId（4=gemini-3-pro, 1=gemini-2.5-flash, 0=失败）
    """
    try:
        project_id = key_data.get("project_id")
        
        # 步骤1: 直接刷新 access_token
        print("🔄 刷新 access_token...")
        access_token = await refresh_access_token(key_data)
        if not access_token:
            print("❌ 无法获取 access_token，凭证无效")
            return False, None, None, 0
        
        # 步骤2: 如果没有 project_id，创建新项目
        if not project_id:
            project_id = generate_project_id()
            print(f"🔄 创建新项目: {project_id}")
            
            create_success = await create_project(access_token, project_id)
            if not create_success:
                print(f"❌ 创建项目失败: {project_id}")
                return False, None, None, 0
            
            await asyncio.sleep(3)
            
            print(f"🔄 启用 cloudaicompanion API: {project_id}")
            await enable_cli_api(access_token, project_id)
            await asyncio.sleep(3)
        
        # 步骤3: 测试凭证活性
        print(f"🚀 开始测试 CLI 凭证活性: {project_id}")
        is_valid, group_id = await test_cli_key_alive(access_token, project_id)
        
        if is_valid:
            updated_key = key_data.copy()
            updated_key["project_id"] = project_id
            updated_key["access_token"] = access_token
            print(f"🎉 CLI 凭证验证成功: {project_id}, groupId={group_id}")
            return True, project_id, updated_key, group_id
        
        print(f"❌ CLI 凭证验证失败: 活性测试未通过")
        return False, None, None, 0
        
    except Exception as e:
        print(f"❌ 验证 CLI 凭证时发生错误: {e}")
        import traceback
        traceback.print_exc()
        return False, None, None, 0
