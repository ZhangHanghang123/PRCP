#!/usr/bin/env python3
"""查曲线库每个源的真实日期范围与最新日期"""
import pymysql


def env_get(k, path="/home/almd/prcp/backend/.env"):
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line.startswith(k + "="):
            return line.split("=", 1)[1].strip().strip('"')
    return None


conn = pymysql.connect(host="127.0.0.1", user="prcp",
                       password=env_get("MYSQL_PASSWORD"), database="prcp_db",
                       charset="utf8mb4")
cur = conn.cursor()
cur.execute("""
    SELECT source, COUNT(*), COUNT(DISTINCT curve_date),
           MIN(curve_date), MAX(curve_date)
    FROM prcp_esg_curve_point WHERE is_deleted=0
    GROUP BY source
""")
print(f"{'源':<8}{'总行数':>8}{'日期数':>8}  {'最早':<12}{'最新':<12}")
for r in cur.fetchall():
    print(f"{r[0]:<8}{r[1]:>8}{r[2]:>8}  {str(r[3]):<12}{str(r[4]):<12}")

print("\n前端默认日期 2024-06-03 是否命中：")
cur.execute("""
    SELECT source, COUNT(*) FROM prcp_esg_curve_point
    WHERE curve_date='2024-06-03' AND is_deleted=0 GROUP BY source
""")
rows = cur.fetchall()
print("  ", rows if rows else "无任何源命中 → 前端步骤2 默认打开就是空")

print("\n各源最新日期前后各 3 个日期：")
for src in ("ECB", "FRB", "CUSTOM", "BANK"):
    cur.execute("""
        SELECT DISTINCT curve_date FROM prcp_esg_curve_point
        WHERE source=%s AND is_deleted=0 ORDER BY curve_date DESC LIMIT 3
    """, (src,))
    print(f"  {src}: {[str(r[0]) for r in cur.fetchall()]}")
conn.close()
