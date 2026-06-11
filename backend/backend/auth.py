"""OAuth2认证模块 - 薄荷CLI共享池"""
import secrets
import httpx
from typing import Optional, Dict, Any
from urllib.parse import urlencode
from fastapi import HTTPException
from config import get_settings

settings = get_settings()

# 存储 state 用于验证
pending_states: Dict[str, bool] = {}


def generate_auth_url() -> tuple[str, str]:
    """生成OAuth2授权URL"""
    state = secrets.token_urlsafe(32)
    pending_states[state] = True
    
    params = {
        "response_type": "code",
        "client_id": settings.OAUTH2_CLIENT_ID,
        "redirect_uri": settings.OAUTH2_REDIRECT_URI,
        "state": state,
    }
    
    auth_url = f"{settings.OAUTH2_AUTHORIZE_URL}?{urlencode(params)}"
    return auth_url, state


def verify_state(state: str) -> bool:
    """验证state"""
    if state in pending_states:
        del pending_states[state]
        return True
    return False


async def exchange_code_for_token(code: str) -> Dict[str, Any]:
    """用code换取token"""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            settings.OAUTH2_TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "client_id": settings.OAUTH2_CLIENT_ID,
                "client_secret": settings.OAUTH2_CLIENT_SECRET,
                "redirect_uri": settings.OAUTH2_REDIRECT_URI,
                "code": code,
            },
            headers={"Accept": "application/json"}
        )
        
        if response.status_code != 200:
            raise HTTPException(status_code=400, detail="获取token失败")
        
        return response.json()


async def get_user_info(access_token: str) -> Dict[str, Any]:
    """获取用户信息"""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            settings.OAUTH2_USERINFO_URL,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json"
            }
        )
        
        if response.status_code != 200:
            raise HTTPException(status_code=400, detail="获取用户信息失败")
        
        return response.json()

