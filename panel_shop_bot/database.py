import aiosqlite

DB_NAME = "panel_shop.db"

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, username TEXT, full_name TEXT, phone TEXT DEFAULT '', balance INTEGER DEFAULT 0, is_banned INTEGER DEFAULT 0, invited_by INTEGER DEFAULT 0, used_test INTEGER DEFAULT 0, joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        await db.execute("CREATE TABLE IF NOT EXISTS panels (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, panel_type TEXT, url TEXT, username TEXT, password TEXT, test_enabled INTEGER DEFAULT 0, test_hours INTEGER DEFAULT 24, test_volume_gb INTEGER DEFAULT 1)")
        await db.execute("CREATE TABLE IF NOT EXISTS categories (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, cat_type TEXT DEFAULT 'custom')")
        await db.execute("CREATE TABLE IF NOT EXISTS plans (id INTEGER PRIMARY KEY AUTOINCREMENT, panel_id INTEGER, category_id INTEGER DEFAULT 0, title TEXT, price INTEGER, days INTEGER DEFAULT 0, volume_gb INTEGER DEFAULT 0, user_limit INTEGER DEFAULT 0)")
        await db.execute("CREATE TABLE IF NOT EXISTS renew_packs (id INTEGER PRIMARY KEY AUTOINCREMENT, panel_id INTEGER, title TEXT, price INTEGER, days INTEGER DEFAULT 0, volume_gb INTEGER DEFAULT 0, user_limit INTEGER DEFAULT 0)")
        await db.execute("CREATE TABLE IF NOT EXISTS discounts (code TEXT PRIMARY KEY, percent INTEGER, max_uses INTEGER DEFAULT 100, used_count INTEGER DEFAULT 0)")
        await db.execute("CREATE TABLE IF NOT EXISTS payments (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, amount INTEGER, status TEXT DEFAULT 'pending', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        await db.execute("CREATE TABLE IF NOT EXISTS pinned_msgs (id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, message_id INTEGER)")
        await db.execute("CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, plan_id INTEGER, panel_id INTEGER DEFAULT 0, admin_username TEXT DEFAULT '', admin_password TEXT DEFAULT '', price_paid INTEGER DEFAULT 0, expire_ts INTEGER DEFAULT 0, is_expired INTEGER DEFAULT 0, expired_at INTEGER DEFAULT 0, details TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        
        for col_sql in [
            "ALTER TABLE panels ADD COLUMN test_enabled INTEGER DEFAULT 0",
            "ALTER TABLE panels ADD COLUMN test_hours INTEGER DEFAULT 24",
            "ALTER TABLE panels ADD COLUMN test_volume_gb INTEGER DEFAULT 1",
            "ALTER TABLE plans ADD COLUMN category_id INTEGER DEFAULT 0",
            "ALTER TABLE plans ADD COLUMN volume_gb INTEGER DEFAULT 0",
            "ALTER TABLE plans ADD COLUMN user_limit INTEGER DEFAULT 0",
            "ALTER TABLE users ADD COLUMN phone TEXT DEFAULT ''",
            "ALTER TABLE users ADD COLUMN is_banned INTEGER DEFAULT 0",
            "ALTER TABLE users ADD COLUMN invited_by INTEGER DEFAULT 0",
            "ALTER TABLE users ADD COLUMN used_test INTEGER DEFAULT 0",
            "ALTER TABLE orders ADD COLUMN panel_id INTEGER DEFAULT 0",
            "ALTER TABLE orders ADD COLUMN admin_username TEXT DEFAULT ''",
            "ALTER TABLE orders ADD COLUMN admin_password TEXT DEFAULT ''",
            "ALTER TABLE orders ADD COLUMN price_paid INTEGER DEFAULT 0",
            "ALTER TABLE orders ADD COLUMN expire_ts INTEGER DEFAULT 0",
            "ALTER TABLE orders ADD COLUMN is_expired INTEGER DEFAULT 0",
            "ALTER TABLE orders ADD COLUMN expired_at INTEGER DEFAULT 0",
            "ALTER TABLE payments ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP"
        ]:
            try:
                await db.execute(col_sql)
            except Exception:
                pass
        
        try:
            await db.execute("ALTER TABLE categories ADD COLUMN name TEXT")
            await db.execute("UPDATE categories SET name = title WHERE name IS NULL")
        except Exception:
            pass

        
        for _sql in [
            "ALTER TABLE discounts ADD COLUMN expires_at TEXT DEFAULT ''",
            "ALTER TABLE discounts ADD COLUMN target_type TEXT DEFAULT 'all'"
        ]:
            try:
                await db.execute(_sql)
            except Exception:
                pass

        await db.commit()
