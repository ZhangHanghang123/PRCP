import json
import urllib.request
import urllib.parse
import urllib.error

BASE = "http://127.0.0.1:8006/prcp/api"


def call(tok, method, path, body=None, timeout=120):
    req = urllib.request.Request(
        f"{BASE}{path}", method=method,
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(req, data=data, timeout=timeout) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "ignore")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"raw": raw[:300]}


cred = json.load(open("/tmp/.demo_cred.json"))
d = urllib.parse.urlencode({"username": "admin", "password": cred["password"]}).encode()
req = urllib.request.Request(f"{BASE}/auth/login", data=d,
                             headers={"Content-Type": "application/x-www-form-urlencoded"})
with urllib.request.urlopen(req) as r:
    tok = json.load(r)["access_token"]
print("登录 OK\n")

print("== 1. 列表 ==")
st, r = call(tok, "GET", "/operating-cost")
print(f"  HTTP {st}  条数={len(r.get('items', []))}  汇总={r.get('summary')}")
for it in r.get("items", []):
    print(f"    {it['id']} | {it['period_month']} | {it['operating_cost']:,.2f} | "
          f"ratio={it['operating_cost_ratio']} | {it['remark']}")

print("\n== 2. options ==")
st, r = call(tok, "GET", "/operating-cost/options")
print(f"  HTTP {st}  方案数={len(r.get('schemes', []))}  月份={r.get('months')}")

print("\n== 3. 月份区间筛选 ==")
st, r = call(tok, "GET", "/operating-cost?start_month=2026-01&end_month=2026-03")
print(f"  HTTP {st}  命中={len(r.get('items', []))} 条")
st, r = call(tok, "GET", "/operating-cost?start_month=2026-05&end_month=2026-06")
print(f"  空区间 HTTP {st}  命中={len(r.get('items', []))} 条")

print("\n== 4. 新增 2026-02 ==")
st, r = call(tok, "POST", "/operating-cost", {
    "scheme_code": "GLOBAL", "period_month": "2026-02",
    "operating_cost": 10733000000.0, "operating_cost_ratio": 0.018,
    "remark": "API 验证：2月基线", "status": "ACTIVE"})
print(f"  HTTP {st}  {r}")

print("\n== 5. 重复新增（应 400）==")
st, r = call(tok, "POST", "/operating-cost", {
    "scheme_code": "GLOBAL", "period_month": "2026-02",
    "operating_cost": 1.0, "operating_cost_ratio": None})
print(f"  HTTP {st}  {r.get('detail')}")

print("\n== 6. 负数校验（应 400）==")
st, r = call(tok, "POST", "/operating-cost", {
    "scheme_code": "GLOBAL", "period_month": "2026-03",
    "operating_cost": -100.0, "operating_cost_ratio": None})
print(f"  HTTP {st}  {r.get('detail')}")

print("\n== 7. 非法月份（应 400）==")
st, r = call(tok, "POST", "/operating-cost", {
    "scheme_code": "GLOBAL", "period_month": "2026/13",
    "operating_cost": 1.0, "operating_cost_ratio": None})
print(f"  HTTP {st}  {r.get('detail')}")

print("\n== 8. 更新 2026-02 ==")
st, r = call(tok, "PUT", "/operating-cost/GLOBAL_202602",
             {"operating_cost": 11000000000.0, "operating_cost_ratio": 0.019,
              "remark": "API 验证：已更新"})
print(f"  HTTP {st}  {r}")

print("\n== 9. 回读 ==")
st, r = call(tok, "GET", "/operating-cost")
for it in r.get("items", []):
    print(f"    {it['id']} | {it['period_month']} | {it['operating_cost']:,.2f} | "
          f"ratio={it['operating_cost_ratio']} | {it['remark']}")
print(f"  汇总: {r.get('summary')}")

print("\n== 10. 删除 2026-02 ==")
st, r = call(tok, "DELETE", "/operating-cost/GLOBAL_202602")
print(f"  HTTP {st}  {r}")
st, r = call(tok, "GET", "/operating-cost")
print(f"  删除后剩余 {len(r.get('items', []))} 条: "
      f"{[i['id'] for i in r.get('items', [])]}")

print("\n== 11. 软删后可再录同月 ==")
st, r = call(tok, "POST", "/operating-cost", {
    "scheme_code": "GLOBAL", "period_month": "2026-02",
    "operating_cost": 10733000000.0, "operating_cost_ratio": 0.018,
    "remark": "重建验证"})
print(f"  HTTP {st}  {r}")
st, r = call(tok, "DELETE", "/operating-cost/GLOBAL_202602")
print(f"  清理: HTTP {st}")

print("\n✓ API 全链路验证完成")
