#!/usr/bin/env python3
"""重置 PRCP admin 密码为 sha256(admin123)（auth.py 用 hashlib.sha256）"""
import hashlib
import pymysql


def env_get(k, path="/home/almd/prcp/backend/.env"):
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line.startswith(k + "="):
            return line.split("=", 1)[1].strip().strip('"')
    return None


new_hash = hashlib.sha256("admin123".encode("utf-8")).hexdigest()
conn = pymysql.connect(host="127.0.0.1", user="prcp",
                       password=env_get("MYSQL_PASSWORD"), database="prcp_db",
                       charset="utf8mb4")
cur = conn.cursor()
cur.execute("SELECT password_hash FROM sys_user WHERE username='admin'")
old = cur.fetchone()[0]
print("old:", old[:16], "new:", new_hash[:16])
if old != new_hash:
    cur.execute("UPDATE sys_user SET password_hash=%s, updated_by=1 WHERE username='admin'",
                (new_hash,))
    conn.commit()
    print("reset rows:", cur.rowcount)
else:
    print("already correct")
conn.close()
