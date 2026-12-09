#!/usr/bin/env python3
"""清理旧演示包（保留走库验证的新包）+ 补齐 neural 推理结果"""
import json
import urllib.request
import urllib.parse

import pymysql


def env_get(k, path="/home/almd/prcp/backend/.env"):
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line.startswith(k + "="):
            return line.split("=", 1)[1].strip().strip('"')
    return None


BASE = "http://127.0.0.1:8006/prcp/api"
KEEP_CODE = "BRG_0fd6d3b8036a"

conn = pymysql.connect(host="127.0.0.1", user="prcp",
                       password=env_get("MYSQL_PASSWORD"), database="prcp_db",
                       charset="utf8mb4")
cur = conn.cursor()
cur.execute("SELECT id, package_code FROM prcp_esg_bridge_package ORDER BY id")
all_pkgs = cur.fetchall()
print("清理前:", all_pkgs)
keep_id = None
for pid, code in all_pkgs:
    if code == KEEP_CODE:
        keep_id = pid
if keep_id is None:
    print("!! 找不到保留包")
    raise SystemExit(1)

cur.execute("""DELETE m FROM prcp_esg_bridge_month m
               JOIN prcp_esg_bridge_result r ON m.result_id=r.id
               WHERE r.package_id<>%s""", (keep_id,))
cur.execute("""DELETE f FROM prcp_esg_bridge_final f
               JOIN prcp_esg_bridge_result r ON f.result_id=r.id
               WHERE r.package_id<>%s""", (keep_id,))
cur.execute("DELETE FROM prcp_esg_bridge_result WHERE package_id<>%s", (keep_id,))
cur.execute("DELETE FROM prcp_esg_bridge_pca WHERE package_id<>%s", (keep_id,))
cur.execute("DELETE FROM prcp_esg_bridge_package WHERE id<>%s", (keep_id,))
conn.commit()
print(f"已清理，仅保留包 {keep_id}")
cur.execute("SELECT id, package_code FROM prcp_esg_bridge_package")
print("清理后:", cur.fetchall())
cur.execute("SELECT id, result_code, run_mode, status FROM prcp_esg_bridge_result")
print("现有结果:", cur.fetchall())
conn.close()

# 补 neural 推理
cred = json.load(open("/tmp/.demo_cred.json"))
data = urllib.parse.urlencode({"username": "admin",
                               "password": cred["password"]}).encode()
req = urllib.request.Request(f"{BASE}/auth/login", data=data,
                             headers={"Content-Type": "application/x-www-form-urlencoded"})
with urllib.request.urlopen(req) as r:
    tok = json.load(r)["access_token"]

r = urllib.request.Request(f"{BASE}/esg-bridge/packages/{keep_id}/infer", method="POST",
                           headers={"Authorization": f"Bearer {tok}",
                                    "Content-Type": "application/json"},
                           data=json.dumps({"mode": "neural",
                                            "scenario_index": 0}).encode())
with urllib.request.urlopen(r, timeout=900) as resp:
    out = json.load(resp)
print("\nneural 推理:", json.dumps({k: out.get(k) for k in
      ("result_code", "month_rows", "final_rows", "duration_ms")}, ensure_ascii=False))
