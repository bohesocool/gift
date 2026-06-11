"""配置模块 - 薄荷双模式凭证共享池
支持 CLI 和 Antigravity 两种凭证类型的独立配置
"""
import os
from pathlib import Path
import secrets
from pydantic_settings import BaseSettings


def find_env_file():
    """查找 .env 文件，支持多个位置"""
    # 可能的 .env 文件位置
    possible_paths = [
        Path(".env"),                    # 当前目录 (backend/)
        Path("../.env"),                 # 上级目录 (项目根目录)
        Path(__file__).parent / ".env",  # config.py 同目录
        Path(__file__).parent.parent / ".env",  # 项目根目录
    ]
    
    for path in possible_paths:
        if path.exists():
            return str(path.resolve())
    
    return ".env"  # 默认


class Settings(BaseSettings):
    """应用配置 - 支持 CLI 和 Antigravity 双模式"""
    
    # ==================== 应用配置 ====================
    APP_NAME: str = "薄荷共享池"
    APP_SECRET_KEY: str = secrets.token_urlsafe(32)  # 自动生成随机密钥
    DEBUG: bool = False
    
    # ==================== OAuth2 配置 (linux.do) ====================
    OAUTH2_CLIENT_ID: str = ""
    OAUTH2_CLIENT_SECRET: str = ""
    OAUTH2_REDIRECT_URI: str = "http://localhost:8181/oauth2/callback"
    OAUTH2_AUTHORIZE_URL: str = "https://connect.linux.do/oauth2/authorize"
    OAUTH2_TOKEN_URL: str = "https://connect.linux.do/oauth2/token"
    OAUTH2_USERINFO_URL: str = "https://connect.linux.do/api/user"

    # ==================== CLI 号池配置 ====================
    # CLI 凭证使用 cloudaicompanion.googleapis.com API
    CLI_POOL_API_BASE_URL: str = "http://localhost:5035"
    CLI_POOL_API_AUTH_KEY: str = "change-me-cli-pool-api-auth-key"

    # ==================== Antigravity 号池配置 ====================
    # Antigravity 凭证使用 cloudcode-pa.googleapis.com API
    ANTI_POOL_API_BASE_URL: str = "http://localhost:5036"
    ANTI_POOL_API_AUTH_KEY: str = "change-me-anti-pool-api-auth-key"
    
    # ==================== Google OAuth 一键获取配置 ====================
    # CLI 和 Antigravity 使用不同的回调地址
    GOOGLE_OAUTH_REDIRECT_URI_CLI: str = "http://localhost:8181/oauth2/google/cli/callback"
    GOOGLE_OAUTH_REDIRECT_URI_ANTI: str = "http://localhost:8181/oauth2/google/anti/callback"
    GOOGLE_CLI_CLIENT_ID: str = ""
    GOOGLE_CLI_CLIENT_SECRET: str = ""
    GOOGLE_ANTI_CLIENT_ID: str = ""
    GOOGLE_ANTI_CLIENT_SECRET: str = ""
    
    # 兼容旧配置（保留原有的单一回调地址）
    GOOGLE_OAUTH_REDIRECT_URI: str = "http://localhost:8181/oauth2/google/callback"
    
    # ==================== 数据库配置 ====================
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/bohe_pool.db"
    
    # ==================== 会话配置 ====================
    SESSION_EXPIRE_HOURS: int = 24  # 会话过期时间（小时）
    
    model_config = {
        "env_file": find_env_file(),
        "env_file_encoding": "utf-8",
        "extra": "ignore"
    }


# 全局设置实例（启动时加载一次）
_settings = None


def get_settings() -> Settings:
    """获取配置实例（单例模式）"""
    global _settings
    if _settings is None:
        _settings = Settings()
        # 打印加载的配置（调试用）
        if _settings.DEBUG:
            print(f"📝 配置已加载:")
            print(f"   - CLI 号池: {_settings.CLI_POOL_API_BASE_URL}")
            print(f"   - Antigravity 号池: {_settings.ANTI_POOL_API_BASE_URL}")
            print(f"   - CLI OAuth 回调: {_settings.GOOGLE_OAUTH_REDIRECT_URI_CLI}")
            print(f"   - Antigravity OAuth 回调: {_settings.GOOGLE_OAUTH_REDIRECT_URI_ANTI}")
    return _settings


def reset_settings():
    """重置配置实例（用于测试）"""
    global _settings
    _settings = None
