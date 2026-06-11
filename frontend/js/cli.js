/**
 * 薄荷共享池 - CLI 页面 JavaScript
 * 处理 CLI 号池统计、排行榜、一键获取和凭证捐赠
 */

// ==================== 状态管理 ====================
let generatedCredential = null;  // 存储一键获取的凭证

// ==================== 初始化 ====================
document.addEventListener('DOMContentLoaded', () => {
    initCLIPage();
});

/**
 * 初始化 CLI 页面
 */
async function initCLIPage() {
    // 检查 URL 参数（登录回调、一键获取回调等）
    const urlResult = checkUrlParams({ credentialType: 'cli' });
    
    // 如果是一键获取成功回调，获取凭证
    if (urlResult && urlResult.type === 'oneclick_success') {
        fetchGeneratedCredential(urlResult.credentialId);
    }
    
    // 并行加载数据
    await Promise.all([
        loadUserInfo(),
        loadCLIStats(),
        loadCLILeaderboard()
    ]);
    
    // 定时刷新统计数据（每30秒）
    setInterval(loadCLIStats, 30000);
}

// ==================== API 调用 ====================

/**
 * 加载 CLI 号池统计数据（2.5Pro + 3Pro + 今日捐赠）
 */
async function loadCLIStats() {
    try {
        // 并行加载 2.5Pro 和 3Pro 统计
        const [flashResponse, proResponse] = await Promise.all([
            fetch('/api/stats/cli'),
            fetch('/api/stats/cli/pro')
        ]);
        
        const flashData = await flashResponse.json();
        const proData = await proResponse.json();
        
        // 2.5Pro 统计
        animateValue('aliveCount', flashData.alive_count || 0);
        animateValue('deadCount', flashData.dead_count || 0);
        
        // 3Pro 统计
        animateValue('proAliveCount', proData.alive_count || 0);
        animateValue('proDeadCount', proData.dead_count || 0);
        
        // 今日捐赠
        animateValue('todayDonationCount', flashData.today_donation_count || 0);
    } catch (error) {
        console.error('加载 CLI 统计数据失败:', error);
        document.getElementById('aliveCount').textContent = '--';
        document.getElementById('deadCount').textContent = '--';
        document.getElementById('proAliveCount').textContent = '--';
        document.getElementById('proDeadCount').textContent = '--';
        document.getElementById('todayDonationCount').textContent = '--';
    }
}

/**
 * 加载 CLI 捐赠排行榜
 */
async function loadCLILeaderboard() {
    const container = document.getElementById('leaderboard');
    
    try {
        const response = await fetch('/api/leaderboard/cli');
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
                    <p>暂无 CLI 捐赠记录</p>
                    <p>成为第一个贡献者吧！</p>
                </div>
            `;
        }
    } catch (error) {
        console.error('加载 CLI 排行榜失败:', error);
        container.innerHTML = `
            <div class="empty-state">
                <p>加载失败，请刷新重试</p>
            </div>
        `;
    }
}

// ==================== 一键获取功能 ====================

/**
 * 处理一键获取按钮点击
 * 新窗口打开 Google OAuth，当前页面显示回调地址输入框
 */
async function handleOneClick() {
    const oneclickBtn = document.getElementById('oneclickBtn');
    const callbackSection = document.getElementById('callbackInputSection');
    
    try {
        oneclickBtn.classList.add('loading');
        oneclickBtn.disabled = true;
        
        const response = await fetch('/api/oneclick/cli/auth');
        const data = await response.json();
        
        if (data.auth_url) {
            // 新窗口打开 Google 授权页面
            window.open(data.auth_url, '_blank', 'width=600,height=700');
            showToast('info', '已在新窗口打开 Google 授权页面，请完成授权后复制回调地址');
            
            // 显示回调地址输入区域
            callbackSection.style.display = 'block';
            oneclickBtn.style.display = 'none';
            
            // 清空输入框
            document.getElementById('callbackUrlInput').value = '';
        } else {
            showToast('error', '获取授权链接失败');
            oneclickBtn.classList.remove('loading');
            oneclickBtn.disabled = false;
        }
    } catch (error) {
        console.error('CLI 一键获取失败:', error);
        showToast('error', '网络错误，请稍后重试');
        oneclickBtn.classList.remove('loading');
        oneclickBtn.disabled = false;
    }
}

/**
 * 取消一键获取
 */
function cancelOneClick() {
    const oneclickBtn = document.getElementById('oneclickBtn');
    const callbackSection = document.getElementById('callbackInputSection');
    
    callbackSection.style.display = 'none';
    oneclickBtn.style.display = 'block';
    oneclickBtn.classList.remove('loading');
    oneclickBtn.disabled = false;
    
    showToast('info', '已取消一键获取');
}

/**
 * 提交回调地址，获取凭证
 */
async function submitCallbackUrl() {
    const callbackUrlInput = document.getElementById('callbackUrlInput');
    const submitBtn = document.getElementById('submitCallbackBtn');
    const callbackUrl = callbackUrlInput.value.trim();
    
    if (!callbackUrl) {
        showToast('warning', '请粘贴回调地址');
        callbackUrlInput.focus();
        return;
    }
    
    // 解析回调地址中的 code 和 state 参数
    let code, state;
    try {
        const url = new URL(callbackUrl);
        code = url.searchParams.get('code');
        state = url.searchParams.get('state');
        
        if (!code) {
            showToast('error', '回调地址中缺少授权码 (code)，请检查地址是否完整');
            return;
        }
    } catch (e) {
        showToast('error', '回调地址格式无效，请粘贴完整的地址');
        return;
    }
    
    // 设置加载状态
    setButtonLoading(submitBtn, true);
    
    try {
        // 调用后端 API 处理回调
        const response = await fetch(`/api/oneclick/cli/callback?code=${encodeURIComponent(code)}&state=${encodeURIComponent(state || '')}`);
        const data = await response.json();
        
        if (response.ok && data.credential) {
            generatedCredential = data.credential;
            showCredentialResult(data.credential);
            showToast('success', '🎉 CLI 凭证获取成功！');
            
            // 隐藏回调输入区域
            document.getElementById('callbackInputSection').style.display = 'none';
            document.getElementById('oneclickBtn').style.display = 'block';
            document.getElementById('oneclickBtn').classList.remove('loading');
            document.getElementById('oneclickBtn').disabled = false;
        } else {
            showToast('error', data.detail || '获取凭证失败');
        }
    } catch (error) {
        console.error('提交回调地址失败:', error);
        showToast('error', '网络错误，请稍后重试');
    } finally {
        setButtonLoading(submitBtn, false);
    }
}

/**
 * 获取生成的凭证（用于 URL 回调方式）
 * @param {string} credentialId - 凭证 ID
 */
async function fetchGeneratedCredential(credentialId) {
    try {
        showToast('info', '正在获取 CLI 凭证...');
        
        const response = await fetch(`/api/oneclick/credential/${credentialId}`);
        const data = await response.json();
        
        if (response.ok && data.credential) {
            generatedCredential = data.credential;
            showCredentialResult(data.credential);
            showToast('success', '🎉 CLI 凭证获取成功！');
        } else {
            showToast('error', data.detail || '获取凭证失败');
        }
    } catch (error) {
        console.error('获取 CLI 凭证失败:', error);
        showToast('error', '获取凭证失败，请重试');
    }
}

/**
 * 显示凭证结果
 * @param {Object} credential - 凭证对象
 */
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

/**
 * 复制凭证到剪贴板
 */
async function copyCredential() {
    if (!generatedCredential) {
        showToast('warning', '没有可复制的凭证');
        return;
    }
    
    const credentialText = JSON.stringify(generatedCredential, null, 2);
    const success = await copyToClipboard(credentialText);
    
    if (success) {
        showToast('success', 'CLI 凭证已复制到剪贴板');
    } else {
        showToast('error', '复制失败，请手动复制');
    }
}

/**
 * 使用凭证（填入捐赠表单）
 */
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
    
    showToast('success', 'CLI 凭证已填入，请点击提交捐赠');
}

// ==================== 捐赠功能 ====================

/**
 * 处理捐赠提交
 */
async function handleDonate() {
    const currentUser = getCurrentUser();
    if (!currentUser) {
        showToast('warning', '请先登录后再捐赠');
        return;
    }
    
    const keysInput = document.getElementById('keysInput');
    const donateBtn = document.getElementById('donateBtn');
    const keysText = keysInput.value.trim();
    
    if (!keysText) {
        showToast('warning', '请输入 CLI 凭证 JSON');
        keysInput.focus();
        return;
    }
    
    // 验证 JSON 格式
    if (!validateKeysInput(keysText)) {
        showToast('error', 'JSON 格式无效，请检查输入');
        return;
    }
    
    // 设置加载状态
    setButtonLoading(donateBtn, true);
    
    try {
        const response = await fetch('/api/donate/cli', {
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
            loadCLILeaderboard();
            loadCLIStats();
        } else {
            showToast('error', data.detail || data.message || 'CLI 凭证捐赠失败');
        }
    } catch (error) {
        console.error('CLI 捐赠失败:', error);
        showToast('error', '网络错误，请稍后重试');
    } finally {
        setButtonLoading(donateBtn, false);
    }
}

/**
 * 验证凭证输入格式
 * @param {string} keysText - 凭证文本
 * @returns {boolean} 是否有效
 */
function validateKeysInput(keysText) {
    try {
        // 尝试解析单个或数组
        if (keysText.startsWith('[')) {
            JSON.parse(keysText);
            return true;
        }
        JSON.parse(keysText);
        return true;
    } catch (e) {
        // 检查是否是用 ,,, 分隔的多个 JSON
        if (keysText.includes(',,,')) {
            return true;  // 后端会处理
        }
        // 检查是否是 {},{} 格式
        if (/\}\s*,\s*\{/.test(keysText)) {
            return true;  // 后端会处理
        }
        return false;
    }
}

// ==================== 导出全局函数 ====================
// 这些函数需要在 HTML 中通过 onclick 调用
window.handleOneClick = handleOneClick;
window.cancelOneClick = cancelOneClick;
window.submitCallbackUrl = submitCallbackUrl;
window.copyCredential = copyCredential;
window.useCredential = useCredential;
window.handleDonate = handleDonate;
