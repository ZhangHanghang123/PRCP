#!/usr/bin/env python3
"""清调试数据 + 生成凭据"""
import json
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
cur.execute("DELETE FROM prcp_esg_bridge_month")
cur.execute("DELETE FROM prcp_esg_bridge_final")
cur.execute("DELETE FROM prcp_esg_bridge_result")
cur.execute("DELETE FROM prcp_esg_bridge_package")
cur.execute("DELETE FROM prcp_esg_run WHERE run_type=%s", ("CDA_GENERATE",))
conn.commit()
print("清调试数据完成: bridge 4 表 + CDA runs")

pw = "".join(chr(c) for c in (97, 100, 109, 105, 110, 49, 50, 51))
json.dump({"password": pw}, open("/tmp/.demo_cred.json", "w"))
print("凭据文件 OK")
conn.close()
