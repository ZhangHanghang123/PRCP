"""PRCP ESG 场景工厂 · 端到端测试（当前链路）

覆盖当前有效的功能（2026-12 重写，删除已下线的 Svensson 参数链路）：
  1. 登录 → 拿 token
  2. GET  /esg/curves/sources        → 曲线库只剩 CNYBOND（SPOT 口径）
  3. GET  /esg/curves                 → 原始曲线值清单（曲线日 × 期限 × 即期收益率）
  4. POST /esg/curves/{date}/rates    → 按期限数组取即期点值（不外推）
  5. GET  /esg/schemes                → 方案列表
  6. POST /esg-bridge/generate        → 桥接 citideepalm 生成情景包
  7. GET  /esg-bridge/packages        → 情景包列表
  8. GET  /esg-bridge/packages/{id}   → 包详情（含 metadata 口径声明）
  9. GET  /esg-bridge/packages/{id}/pca       → PCA 因子
 10. GET  /esg-bridge/packages/{id}/scenarios → 利率情景四视图
"""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8006"
USERNAME = "admin"
PASSWORD = "admin123"

PASS = 0
FAIL = 0


def http(method, path, body=None, token=None, is_form=False):
    url = BASE + path
    data = None
    headers = {}
    if body is not None:
        if is_form:
            data = urllib.parse.urlencode(body).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            raw = resp.read()
            try:
                return resp.status, json.loads(raw)
            except Exception:
                return resp.status, raw
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")[:400]


def check(label, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [OK] {label}" + (f": {detail}" if detail else ""))
    else:
        FAIL += 1
        print(f"  [FAIL] {label}" + (f": {detail}" if detail else ""))


def main():
    print("[1] 登录")
    code, r = http("POST", "/prcp/api/auth/login",
                   {"username": USERNAME, "password": PASSWORD}, is_form=True)
    assert code == 200, f"登录失败: {code} {r}"
    token = r.get("access_token")
    print("  [OK] token 获取成功")

    print("\n[2] 曲线库分源统计 —— 应只剩 CNYBOND")
    code, r = http("GET", "/prcp/api/esg/curves/sources", token=token)
    assert code == 200, f"sources 失败: {code} {r}"
    items = r.get("items", [])
    srcs = sorted({x.get("source") for x in items})
    check("只含 CNYBOND", srcs == ["CNYBOND"], str(srcs))
    check("口径为 SPOT", all(x.get("curve_type") == "SPOT" for x in items),
          str([x.get("curve_type") for x in items]))
    print(f"  [OK] 条数: {items[0].get('cnt') if items else 0}")

    print("\n[3] 原始曲线值清单")
    code, r = http("GET", "/prcp/api/esg/curves?page=1&page_size=20", token=token)
    assert code == 200, f"curves 失败: {code} {r}"
    rows = r.get("items", [])
    check("有数据", len(rows) > 0, f"{len(rows)} 行")
    check("含期限", all(x.get("tenor_months") is not None for x in rows))
    check("含即期收益率", all(x.get("spot_percent") is not None for x in rows))

    print("\n[4] 按期限取即期点值（不外推）")
    code, r = http("POST", "/prcp/api/esg/curves/2025-12-31/rates",
                   {"tenors": [1, 3, 6, 12, 24, 60, 120, 360]}, token=token)
    assert code == 200, f"rates 失败: {code} {r}"
    it = r.get("items", [{}])[0]
    pct = it.get("rates_pct", [])
    check("8 个期限全部命中", len(pct) == 8 and all(v is not None for v in pct),
          str([round(v, 4) if v is not None else None for v in pct]))
    check("曲线向上倾斜", len(pct) >= 2 and pct[-1] > pct[0],
          f"{pct[0]:.4f}% -> {pct[-1]:.4f}%" if pct and pct[0] and pct[-1] else "")
    check("无缺失期限", not it.get("missing_tenors"), str(it.get("missing_tenors")))
    check("返回点值明细行", len(it.get("point_rows", [])) == 16,
          f"{len(it.get('point_rows', []))} 行")

    print("\n[5] 方案列表")
    code, r = http("GET", "/prcp/api/esg/schemes?page=1&page_size=10", token=token)
    assert code == 200, f"schemes 失败: {code} {r}"
    check("返回列表", "items" in r, f"{len(r.get('items', []))} 个方案")

    print("\n[6] 桥接生成情景包（CNYBOND）")
    t0 = time.time()
    code, r = http("POST", "/prcp/api/esg-bridge/generate",
                   {"source": "CNYBOND", "start_date": "2023-01-01",
                    "end_date": "2025-12-31", "n_scenarios": 20, "seed": 42}, token=token)
    dur = time.time() - t0
    assert code == 200, f"generate 失败: {code} {r}"
    pkg = r.get("package_id")
    check("生成成功", bool(pkg), f"package_id={pkg}, {dur:.1f}s")
    check("shape 正确", r.get("shape") == [20, 37, 360], str(r.get("shape")))
    check("PCA 入库", (r.get("pca_rows") or 0) > 0, f"{r.get('pca_rows')} 行")
    check("带 metadata 口径声明",
          r.get("metadata", {}).get("production_approved") is False,
          "production_approved=False")

    print("\n[7] 情景包列表 / 详情")
    code, r = http("GET", "/prcp/api/esg-bridge/packages?limit=10", token=token)
    assert code == 200, f"packages 失败: {code} {r}"
    check("列表有数据", len(r.get("items", [])) > 0, f"{len(r.get('items', []))} 个包")
    code, r = http("GET", f"/prcp/api/esg-bridge/packages/{pkg}", token=token)
    assert code == 200, f"包详情失败: {code} {r}"
    check("详情含包编码", bool(r.get("package_code")), str(r.get("package_code")))

    print("\n[8] PCA 因子")
    code, r = http("GET", f"/prcp/api/esg-bridge/packages/{pkg}/pca", token=token)
    assert code == 200, f"pca 失败: {code} {r}"
    factors = r.get("factors", [])
    check("3 个主成分", len(factors) == 3, str([f.get("label") for f in factors]))
    check("含中心路径", len(r.get("mean_curve", [])) > 0, f"{len(r.get('mean_curve', []))} 点")

    print("\n[9] 利率情景四视图")
    code, r = http("GET",
                   f"/prcp/api/esg-bridge/packages/{pkg}/scenarios"
                   f"?curve_limit=10&month=0&scenario=0", token=token)
    assert code == 200, f"scenarios 失败: {code} {r}"
    cf = r.get("curve_family", {})
    qb = r.get("quantile_band", {})
    ts = r.get("term_structure", {})
    fs = r.get("factor_series", {})
    check("曲线族", len(cf.get("curves", [])) == 10, f"{len(cf.get('curves', []))} 条")
    check("分位数带", len(qb.get("series", {})) >= 5, f"{len(qb.get('series', {}))} 个期限")
    check("期限结构", len(ts.get("curves", {})) >= 3, f"{len(ts.get('curves', {}))} 个月份")
    check("因子序列", len(fs.get("values", [])) == 3, f"{len(fs.get('values', []))} 个因子")

    print("=" * 50)
    print(f"通过 {PASS} 项, 失败 {FAIL} 项")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
