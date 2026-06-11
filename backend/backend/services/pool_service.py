"""号池服务 - 薄荷双模式凭证共享池
支持 CLI 和 Antigravity 两种凭证类型的独立号池
"""
import httpx
import json
from typing import Dict, Any, List
from config import get_settings

settings = get_settings()


async def get_cli_pool_stats() -> Dict[str, Any]:
    """获取 CLI 号池统计数据"""
    return await _get_pool_stats(
        settings.CLI_POOL_API_BASE_URL,
        settings.CLI_POOL_API_AUTH_KEY
    )


async def get_anti_pool_stats() -> Dict[str, Any]:
    """获取 Antigravity 号池统计数据"""
    return await _get_pool_stats(
        settings.ANTI_POOL_API_BASE_URL,
        settings.ANTI_POOL_API_AUTH_KEY
    )


async def _get_pool_stats(base_url: str, auth_key: str) -> Dict[str, Any]:
    """获取号池统计数据（内部通用方法）"""
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.get(
                f"{base_url}/api/dashboard/stats",
                headers={
                    "Authorization": f"Bearer {auth_key}",
                    "Accept": "application/json"
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get("code") == 0:
                    key_count = data.get("data", {}).get("key_count", {})
                    return {
                        "alive_count": key_count.get("value", 0),
                        "dead_count": key_count.get("sub_value", 0),
                        "success": True
                    }
            
            return {
                "alive_count": 0,
                "dead_count": 0,
                "success": False,
                "error": "获取统计数据失败"
            }
        except Exception as e:
            print(f"获取号池统计失败: {e}")
            return {
                "alive_count": 0,
                "dead_count": 0,
                "success": False,
                "error": str(e)
            }


async def upload_keys_to_cli_pool(keys: List[Dict[str, Any]], group_id: int = 1) -> Dict[str, Any]:
    """上传凭证到 CLI 号池"""
    return await _upload_keys_to_pool(
        keys,
        settings.CLI_POOL_API_BASE_URL,
        settings.CLI_POOL_API_AUTH_KEY,
        group_id
    )


async def upload_keys_to_anti_pool(keys: List[Dict[str, Any]], group_id: int = 1) -> Dict[str, Any]:
    """上传凭证到 Antigravity 号池"""
    return await _upload_keys_to_pool(
        keys,
        settings.ANTI_POOL_API_BASE_URL,
        settings.ANTI_POOL_API_AUTH_KEY,
        group_id
    )


async def _upload_keys_to_pool(
    keys: List[Dict[str, Any]], 
    base_url: str, 
    auth_key: str,
    group_id: int = 1
) -> Dict[str, Any]:
    """上传凭证到号池（内部通用方法）"""
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            # 将 keys 转换为 JSON 字符串
            keys_text = json.dumps(keys)
            
            response = await client.post(
                f"{base_url}/api/keys/bulk",
                headers={
                    "Authorization": f"Bearer {auth_key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json"
                },
                json={
                    "group_id": group_id,
                    "keys_text": keys_text
                }
            )
            
            if response.status_code in [200, 201]:
                return {
                    "success": True,
                    "message": "上传成功",
                    "count": len(keys)
                }
            
            return {
                "success": False,
                "message": f"上传失败: HTTP {response.status_code}"
            }
        except Exception as e:
            print(f"上传凭证到号池失败: {e}")
            return {
                "success": False,
                "message": str(e)
            }


# 兼容旧接口（保留原有的单一号池方法）
async def get_pool_stats() -> Dict[str, Any]:
    """获取号池统计数据（兼容旧接口，默认返回 CLI 号池）"""
    return await get_cli_pool_stats()


async def upload_keys_to_pool(keys: List[Dict[str, Any]], group_id: int = 1) -> Dict[str, Any]:
    """上传凭证到号池（兼容旧接口，默认上传到 CLI 号池）"""
    return await upload_keys_to_cli_pool(keys, group_id)
