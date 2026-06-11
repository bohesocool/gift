"""薄荷双模式凭证共享池 - 主应用

支持 CLI 和 Antigravity 两种凭证类型的独立管理

Requirements: 1.2, 1.3, 1.4, 2.1, 2.2, 2.3, 2.4, 3.1, 3.2, 4.1, 4.2, 5.1, 5.2,
              6.1-6.5, 7.1-7.5, 8.1-8.5, 9.1-9.5
"""
import json
import secrets
from contextlib import asynccontextmanager
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import get_settings
from database import init_db, get_or_create_user, record_donation, get_leaderboard, get_today_donation_count
from auth import generate_auth_url, verify_state, exchange_code_for_token, get_user_info
from services.cli_validator import validate_cli_key
from services.anti_validator import validate_anti_key
from services.pool_service import (
    get_cli_pool_stats,
    get_cli_pro_pool_stats,
    get_anti_pool_stats,
    upload_keys_to_cli_pool, 
    upload_keys_to_anti_pool
)
from services.oauth_generator import (
    generate_google_auth_url,
    verify_google_state,
    get_state_credential_type,
    complete_oauth_and_generate_credential,
    store_credential,
    pop_stored_credential
)
from services.credential_parser import parse_and_validate_credentials

settings = get_settings()

# 会话存储（内存存储）
# 格式: {session_id: {"user": {...}, "created_at": datetime}}
sessions: Dict[str, Dict[str, Any]] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    await init_db()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    lifespan=lifespan
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 获取项目根目录路径
BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

# 静态文件服务 - Requirements 2.1, 2.2, 2.3
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


class DonationRequest(BaseModel):
    """捐赠请求模型"""
    keys_text: str


def get_session_user(request: Request) -> Optional[Dict[str, Any]]:
    """获取当前会话用户
    
    从 cookie 中获取 session_id，验证会话有效性并返回用户信息
    会话有效期为 24 小时（Requirements 1.3）
    
    Args:
        request: FastAPI 请求对象
        
    Returns:
        Optional[Dict[str, Any]]: 用户信息字典，会话无效返回 None
        
    Requirements: 1.2, 1.3 - 会话管理和过期验证
    """
    session_id = request.cookies.get("session_id")
    if session_id and session_id in sessions:
        session = sessions[session_id]
        # 检查会话是否过期 (24小时) - Requirements 1.3
        created_at = session.get("created_at", datetime.now())
        if datetime.now() - created_at < timedelta(hours=settings.SESSION_EXPIRE_HOURS):
            return session.get("user")
        else:
            # 会话过期，删除
            del sessions[session_id]
    return None


# ==================== 页面路由 ====================

@app.get("/", response_class=HTMLResponse)
async def index():
    """CLI 主页
    
    返回 CLI 页面，显示 CLI 专属的仪表盘、排行榜和捐赠功能
    
    Requirements: 2.1, 2.2 - 提供导航菜单和 CLI 专属功能
    """
    index_path = FRONTEND_DIR / "index.html"
    with open(index_path, "r", encoding="utf-8") as f:
        return f.read()


@app.get("/anti", response_class=HTMLResponse)
async def anti_page():
    """Antigravity 页面
    
    返回 Antigravity 页面，显示 Antigravity 专属的仪表盘、排行榜和捐赠功能
    
    Requirements: 2.1, 2.3 - 提供导航菜单和 Antigravity 专属功能
    """
    anti_path = FRONTEND_DIR / "anti.html"
    with open(anti_path, "r", encoding="utf-8") as f:
        return f.read()


# ==================== 认证相关路由 ====================

@app.get("/api/auth/login")
async def login():
    """发起 OAuth2 登录 - Requirements 1.1"""
    auth_url, state = generate_auth_url()
    return {"auth_url": auth_url}


@app.get("/oauth2/callback")
async def oauth_callback(code: str = None, state: str = None, error: str = None):
    """OAuth2 回调处理 - Requirements 1.2"""
    if error:
        return RedirectResponse(url="/?error=auth_denied")
    
    if not code or not state:
        return RedirectResponse(url="/?error=invalid_callback")
    
    if not verify_state(state):
        return RedirectResponse(url="/?error=invalid_state")
    
    try:
        # 获取 token
        token_data = await exchange_code_for_token(code)
        access_token = token_data.get("access_token")
        
        if not access_token:
            return RedirectResponse(url="/?error=no_token")
        
        # 获取用户信息
        user_info = await get_user_info(access_token)
        
        # 保存或更新用户
        user = await get_or_create_user(user_info)
        
        # 创建会话 - Requirements 1.2
        session_id = secrets.token_urlsafe(32)
        sessions[session_id] = {
            "user": user,
            "created_at": datetime.now()
        }
        
        # 设置 cookie 并重定向
        response = RedirectResponse(url="/?login=success")
        response.set_cookie(
            key="session_id",
            value=session_id,
            httponly=True,
            max_age=86400,  # 24小时
            samesite="lax"
        )
        return response
        
    except Exception as e:
        print(f"OAuth callback error: {e}")
        return RedirectResponse(url="/?error=callback_failed")


@app.post("/api/auth/logout")
async def logout(request: Request):
    """退出登录 - Requirements 1.4"""
    session_id = request.cookies.get("session_id")
    if session_id and session_id in sessions:
        del sessions[session_id]
    
    response = JSONResponse({"success": True})
    response.delete_cookie("session_id")
    return response


@app.get("/api/user")
async def get_current_user(request: Request):
    """获取当前登录用户 - Requirements 1.2"""
    user = get_session_user(request)
    if user:
        return {"logged_in": True, "user": user}
    return {"logged_in": False, "user": None}


# ==================== 统计和排行榜路由 ====================

@app.get("/api/stats/cli")
async def get_cli_stats():
    """获取 CLI 号池统计数据 - Requirements 3.1, 3.2"""
    stats = await get_cli_pool_stats()
    today_count = await get_today_donation_count('cli')
    return {
        "alive_count": stats.get("alive_count", 0),
        "dead_count": stats.get("dead_count", 0),
        "today_donation_count": today_count
    }


@app.get("/api/stats/cli/pro")
async def get_cli_pro_stats():
    """获取 CLI Pro (3Pro) 号池统计数据"""
    stats = await get_cli_pro_pool_stats()
    return {
        "alive_count": stats.get("alive_count", 0),
        "dead_count": stats.get("dead_count", 0)
    }


@app.get("/api/stats/anti")
async def get_anti_stats():
    """获取 Antigravity 号池统计数据 - Requirements 4.1, 4.2"""
    stats = await get_anti_pool_stats()
    today_count = await get_today_donation_count('anti')
    return {
        "alive_count": stats.get("alive_count", 0),
        "dead_count": stats.get("dead_count", 0),
        "today_donation_count": today_count
    }


@app.get("/api/leaderboard/cli")
async def get_cli_leaderboard():
    """获取 CLI 捐赠排行榜 - Requirements 5.1"""
    leaderboard = await get_leaderboard(30, credential_type='cli')
    return {"leaderboard": leaderboard}


@app.get("/api/leaderboard/anti")
async def get_anti_leaderboard():
    """获取 Antigravity 捐赠排行榜 - Requirements 5.2"""
    leaderboard = await get_leaderboard(30, credential_type='anti')
    return {"leaderboard": leaderboard}


# ==================== 一键获取路由 ====================

@app.get("/api/oneclick/cli/auth")
async def oneclick_cli_auth():
    """CLI 一键获取授权 - Requirements 6.1
    
    使用统一的回调地址，通过 state 参数区分凭证类型
    这样可以兼容 Google OAuth 客户端只配置了一个回调地址的情况
    """
    auth_url, state = generate_google_auth_url(
        settings.GOOGLE_OAUTH_REDIRECT_URI,  # 使用统一的回调地址
        credential_type="cli"
    )
    return {"auth_url": auth_url, "state": state}


@app.get("/api/oneclick/anti/auth")
async def oneclick_anti_auth():
    """Antigravity 一键获取授权 - Requirements 7.1
    
    使用统一的回调地址，通过 state 参数区分凭证类型
    这样可以兼容 Google OAuth 客户端只配置了一个回调地址的情况
    """
    auth_url, state = generate_google_auth_url(
        settings.GOOGLE_OAUTH_REDIRECT_URI,  # 使用统一的回调地址
        credential_type="anti"
    )
    return {"auth_url": auth_url, "state": state}



# 注意：CLI 和 Antigravity 的一键获取都使用统一的回调地址 /oauth2/google/callback
# 通过 state 参数区分凭证类型，这样可以兼容 Google OAuth 客户端只配置了一个回调地址的情况
# 原有的 /oauth2/google/cli/callback 和 /oauth2/google/anti/callback 路由已移除


async def _handle_google_oauth_callback(
    code: str,
    state: str,
    error: str,
    redirect_uri: str,
    credential_type: str,
    redirect_base: str
) -> RedirectResponse:
    """Google OAuth 回调处理的通用逻辑
    
    Args:
        code: 授权码
        state: state 参数
        error: 错误信息
        redirect_uri: OAuth 回调地址
        credential_type: 凭证类型 ('cli' 或 'anti')
        redirect_base: 重定向基础路径
        
    Returns:
        RedirectResponse: 重定向响应
    """
    if error:
        return RedirectResponse(url=f"{redirect_base}?oneclick_error=auth_denied")
    
    if not code or not state:
        return RedirectResponse(url=f"{redirect_base}?oneclick_error=invalid_callback")
    
    if not verify_google_state(state):
        return RedirectResponse(url=f"{redirect_base}?oneclick_error=invalid_state")
    
    try:
        # 完成 OAuth 流程并生成凭证
        credential = await complete_oauth_and_generate_credential(
            code, 
            redirect_uri,
            credential_type
        )
        
        if not credential:
            return RedirectResponse(url=f"{redirect_base}?oneclick_error=generate_failed")
        
        # 生成唯一的凭证 ID 用于前端获取
        credential_id = secrets.token_urlsafe(16)
        store_credential(credential_id, credential)
        
        # 重定向回前端，带上凭证 ID
        return RedirectResponse(url=f"{redirect_base}?oneclick_success={credential_id}")
        
    except Exception as e:
        print(f"Google OAuth callback error: {e}")
        return RedirectResponse(url=f"{redirect_base}?oneclick_error=callback_failed")


@app.get("/api/oneclick/cli/callback")
async def oneclick_cli_callback(code: str = None, state: str = None):
    """CLI 一键获取回调处理（手动提交回调地址）
    
    用户在新窗口完成 Google 授权后，将 localhost 回调地址粘贴到页面，
    前端解析出 code 和 state 参数后调用此接口
    """
    if not code:
        raise HTTPException(status_code=400, detail="缺少授权码 (code)")
    
    try:
        # 完成 OAuth 流程并生成凭证
        credential = await complete_oauth_and_generate_credential(
            code, 
            settings.GOOGLE_OAUTH_REDIRECT_URI,
            "cli"
        )
        
        if not credential:
            raise HTTPException(status_code=500, detail="凭证生成失败")
        
        return {"credential": credential}
        
    except Exception as e:
        print(f"CLI callback error: {e}")
        raise HTTPException(status_code=500, detail=f"处理回调失败: {str(e)}")


@app.get("/api/oneclick/anti/callback")
async def oneclick_anti_callback(code: str = None, state: str = None):
    """Antigravity 一键获取回调处理（手动提交回调地址）
    
    用户在新窗口完成 Google 授权后，将 localhost 回调地址粘贴到页面，
    前端解析出 code 和 state 参数后调用此接口
    """
    if not code:
        raise HTTPException(status_code=400, detail="缺少授权码 (code)")
    
    try:
        # 完成 OAuth 流程并生成凭证
        credential = await complete_oauth_and_generate_credential(
            code, 
            settings.GOOGLE_OAUTH_REDIRECT_URI,
            "anti"
        )
        
        if not credential:
            raise HTTPException(status_code=500, detail="凭证生成失败")
        
        return {"credential": credential}
        
    except Exception as e:
        print(f"Antigravity callback error: {e}")
        raise HTTPException(status_code=500, detail=f"处理回调失败: {str(e)}")


@app.get("/api/oneclick/credential/{credential_id}")
async def get_oneclick_credential(credential_id: str):
    """获取一键生成的凭证 - Requirements 6.5, 7.5"""
    credential = pop_stored_credential(credential_id)
    if not credential:
        raise HTTPException(status_code=404, detail="凭证不存在或已过期")
    return {"credential": credential}


# ==================== 捐赠路由 ====================

@app.post("/api/donate/cli")
async def donate_cli(request: Request, donation: DonationRequest):
    """CLI 凭证捐赠 - 支持根据模型能力分配到不同号池
    
    验证逻辑：
    - gemini-3-pro-preview 可用 → 上传到 groupId=4
    - gemini-2.5-flash 可用 → 上传到 groupId=1
    """
    user = get_session_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="请先登录")
    
    try:
        # 解析凭证
        credentials, parse_errors = parse_and_validate_credentials(donation.keys_text)
        
        if not credentials:
            error_msg = "; ".join(parse_errors) if parse_errors else "未找到有效的凭证"
            raise HTTPException(status_code=400, detail=error_msg)
        
        # 验证每个凭证，按 group_id 分组
        keys_by_group: Dict[int, list] = {1: [], 4: []}
        
        for key_data in credentials:
            # CLI 验证返回 4 个值：(is_valid, project_id, updated_key, group_id)
            is_valid, project_id, updated_key, group_id = await validate_cli_key(key_data)
            if is_valid and updated_key and group_id in keys_by_group:
                keys_by_group[group_id].append(updated_key)
        
        total_valid = len(keys_by_group[1]) + len(keys_by_group[4])
        
        if total_valid == 0:
            raise HTTPException(status_code=400, detail="所有凭证验证失败，请检查凭证是否有效")
        
        # 分别上传到不同的号池
        upload_success = True
        
        if keys_by_group[4]:
            print(f"🚀 上传 {len(keys_by_group[4])} 个 gemini-3-pro 凭证到 groupId=4")
            result = await upload_keys_to_cli_pool(keys_by_group[4], group_id=4)
            if not result.get("success"):
                upload_success = False
        
        if keys_by_group[1]:
            print(f"🚀 上传 {len(keys_by_group[1])} 个 gemini-2.5-flash 凭证到 groupId=1")
            result = await upload_keys_to_cli_pool(keys_by_group[1], group_id=1)
            if not result.get("success"):
                upload_success = False
        
        if not upload_success:
            raise HTTPException(status_code=500, detail="部分凭证上传到号池失败")
        
        # 记录捐赠
        await record_donation(
            user_id=user["id"],
            username=user["username"],
            name=user.get("name", user["username"]),
            avatar_url=user.get("avatar_url", ""),
            valid_count=total_valid,
            credential_type="cli"
        )
        
        # 构建详细消息
        msg_parts = []
        if keys_by_group[4]:
            msg_parts.append(f"{len(keys_by_group[4])} 个 Pro 凭证")
        if keys_by_group[1]:
            msg_parts.append(f"{len(keys_by_group[1])} 个 Flash 凭证")
        
        return {
            "success": True,
            "message": f"成功捐赠 {' + '.join(msg_parts)}",
            "total_submitted": len(credentials),
            "valid_count": total_valid,
            "pro_count": len(keys_by_group[4]),
            "flash_count": len(keys_by_group[1])
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"CLI 捐赠处理失败: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="处理捐赠时发生错误")


@app.post("/api/donate/anti")
async def donate_anti(request: Request, donation: DonationRequest):
    """Antigravity 凭证捐赠 - Requirements 9.1, 9.2, 9.3, 9.4, 9.5"""
    return await _handle_donation(
        request=request,
        keys_text=donation.keys_text,
        credential_type="anti",
        validator=validate_anti_key,
        uploader=upload_keys_to_anti_pool
    )


async def _handle_donation(
    request: Request,
    keys_text: str,
    credential_type: str,
    validator,
    uploader
) -> Dict[str, Any]:
    """捐赠处理的通用逻辑
    
    Args:
        request: FastAPI 请求对象
        keys_text: 凭证文本
        credential_type: 凭证类型 ('cli' 或 'anti')
        validator: 凭证验证函数
        uploader: 号池上传函数
        
    Returns:
        Dict[str, Any]: 捐赠结果
        
    Requirements: 8.1-8.5, 9.1-9.5
    """
    user = get_session_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="请先登录")
    
    try:
        # 解析凭证 - Requirements 8.1, 9.1, 8.5, 9.5
        credentials, parse_errors = parse_and_validate_credentials(keys_text)
        
        if not credentials:
            error_msg = "; ".join(parse_errors) if parse_errors else "未找到有效的凭证"
            raise HTTPException(status_code=400, detail=error_msg)
        
        # 验证每个凭证 - Requirements 8.2, 9.2
        valid_keys = []
        for key_data in credentials:
            is_valid, project_id, updated_key = await validator(key_data)
            if is_valid and updated_key:
                valid_keys.append(updated_key)
        
        if not valid_keys:
            raise HTTPException(status_code=400, detail="所有凭证验证失败，请检查凭证是否有效")
        
        # 上传到号池 - Requirements 8.3, 9.3
        upload_result = await uploader(valid_keys)
        
        if not upload_result.get("success"):
            raise HTTPException(status_code=500, detail="上传到号池失败")
        
        # 记录捐赠 - Requirements 8.4, 9.4
        await record_donation(
            user_id=user["id"],
            username=user["username"],
            name=user.get("name", user["username"]),
            avatar_url=user.get("avatar_url", ""),
            valid_count=len(valid_keys),
            credential_type=credential_type
        )
        
        type_name = "CLI" if credential_type == "cli" else "Antigravity"
        return {
            "success": True,
            "message": f"成功捐赠 {len(valid_keys)} 个有效 {type_name} 凭证",
            "total_submitted": len(credentials),
            "valid_count": len(valid_keys)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"捐赠处理失败: {e}")
        raise HTTPException(status_code=500, detail="处理捐赠时发生错误")


# ==================== 兼容旧接口 ====================

@app.get("/api/stats")
async def get_stats():
    """获取仪表盘统计数据（兼容旧接口，默认返回 CLI）"""
    return await get_cli_stats()


@app.get("/api/leaderboard")
async def get_donation_leaderboard():
    """获取捐赠排行榜（兼容旧接口，默认返回 CLI）"""
    return await get_cli_leaderboard()


@app.get("/api/oneclick/auth")
async def oneclick_auth():
    """一键获取授权（兼容旧接口，默认 CLI）"""
    return await oneclick_cli_auth()


@app.get("/oauth2/google/callback")
async def google_oauth_callback(code: str = None, state: str = None, error: str = None):
    """Google OAuth 回调（兼容旧接口）"""
    # 尝试从 state 获取凭证类型
    credential_type = get_state_credential_type(state) if state else "cli"
    
    if credential_type == "anti":
        return await _handle_google_oauth_callback(
            code=code,
            state=state,
            error=error,
            redirect_uri=settings.GOOGLE_OAUTH_REDIRECT_URI,
            credential_type="anti",
            redirect_base="/anti"
        )
    else:
        return await _handle_google_oauth_callback(
            code=code,
            state=state,
            error=error,
            redirect_uri=settings.GOOGLE_OAUTH_REDIRECT_URI,
            credential_type="cli",
            redirect_base="/"
        )


@app.post("/api/donate")
async def donate(request: Request, donation: DonationRequest):
    """捐赠凭证（兼容旧接口，默认 CLI）"""
    return await donate_cli(request, donation)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8181)
