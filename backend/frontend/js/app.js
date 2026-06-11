/**
 * 薄荷CLI共享池 - 前端应用
 */

// ==================== 状态管理 ====================
let currentUser = null;
let generatedCredential = null;  // 存储一键获取的凭证

// ==================== 初始化 ====================
document.addEventListener('DOMContentLoaded', () => {
    init();
});

async function init() {
    // 检查URL参数
    checkUrlParams();
    
    // 并行加载数据
    await Promise.all([
        loadUserInfo(),
        loadStats(),
        loadLeaderboard()
    ]);
    
    // 定时刷新统计数据
    setInterval(loadStats, 30000);
}

function checkUrlParams() {
    const urlParams = new URLSearchParams(window.location.search);
    
    if (urlParams.has('login')) {
        showToast('success', '登录成功，欢迎回来！');
        // 清除URL参数
        window.history.replaceState({}, '', '/');
    }
    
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
        window.history.replaceState({}, '', '/');
    }
    
    // 处理一键获取成功回调
    if (urlParams.has('oneclick_success')) {
        const credentialId = urlParams.get('oneclick_success');
        window.history.replaceState({}, '', '/');
        fetchGeneratedCredential(credentialId);
    }
    
    // 处理一键获取错误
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
        window.history.replaceState({}, '', '/');
    }
}

// ==================== API调用 ====================
async function loadUserInfo() {
    try {
        const response = await fetch('/api/user');
        const data = await response.json();
        
        if (data.logged_in) {
            currentUser = data.user;
            updateUserUI();
        } else {
            currentUser = null;
            updateUserUI();
        }
    } catch (error) {
        console.error('加载用户信息失败:', error);
    }
}

async function loadStats() {
    try {
        const response = await fetch('/api/stats');
        const data = await response.json();
        
        animateValue('aliveCount', data.alive_count || 0);
        animateValue('deadCount', data.dead_count || 0);
    } catch (error) {
        console.error('加载统计数据失败:', error);
        document.getElementById('aliveCount').textContent = '--';
        document.getElementById('deadCount').textContent = '--';
    }
}

async function loadLeaderboard() {
    const container = document.getElementById('leaderboard');
    
    try {
        const response = await fetch('/api/leaderboard');
        const data = await response.json();
        
        if (data.leaderboard && data.leaderboard.length > 0) {
            container.innerHTML = data.leaderboard.map((item, index) => `
                <div class="leaderboard-item">
                    <div class="rank ${index < 3 ? 'rank-' + (index + 1) : ''}">${index + 1}</div>
                    <img class="leaderboard-avatar" 
                         src="${item.avatar_url || generateAvatar(item.username)}" 
                         alt="${item.name}"
                         onerror="this.src='${generateAvatar(item.username)}'">
                    <div class="leaderboard-info">
                        <div class="leaderboard-name">${escapeHtml(item.name || item.username)}</div>
                        <div class="leaderboard-username">@${escapeHtml(item.username)}</div>
                    </div>
                    <div class="leaderboard-count">${item.total_valid_donations}</div>
                </div>
            `).join('');
        } else {
            container.innerHTML = `
                <div class="empty-state">
                    <div class="empty-icon">🌱</div>
                    <p>暂无捐赠记录</p>
                    <p>成为第一个贡献者吧！</p>
                </div>
            `;
        }
    } catch (error) {
        console.error('加载排行榜失败:', error);
        container.innerHTML = `
            <div class="empty-state">
                <p>加载失败，请刷新重试</p>
            </div>
        `;
    }
}

// ==================== 用户操作 ====================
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

async function handleLogout() {
    try {
        await fetch('/api/auth/logout', { method: 'POST' });
        currentUser = null;
        updateUserUI();
        showToast('success', '已退出登录');
    } catch (error) {
        console.error('退出登录失败:', error);
    }
}

// ==================== 一键获取功能 ====================
async function handleOneClick() {
    const oneclickBtn = document.getElementById('oneclickBtn');
    
    try {
        oneclickBtn.classList.add('loading');
        oneclickBtn.disabled = true;
        
        const response = await fetch('/api/oneclick/auth');
        const data = await response.json();
        
        if (data.auth_url) {
            showToast('info', '正在跳转到 Google 授权页面...');
            // 在当前窗口跳转，这样回调后会返回到当前页面
            window.location.href = data.auth_url;
        } else {
            showToast('error', '获取授权链接失败');
            oneclickBtn.classList.remove('loading');
            oneclickBtn.disabled = false;
        }
    } catch (error) {
        console.error('一键获取失败:', error);
        showToast('error', '网络错误，请稍后重试');
        oneclickBtn.classList.remove('loading');
        oneclickBtn.disabled = false;
    }
}

async function fetchGeneratedCredential(credentialId) {
    try {
        showToast('info', '正在获取凭证...');
        
        const response = await fetch(`/api/oneclick/credential/${credentialId}`);
        const data = await response.json();
        
        if (response.ok && data.credential) {
            generatedCredential = data.credential;
            showCredentialResult(data.credential);
            showToast('success', '🎉 凭证获取成功！');
        } else {
            showToast('error', data.detail || '获取凭证失败');
        }
    } catch (error) {
        console.error('获取凭证失败:', error);
        showToast('error', '获取凭证失败，请重试');
    }
}

function showCredentialResult(credential) {
    const resultSection = document.getElementById('oneclickResult');
    const previewEl = document.getElementById('credentialPreview');
    const oneclickBtn = document.getElementById('oneclickBtn');
    
    // 重置按钮状态
    oneclickBtn.classList.remove('loading');
    oneclickBtn.disabled = false;
    
    // 格式化显示凭证（隐藏部分敏感信息）
    const displayCredential = {
        refresh_token: credential.refresh_token ? 
            credential.refresh_token.substring(0, 15) + '...' : null,
        project_id: credential.project_id,
        access_token: credential.access_token ? 
            credential.access_token.substring(0, 20) + '...' : null
    };
    
    previewEl.textContent = JSON.stringify(displayCredential, null, 2);
    resultSection.style.display = 'block';
    
    // 滚动到结果区域
    resultSection.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

function copyCredential() {
    if (!generatedCredential) {
        showToast('warning', '没有可复制的凭证');
        return;
    }
    
    const credentialText = JSON.stringify(generatedCredential, null, 2);
    navigator.clipboard.writeText(credentialText).then(() => {
        showToast('success', '凭证已复制到剪贴板');
    }).catch(() => {
        // 降级方案
        const textarea = document.createElement('textarea');
        textarea.value = credentialText;
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand('copy');
        document.body.removeChild(textarea);
        showToast('success', '凭证已复制到剪贴板');
    });
}

function useCredential() {
    if (!generatedCredential) {
        showToast('warning', '没有可使用的凭证');
        return;
    }
    
    // 将凭证填入输入框
    const keysInput = document.getElementById('keysInput');
    keysInput.value = JSON.stringify(generatedCredential, null, 2);
    
    // 隐藏结果区域
    document.getElementById('oneclickResult').style.display = 'none';
    
    // 滚动到捐赠表单
    const donateCard = document.querySelector('.donate-card');
    donateCard.scrollIntoView({ behavior: 'smooth', block: 'center' });
    
    showToast('success', '凭证已填入，请点击提交捐赠');
}

async function handleDonate() {
    if (!currentUser) {
        showToast('warning', '请先登录后再捐赠');
        return;
    }
    
    const keysInput = document.getElementById('keysInput');
    const donateBtn = document.getElementById('donateBtn');
    const keysText = keysInput.value.trim();
    
    if (!keysText) {
        showToast('warning', '请输入凭证JSON');
        keysInput.focus();
        return;
    }
    
    // 验证JSON格式
    try {
        // 尝试解析单个或数组
        const testParse = keysText.startsWith('[') ? JSON.parse(keysText) : JSON.parse(keysText);
    } catch (e) {
        // 检查是否是用 ,,, 分隔的多个JSON
        if (keysText.includes(',,,')) {
            // ,,, 分隔格式，后端会处理
        } else if (/\}\s*,\s*\{/.test(keysText)) {
            // {},{} 格式，后端会处理
        } else {
            showToast('error', 'JSON格式无效，请检查输入');
            return;
        }
    }
    
    // 设置加载状态
    donateBtn.classList.add('loading');
    donateBtn.disabled = true;
    
    try {
        const response = await fetch('/api/donate', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ keys_text: keysText })
        });
        
        const data = await response.json();
        
        if (response.ok && data.success) {
            showToast('success', data.message);
            keysInput.value = '';
            // 刷新排行榜和统计
            loadLeaderboard();
            loadStats();
        } else {
            showToast('error', data.detail || data.message || '捐赠失败');
        }
    } catch (error) {
        console.error('捐赠失败:', error);
        showToast('error', '网络错误，请稍后重试');
    } finally {
        donateBtn.classList.remove('loading');
        donateBtn.disabled = false;
    }
}

// ==================== UI更新 ====================
function updateUserUI() {
    const userArea = document.getElementById('userArea');
    const donateForm = document.getElementById('donateForm');
    const donateLocked = document.getElementById('donateLocked');
    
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
        
        donateForm.classList.remove('hidden');
        donateLocked.classList.remove('show');
    } else {
        userArea.innerHTML = `
            <button class="btn btn-login" onclick="handleLogin()">
                <span class="btn-icon">⚡</span>
                登录
            </button>
        `;
        
        donateForm.classList.add('hidden');
        donateLocked.classList.add('show');
    }
}

// ==================== 工具函数 ====================
function showToast(type, message) {
    const container = document.getElementById('toastContainer');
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
    
    // 3秒后自动移除
    setTimeout(() => {
        toast.style.animation = 'slideOut 0.3s ease forwards';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

function animateValue(elementId, endValue) {
    const element = document.getElementById(elementId);
    const startValue = parseInt(element.textContent) || 0;
    const duration = 800;
    const startTime = performance.now();
    
    function update(currentTime) {
        const elapsed = currentTime - startTime;
        const progress = Math.min(elapsed / duration, 1);
        
        // 使用缓动函数
        const easeOut = 1 - Math.pow(1 - progress, 3);
        const currentValue = Math.round(startValue + (endValue - startValue) * easeOut);
        
        element.textContent = currentValue.toLocaleString();
        
        if (progress < 1) {
            requestAnimationFrame(update);
        }
    }
    
    requestAnimationFrame(update);
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function generateAvatar(username) {
    // 使用 DiceBear 生成默认头像
    return `https://api.dicebear.com/7.x/initials/svg?seed=${encodeURIComponent(username)}&backgroundColor=16a34a`;
}

