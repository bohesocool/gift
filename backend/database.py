"""数据库模块 - 薄荷CLI共享池"""
import aiosqlite
import os
from datetime import datetime
from typing import Optional, List, Dict, Any

DATABASE_PATH = "./data/bohe_pool.db"


async def init_db():
    """初始化数据库"""
    os.makedirs("./data", exist_ok=True)
    
    async with aiosqlite.connect(DATABASE_PATH) as db:
        # 用户表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                name TEXT,
                avatar_url TEXT,
                trust_level INTEGER DEFAULT 0,
                email TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # 捐赠记录表 - 支持 credential_type 区分 CLI 和 Antigravity
        await db.execute("""
            CREATE TABLE IF NOT EXISTS donations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                key_count INTEGER DEFAULT 1,
                valid_count INTEGER DEFAULT 0,
                credential_type TEXT DEFAULT 'cli',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        """)
        
        # 捐赠统计表 (用于排行榜) - 支持按 credential_type 分别统计
        await db.execute("""
            CREATE TABLE IF NOT EXISTS donation_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT NOT NULL,
                name TEXT,
                avatar_url TEXT,
                total_valid_donations INTEGER DEFAULT 0,
                credential_type TEXT DEFAULT 'cli',
                last_donation_at TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id),
                UNIQUE(user_id, credential_type)
            )
        """)
        
        # 迁移：为旧表添加 credential_type 列（如果不存在）
        await _migrate_add_credential_type_column(db)
        
        await db.commit()


async def _migrate_add_credential_type_column(db):
    """迁移：为旧表添加 credential_type 列并重建约束"""
    # 检查 donations 表是否有 credential_type 列
    cursor = await db.execute("PRAGMA table_info(donations)")
    columns = await cursor.fetchall()
    has_credential_type = any(col[1] == 'credential_type' for col in columns)
    
    if not has_credential_type:
        print("🔄 迁移数据库：为 donations 表添加 credential_type 列...")
        await db.execute("ALTER TABLE donations ADD COLUMN credential_type TEXT DEFAULT 'cli'")
        print("✅ donations 表迁移完成")
    
    # 检查 donation_stats 表是否有 credential_type 列
    cursor = await db.execute("PRAGMA table_info(donation_stats)")
    columns = await cursor.fetchall()
    has_credential_type = any(col[1] == 'credential_type' for col in columns)
    
    if not has_credential_type:
        print("🔄 迁移数据库：重建 donation_stats 表以支持 credential_type...")
        
        # 1. 备份旧数据
        await db.execute("""
            CREATE TABLE IF NOT EXISTS donation_stats_backup AS 
            SELECT * FROM donation_stats
        """)
        
        # 2. 删除旧表
        await db.execute("DROP TABLE IF EXISTS donation_stats")
        
        # 3. 创建新表（带 credential_type 和新的 UNIQUE 约束）
        await db.execute("""
            CREATE TABLE donation_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT NOT NULL,
                name TEXT,
                avatar_url TEXT,
                total_valid_donations INTEGER DEFAULT 0,
                credential_type TEXT DEFAULT 'cli',
                last_donation_at TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id),
                UNIQUE(user_id, credential_type)
            )
        """)
        
        # 4. 恢复旧数据（设置 credential_type 为 'cli'）
        await db.execute("""
            INSERT INTO donation_stats (user_id, username, name, avatar_url, total_valid_donations, credential_type, last_donation_at)
            SELECT user_id, username, name, avatar_url, total_valid_donations, 'cli', last_donation_at
            FROM donation_stats_backup
        """)
        
        # 5. 删除备份表
        await db.execute("DROP TABLE IF EXISTS donation_stats_backup")
        
        print("✅ donation_stats 表迁移完成")


async def get_or_create_user(user_data: Dict[str, Any]) -> Dict[str, Any]:
    """获取或创建用户"""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        
        # 检查用户是否存在
        cursor = await db.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_data["id"],)
        )
        user = await cursor.fetchone()
        
        if user:
            # 更新用户信息
            await db.execute("""
                UPDATE users SET 
                    username = ?, name = ?, avatar_url = ?, 
                    trust_level = ?, email = ?, updated_at = ?
                WHERE id = ?
            """, (
                user_data["username"],
                user_data.get("name"),
                user_data.get("avatar_url"),
                user_data.get("trust_level", 0),
                user_data.get("email"),
                datetime.now().isoformat(),
                user_data["id"]
            ))
        else:
            # 创建新用户
            await db.execute("""
                INSERT INTO users (id, username, name, avatar_url, trust_level, email)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                user_data["id"],
                user_data["username"],
                user_data.get("name"),
                user_data.get("avatar_url"),
                user_data.get("trust_level", 0),
                user_data.get("email")
            ))
        
        await db.commit()
        
        cursor = await db.execute("SELECT * FROM users WHERE id = ?", (user_data["id"],))
        user = await cursor.fetchone()
        return dict(user)


async def record_donation(
    user_id: int, 
    username: str, 
    name: str, 
    avatar_url: str, 
    valid_count: int,
    credential_type: str = 'cli'
):
    """
    记录捐赠
    
    Args:
        user_id: 用户 ID
        username: 用户名
        name: 显示名称
        avatar_url: 头像 URL
        valid_count: 有效凭证数量
        credential_type: 凭证类型 ('cli' 或 'anti')
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        # 记录捐赠（包含凭证类型）
        await db.execute("""
            INSERT INTO donations (user_id, key_count, valid_count, credential_type)
            VALUES (?, ?, ?, ?)
        """, (user_id, valid_count, valid_count, credential_type))
        
        # 使用 INSERT OR REPLACE 来处理唯一约束
        # 先尝试更新，如果不存在则插入
        cursor = await db.execute(
            "SELECT total_valid_donations FROM donation_stats WHERE user_id = ? AND credential_type = ?",
            (user_id, credential_type)
        )
        existing = await cursor.fetchone()
        
        if existing:
            # 更新现有记录
            await db.execute("""
                UPDATE donation_stats SET 
                    total_valid_donations = total_valid_donations + ?,
                    username = ?,
                    name = ?,
                    avatar_url = ?,
                    last_donation_at = ?
                WHERE user_id = ? AND credential_type = ?
            """, (valid_count, username, name, avatar_url, datetime.now().isoformat(), user_id, credential_type))
        else:
            # 插入新记录，使用 INSERT OR IGNORE 避免唯一约束冲突
            await db.execute("""
                INSERT OR IGNORE INTO donation_stats 
                    (user_id, username, name, avatar_url, total_valid_donations, credential_type, last_donation_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (user_id, username, name, avatar_url, valid_count, credential_type, datetime.now().isoformat()))
            
            # 如果 INSERT OR IGNORE 没有插入（因为旧的唯一约束），则更新
            if db.total_changes == 0:
                await db.execute("""
                    UPDATE donation_stats SET 
                        total_valid_donations = total_valid_donations + ?,
                        username = ?,
                        name = ?,
                        avatar_url = ?,
                        credential_type = ?,
                        last_donation_at = ?
                    WHERE user_id = ?
                """, (valid_count, username, name, avatar_url, credential_type, datetime.now().isoformat(), user_id))
        
        await db.commit()


async def get_leaderboard(limit: int = 30, credential_type: str = 'cli') -> List[Dict[str, Any]]:
    """
    获取捐赠排行榜
    
    Args:
        limit: 返回的最大条目数
        credential_type: 凭证类型 ('cli' 或 'anti')
    
    Returns:
        排行榜列表，每个条目包含 username、avatar_url、total_valid_donations 等字段
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        
        # 检查表结构是否有 credential_type 字段
        cursor = await db.execute("PRAGMA table_info(donation_stats)")
        columns = await cursor.fetchall()
        has_credential_type = any(col[1] == 'credential_type' for col in columns)
        
        if has_credential_type:
            if credential_type == 'cli':
                # CLI 排行榜：包含 credential_type='cli' 和旧数据（NULL 或空）
                # 旧数据默认归属于 CLI
                cursor = await db.execute("""
                    SELECT user_id, username, name, avatar_url, total_valid_donations
                    FROM donation_stats
                    WHERE total_valid_donations > 0 
                      AND (credential_type = 'cli' OR credential_type IS NULL OR credential_type = '')
                    ORDER BY total_valid_donations DESC
                    LIMIT ?
                """, (limit,))
            else:
                # Antigravity 排行榜：仅包含 credential_type='anti' 的数据
                cursor = await db.execute("""
                    SELECT user_id, username, name, avatar_url, total_valid_donations
                    FROM donation_stats
                    WHERE total_valid_donations > 0 AND credential_type = ?
                    ORDER BY total_valid_donations DESC
                    LIMIT ?
                """, (credential_type, limit))
        else:
            # 旧版本表结构没有 credential_type 字段
            if credential_type == 'cli':
                # 旧数据全部归属于 CLI
                cursor = await db.execute("""
                    SELECT user_id, username, name, avatar_url, total_valid_donations
                    FROM donation_stats
                    WHERE total_valid_donations > 0
                    ORDER BY total_valid_donations DESC
                    LIMIT ?
                """, (limit,))
            else:
                # Antigravity 没有旧数据，返回空列表
                return []
        
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]



async def get_today_donation_count(credential_type: str = 'cli') -> int:
    """
    获取今日捐赠次数
    
    Args:
        credential_type: 凭证类型 ('cli' 或 'anti')
    
    Returns:
        今日捐赠的有效凭证总数
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        # 获取今天的日期（UTC）
        today = datetime.now().strftime('%Y-%m-%d')
        
        cursor = await db.execute("""
            SELECT COALESCE(SUM(valid_count), 0) as total
            FROM donations
            WHERE DATE(created_at) = DATE(?)
              AND credential_type = ?
        """, (today, credential_type))
        
        row = await cursor.fetchone()
        return row[0] if row else 0
