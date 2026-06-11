"""Key验证服务 - 薄荷CLI共享池"""
import httpx
import secrets
import string
from typing import Dict, Any, Optional, Tuple

from config import get_settings


def generate_project_id() -> str:
    """生成唯一的项目ID"""
    suffix = ''.join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(8))
    return f"bohe-cli-{suffix}"


async def refresh_access_token(key_data: Dict[str, Any]) -> Optional[str]:
    """通过refresh_token获取access_token（优先使用凭证自带的client_id/secret，否则使用默认的）"""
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
    """创建Google Cloud项目"""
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
            
            # 200或409(已存在)都算成功
            return response.status_code in [200, 201, 409]
        except Exception as e:
            print(f"创建项目失败: {e}")
            return False


async def enable_api(access_token: str, project_id: str) -> bool:
    """启用cloudaicompanion.googleapis.com API"""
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
            print(f"启用API失败: {e}")
            return False


async def test_key_alive(access_token: str, project_id: str) -> bool:
    """测试key是否可用 (通过调用Gemini API)"""
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.post(
                "https://cloudcode-pa.googleapis.com/v1internal:generateContent",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                    "Accept": "*/*",
                    "User-Agent": "GeminiCLI/0.19.0 (bohe-pool)"
                },
                json={
                    "model": "gemini-2.5-pro",
                    "project": project_id,
                    "request": {
                        "contents": [
                            {
                                "role": "user",
                                "parts": [{"text": "Hi"}]
                            }
                        ],
                        "safetySettings": [
                            {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "OFF"},
                            {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "OFF"},
                            {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "OFF"},
                            {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "OFF"},
                            {"category": "HARM_CATEGORY_CIVIC_INTEGRITY", "threshold": "OFF"}
                        ]
                    }
                }
            )
            
            return response.status_code == 200
        except Exception as e:
            print(f"测试key失败: {e}")
            return False


async def validate_key(key_data: Dict[str, Any]) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
    """
    验证单个key是否有效
    返回: (是否有效, 项目ID, 更新后的key数据)
    
    验证流程：
    1. 直接使用凭证里的access_token（如果有且未过期）
    2. 如果access_token不可用，用凭证里的refresh_token + client_id + client_secret刷新
    3. 如果没有project_id，创建新项目并启用API
    4. 调用Gemini API测试活性
    """
    try:
        # 获取access_token (优先使用现有的，否则通过refresh_token获取)
        access_token = key_data.get("access_token")
        
        # 如果没有access_token，尝试用refresh_token刷新
        if not access_token:
            access_token = await refresh_access_token(key_data)
            if not access_token:
                print("无法获取access_token")
                return False, None, None
        
        # 检查是否已有项目ID
        project_id = key_data.get("project_id")
        
        if not project_id:
            # 创建新项目
            project_id = generate_project_id()
            print(f"创建新项目: {project_id}")
            
            # 创建项目
            create_success = await create_project(access_token, project_id)
            if not create_success:
                # 如果创建失败，可能是access_token过期，尝试刷新
                new_token = await refresh_access_token(key_data)
                if new_token:
                    access_token = new_token
                    create_success = await create_project(access_token, project_id)
            
            if create_success:
                # 等待一小段时间让项目创建完成
                import asyncio
                await asyncio.sleep(3)
                
                # 启用API
                print(f"启用API: {project_id}")
                await enable_api(access_token, project_id)
                
                # 等待API启用
                await asyncio.sleep(3)
        
        # 测试key是否可用
        print(f"测试活性: {project_id}")
        is_alive = await test_key_alive(access_token, project_id)
        
        if is_alive:
            # 更新key数据，添加项目ID，更新access_token
            updated_key = key_data.copy()
            updated_key["project_id"] = project_id
            updated_key["access_token"] = access_token
            print(f"验证成功: {project_id}")
            return True, project_id, updated_key
        
        print(f"验证失败: 测活请求返回false")
        return False, None, None
        
    except Exception as e:
        print(f"验证key时发生错误: {e}")
        return False, None, None

