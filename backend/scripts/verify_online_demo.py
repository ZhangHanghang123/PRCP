#!/usr/bin/env python3
"""线上（域名）端到端演示验证：CNYBOND 生成 + 双推理 + 结果详情"""
import json
import urllib.request
import urllib.parse

BASE = "https://wxfzhh.online/prcp/api"
CRED = "/tmp/.demo_cred.json"


def call(tok, method, path, body=None, timeout=600):
    req = urllib.request.Request(f"{BASE}{path}", method=method,
                                 headers={"Authorization": f"Bearer {tok}",
                                          "Content-Type": "application/json"})
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(req, data=data, timeout=timeout) as r:
        return json.load(r)


cred = json.load(open(CRED))
data = urllib.parse.urlencode({"username": "admin",
                               "password": cred["password"]}).encode()
req = urllib.request.Request(f"{BASE}/auth/login", data=data,
                             headers={"Content-Type": "application/x-www-form-urlencoded"})
with urllib.request.urlopen(req) as r:
    tok = json.load(r)["access_token"]
print("线上登录 OK")

# 演示资产核验
pkgs = call(tok, "GET", "/esg-bridge/packages?limit=10")
print("\n线上桥接包:")
for p in pkgs.get("items", []):
    print(f"  {p['package_code']} {p['status']} {p['n_scenarios']}×{p['horizon_months']}M "
          f"1M={round((p['y1m_mean'] or 0)*100,2)}% 30Y={round((p['y30y_mean'] or 0)*100,2)}%")
results = call(tok, "GET", "/esg-bridge/results?limit=10")
print("线上推理结果:")
for r in results.get("items", []):
    print(f"  {r['result_code']} {r['run_mode']} {r['status']}")

# 详情（走势图数据源）
d = call(tok, "GET", f"/esg-bridge/results/{results['items'][0]['result_id']}")
monthly = d.get("monthly", [])
print(f"\n走势数据: {len(monthly)} 月, 账户走势 {len(d.get('account_trends', {}))} 条")
print(f"期末摘要: {len(d.get('finals', []))} 行")
print("\n✓ 线上演示数据全部就绪")
