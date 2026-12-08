#!/usr/bin/env python3
"""验证 PCA 与情景分析端点"""
import json
import urllib.request
import urllib.parse

BASE = "http://127.0.0.1:8006/prcp/api"
CRED = "/tmp/.demo_cred.json"


def call(tok, path, timeout=300):
    req = urllib.request.Request(f"{BASE}{path}",
                                 headers={"Authorization": f"Bearer {tok}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


cred = json.load(open(CRED))
data = urllib.parse.urlencode({"username": "admin",
                               "password": cred["password"]}).encode()
req = urllib.request.Request(f"{BASE}/auth/login", data=data,
                             headers={"Content-Type": "application/x-www-form-urlencoded"})
with urllib.request.urlopen(req) as r:
    tok = json.load(r)["access_token"]
print("登录 OK")

pkgs = call(tok, "/esg-bridge/packages?limit=10")
pkg = next(p for p in pkgs["items"] if p["status"] == "SUCCESS")
pid = pkg["package_id"]
print(f"测试包 {pkg['package_code']} (id={pid})")

print("\n== PCA 端点 ==")
pca = call(tok, f"/esg-bridge/packages/{pid}/pca")
print("因子数:", len(pca["factors"]))
for f in pca["factors"]:
    print(f"  F{f['index']} {f['label']}: 解释方差 {f['ratio']:.4f} "
          f"载荷点数 {len(f['loadings'])} 首值 {f['loadings'][0]:.6f}")
print("平均曲线点数:", len(pca["mean_curve"]), "首值:", pca["mean_curve"][0])

print("\n== 情景分析端点（curve_limit=10）==")
sc = call(tok, f"/esg-bridge/packages/{pid}/scenarios?curve_limit=10&month=0&scenario=0")
print(f"维度: {sc['n_scenarios']} 情景 × {sc['n_months']} 期 × {sc['n_tenors']} 期限")
cf = sc["curve_family"]
print(f"曲线族: {len(cf['curves'])} 条 × {len(cf['tenors'])} 期限点，月份 M{cf['month']}")
print(f"  第1条曲线首值 {cf['curves'][0][0]:.6f} / 末值 {cf['curves'][0][-1]:.6f}")
band = sc["quantile_band"]
print(f"分位数带: {len(band['series'])} 个期限 × {len(band['months'])} 个月")
t1 = band["series"]["12"]
print(f"  1Y: p10 {t1['p10'][0]:.6f} → p50 {t1['p50'][-1]:.6f} → p90 {t1['p90'][-1]:.6f}")
ts = sc["term_structure"]
print(f"期限结构: 情景 {ts['scenario']} 的 {len(ts['months'])} 个月份曲线 {list(ts['curves'].keys())}")
fs = sc["factor_series"]
print(f"因子序列: {len(fs['values'])} 因子 × {len(fs['months'])} 月，名称 {fs['names']}")

print("\n== curve_limit=50（曲线太多时）==")
sc50 = call(tok, f"/esg-bridge/packages/{pid}/scenarios?curve_limit=50&month=36")
print("曲线族条数:", len(sc50["curve_family"]["curves"]))
print("\n✓ 两个端点均正常")
