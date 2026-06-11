"""Antigravity 验证服务 - 薄荷双模式凭证共享池

Antigravity 凭证使用 loadCodeAssist API 获取 project_id 进行验证
通过调用 cloudcode-pa.googleapis.com API 获取 cloudaicompanionProject
"""
from typing import Dict, Any, Optional, Tuple
import httpx

from config import get_settings

# Antigravity API 基础 URL
ANTI_API_BASE_URL = "https://cloudcode-pa.googleapis.com"


async def refresh_access_token(key_data: Dict[str, Any]) -> Optional[str]:
    """通过 refresh_token 获取新的 access_token（Antigravity 专用）
    
    使用 Antigravity 专用的 client_id/client_secret
    
    Args:
        key_data: 包含 refresh_token 的凭证数据
        
    Returns:
        Optional[str]: 新的 access_token，失败返回 None
    """
    refresh_token = key_data.get("refresh_token")
    
    if not refresh_token:
        print("凭证缺少必要字段: refresh_token")
        return None
    
    # 优先使用凭证自带的，否则使用配置中的 Antigravity 默认值
    settings = get_settings()
    client_id = key_data.get("client_id") or settings.GOOGLE_ANTI_CLIENT_ID
    client_secret = key_data.get("client_secret") or settings.GOOGLE_ANTI_CLIENT_SECRET
    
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


async def call_load_code_assist(access_token: str) -> Optional[Dict[str, Any]]:
    """调用 loadCodeAssist API 获取 cloudaicompanionProject
    
    请求: POST https://cloudcode-pa.googleapis.com/v1internal:loadCodeAssist
    
    Args:
        access_token: 有效的访问令牌
        
    Returns:
        Optional[Dict[str, Any]]: cloudaicompanionProject 对象，失败返回 None
    """
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            print("🔄 正在调用 loadCodeAssist API...")
            response = await client.post(
                f"{ANTI_API_BASE_URL}/v1internal:loadCodeAssist",
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {access_token}",
                    "User-Agent": "antigravity/windows/amd64"
                },
                json={
                    "metadata": {
                        "ideType": "ANTIGRAVITY"
                    }
                }
            )
            
            print(f"   loadCodeAssist 响应状态: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                print(f"   loadCodeAssist 响应数据: {data}")
                project = data.get("cloudaicompanionProject")
                
                if project:
                    # cloudaicompanionProject 可能是字符串（直接是 project_id）或对象
                    if isinstance(project, str):
                        # 直接返回字符串作为 project_id
                        print(f"✅ loadCodeAssist 成功，获取到 cloudaicompanionProject: {project}")
                        return {"id": project}
                    else:
                        # 是对象，提取 id
                        print(f"✅ loadCodeAssist 成功，获取到 cloudaicompanionProject: {project.get('id')}")
                        return project
                else:
                    print(f"❌ loadCodeAssist 响应中没有 cloudaicompanionProject 字段: {data}")
                    return None
            else:
                print(f"❌ loadCodeAssist API 调用失败: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            print(f"❌ 调用 loadCodeAssist API 失败: {e}")
            import traceback
            traceback.print_exc()
            return None


async def validate_anti_key(key_data: Dict[str, Any]) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
    """验证 Antigravity 凭证的完整流程
    
    验证流程：
    1. 使用 refresh_token 刷新获取新的 access_token
    2. 调用 loadCodeAssist API 获取 cloudaicompanionProject
    3. 从响应中提取 cloudaicompanionProject.id 作为 project_id
    4. 返回更新后的凭证数据
    
    Args:
        key_data: 凭证数据，包含 refresh_token
        
    Returns:
        Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
            - 是否有效
            - 项目ID（验证成功时）
            - 更新后的凭证数据（包含新的 access_token 和 project_id）
    """
    try:
        # 步骤1: 直接刷新 access_token
        print("🔄 刷新 access_token...")
        access_token = await refresh_access_token(key_data)
        if not access_token:
            print("❌ 无法获取 access_token，凭证无效")
            return False, None, None
        
        # 步骤2: 调用 loadCodeAssist API 获取 cloudaicompanionProject
        print("🚀 调用 loadCodeAssist 获取 cloudaicompanionProject...")
        project = await call_load_code_assist(access_token)
        
        if not project:
            print("❌ loadCodeAssist 失败，无法获取 project_id，凭证不会被上传")
            return False, None, None
        
        # 步骤3: 从响应中提取 project_id
        project_id = project.get("id")
        if project_id:
            # 步骤4: 返回更新后的凭证数据
            updated_key = key_data.copy()
            updated_key["project_id"] = project_id
            updated_key["access_token"] = access_token
            print(f"🎉 Antigravity 凭证验证成功! (project_id: {project_id})")
            return True, project_id, updated_key
        
        print("❌ Antigravity 凭证验证失败: 无法获取 project_id")
        return False, None, None
        
    except Exception as e:
        print(f"❌ 验证 Antigravity 凭证时发生错误: {e}")
        import traceback
        traceback.print_exc()
        return False, None, None
