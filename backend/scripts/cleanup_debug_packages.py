#!/usr/bin/env python3
"""清理调试残留情景包（只留 CNY 真实数据演示包 14）+ 其关联结果"""
import pymysql


def env_get(k, path="/home/almd/prcp/backend/.env"):
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line.startswith(k + "="):
            return line.split("=", 1)[1].strip().strip('"')
    return None


KEEP = 14

conn = pymysql.connect(host="127.0.0.1", user="prcp",
                       password=env_get("MYSQL_PASSWORD"), database="prcp_db",
                       charset="utf8mb4")
cur = conn.cursor()
cur.execute("SELECT id, package_code, status FROM prcp_esg_bridge_package ORDER BY id")
print("清理前:", cur.fetchall())

# 关联的推理结果先删（外键顺序）
cur.execute("""
    DELETE m FROM prcp_esg_bridge_month m
    JOIN prcp_esg_bridge_result r ON m.result_id = r.id
    WHERE r.package_id <> %s
""", (KEEP,))
print("  月度行:", cur.rowcount)
cur.execute("""
    DELETE f FROM prcp_esg_bridge_final f
    JOIN prcp_esg_bridge_result r ON f.result_id = r.id
    WHERE r.package_id <> %s
""", (KEEP,))
print("  期末行:", cur.rowcount)
cur.execute("DELETE FROM prcp_esg_bridge_result WHERE package_id <> %s", (KEEP,))
print("  推理结果:", cur.rowcount)
cur.execute("DELETE FROM prcp_esg_bridge_pca WHERE package_id <> %s", (KEEP,))
print("  PCA:", cur.rowcount)
cur.execute("DELETE FROM prcp_esg_bridge_package WHERE id <> %s", (KEEP,))
print("  情景包:", cur.rowcount)
conn.commit()

cur.execute("SELECT id, package_code, status FROM prcp_esg_bridge_package ORDER BY id")
print("清理后:", cur.fetchall())
cur.execute("SELECT id, result_code, run_mode, status FROM prcp_esg_bridge_result ORDER BY id")
print("推理结果:", cur.fetchall())
conn.close()
print("完成")
