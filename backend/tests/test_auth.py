"""认证模块测试"""
import pytest
import os
import sys

# 添加 backend 目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from auth import generate_auth_url, verify_state, pending_states


class TestAuth:
    """认证模块测试"""
    
    def setup_method(self):
        """每个测试前清理 pending_states"""
        pending_states.clear()
    
    def test_generate_auth_url_returns_url_and_state(self):
        """测试生成授权 URL 返回 URL 和 state"""
        auth_url, state = generate_auth_url()
        
        assert auth_url is not None
        assert state is not None
        assert len(state) > 0
    
    def test_generate_auth_url_contains_required_params(self):
        """测试授权 URL 包含必要参数"""
        auth_url, state = generate_auth_url()
        
        assert "response_type=code" in auth_url
        assert "client_id=" in auth_url
        assert "redirect_uri=" in auth_url
        assert f"state={state}" in auth_url
    
    def test_generate_auth_url_stores_state(self):
        """测试生成授权 URL 后 state 被存储"""
        auth_url, state = generate_auth_url()
        
        assert state in pending_states
        assert pending_states[state] is True
    
    def test_verify_state_returns_true_for_valid_state(self):
        """测试验证有效的 state 返回 True"""
        auth_url, state = generate_auth_url()
        
        result = verify_state(state)
        
        assert result is True
    
    def test_verify_state_removes_state_after_verification(self):
        """测试验证后 state 被移除"""
        auth_url, state = generate_auth_url()
        
        verify_state(state)
        
        assert state not in pending_states
    
    def test_verify_state_returns_false_for_invalid_state(self):
        """测试验证无效的 state 返回 False"""
        result = verify_state("invalid_state_12345")
        
        assert result is False
    
    def test_verify_state_returns_false_for_reused_state(self):
        """测试重复使用的 state 返回 False"""
        auth_url, state = generate_auth_url()
        
        # 第一次验证
        verify_state(state)
        
        # 第二次验证应该失败
        result = verify_state(state)
        
        assert result is False
    
    def test_multiple_states_can_be_generated(self):
        """测试可以生成多个 state"""
        url1, state1 = generate_auth_url()
        url2, state2 = generate_auth_url()
        
        assert state1 != state2
        assert state1 in pending_states
        assert state2 in pending_states
