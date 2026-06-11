"""号池服务 - 薄荷双模式凭证共享池
支持 CLI 和 Antigravity 两种凭证类型的独立号池
"""
import httpx
import json
from typing import Dict, Any, List
from config import get_settings

settings = get_settings()


async def get_cli_pool_stats() -> Dict[str, Any]:
    """获取 CLI 号池统计数据（groupId=1，Flash）"""
    return await _get_pool_stats_by_group(
        settings.CLI_POOL_API_BASE_URL,
        settings.CLI_POOL_API_AUTH_KEY,
        group_id=1
    )


async def get_cli_pro_pool_stats() -> Dict[str, Any]:
    """获取 CLI Pro 号池统计数据（groupId=4，3Pro）"""
    return await _get_pool_stats_by_group(
        settings.CLI_POOL_API_BASE_URL,
        settings.CLI_POOL_API_AUTH_KEY,
        group_id=4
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


async def _get_pool_stats_by_group(base_url: str, auth_key: str, group_id: int) -> Dict[str, Any]:
    """获取指定 group_id 的号池统计数据"""
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.get(
                f"{base_url}/api/dashboard/stats?group_id={group_id}",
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


async def upload_keys_to_anti_pool(keys: List[Dict[str, Any]], group_id: int = 2) -> Dict[str, Any]:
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
            
            print(f"🔄 正在上传 {len(keys)} 个凭证到号池: {base_url}")
            print(f"   请求地址: {base_url}/api/keys/bulk")
            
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
            
            print(f"   响应状态: {response.status_code}")
            print(f"   响应内容: {response.text[:500] if response.text else 'empty'}")
            
            if response.status_code in [200, 201]:
                # 尝试解析响应
                try:
                    data = response.json()
                    print(f"   响应数据: {data}")
                    # 检查响应中是否有 code 字段（某些 API 使用 code: 0 表示成功）
                    if data.get("code") == 0 or data.get("success") == True:
                        return {
                            "success": True,
                            "message": "上传成功",
                            "count": len(keys)
                        }
                except:
                    pass
                
                return {
                    "success": True,
                    "message": "上传成功",
                    "count": len(keys)
                }
            
            print(f"❌ 上传失败: HTTP {response.status_code}")
            return {
                "success": False,
                "message": f"上传失败: HTTP {response.status_code} - {response.text[:200] if response.text else 'no response'}"
            }
        except Exception as e:
            print(f"❌ 上传凭证到号池失败: {e}")
            import traceback
            traceback.print_exc()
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
