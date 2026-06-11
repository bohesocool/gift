/**
 * 薄荷共享池 - 公共 JavaScript 模块
 * 包含 Toast 消息、登录/退出、用户状态检查、加载状态管理
 */

// ==================== 全局状态 ====================
let currentUser = null;

// ==================== Toast 消息组件 ====================

/**
 * 显示 Toast 消息
 * @param {string} type - 消息类型: 'success' | 'error' | 'warning' | 'info'
 * @param {string} message - 消息内容
 * @param {number} duration - 显示时长（毫秒），默认 3000
 */
function showToast(type, message, duration = 3000) {
    const container = getOrCreateToastContainer();
    const icons = {
        success: '✅',
        error: '❌',
        warning: '⚠️',
        info: 'ℹ️'
    };
    
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
        <span class="toast-icon">${icons[type] || icons.info}</span>
        <span class="toast-message">${escapeHtml(message)}</span>
    `;
    
    container.appendChild(toast);
    
    // 自动移除
    setTimeout(() => {
        toast.style.animation = 'slideOut 0.3s ease forwards';
        setTimeout(() => toast.remove(), 300);
    }, duration);
}

/**
 * 获取或创建 Toast 容器
 */
function getOrCreateToastContainer() {
    let container = document.getElementById('toastContainer');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toastContainer';
        container.className = 'toast-container';
        document.body.appendChild(container);
    }
    return container;
}

// ==================== 用户认证 ====================

/**
 * 加载用户信息
 * @returns {Promise<Object|null>} 用户信息或 null
 */
async function loadUserInfo() {
    try {
        const response = await fetch('/api/user');
        const data = await response.json();
        
        if (data.logged_in) {
            currentUser = data.user;
            updateUserUI();
            return currentUser;
        } else {
            currentUser = null;
            updateUserUI();
            return null;
        }
    } catch (error) {
        console.error('加载用户信息失败:', error);
        currentUser = null;
        updateUserUI();
        return null;
    }
}

/**
 * 获取当前用户
 * @returns {Object|null} 当前用户信息
 */
function getCurrentUser() {
    return currentUser;
}

/**
 * 发起登录
 */
async function handleLogin() {
    try {
        const response = await fetch('/api/auth/login');
        const data = await response.json();
        
        if (data.auth_url) {
            window.location.href = data.auth_url;
        }
    } catch (error) {
        console.error('发起登录失败:', error);
        showToast('error', '无法发起登录，请稍后重试');
    }
}

/**
 * 退出登录
 */
async function handleLogout() {
    try {
        await fetch('/api/auth/logout', { method: 'POST' });
        currentUser = null;
        updateUserUI();
        showToast('success', '已退出登录');
    } catch (error) {
        console.error('退出登录失败:', error);
        showToast('error', '退出登录失败');
    }
}

/**
 * 更新用户 UI 显示
 * 根据登录状态显示/隐藏相关元素
 */
function updateUserUI() {
    const userArea = document.getElementById('userArea');
    const donateForm = document.getElementById('donateForm');
    const donateLocked = document.getElementById('donateLocked');
    
    if (!userArea) return;
    
    if (currentUser) {
        userArea.innerHTML = `
            <div class="user-info">
                <img class="user-avatar" 
                     src="${currentUser.avatar_url || generateAvatar(currentUser.username)}" 
                     alt="${currentUser.name}"
                     onerror="this.src='${generateAvatar(currentUser.username)}'">
                <span class="user-name">${escapeHtml(currentUser.name || currentUser.username)}</span>
            </div>
            <button class="btn btn-logout" onclick="handleLogout()">退出</button>
        `;
        
        if (donateForm) donateForm.classList.remove('hidden');
        if (donateLocked) donateLocked.classList.remove('show');
    } else {
        userArea.innerHTML = `
            <button class="btn btn-login" onclick="handleLogin()">
                <span class="btn-icon">⚡</span>
                登录
            </button>
        `;
        
        if (donateForm) donateForm.classList.add('hidden');
        if (donateLocked) donateLocked.classList.add('show');
    }
}

// ==================== 加载状态管理 ====================

/**
 * 显示页面加载状态
 * @param {string} text - 加载提示文字
 */
function showPageLoading(text = '加载中...') {
    let loader = document.getElementById('pageLoading');
    if (!loader) {
        loader = document.createElement('div');
        loader.id = 'pageLoading';
        loader.className = 'page-loading';
        loader.innerHTML = `
            <div class="loading-spinner"></div>
            <span class="page-loading-text">${escapeHtml(text)}</span>
        `;
        document.body.appendChild(loader);
    } else {
        loader.classList.remove('hidden');
        const textEl = loader.querySelector('.page-loading-text');
        if (textEl) textEl.textContent = text;
    }
}

/**
 * 隐藏页面加载状态
 */
function hidePageLoading() {
    const loader = document.getElementById('pageLoading');
    if (loader) {
        loader.classList.add('hidden');
    }
}

/**
 * 设置按钮加载状态
 * @param {HTMLElement} button - 按钮元素
 * @param {boolean} loading - 是否加载中
 */
function setButtonLoading(button, loading) {
    if (!button) return;
    
    if (loading) {
        button.classList.add('loading');
        button.disabled = true;
    } else {
        button.classList.remove('loading');
        button.disabled = false;
    }
}

/**
 * 显示内容加载状态
 * @param {HTMLElement} container - 容器元素
 * @param {string} text - 加载提示文字
 */
function showContentLoading(container, text = '加载中...') {
    if (!container) return;
    
    container.innerHTML = `
        <div class="content-loading">
            <div class="loading-spinner"></div>
            <span>${escapeHtml(text)}</span>
        </div>
    `;
}

// ==================== URL 参数处理 ====================

/**
 * 检查 URL 参数并显示相应消息
 * @param {Object} options - 配置选项
 * @param {string} options.credentialType - 凭证类型 ('cli' | 'anti')
 */
function checkUrlParams(options = {}) {
    const urlParams = new URLSearchParams(window.location.search);
    const credentialType = options.credentialType || 'cli';
    const basePath = credentialType === 'anti' ? '/anti' : '/';
    
    // 登录成功
    if (urlParams.has('login')) {
        showToast('success', '登录成功，欢迎回来！');
        window.history.replaceState({}, '', basePath);
    }
    
    // 登录错误
    if (urlParams.has('error')) {
        const error = urlParams.get('error');
        let message = '登录失败，请重试';
        switch (error) {
            case 'auth_denied': message = '授权已取消'; break;
            case 'invalid_callback': message = '回调参数无效'; break;
            case 'invalid_state': message = '安全验证失败，请重试'; break;
            case 'no_token': message = '获取令牌失败'; break;
            case 'callback_failed': message = '认证回调失败'; break;
        }
        showToast('error', message);
        window.history.replaceState({}, '', basePath);
    }
    
    // 一键获取成功
    if (urlParams.has('oneclick_success')) {
        const credentialId = urlParams.get('oneclick_success');
        window.history.replaceState({}, '', basePath);
        return { type: 'oneclick_success', credentialId };
    }
    
    // 一键获取错误
    if (urlParams.has('oneclick_error')) {
        const error = urlParams.get('oneclick_error');
        let message = '一键获取失败，请重试';
        switch (error) {
            case 'auth_denied': message = 'Google 授权已取消'; break;
            case 'invalid_callback': message = '回调参数无效'; break;
            case 'invalid_state': message = '安全验证失败，请重试'; break;
            case 'generate_failed': message = '凭证生成失败，请检查账号权限'; break;
            case 'callback_failed': message = '处理回调时发生错误'; break;
        }
        showToast('error', message);
        window.history.replaceState({}, '', basePath);
    }
    
    return null;
}

// ==================== 工具函数 ====================

/**
 * HTML 转义
 * @param {string} text - 原始文本
 * @returns {string} 转义后的文本
 */
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

/**
 * 生成默认头像 URL
 * @param {string} username - 用户名
 * @returns {string} 头像 URL
 */
function generateAvatar(username) {
    return `https://api.dicebear.com/7.x/initials/svg?seed=${encodeURIComponent(username || 'user')}&backgroundColor=16a34a`;
}

/**
 * 数字动画
 * @param {string} elementId - 元素 ID
 * @param {number} endValue - 目标值
 * @param {number} duration - 动画时长（毫秒）
 */
function animateValue(elementId, endValue, duration = 800) {
    const element = document.getElementById(elementId);
    if (!element) return;
    
    const startValue = parseInt(element.textContent) || 0;
    const startTime = performance.now();
    
    function update(currentTime) {
        const elapsed = currentTime - startTime;
        const progress = Math.min(elapsed / duration, 1);
        
        // 缓动函数
        const easeOut = 1 - Math.pow(1 - progress, 3);
        const currentValue = Math.round(startValue + (endValue - startValue) * easeOut);
        
        element.textContent = currentValue.toLocaleString();
        
        if (progress < 1) {
            requestAnimationFrame(update);
        }
    }
    
    requestAnimationFrame(update);
}

/**
 * 复制文本到剪贴板
 * @param {string} text - 要复制的文本
 * @returns {Promise<boolean>} 是否成功
 */
async function copyToClipboard(text) {
    try {
        await navigator.clipboard.writeText(text);
        return true;
    } catch (error) {
        // 降级方案
        const textarea = document.createElement('textarea');
        textarea.value = text;
        textarea.style.position = 'fixed';
        textarea.style.opacity = '0';
        document.body.appendChild(textarea);
        textarea.select();
        const success = document.execCommand('copy');
        document.body.removeChild(textarea);
        return success;
    }
}

// ==================== 导航菜单管理 ====================

/**
 * 初始化导航菜单
 * 根据当前 URL 设置 active 状态
 */
function initNavigation() {
    const currentPath = window.location.pathname;
    const navItems = document.querySelectorAll('.nav-item');
    
    navItems.forEach(item => {
        const href = item.getAttribute('href');
        // 移除所有 active 状态
        item.classList.remove('active');
        
        // 根据当前路径设置 active
        if (currentPath === href || 
            (currentPath === '/' && href === '/') ||
            (currentPath === '/anti' && href === '/anti')) {
            item.classList.add('active');
        }
    });
}

// 页面加载时初始化导航
document.addEventListener('DOMContentLoaded', () => {
    initNavigation();
});

// ==================== 导出全局函数 ====================
// 这些函数需要在 HTML 中通过 onclick 调用
window.showToast = showToast;
window.handleLogin = handleLogin;
window.handleLogout = handleLogout;
window.loadUserInfo = loadUserInfo;
window.getCurrentUser = getCurrentUser;
window.updateUserUI = updateUserUI;
window.showPageLoading = showPageLoading;
window.hidePageLoading = hidePageLoading;
window.setButtonLoading = setButtonLoading;
window.showContentLoading = showContentLoading;
window.checkUrlParams = checkUrlParams;
window.escapeHtml = escapeHtml;
window.generateAvatar = generateAvatar;
window.animateValue = animateValue;
window.copyToClipboard = copyToClipboard;
window.initNavigation = initNavigation;
