#!/usr/bin/env python3
"""初始化演示方案：跑 generate-cda 生成演示桥接包并验证"""
import json
import urllib.request
import urllib.parse

BASE = "http://127.0.0.1:8006/prcp/api"

# 凭据从服务器文件读（不进命令行）
CRED = "/tmp/.prcp_cred.json"


def login():
    cred = json.load(open(CRED))
    data = urllib.parse.urlencode({"username": "admin",
                                   "password": cred["password"]}).encode()
    req = urllib.request.Request(f"{BASE}/auth/login", data=data,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)["access_token"]


def call(token, method, path, body=None):
    req = urllib.request.Request(f"{BASE}{path}", method=method,
                                 headers={"Authorization": f"Bearer {token}",
                                          "Content-Type": "application/json"})
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(req, data=data, timeout=300) as r:
        return json.load(r)


tok = login()
print("登录 OK")

print("\n== 生成演示桥接包（PRCP_ESG_DEMO_001, seed=20261012）==")
r = call(tok, "POST", "/esg/schemes/1/generate-cda",
         {"scenario_count": 50, "seed": 20261012})
print(json.dumps(r, ensure_ascii=False, indent=1))

print("\n== 验证桥接包列表 ==")
pkgs = call(tok, "GET", "/esg-bridge/packages?scheme_id=1&limit=10")
for p in pkgs.get("items", []):
    print(p["package_code"], p["status"], p["n_scenarios"], "x", p["horizon_months"],
          "M,", p["n_factors"], "F, y1m:", round(p["y1m_mean"] * 100, 2) if p["y1m_mean"] else None)

print("\n== 验证包详情（metadata）==")
detail = call(tok, "GET", f"/esg-bridge/packages/{r['package_id']}")
md = detail.get("metadata") or {}
print("generator:", md.get("generator"))
print("currency:", md.get("currency"), "/ units:", md.get("units"))
print("initial_date:", md.get("initial_date"))
print("calibration:", md.get("calibration_start"), "~", md.get("calibration_end"))
print("shape:", detail.get("paths_shape"))

print("\n== 验证运行历史 ==")
runs = call(tok, "GET", "/esg/schemes/1/runs?limit=5")
for it in runs.get("items", []):
    print(it["run_type"], it["status"], it.get("created_at", "")[:19],
          f'{it.get("duration_ms")}ms')

print("\n== 全局方案列表 ==")
schemes = call(tok, "GET", "/esg/schemes?page_size=10")
for s in schemes.get("items", []):
    print(s["id"], s["scheme_code"], s["status"], "run_count:", s.get("run_count"))

print("\n演示方案初始化完成 ✓")
