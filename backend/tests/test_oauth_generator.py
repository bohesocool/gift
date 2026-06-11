"""OAuth 生成服务测试 - 一键获取功能

测试 services/oauth_generator.py 模块的核心功能
Requirements: 6.1, 6.2, 6.3, 6.4, 7.1, 7.2, 7.3, 7.4
"""
import pytest
from services.oauth_generator import (
    generate_google_auth_url,
    verify_google_state,
    get_state_credential_type,
    store_credential,
    get_stored_credential,
    pop_stored_credential,
    pending_google_states,
    generated_credentials,
)


class TestGoogleAuthUrl:
    """测试 Google OAuth 授权 URL 生成"""
    
    def setup_method(self):
        """每个测试前清理状态"""
        pending_google_states.clear()
        generated_credentials.clear()
    
    def test_generate_cli_auth_url(self):
        """测试生成 CLI 授权 URL"""
        url, state = generate_google_auth_url("http://localhost:8181/callback", "cli")
        
        # 验证 URL 包含必要的参数
        assert "accounts.google.com" in url
        assert "client_id=" in url
        assert "redirect_uri=" in url
        assert "response_type=code" in url
        assert "access_type=offline" in url
        assert f"state={state}" in url
        
        # 验证 state 被存储
        assert state in pending_google_states
        assert pending_google_states[state]["credential_type"] == "cli"
    
    def test_generate_anti_auth_url(self):
        """测试生成 Antigravity 授权 URL"""
        url, state = generate_google_auth_url("http://localhost:8181/callback", "anti")
        
        # 验证 URL 包含必要的参数
        assert "accounts.google.com" in url
        assert f"state={state}" in url
        
        # 验证 state 被存储且类型正确
        assert state in pending_google_states
        assert pending_google_states[state]["credential_type"] == "anti"
    
    def test_state_is_unique(self):
        """测试每次生成的 state 都是唯一的"""
        _, state1 = generate_google_auth_url("http://localhost:8181/callback", "cli")
        _, state2 = generate_google_auth_url("http://localhost:8181/callback", "cli")
        
        assert state1 != state2


class TestStateVerification:
    """测试 state 验证"""
    
    def setup_method(self):
        """每个测试前清理状态"""
        pending_google_states.clear()
    
    def test_verify_valid_state(self):
        """测试验证有效的 state"""
        _, state = generate_google_auth_url("http://localhost:8181/callback", "cli")
        
        assert verify_google_state(state) is True
    
    def test_verify_invalid_state(self):
        """测试验证无效的 state"""
        assert verify_google_state("invalid-state") is False
    
    def test_state_cannot_be_reused(self):
        """测试 state 不能重复使用"""
        _, state = generate_google_auth_url("http://localhost:8181/callback", "cli")
        
        # 第一次验证成功
        assert verify_google_state(state) is True
        # 第二次验证失败
        assert verify_google_state(state) is False
    
    def test_get_state_credential_type(self):
        """测试获取 state 对应的凭证类型"""
        _, cli_state = generate_google_auth_url("http://localhost:8181/callback", "cli")
        _, anti_state = generate_google_auth_url("http://localhost:8181/callback", "anti")
        
        assert get_state_credential_type(cli_state) == "cli"
        assert get_state_credential_type(anti_state) == "anti"
        assert get_state_credential_type("invalid") is None


class TestCredentialStorage:
    """测试凭证临时存储"""
    
    def setup_method(self):
        """每个测试前清理状态"""
        generated_credentials.clear()
    
    def test_store_and_get_credential(self):
        """测试存储和获取凭证"""
        test_cred = {
            "refresh_token": "test-refresh",
            "project_id": "test-project",
            "access_token": "test-access"
        }
        
        store_credential("test-id", test_cred)
        retrieved = get_stored_credential("test-id")
        
        assert retrieved == test_cred
    
    def test_get_nonexistent_credential(self):
        """测试获取不存在的凭证"""
        assert get_stored_credential("nonexistent") is None
    
    def test_pop_credential(self):
        """测试获取并删除凭证"""
        test_cred = {
            "refresh_token": "test-refresh",
            "project_id": "test-project",
            "access_token": "test-access"
        }
        
        store_credential("test-id", test_cred)
        
        # pop 应该返回凭证
        popped = pop_stored_credential("test-id")
        assert popped == test_cred
        
        # pop 后凭证应该不存在
        assert get_stored_credential("test-id") is None
    
    def test_pop_nonexistent_credential(self):
        """测试 pop 不存在的凭证"""
        assert pop_stored_credential("nonexistent") is None
    
    def test_credential_contains_required_fields(self):
        """测试凭证包含必要字段 (Requirements 6.4, 7.4)"""
        # 模拟生成的凭证应包含三个必要字段
        test_cred = {
            "refresh_token": "test-refresh",
            "project_id": "test-project",
            "access_token": "test-access"
        }
        
        store_credential("test-id", test_cred)
        retrieved = get_stored_credential("test-id")
        
        # 验证必要字段存在
        assert "refresh_token" in retrieved
        assert "project_id" in retrieved
        assert "access_token" in retrieved
