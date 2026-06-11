"""Antigravity 验证服务 - 薄荷双模式凭证共享池

Antigravity 凭证使用 cloudcode-pa.googleapis.com API 进行验证
复用 CLI 验证服务的 refresh_access_token、create_project 等通用逻辑
"""
import asyncio
from typing import Dict, Any, Optional, Tuple

# 从 CLI 验证服务复用通用函数
from .cli_validator import (
    refresh_access_token,
    create_project,
    generate_project_id,
)
import httpx


async def enable_anti_api(access_token: str, project_id: str) -> bool:
    """启用 cloudaicompanion.googleapis.com API（Antigravity 也使用此 API）
    
    Antigravity 凭证需要启用 cloudaicompanion.googleapis.com API
    
    Args:
        access_token: 有效的访问令牌
        project_id: 项目ID
        
    Returns:
        bool: 启用成功返回 True
        
    Requirements: 11.4 - 项目创建成功后启用 cloudaicompanion.googleapis.com API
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
            print(f"启用 Antigravity API 失败: {e}")
            return False


async def test_anti_key_alive(access_token: str, project_id: str) -> bool:
    """测试 Antigravity 凭证活性
    
    通过调用 cloudcode-pa.googleapis.com API 测试凭证是否可用
    
    Args:
        access_token: 有效的访问令牌
        project_id: 项目ID
        
    Returns:
        bool: 凭证可用返回 True
        
    Requirements: 11.5 - 调用 cloudcode-pa.googleapis.com API 测试凭证活性
    """
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            # 使用 cloudcode-pa API 进行活性测试
            response = await client.post(
                "https://cloudcode-pa.googleapis.com/v1/complete:generateCode",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                    "Accept": "*/*",
                    "X-Goog-User-Project": project_id
                },
                json={
                    "instances": [
                        {
                            "prefix": "# 测试代码\n",
                            "suffix": "",
                            "language": "python"
                        }
                    ]
                }
            )
            
            # 200 表示成功，其他状态码可能表示凭证无效或 API 未启用
            return response.status_code == 200
        except Exception as e:
            print(f"测试 Antigravity 凭证活性失败: {e}")
            return False


async def validate_anti_key(key_data: Dict[str, Any]) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
    """验证 Antigravity 凭证的完整流程
    
    验证流程：
    1. 首先尝试使用现有的 access_token（Requirements 11.1）
    2. 如果 access_token 不可用，使用 refresh_token 刷新（Requirements 11.2）
    3. 如果没有 project_id，创建新项目（Requirements 11.3）
    4. 启用 cloudaicompanion.googleapis.com API（Requirements 11.4）
    5. 调用 cloudcode-pa.googleapis.com API 测试活性（Requirements 11.5）
    6. 返回更新后的凭证数据（Requirements 11.6）
    
    Args:
        key_data: 凭证数据，包含 refresh_token，可选 access_token、project_id
        
    Returns:
        Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
            - 是否有效
            - 项目ID（验证成功时）
            - 更新后的凭证数据（包含新的 access_token 和 project_id）
            
    Requirements: 11.1, 11.2, 11.3, 11.4, 11.5, 11.6
    """
    try:
        # 步骤1: 首先尝试使用现有的 access_token (Requirements 11.1)
        access_token = key_data.get("access_token")
        project_id = key_data.get("project_id")
        
        # 如果有 access_token 和 project_id，先尝试直接测试活性
        if access_token and project_id:
            print(f"尝试使用现有 access_token 测试 Antigravity 活性: {project_id}")
            is_alive = await test_anti_key_alive(access_token, project_id)
            if is_alive:
                # 凭证有效，直接返回
                updated_key = key_data.copy()
                print(f"Antigravity 凭证验证成功（使用现有 token）: {project_id}")
                return True, project_id, updated_key
        
        # 步骤2: access_token 无效或过期，使用 refresh_token 刷新 (Requirements 11.2)
        print("尝试刷新 access_token...")
        new_access_token = await refresh_access_token(key_data)
        if not new_access_token:
            print("无法获取 access_token，凭证无效")
            return False, None, None
        
        access_token = new_access_token
        
        # 步骤3: 检查是否需要创建项目 (Requirements 11.3)
        if not project_id:
            # 使用 bohe-anti 前缀区分 Antigravity 项目
            project_id = generate_project_id().replace("bohe-cli", "bohe-anti")
            print(f"创建新项目: {project_id}")
            
            # 创建项目
            create_success = await create_project(access_token, project_id)
            if not create_success:
                print(f"创建项目失败: {project_id}")
                return False, None, None
            
            # 等待项目创建完成
            await asyncio.sleep(3)
            
            # 步骤4: 启用 cloudaicompanion API (Requirements 11.4)
            print(f"启用 cloudaicompanion API: {project_id}")
            api_enabled = await enable_anti_api(access_token, project_id)
            if not api_enabled:
                print(f"启用 API 失败: {project_id}")
                # API 启用失败不一定是致命错误，继续尝试测试活性
            
            # 等待 API 启用
            await asyncio.sleep(3)
        
        # 步骤5: 测试凭证活性 (Requirements 11.5)
        print(f"测试 Antigravity 凭证活性: {project_id}")
        is_alive = await test_anti_key_alive(access_token, project_id)
        
        if is_alive:
            # 步骤6: 返回更新后的凭证数据 (Requirements 11.6)
            updated_key = key_data.copy()
            updated_key["project_id"] = project_id
            updated_key["access_token"] = access_token
            print(f"Antigravity 凭证验证成功: {project_id}")
            return True, project_id, updated_key
        
        print(f"Antigravity 凭证验证失败: 活性测试未通过")
        return False, None, None
        
    except Exception as e:
        print(f"验证 Antigravity 凭证时发生错误: {e}")
        return False, None, None
