#!/usr/bin/env python3
"""清理 ESG 废弃历史数据（v2：二进制模式备份）"""
import subprocess
import sys


def env_get(k, path="/home/almd/prcp/backend/.env"):
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line.startswith(k + "="):
            return line.split("=", 1)[1].strip().strip('"')
    return None


import pymysql  # noqa: E402

conn = pymysql.connect(host="127.0.0.1", user="prcp",
                       password=env_get("MYSQL_PASSWORD"), database="prcp_db",
                       charset="utf8mb4")
cur = conn.cursor()

print("== 备份（mysqldump 二进制模式）==")
pw = env_get("MYSQL_PASSWORD")
with open("/tmp/esg_backup_20261207.sql", "wb") as f:
    r = subprocess.run(["mysqldump", "-h", "127.0.0.1", "-uprcp", f"-p{pw}",
                        "--default-character-set=utf8mb4",
                        "prcp_db", "prcp_esg_run", "prcp_esg_scenario",
                        "prcp_esg_bridge_package", "prcp_esg_bridge_result",
                        "prcp_esg_bridge_month", "prcp_esg_bridge_final",
                        "prcp_esg_scheme"],
                       stdout=f, stderr=subprocess.PIPE)
if r.returncode != 0:
    print("!! mysqldump 失败:", r.stderr.decode()[:300])
    sys.exit(1)
import os
print(f"备份 OK: /tmp/esg_backup_20261207.sql ({os.path.getsize('/tmp/esg_backup_20261207.sql') // 1024} KB)")

print("\n== 执行清理 ==")
CLEANUP = [
    ("DELETE FROM prcp_esg_run WHERE run_type IN ('PCA_FIT','HJM_GENERATE','SCENARIO_GENERATE')",
     "旧 run 记录"),
    ("DELETE FROM prcp_esg_scenario", "prcp_esg_scenario 全部（.npz 链退役）"),
    ("DELETE FROM prcp_esg_bridge_month", "bridge_month"),
    ("DELETE FROM prcp_esg_bridge_final", "bridge_final"),
    ("DELETE FROM prcp_esg_bridge_result", "bridge_result"),
    ("DELETE FROM prcp_esg_bridge_package", "bridge_package"),
    ("UPDATE prcp_esg_scheme SET is_deleted=1 WHERE scheme_code LIKE 'SCH_ECG_E2E_%' OR scheme_code='ESG_DEMO_CLONE_TEST'",
     "测试方案软删"),
    ("DELETE FROM prcp_esg_run WHERE run_type='CDA_GENERATE'", "调试期 CDA 记录"),
]
for sql, label in CLEANUP:
    cur.execute(sql)
    print(f"  {label}: {cur.rowcount} 行")
conn.commit()

print("\n== 清理后状态 ==")
cur.execute("SELECT run_type, COUNT(*) FROM prcp_esg_run GROUP BY run_type")
print("run:", cur.fetchall() or "(空)")
cur.execute("SELECT id, scheme_code, status, is_deleted FROM prcp_esg_scheme ORDER BY id")
print("方案:", cur.fetchall())
cur.execute("SELECT COUNT(*) FROM prcp_esg_bridge_package")
print("bridge_package:", cur.fetchone()[0])
conn.close()
print("\n数据库清理完成")
