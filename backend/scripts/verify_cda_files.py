#!/usr/bin/env python3
"""citideepalm 服务器端完整校验：CSV → load_history → 生成 → T0 read_layout → EngineSession"""
import sys
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path("/opt/citideepalm/repo")
sys.path.insert(0, str(ROOT / "esg" / "src"))
sys.path.insert(0, str(ROOT / "engine" / "src"))

print("== 1. CSV → load_history 契约校验 ==")
from prcp_esg.curves import load_history
from prcp_esg import QUOTE_TENORS_MONTHS
history, observed = load_history(
    str(ROOT / "esg/data/CNY/chinabond_spot_20000101_20251231.csv"),
    grid_months=600, max_source_tenor_months=600)
print("history 形状:", history.shape)
print("16 期限列匹配:", tuple(map(int, observed.columns)) == tuple(QUOTE_TENORS_MONTHS))
print("日期范围:", history.index.min(), "~", history.index.max())
print("负值:", int((history.values < 0).sum()), "NaN:", bool(history.isna().any().any()))

print("\n== 2. 生成脚本端到端（50 情景）==")
out_dir = Path(tempfile.mkdtemp(prefix="cda_check_"))
r = subprocess.run(
    [sys.executable, str(ROOT / "esg/scripts/generate_prcp_training_scenarios.py"),
     "--scenario-count", "50", "--seed", "20261012", "--output", str(out_dir)],
    capture_output=True, text=True, timeout=300, cwd=str(ROOT / "esg"))
if r.returncode != 0:
    print("✗ 生成失败:", r.stderr[-500:])
    sys.exit(1)
manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
pt = Path(manifest["scenario_file"])
print("生成 OK:", pt.name, f"{pt.stat().st_size/1024:.0f} KB")
print("shape:", manifest["shape"], "factors:", manifest["factor_shape"])
print("calibration:", manifest["calibration_start"], "~", manifest["calibration_end"])
print("initial_date:", manifest["initial_date"])

print("\n== 3. T0 工作簿 → read_layout 契约校验 ==")
import torch  # noqa: F401  引擎需要
from prcp_alm.workbook_layout import read_layout, latest_t0_workbook
cfg = json.loads((ROOT / "engine/config/accounts.json").read_text(encoding="utf-8"))
codes = [row["account_code"] for row in cfg["accounts"]]
t0_auto = latest_t0_workbook(ROOT / "engine/data/t0", codes)
print("自动选中:", t0_auto.name)
layout = read_layout(str(t0_auto), codes)
print("as_of_date:", layout["as_of_date"], "/ 账户:", len(layout["accounts"]),
      "/ cash: {:,.0f}".format(layout["cash"]))

print("\n== 4. EngineSession.from_files 完整装配（推理引擎真实入口）==")
from prcp_engine import EngineSession
session = EngineSession.from_files(
    ROOT / "engine/config/accounts.json", ROOT / "engine/data/t0", pt,
    scenario_index=0, final_balance_sheet_path=None)
print("装配 OK: horizon =", session.horizon,
      "决策账户:", len(session.decision_account_ids),
      "总账户:", len(session.account_rows))
obs = session.observation()
print("初始观测: month =", obs["month"])
session.close()
print("\n✓✓ 全链路校验通过（CSV / 生成 / T0 / EngineSession）")
print("临时目录:", out_dir, "（保留供排查，可删）")
