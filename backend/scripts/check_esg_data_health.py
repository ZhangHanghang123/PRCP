#!/usr/bin/env python3
"""ESG 场景工厂流程页五步 —— 数据可用性逐项体检"""
import json
import urllib.request
import urllib.parse

BASE = "http://127.0.0.1:8006/prcp/api"
CRED = "/tmp/.demo_cred.json"


def post_call(tok, path, body, timeout=180):
    req = urllib.request.Request(f"{BASE}{path}", method="POST",
                                 headers={"Authorization": f"Bearer {tok}",
                                          "Content-Type": "application/json"},
                                 data=json.dumps(body).encode())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"__error__": f"{e.code} {e.read().decode()[:120]}"}


def call(tok, path, timeout=180):
    req = urllib.request.Request(f"{BASE}{path}",
                                 headers={"Authorization": f"Bearer {tok}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"__error__": f"{e.code} {e.read().decode()[:120]}"}


cred = json.load(open(CRED))
data = urllib.parse.urlencode({"username": "admin",
                               "password": cred["password"]}).encode()
req = urllib.request.Request(f"{BASE}/auth/login", data=data,
                             headers={"Content-Type": "application/x-www-form-urlencoded"})
with urllib.request.urlopen(req) as r:
    tok = json.load(r)["access_token"]
print("登录 OK\n")

# ── 步骤1 方案定义 ──
print("【步骤1 方案定义】")
s = call(tok, "/esg/schemes?page_size=100")
items = s.get("items", [])
print(f"  GET /esg/schemes → {len(items)} 个方案")
for it in items[:3]:
    print(f"    {it['scheme_code']} | {it['scheme_name']} | {it['data_source']} | "
          f"{it['status']} | {it['n_scenarios']}S seed={it['seed']} | runs={it.get('run_count')}")

# ── 步骤2 曲线准备 ──
print("\n【步骤2 曲线准备】")
src = call(tok, "/esg/curves/sources")
srcs = src.get("items", [])
print(f"  GET /esg/curves/sources → {len(srcs)} 个源")
for x in srcs:
    print(f"    {x['source']}: {x['count']} 行")
# 各源各取一个日期试还原
for x in srcs:
    d = call(tok, f"/esg/curves?source={x['source']}&page_size=3")
    dates = d.get("items", [])
    if not dates:
        print(f"    {x['source']}: 无可还原日期 ✗")
        continue
    dt = dates[0].get("curve_date")
    rates = post_call(tok, f"/esg/curves/{dt}/rates",
                      {"source": x["source"], "tenors": [1, 12, 120]})
    ri = rates.get("items", [])
    ok = "✓" if ri else f"✗ {rates.get('__error__', '')}"
    print(f"    {x['source']}: 最新日期 {dt} → 还原 {len(ri)} 组 {ok}"
          f"{' | 利率% ' + str(ri[0]['rates_pct'][:3]) if ri else ''}")

# ── 步骤3 情景生成 ──
print("\n【步骤3 情景生成】")
pk = call(tok, "/esg-bridge/packages?limit=100")
pks = pk.get("items", [])
print(f"  GET /esg-bridge/packages → {len(pks)} 个包")
if pks:
    pid = pks[0]["package_id"]
    pca = call(tok, f"/esg-bridge/packages/{pid}/pca")
    print(f"    包 {pks[0]['package_code']} PCA → {len(pca.get('factors', []))} 因子, "
          f"平均曲线 {len(pca.get('mean_curve', []))} 点")
    scn = call(tok, f"/esg-bridge/packages/{pid}/scenarios?curve_limit=10&month=36&scenario=0")
    cf = scn.get("curve_family", {})
    print(f"    情景分析 → 曲线族 {len(cf.get('curves', []))} 条, "
          f"分位数期限 {len(scn.get('quantile_band', {}).get('series', {}))} 个, "
          f"因子 {len((scn.get('factor_series') or {}).get('values', []))} 维")

# ── 步骤4 策略推理 ──
print("\n【步骤4 策略推理】")
rs = call(tok, "/esg-bridge/results?limit=100")
rss = rs.get("items", [])
print(f"  GET /esg-bridge/results → {len(rss)} 条推理结果")
for r in rss:
    print(f"    {r['result_code']} | {r['run_mode']} | {r['status']} | "
          f"{r.get('n_month_rows')}月行/{r.get('n_final_rows')}末行")
runs = call(tok, "/esg/runs?page_size=50")
ri = runs.get("items", [])
print(f"  GET /esg/runs → {len(ri)} 条运行历史")
for r in ri[:3]:
    print(f"    #{r['id']} {r.get('scheme_code')} {r['run_type']} {r['status']} "
          f"{r.get('duration_ms')}ms")

# ── 步骤5 结果分析 ──
print("\n【步骤5 结果分析】")
if rss:
    d = call(tok, f"/esg-bridge/results/{rss[0]['result_id']}")
    print(f"  GET /esg-bridge/results/{{id}} → 月度 {len(d.get('monthly', []))} 行, "
          f"期末 {len(d.get('finals', []))} 行, "
          f"账户走势 {len(d.get('account_trends', {}))} 条, package_id={d.get('package_id')}")
print("\n体检完成")
