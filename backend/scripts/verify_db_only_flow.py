#!/usr/bin/env python3
"""端到端验证：文件数据全部走库 —— CNYBOND 查库生成 + 推理 + 校验"""
import json
import urllib.request
import urllib.parse

BASE = "http://127.0.0.1:8006/prcp/api"
CRED = "/tmp/.demo_cred.json"


def call(tok, method, path, body=None, timeout=900):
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
print("登录 OK\n")

print("== 1. CNYBOND 查库生成情景包（不再读文件）==")
gen = call(tok, "POST", "/esg-bridge/generate", {
    "scheme_id": 1, "source": "CNYBOND",
    "start_date": "2015-01-04", "end_date": "2025-12-31",
    "scenario_count": 50, "seed": 20261012,
})
print("  ", json.dumps({k: gen.get(k) for k in
      ("package_code", "n_scenarios", "horizon_months", "n_factors",
       "y1m_mean", "y30y_mean", "duration_ms")}, ensure_ascii=False))
pid = gen["package_id"]

print("\n== 2. PCA 落库校验 ==")
pca = call(tok, "GET", f"/esg-bridge/packages/{pid}/pca")
print(f"   因子 {len(pca['factors'])} 个, 解释方差 "
      f"{[round(f['ratio'], 4) for f in pca['factors']]}, 平均曲线 {len(pca['mean_curve'])} 点")

print("\n== 3. 推理 ==")
r1 = call(tok, "POST", f"/esg-bridge/packages/{pid}/infer",
          {"mode": "bmd", "scenario_index": 0})
print("   BMD:", json.dumps({k: r1.get(k) for k in
      ("result_code", "month_rows", "final_rows", "duration_ms")}, ensure_ascii=False))

print("\n== 4. 结果详情 ==")
d = call(tok, "GET", f"/esg-bridge/results/{r1['result_id']}")
m = d.get("monthly", [])
print(f"   月度 {len(m)} 行, 期末 {len(d.get('finals', []))} 行, "
      f"账户走势 {len(d.get('account_trends', {}))} 条")
if m:
    print(f"   月1 {m[0]['total_balance']/1e8:,.0f} 亿 → "
          f"月{m[-1]['month']} {m[-1]['total_balance']/1e8:,.0f} 亿")

print("\n✓ 全链路走库验证通过")
