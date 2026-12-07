#!/usr/bin/env python3
"""bridge 端到端推理验证：登录 → 取包 → BMD 推理 → 结果详情

凭据从 /tmp/.prcp_cred.json 读取（服务器端生成，不进命令行）
"""
import json
import urllib.request
import urllib.parse

BASE = "http://127.0.0.1:8006/prcp/api"
cred = json.load(open("/tmp/.prcp_cred.json"))

data = urllib.parse.urlencode({"username": "admin",
                               "password": cred["password"]}).encode()
req = urllib.request.Request(f"{BASE}/auth/login", data=data,
                             headers={"Content-Type": "application/x-www-form-urlencoded"})
with urllib.request.urlopen(req) as r:
    tok = json.load(r)["access_token"]
print("login OK, token len:", len(tok))

r = json.loads(urllib.request.urlopen(urllib.request.Request(
    f"{BASE}/esg-bridge/packages?scheme_id=1&limit=1",
    headers={"Authorization": f"Bearer {tok}"})).read())
pkg = r["items"][0]
print("用桥接包:", pkg["package_code"])

req = urllib.request.Request(f"{BASE}/esg-bridge/packages/{pkg['package_id']}/infer",
    method="POST",
    headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req, data=json.dumps(
            {"mode": "bmd", "scenario_index": 0}).encode(), timeout=600) as resp:
        out = json.load(resp)
    print("推理成功:", json.dumps({k: out.get(k) for k in
          ("result_id", "result_code", "mode", "month_rows", "final_rows", "duration_ms")},
          ensure_ascii=False))
    detail = json.loads(urllib.request.urlopen(urllib.request.Request(
        f"{BASE}/esg-bridge/results/{out['result_id']}",
        headers={"Authorization": f"Bearer {tok}"})).read())
    monthly = detail.get("monthly", [])
    print("月度数:", len(monthly))
    if monthly:
        m0, m_last = monthly[0], monthly[-1]
        print(f"  月1: 账户 {m0['n_accounts']} / 总余额 {m0['total_balance']/1e8:.1f} 亿")
        print(f"  末月({m_last['month']}): 账户 {m_last['n_accounts']} / 总余额 {m_last['total_balance']/1e8:.1f} 亿")
    print("期末账户行数:", len(detail.get("finals", [])))
    print("走势账户:", list(detail.get("account_trends", {}).keys())[:3])
except urllib.error.HTTPError as e:
    print("推理失败:", e.code, e.read().decode()[:500])
