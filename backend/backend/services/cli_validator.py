"""CLI 验证服务 - 薄荷双模式凭证共享池

CLI 凭证使用 cloudaicompanion.googleapis.com API 进行验证
"""
import httpx
import secrets
import string
import asyncio
from typing import Dict, Any, Optional, Tuple

from config import get_settings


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
        
    Requirements: 10.2 - access_token 无效或过期时使用 refresh_token 刷新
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
        
    Requirements: 10.3 - 凭证缺少 project_id 时自动创建新项目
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
    
    CLI 凭证专用的 API 启用方法
    
    Args:
        access_token: 有效的访问令牌
        project_id: 项目ID
        
    Returns:
        bool: 启用成功返回 True
        
    Requirements: 10.4 - 项目创建成功后启用 cloudaicompanion.googleapis.com API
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


async def test_cli_key_alive(access_token: str, project_id: str) -> bool:
    """测试 CLI 凭证活性
    
    通过调用 cloudaicompanion.googleapis.com API 测试凭证是否可用
    
    Args:
        access_token: 有效的访问令牌
        project_id: 项目ID
        
    Returns:
        bool: 凭证可用返回 True
        
    Requirements: 10.5 - 调用 cloudaicompanion API 测试凭证活性
    """
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            # 使用 cloudaicompanion API 进行活性测试
            response = await client.post(
                "https://cloudaicompanion.googleapis.com/v1:completeTask",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                    "Accept": "*/*",
                    "X-Goog-User-Project": project_id
                },
                json={
                    "input": {
                        "origin": "ORIGIN_KEYBOARD_SHORTCUT",
                        "currentFileContext": {
                            "filename": "test.py",
                            "programmingLanguage": "PROGRAMMING_LANGUAGE_PYTHON",
                            "content": "# test"
                        }
                    }
                }
            )
            
            # 200 表示成功，其他状态码可能表示凭证无效或 API 未启用
            return response.status_code == 200
        except Exception as e:
            print(f"测试 CLI 凭证活性失败: {e}")
            return False


async def validate_cli_key(key_data: Dict[str, Any]) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
    """验证 CLI 凭证的完整流程
    
    验证流程：
    1. 首先尝试使用现有的 access_token（Requirements 10.1）
    2. 如果 access_token 不可用，使用 refresh_token 刷新（Requirements 10.2）
    3. 如果没有 project_id，创建新项目（Requirements 10.3）
    4. 启用 cloudaicompanion.googleapis.com API（Requirements 10.4）
    5. 调用 cloudaicompanion API 测试活性（Requirements 10.5）
    6. 返回更新后的凭证数据（Requirements 10.6）
    
    Args:
        key_data: 凭证数据，包含 refresh_token，可选 access_token、project_id
        
    Returns:
        Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
            - 是否有效
            - 项目ID（验证成功时）
            - 更新后的凭证数据（包含新的 access_token 和 project_id）
            
    Requirements: 10.1, 10.2, 10.3, 10.4, 10.5, 10.6
    """
    try:
        # 步骤1: 首先尝试使用现有的 access_token (Requirements 10.1)
        access_token = key_data.get("access_token")
        project_id = key_data.get("project_id")
        
        # 如果有 access_token 和 project_id，先尝试直接测试活性
        if access_token and project_id:
            print(f"尝试使用现有 access_token 测试活性: {project_id}")
            is_alive = await test_cli_key_alive(access_token, project_id)
            if is_alive:
                # 凭证有效，直接返回
                updated_key = key_data.copy()
                print(f"CLI 凭证验证成功（使用现有 token）: {project_id}")
                return True, project_id, updated_key
        
        # 步骤2: access_token 无效或过期，使用 refresh_token 刷新 (Requirements 10.2)
        print("尝试刷新 access_token...")
        new_access_token = await refresh_access_token(key_data)
        if not new_access_token:
            print("无法获取 access_token，凭证无效")
            return False, None, None
        
        access_token = new_access_token
        
        # 步骤3: 检查是否需要创建项目 (Requirements 10.3)
        if not project_id:
            project_id = generate_project_id()
            print(f"创建新项目: {project_id}")
            
            # 创建项目
            create_success = await create_project(access_token, project_id)
            if not create_success:
                print(f"创建项目失败: {project_id}")
                return False, None, None
            
            # 等待项目创建完成
            await asyncio.sleep(3)
            
            # 步骤4: 启用 cloudaicompanion API (Requirements 10.4)
            print(f"启用 cloudaicompanion API: {project_id}")
            api_enabled = await enable_cli_api(access_token, project_id)
            if not api_enabled:
                print(f"启用 API 失败: {project_id}")
                # API 启用失败不一定是致命错误，继续尝试测试活性
            
            # 等待 API 启用
            await asyncio.sleep(3)
        
        # 步骤5: 测试凭证活性 (Requirements 10.5)
        print(f"测试 CLI 凭证活性: {project_id}")
        is_alive = await test_cli_key_alive(access_token, project_id)
        
        if is_alive:
            # 步骤6: 返回更新后的凭证数据 (Requirements 10.6)
            updated_key = key_data.copy()
            updated_key["project_id"] = project_id
            updated_key["access_token"] = access_token
            print(f"CLI 凭证验证成功: {project_id}")
            return True, project_id, updated_key
        
        print(f"CLI 凭证验证失败: 活性测试未通过")
        return False, None, None
        
    except Exception as e:
        print(f"验证 CLI 凭证时发生错误: {e}")
        return False, None, None
