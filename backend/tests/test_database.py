"""数据库模块测试"""
import pytest
import pytest_asyncio
import os
import sys

# 添加 backend 目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import database


# 使用测试数据库
TEST_DB_PATH = "./data/test_bohe_pool.db"


@pytest.fixture(autouse=True)
def setup_test_db():
    """设置测试数据库"""
    # 保存原始路径
    original_path = database.DATABASE_PATH
    database.DATABASE_PATH = TEST_DB_PATH
    
    # 确保 data 目录存在
    os.makedirs("./data", exist_ok=True)
    
    yield
    
    # 恢复原始路径
    database.DATABASE_PATH = original_path
    
    # 清理测试数据库
    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)


@pytest.mark.asyncio
async def test_init_db():
    """测试数据库初始化"""
    await database.init_db()
    
    # 验证数据库文件已创建
    assert os.path.exists(TEST_DB_PATH)


@pytest.mark.asyncio
async def test_get_or_create_user_creates_new_user():
    """测试创建新用户"""
    await database.init_db()
    
    user_data = {
        "id": 1,
        "username": "testuser",
        "name": "Test User",
        "avatar_url": "https://example.com/avatar.png",
        "trust_level": 1,
        "email": "test@example.com"
    }
    
    user = await database.get_or_create_user(user_data)
    
    assert user["id"] == 1
    assert user["username"] == "testuser"
    assert user["name"] == "Test User"


@pytest.mark.asyncio
async def test_get_or_create_user_updates_existing_user():
    """测试更新已存在的用户"""
    await database.init_db()
    
    # 创建用户
    user_data = {
        "id": 1,
        "username": "testuser",
        "name": "Test User",
        "avatar_url": "https://example.com/avatar.png"
    }
    await database.get_or_create_user(user_data)
    
    # 更新用户
    updated_data = {
        "id": 1,
        "username": "testuser",
        "name": "Updated Name",
        "avatar_url": "https://example.com/new_avatar.png"
    }
    user = await database.get_or_create_user(updated_data)
    
    assert user["name"] == "Updated Name"


@pytest.mark.asyncio
async def test_record_donation_cli():
    """测试记录 CLI 捐赠"""
    await database.init_db()
    
    # 先创建用户
    user_data = {"id": 1, "username": "donor1", "name": "Donor One", "avatar_url": ""}
    await database.get_or_create_user(user_data)
    
    # 记录 CLI 捐赠
    await database.record_donation(
        user_id=1,
        username="donor1",
        name="Donor One",
        avatar_url="",
        valid_count=5,
        credential_type="cli"
    )
    
    # 验证排行榜
    leaderboard = await database.get_leaderboard(limit=10, credential_type="cli")
    assert len(leaderboard) == 1
    assert leaderboard[0]["username"] == "donor1"
    assert leaderboard[0]["total_valid_donations"] == 5


@pytest.mark.asyncio
async def test_record_donation_anti():
    """测试记录 Antigravity 捐赠"""
    await database.init_db()
    
    # 先创建用户
    user_data = {"id": 2, "username": "donor2", "name": "Donor Two", "avatar_url": ""}
    await database.get_or_create_user(user_data)
    
    # 记录 Antigravity 捐赠
    await database.record_donation(
        user_id=2,
        username="donor2",
        name="Donor Two",
        avatar_url="",
        valid_count=3,
        credential_type="anti"
    )
    
    # 验证 Antigravity 排行榜
    leaderboard = await database.get_leaderboard(limit=10, credential_type="anti")
    assert len(leaderboard) == 1
    assert leaderboard[0]["username"] == "donor2"
    assert leaderboard[0]["total_valid_donations"] == 3


@pytest.mark.asyncio
async def test_leaderboard_separates_cli_and_anti():
    """测试排行榜按凭证类型分开"""
    await database.init_db()
    
    # 创建用户
    await database.get_or_create_user({"id": 1, "username": "user1", "name": "User 1", "avatar_url": ""})
    
    # 记录 CLI 捐赠
    await database.record_donation(1, "user1", "User 1", "", 10, "cli")
    
    # 记录 Antigravity 捐赠
    await database.record_donation(1, "user1", "User 1", "", 5, "anti")
    
    # CLI 排行榜应该只有 CLI 捐赠
    cli_leaderboard = await database.get_leaderboard(limit=10, credential_type="cli")
    assert len(cli_leaderboard) == 1
    assert cli_leaderboard[0]["total_valid_donations"] == 10
    
    # Antigravity 排行榜应该只有 Antigravity 捐赠
    anti_leaderboard = await database.get_leaderboard(limit=10, credential_type="anti")
    assert len(anti_leaderboard) == 1
    assert anti_leaderboard[0]["total_valid_donations"] == 5


@pytest.mark.asyncio
async def test_leaderboard_data_structure():
    """测试排行榜数据结构包含必要字段"""
    await database.init_db()
    
    # 创建用户并捐赠
    await database.get_or_create_user({
        "id": 1, 
        "username": "testuser", 
        "name": "Test User", 
        "avatar_url": "https://example.com/avatar.png"
    })
    await database.record_donation(1, "testuser", "Test User", "https://example.com/avatar.png", 5, "cli")
    
    leaderboard = await database.get_leaderboard(limit=10, credential_type="cli")
    
    assert len(leaderboard) == 1
    entry = leaderboard[0]
    
    # 验证必要字段存在
    assert "username" in entry
    assert "avatar_url" in entry
    assert "total_valid_donations" in entry


@pytest.mark.asyncio
async def test_donation_updates_leaderboard():
    """测试捐赠后排行榜更新"""
    await database.init_db()
    
    # 创建用户
    await database.get_or_create_user({"id": 1, "username": "user1", "name": "User 1", "avatar_url": ""})
    
    # 第一次捐赠
    await database.record_donation(1, "user1", "User 1", "", 5, "cli")
    leaderboard = await database.get_leaderboard(limit=10, credential_type="cli")
    assert leaderboard[0]["total_valid_donations"] == 5
    
    # 第二次捐赠
    await database.record_donation(1, "user1", "User 1", "", 3, "cli")
    leaderboard = await database.get_leaderboard(limit=10, credential_type="cli")
    assert leaderboard[0]["total_valid_donations"] == 8  # 5 + 3
