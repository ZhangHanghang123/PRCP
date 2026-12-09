#!/usr/bin/env python3
"""验证：从库导出的 T0 + 配置能被 citideepalm 引擎正确识别并读出"""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/almd/prcp/backend")
from app.database import engine
from sqlalchemy import text
from app.services import esg_t0_export

OUT = Path("/var/lib/prcp/esg_bridge/engine_inputs")

with engine.begin() as conn:
    info = esg_t0_export.export_engine_inputs(conn, OUT)
    print("=== 导出结果 ===")
    print(json.dumps(info, ensure_ascii=False, indent=2))

# 引擎侧读取验证（用 citideepalm 的真实代码路径）
sys.path.insert(0, "/opt/citideepalm/engine/src")
from prcp_alm.workbook_layout import read_layout
from prcp_alm.accounts import load_accounts  # noqa

cfg_path = Path(info["config"]["path"])
cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
codes = [a["account_code"] for a in cfg["accounts"]]
print(f"\n=== 引擎读取导出的 T0 ===")
print(f"配置账户 {len(codes)} 个, CASH 由引擎补入")
layout = read_layout(Path(info["t0"]["path"]), codes)
accts = layout["accounts"]
print(f"as_of_date = {layout['as_of_date']}")
print(f"cash = {layout['cash']:,.2f}")
print(f"账户数 = {len(accts)}")
tot_bal = sum(a["balance"] for a in accts)
print(f"余额合计 = {tot_bal:,.2f}")
for a in accts[:4]:
    print(f"  {a['account_code']} {a['name'][:16]:<18} side={a['side']} "
          f"bal={a['balance']:>18,.2f} rate={a.get('weighted_rate_t0')} "
          f"orig65={len(a['original_principal'])} rem65={len(a['remaining_principal'])} "
          f"rates65={len(a.get('t0_rates_65') or [])}")
n_rate = len([a for a in accts if a.get("t0_rates_65")])
print(f"带 65 期限利率的账户: {n_rate} / {len(accts)}")

# 与源文件对照（同一 accounts.json + 源 xlsx）
src = Path("/opt/citideepalm/repo/engine/data/t0/t0_correct_restored_checked.xlsx")
if src.exists():
    print(f"\n=== 与源文件对照（同一 accounts.json）===")
    src_layout = read_layout(src, codes)
    print(f"源: as_of={src_layout['as_of_date']} cash={src_layout['cash']:,.2f} "
          f"账户={len(src_layout['accounts'])} 余额合计={sum(a['balance'] for a in src_layout['accounts']):,.2f}")
    by_code_src = {a["account_code"]: a for a in src_layout["accounts"]}
    diffs = []
    for a in accts:
        s = by_code_src.get(a["account_code"])
        if not s:
            diffs.append((a["account_code"], "源缺失"))
            continue
        if abs(a["balance"] - s["balance"]) > 1e-6:
            diffs.append((a["account_code"], f"bal {a['balance']} vs {s['balance']}"))
        ao, so = a.get("original_principal") or [], s.get("original_principal") or []
        if len(ao) != len(so):
            diffs.append((a["account_code"], f"orig 长度 {len(ao)} vs {len(so)}"))
        else:
            for i, (x, y) in enumerate(zip(ao, so)):
                if abs(float(x) - float(y)) > 1e-6:
                    diffs.append((a["account_code"], f"orig[{i}] {x} vs {y}"))
                    break
        ar, sr = a.get("t0_rates_65") or [], s.get("t0_rates_65") or []
        if len(ar) != len(sr):
            diffs.append((a["account_code"], f"rates 长度 {len(ar)} vs {len(sr)}"))
        else:
            for i, (x, y) in enumerate(zip(ar, sr)):
                if abs(float(x) - float(y)) > 1e-9:
                    diffs.append((a["account_code"], f"rates[{i}] {x} vs {y}"))
                    break
    print(f"逐账户比对差异: {len(diffs)} 项")
    for c, m in diffs[:8]:
        print(f"  ✗ {c}: {m}")
    if not diffs:
        print("  ✓ 导出与源文件完全等价")
