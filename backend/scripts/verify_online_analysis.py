#!/usr/bin/env python3
"""线上验证：PCA + 情景分析端点（走域名）"""
import json
import urllib.request
import urllib.parse

BASE = "https://wxfzhh.online/prcp/api"
CRED = "/tmp/.demo_cred.json"


def call(tok, path, timeout=180):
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
print("线上登录 OK")

pkgs = call(tok, "/esg-bridge/packages?limit=10")
pkg = next(p for p in pkgs["items"] if p["status"] == "SUCCESS")
pid = pkg["package_id"]
print(f"包 {pkg['package_code']} (id={pid})")

pca = call(tok, f"/esg-bridge/packages/{pid}/pca")
print(f"PCA: {len(pca['factors'])} 因子，解释方差 "
      f"{[round(f['ratio'], 4) for f in pca['factors']]}，平均曲线 {len(pca['mean_curve'])} 点")

for limit in (5, 10, 20, 50):
    sc = call(tok, f"/esg-bridge/packages/{pid}/scenarios?curve_limit={limit}&month=12&scenario=0")
    print(f"curve_limit={limit:2d} → 曲线族 {len(sc['curve_family']['curves'])} 条，"
          f"分位数期限 {len(sc['quantile_band']['series'])} 个，"
          f"期限结构 {len(sc['term_structure']['curves'])} 条，"
          f"因子 {len(sc['factor_series']['values'])} 维")

# 结果详情是否带 package_id（前端 Tab 依赖）
results = call(tok, "/esg-bridge/results?limit=5")
rid = results["items"][0]["result_id"]
d = call(tok, f"/esg-bridge/results/{rid}")
print(f"结果详情 package_id = {d.get('package_id')}（前端 Tab 依赖）")
print("✓ 线上全部正常")
