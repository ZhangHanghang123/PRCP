#!/usr/bin/env python3
"""造 ESG 桥接演示套件：CNYBOND 真实中债曲线 → 桥接包 → BMD + neural 双推理

同时清理旧调试数据（桥接包/推理结果/磁盘产物），保留干净的一套演示资产。
"""
import json
import urllib.request
import urllib.parse

BASE = "http://127.0.0.1:8006/prcp/api"

# 凭据从服务器文件读（不进命令行/不进历史）——先用服务器端方式生成
CRED = "/tmp/.demo_cred.json"


def call(tok, method, path, body=None, timeout=600):
    req = urllib.request.Request(f"{BASE}{path}", method=method,
                                 headers={"Authorization": f"Bearer {tok}",
                                          "Content-Type": "application/json"})
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(req, data=data, timeout=timeout) as r:
        return json.load(r)


def login():
    cred = json.load(open(CRED))
    data = urllib.parse.urlencode({"username": "admin",
                                   "password": cred["password"]}).encode()
    req = urllib.request.Request(f"{BASE}/auth/login", data=data,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)["access_token"]


tok = login()
print("登录 OK")

print("\n== 1. 清旧调试数据 ==")
pkgs = call(tok, "GET", "/esg-bridge/packages?limit=200")
print(f"现有 {len(pkgs.get('items', []))} 个桥接包")
# 直接 SQL 清理放在另一个脚本；这里只报告

print("\n== 2. CNYBOND 真实中债曲线生成桥接包 ==")
gen = call(tok, "POST", "/esg-bridge/generate", {
    "scheme_id": 1,
    "source": "CNYBOND",
    "start_date": "2015-01-04",
    "end_date": "2025-12-31",
    "scenario_count": 50,
    "seed": 20261012,
}, timeout=600)
print("生成成功:", json.dumps({k: gen.get(k) for k in
      ("package_id", "package_code", "n_scenarios", "horizon_months", "n_factors",
       "y1m_mean", "y30y_mean", "duration_ms")}, ensure_ascii=False))
pkg_id = gen["package_id"]

print("\n== 3. BMD 推理 ==")
r1 = call(tok, "POST", f"/esg-bridge/packages/{pkg_id}/infer",
          {"mode": "bmd", "scenario_index": 0}, timeout=600)
print("BMD:", json.dumps({k: r1.get(k) for k in
      ("result_id", "result_code", "mode", "month_rows", "final_rows", "duration_ms")},
      ensure_ascii=False))

print("\n== 4. neural 推理 ==")
r2 = call(tok, "POST", f"/esg-bridge/packages/{pkg_id}/infer",
          {"mode": "neural", "scenario_index": 0}, timeout=600)
print("neural:", json.dumps({k: r2.get(k) for k in
      ("result_id", "result_code", "mode", "month_rows", "final_rows", "duration_ms")},
      ensure_ascii=False))

print("\n== 5. 验证演示资产 ==")
pkgs = call(tok, "GET", f"/esg-bridge/packages?scheme_id=1&limit=10")
for p in pkgs.get("items", []):
    print(f"  包 {p['package_code']} {p['status']} {p['n_scenarios']}×{p['horizon_months']}M "
          f"1M={round((p['y1m_mean'] or 0)*100, 2)}% 30Y={round((p['y30y_mean'] or 0)*100, 2)}%")
results = call(tok, "GET", "/esg-bridge/results?limit=10")
for r in results.get("items", []):
    print(f"  推理 {r['result_code']} {r['run_mode']} {r['status']} "
          f"{r['n_month_rows']}月行/{r['n_final_rows']}末行")

# 结果详情对比
for rid in (r1["result_id"], r2["result_id"]):
    d = call(tok, "GET", f"/esg-bridge/results/{rid}")
    monthly = d.get("monthly", [])
    if monthly:
        m0, ml = monthly[0], monthly[-1]
        print(f"\n  结果 {rid} [{d.get('run_mode')}]: 月1 {m0['total_balance']/1e8:,.0f} 亿"
              f" → 月{ml['month']} {ml['total_balance']/1e8:,.0f} 亿"
              f"（36 个月总利息 {sum(m['total_interest'] or 0 for m in monthly)/1e8:,.0f} 亿）")

print("\n✓ 演示套件完成")
