"""给已有的 carpool.db 补上「校内认证」字段（不删数据）：python migrate.py"""
import os
import sqlite3

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "carpool.db")

COLUMNS = {
    "student_no": "VARCHAR(20)",
    "campus_email": "VARCHAR(120)",
    "is_verified": "BOOLEAN NOT NULL DEFAULT 0",
    "verify_code": "VARCHAR(6)",
    "verify_expire": "DATETIME",
    "verified_at": "DATETIME",
}

if not os.path.exists(DB):
    print("还没有 carpool.db，直接运行 py app.py 或 py seed.py 即可")
    raise SystemExit(1)

con = sqlite3.connect(DB)
cur = con.cursor()
existing = {row[1] for row in cur.execute("PRAGMA table_info(users)")}
added = [name for name in COLUMNS if name not in existing]

for name in added:
    cur.execute(f"ALTER TABLE users ADD COLUMN {name} {COLUMNS[name]}")

if added:
    # 老账号没有学号可补，先把它们标记为已认证，避免突然不能发车
    cur.execute("UPDATE users SET is_verified = 1 WHERE is_verified = 0")
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_student_no ON users (student_no)")
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_campus_email ON users (campus_email)")
    con.commit()
    print("已添加字段：" + "、".join(added))
    print("原有账号已标记为「已认证」；之后注册的新账号需要自己走认证流程。")
else:
    print("字段已存在，不需要迁移")

con.close()
