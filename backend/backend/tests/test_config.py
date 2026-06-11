"""配置模块测试"""
import pytest
import os
import sys

# 添加 backend 目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Settings, get_settings, reset_settings


class TestSettings:
    """配置类测试"""
    
    def setup_method(self):
        """每个测试前重置配置"""
        reset_settings()
    
    def test_settings_has_required_fields(self):
        """测试配置包含所有必要字段"""
        settings = Settings()
        
        # OAuth2 配置
        assert hasattr(settings, 'OAUTH2_CLIENT_ID')
        assert hasattr(settings, 'OAUTH2_CLIENT_SECRET')
        assert hasattr(settings, 'OAUTH2_REDIRECT_URI')
        
        # CLI 号池配置
        assert hasattr(settings, 'CLI_POOL_API_BASE_URL')
        assert hasattr(settings, 'CLI_POOL_API_AUTH_KEY')
        
        # Antigravity 号池配置
        assert hasattr(settings, 'ANTI_POOL_API_BASE_URL')
        assert hasattr(settings, 'ANTI_POOL_API_AUTH_KEY')
        
        # 应用配置
        assert hasattr(settings, 'APP_SECRET_KEY')
        assert hasattr(settings, 'APP_NAME')
    
    def test_settings_default_values(self):
        """测试配置默认值"""
        settings = Settings()
        
        assert settings.APP_NAME == "薄荷共享池"
        assert settings.SESSION_EXPIRE_HOURS == 24
        assert settings.DEBUG is False
    
    def test_get_settings_singleton(self):
        """测试 get_settings 返回单例"""
        settings1 = get_settings()
        settings2 = get_settings()
        
        assert settings1 is settings2
    
    def test_reset_settings(self):
        """测试重置配置"""
        settings1 = get_settings()
        reset_settings()
        settings2 = get_settings()
        
        # 重置后应该是新实例
        assert settings1 is not settings2
    
    def test_cli_and_anti_pool_configs_are_independent(self):
        """测试 CLI 和 Antigravity 号池配置是独立的"""
        settings = Settings()
        
        # 两个号池应该有不同的配置
        assert settings.CLI_POOL_API_BASE_URL != settings.ANTI_POOL_API_BASE_URL or \
               settings.CLI_POOL_API_AUTH_KEY != settings.ANTI_POOL_API_AUTH_KEY
    
    def test_google_oauth_redirect_uris_are_different(self):
        """测试 CLI 和 Antigravity 的 Google OAuth 回调地址不同"""
        settings = Settings()
        
        assert settings.GOOGLE_OAUTH_REDIRECT_URI_CLI != settings.GOOGLE_OAUTH_REDIRECT_URI_ANTI
