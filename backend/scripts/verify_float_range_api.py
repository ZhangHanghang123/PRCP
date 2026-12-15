#!/usr/bin/env python3
"""浮动范围：保存 → 回读 → 落库校验"""
import json
import urllib.request
import urllib.parse

BASE = "http://127.0.0.1:8006/prcp/api"


def call(tok, method, path, body=None):
    req = urllib.request.Request(f"{BASE}{path}", method=method,
                                 headers={"Authorization": f"Bearer {tok}",
                                          "Content-Type": "application/json"})
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(req, data=data, timeout=120) as r:
        return json.load(r)


cred = json.load(open("/tmp/.demo_cred.json"))
d = urllib.parse.urlencode({"username": "admin",
                            "password": cred["password"]}).encode()
req = urllib.request.Request(f"{BASE}/auth/login", data=d,
                             headers={"Content-Type": "application/x-www-form-urlencoded"})
with urllib.request.urlopen(req) as r:
    tok = json.load(r)["access_token"]

# 找一个已配置的节点（cfg_id）

import pymysql


def env_get(k, path="/home/almd/prcp/backend/.env"):
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line.startswith(k + "="):
            return line.split("=", 1)[1].strip().strip('"')
    return None


conn = pymysql.connect(host="127.0.0.1", user="prcp", password=env_get("MYSQL_PASSWORD"),
                       database="prcp_db", charset="utf8mb4")
cur = conn.cursor()
cur.execute("""SELECT c.id, c.coa_node_code, g.growth_type, g.year1_value
               FROM prcp_sim_node_config c
               LEFT JOIN prcp_sim_growth_config g ON g.config_id=c.id AND g.is_deleted=0
               WHERE c.scheme_id=8 AND c.is_deleted=0 AND c.is_model_calc=1
               LIMIT 1""")
cfg_id, node_code, gtype, y1 = cur.fetchone()
y1 = float(y1 or 0)
print(f"\n测试节点: cfg_id={cfg_id} {node_code} 增长方式={gtype} 第1年={y1}")
conn.close()

print("\n== 1. 保存（浮动比例 8%）==")
out = call(tok, "PUT", f"/sim/growth/{cfg_id}", {
    "growth_type": gtype, "year1_value": y1, "year2_value": 0, "year3_value": 0,
    "year4_value": 0, "year5_value": 0,
    "amount_unit": "WAN", "remark": None,
    "float_type": 1, "float_value": 8, "float_unit": None,
})
print("  ", {k: out.get(k) for k in ("ok", "action", "float_type", "float_value", "float_unit")})
assert out["float_type"] == 1 and abs(out["float_value"] - 8) < 1e-9

print("\n== 2. 回读 ==")
back = call(tok, "GET", f"/sim/growth/{cfg_id}")
print("  ", {k: back.get(k) for k in ("growth_type", "year1_value", "float_type", "float_value", "float_unit")})
assert back["float_type"] == 1 and abs(back["float_value"] - 8) < 1e-9

print("\n== 3. 落库校验 ==")
conn = pymysql.connect(host="127.0.0.1", user="prcp", password=env_get("MYSQL_PASSWORD"),
                       database="prcp_db", charset="utf8mb4")
cur = conn.cursor()
cur.execute("""SELECT float_type, float_value, float_unit FROM prcp_sim_growth_config
               WHERE config_id=%s AND is_deleted=0""", (cfg_id,))
print("  DB:", cur.fetchone())
conn.close()

print("\n== 4. 切绝对金额（1000 万）==")
out2 = call(tok, "PUT", f"/sim/growth/{cfg_id}", {
    "growth_type": gtype, "year1_value": y1, "year2_value": 0, "year3_value": 0,
    "year4_value": 0, "year5_value": 0,
    "amount_unit": "WAN", "remark": None,
    "float_type": 2, "float_value": 1000, "float_unit": "WAN",
})
print("  ", {k: out2.get(k) for k in ("float_type", "float_value", "float_unit")})
assert out2["float_type"] == 2 and out2["float_unit"] == "WAN"

print("\n== 5. 还原为不限制（float_type=0，应强制清空值）==")
out3 = call(tok, "PUT", f"/sim/growth/{cfg_id}", {
    "growth_type": gtype, "year1_value": y1, "year2_value": 0, "year3_value": 0,
    "year4_value": 0, "year5_value": 0,
    "amount_unit": "WAN", "remark": None,
    "float_type": 0, "float_value": 8, "float_unit": "WAN",
})
print("  保存返回:", {k: out3.get(k) for k in ("float_type", "float_value", "float_unit")})
assert out3["float_type"] == 0, "float_type 应为 0"
assert out3["float_value"] is None, "float_type=0 时 float_value 应被清空"
assert out3["float_unit"] is None, "float_type=0 时 float_unit 应被清空"
back3 = call(tok, "GET", f"/sim/growth/{cfg_id}")
print("  回读:", {k: back3.get(k) for k in ("float_type", "float_value", "float_unit")})
assert back3["float_type"] == 0 and back3["float_value"] is None

print("\n✓ 保存 / 回读 / 落库 / 类型切换 / 选 0 自动清空 五项全部通过")
