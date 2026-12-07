"""ESG 桥接端到端验证：登录 → 生成桥接包 → 列表/详情 → 元数据校验"""
import json
import os
import time
import urllib.request as u

BASE = "https://wxfzhh.online/prcp/api"


def req(path, payload=None, tok=None, method=None, form=False):
    if form:
        import urllib.parse
        data = urllib.parse.urlencode(payload).encode()
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
    else:
        data = json.dumps(payload).encode() if payload is not None else None
        headers = {"Content-Type": "application/json"}
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    r = u.Request(BASE + path, data=data, headers=headers,
                  method=method or ("POST" if payload is not None else "GET"))
    resp = u.urlopen(r, timeout=900)
    return json.loads(resp.read().decode())


cred_path = os.environ.get("PRCP_CRED", "/tmp/.prcp_cred.json")
try:
    cred = json.loads(open(cred_path, encoding="utf-8").read())
except Exception:
    cred = {"username": os.environ.get("PRCP_U", "admin"), "password": os.environ.get("PRCP_P", "")}
tok = req("/auth/login", cred, form=True)["access_token"]
print("登录 OK")

# ① 生成桥接包（ECB 575 个日期 → 16 期限 CSV → citideepalm 生成 50 情景）
print("\n[1] 生成桥接包（scenario_count=50, seed=42）...")
t0 = time.time()
g = req("/esg-bridge/generate",
        {"source": "ECB", "scenario_count": 50, "seed": 42,
         "start_date": "2015-01-01", "end_date": "2030-12-31"}, tok)
print(f"  package_id={g['package_id']} code={g['package_code']} status={g['status']}")
print(f"  n_scenarios={g['n_scenarios']} horizon={g['horizon_months']} "
      f"factors={g['n_factors']} seed={g['seed']} 耗时={g['duration_ms']}ms")
print(f"  1M 均值={g['y1m_mean']:.4f} 30Y 均值={g['y30y_mean']:.4f}")
print(f"  pt={g['market_pt_path']}")

# ② 列表
print("\n[2] 桥接包列表...")
lst = req("/esg-bridge/packages", tok=tok)
print(f"  共 {len(lst['items'])} 个包；最新: "
      f"{lst['items'][0]['package_code']} {lst['items'][0]['status']}")

# ③ 详情 + 元数据硬校验
print("\n[3] 详情与元数据校验...")
d = req(f"/esg-bridge/packages/{g['package_id']}", tok=tok)
meta = d["metadata"] or {}
checks = {
    "currency": meta.get("currency"),
    "units": meta.get("units"),
    "generator": meta.get("generator"),
    "initial_date": meta.get("initial_date"),
    "factors": meta.get("factors"),
    "shape": d["paths_shape"],
}
print(f"  元数据: {checks}")
assert checks["currency"] == "CNY", "currency 必须是 CNY"
assert checks["units"] == "annual_decimal_yield", "units 必须是 annual_decimal_yield"
assert checks["shape"][0] == 50 and checks["shape"][2] == 360, f"形状异常 {checks['shape']}"
print("  ✓ 元数据硬校验通过（CNY / annual_decimal_yield / [50, T+1, 360]）")
print(f"  source_sha256: {meta.get('source_sha256', '')[:16]}...")
print(f"  quote_convention: {meta.get('quote_convention', '')[:50]}")

# ④ 查推理结果列表（应为空，推理需要 checkpoint）
print("\n[4] 推理结果列表（预期空，未触发推理）...")
res = req("/esg-bridge/results", tok=tok)
print(f"  共 {len(res['items'])} 条推理结果")

print(f"\n✓ 端到端验证通过（总耗时 {time.time()-t0:.0f}s）")
