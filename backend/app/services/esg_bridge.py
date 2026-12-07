"""PRCP ↔ citideepalm ESG 桥接服务

职责（不改 citideepalm 任何代码，全部通过 CLI 子进程 + 文件介质）：
    ① 导出   prcp_esg_curve_point（Svensson 参数）→ citideepalm 16 期限历史 CSV
    ② 生成   subprocess 跑 esg/scripts/generate_prcp_training_scenarios.py → market .pt
    ③ 落库   torch.load 解析 .pt → prcp_esg_bridge_package（元数据 + 抽检统计）
    ④ 推理   subprocess 跑 inference/run_bmd.py / run_neural.py（需要 T0 工作簿 + checkpoint）
    ⑤ 解析   读输出 CSV（post.csv / final_balance_sheet.csv）→ prcp_esg_bridge_month / _final

环境约定（服务器）：
    CITIDEEDPALM_REPO   /opt/citideepalm/repo      citideepalm 代码
    CITIDEEPALM_PY      /opt/citideepalm/venv/bin/python  独立 venv（torch 等）
    PRCP_BRIDGE_DIR     /var/lib/prcp/esg_bridge   工作目录（CSV / .pt / 推理输出）
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
from sqlalchemy import text
from sqlalchemy.orm import Session

# ── 环境常量（与服务器部署一致，可用环境变量覆盖）──
REPO = Path(os.environ.get("CITIDEEPALM_REPO", "/opt/citideepalm/repo"))
PY = os.environ.get("CITIDEEPALM_PY", "/opt/citideepalm/venv/bin/python")
WORK = Path(os.environ.get("PRCP_BRIDGE_DIR", "/var/lib/prcp/esg_bridge"))

# citideepalm 的 16 个报价期限（月）—— 与 prcp_esg.QUOTE_TENORS_MONTHS 一致
QUOTE_TENORS = (1, 2, 3, 6, 9, 12, 24, 36, 60, 84, 120, 180, 240, 360, 480, 600)

# .pt metadata 硬校验项（citideepalm inference/common.py 的要求）
REQUIRED_META = {"currency": "CNY", "units": "annual_decimal_yield"}


# ============================================================
# ① 导出：Svensson → 16 期限 CSV（或 CNYBOND 直读中债 CSV）
# ============================================================
# citideepalm 仓库自带的中债国债即期曲线 CSV（真实 CNY 数据）
CNYBOND_CSV = REPO / "esg/data/CNY/chinabond_spot_20000101_20251231.csv"


def export_history_csv(db: Session, source: str = "ECB",
                       start_date: str = "2015-01-01", end_date: str = "2030-12-31",
                       out_csv: Optional[Path] = None) -> Path:
    """导出 citideepalm 16 期限历史 CSV

    CSV 契约（prcp_esg.curves.load_history）：
        columns: date, tenor_months, spot_percent  （百分比，不除 100）
        期限必须覆盖 1..600（load_history 拒绝外推）

    source=CNYBOND：直接按日期区间裁剪 citideepalm 仓库自带的中债 CSV（真实数据），
    其余 source：把 PRCP 曲线库里的 Svensson 参数还原成 16 期限 CSV。
    """
    WORK.mkdir(parents=True, exist_ok=True)
    out = out_csv or (WORK / f"cny_history_{uuid.uuid4().hex[:8]}.csv")

    if source == "CNYBOND":
        import pandas as pd
        if not CNYBOND_CSV.exists():
            raise FileNotFoundError(
                f"中债曲线 CSV 不存在：{CNYBOND_CSV}（需先放入 citideepalm 仓库）")
        df = pd.read_csv(CNYBOND_CSV, parse_dates=["date"])
        df = df[(df["date"] >= start_date) & (df["date"] <= end_date)]
        if len(df) < 30:
            raise ValueError(
                f"中债曲线区间数据不足（{len(df)} 行）：{start_date} ~ {end_date}")
        df = df.sort_values(["date", "tenor_months"]).reset_index(drop=True)
        df.to_csv(out, index=False)
        return out

    rows = db.execute(text("""
        SELECT curve_date, theta0, theta1, theta2, theta3, lambda1, lambda2
        FROM prcp_esg_curve_point
        WHERE source=:s AND is_deleted=0
          AND curve_date BETWEEN :d1 AND :d2
        ORDER BY curve_date
    """), {"s": source, "d1": start_date, "d2": end_date}).fetchall()

    if len(rows) < 3:
        raise ValueError(
            f"曲线历史不足（{len(rows)} 个日期，需 ≥3 才能 PCA 标定）；"
            f"source={source} 请先在曲线管理页灌入数据"
        )

    import pandas as pd
    records = []
    for r in rows:
        pct = _svensson_pct(r[1], r[2], r[3], r[4], r[5], r[6], QUOTE_TENORS)
        for t, v in zip(QUOTE_TENORS, pct):
            records.append({"date": r[0], "tenor_months": int(t), "spot_percent": float(v)})
    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["date", "tenor_months"]).reset_index(drop=True)

    df.to_csv(out, index=False)
    return out


def _svensson_pct(theta0, theta1, theta2, theta3, lambda1, lambda2,
                  tenors) -> np.ndarray:
    """Svensson 6 参数 → 指定期限利率（百分比）。与 services/esg/svensson.py 同公式"""
    T = np.asarray(tenors, dtype=float) / 12.0
    l1 = float(max(lambda1 or 1e-9, 1e-9))
    l2 = float(max(lambda2 or 1e-9, 1e-9))
    x1 = np.where(T > 1e-12, T / l1, 1e-12)
    x2 = np.where(T > 1e-12, T / l2, 1e-12)
    e1, e2 = np.exp(-x1), np.exp(-x2)
    H1 = np.where(x1 > 1e-12, (1 - e1) / x1, 1.0)
    H2 = np.where(x2 > 1e-12, (1 - e2) / x2, 1.0)
    return (float(theta0) + float(theta1) * H1
            + float(theta2) * (H1 - e1) + float(theta3) * (H2 - e2))


# ============================================================
# ② 生成：subprocess 调 citideepalm generate 脚本
# ============================================================
def run_cda_generate(csv_path: Path, scenario_count: int = 50, seed: int = 42,
                     horizon_months: int = 24, initial_date: Optional[str] = None,
                     out_dir: Optional[Path] = None, timeout: int = 600) -> Dict:
    """调 citideepalm 生成 market .pt；返回 {cmd, pt_path, manifest, duration_ms}"""
    out_dir = out_dir or (WORK / f"gen_{uuid.uuid4().hex[:8]}")
    out_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        PY, str(REPO / "esg/scripts/generate_prcp_training_scenarios.py"),
        "--market-history", str(csv_path),
        "--scenario-count", str(scenario_count),
        "--seed", str(seed),
        "--output", str(out_dir),
    ]
    if initial_date:
        cmd += ["--initial-date", initial_date]
    # horizon 来自 config，若非默认值需写临时 config —— 当前用默认 24（与 config 一致）

    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                          cwd=str(REPO / "esg"))
    dur = int((time.time() - t0) * 1000)
    if proc.returncode != 0:
        raise RuntimeError(f"citideepalm 生成失败: {proc.stderr[-800:] or proc.stdout[-800:]}")

    manifest_path = out_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    pt_path = Path(manifest.get("scenario_file", ""))
    if not pt_path.exists():
        # 兜底找 hjm_*.pt
        pts = list(out_dir.glob("hjm_*.pt"))
        if not pts:
            raise RuntimeError(f"未找到 market .pt 输出：{out_dir}")
        pt_path = pts[0]
    return {"cmd": " ".join(cmd), "pt_path": pt_path, "manifest": manifest,
            "duration_ms": dur, "output_dir": out_dir, "stdout_tail": proc.stdout[-500:]}


# ============================================================
# ③ 落库：解析 .pt → prcp_esg_bridge_package
# ============================================================
# .pt 解析子脚本：用 citideepalm venv 跑（PRCP venv 无 torch），输出 JSON
_PT_PROBE_SCRIPT = (
    "import json, sys\n"
    "import numpy as np\n"
    "import torch\n"
    "pack = torch.load(sys.argv[1], map_location=\"cpu\", weights_only=False)\n"
    "metadata = pack.get(\"metadata\", {}) if isinstance(pack, dict) else {}\n"
    "yields = pack.get(\"yields\") if isinstance(pack, dict) else pack\n"
    "if not isinstance(yields, torch.Tensor) or yields.ndim != 3:\n"
    "    print(json.dumps({\"error\": \"yields must be 3d tensor\"}))\n"
    "    sys.exit(1)\n"
    "arr = yields.numpy()\n"
    "n_sc, n_t, n_m = arr.shape\n"
    "final = arr[:, -1, :]\n"
    "i1, i30 = min(1, n_m - 1), min(360, n_m) - 1\n"
    "jsonable = {k: v for k, v in metadata.items()\n"
    "            if isinstance(v, (str, int, float, bool, list, type(None)))}\n"
    "import os\n"
    "out = {\"shape\": list(arr.shape), \"metadata\": jsonable,\n"
    "       \"y1m_mean\": float(final[:, i1].mean()),\n"
    "       \"y30y_mean\": float(final[:, i30].mean()),\n"
    "       \"y1m_p10\": float(np.percentile(final[:, i1], 10)),\n"
    "       \"y1m_p50\": float(np.percentile(final[:, i1], 50)),\n"
    "       \"y1m_p90\": float(np.percentile(final[:, i1], 90)),\n"
    "       \"file_bytes\": os.path.getsize(sys.argv[1])}\n"
    "print(json.dumps(out))\n"
)


def _probe_pt(pt_path: Path) -> Dict:
    """用 citideepalm venv 解析 .pt → dict（PRCP venv 不需要 torch）"""
    proc = subprocess.run([PY, "-c", _PT_PROBE_SCRIPT, str(pt_path)],
                          capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        raise RuntimeError(f".pt 解析失败: {proc.stderr[-500:]}")
    out = json.loads(proc.stdout.strip().splitlines()[-1])
    if "error" in out:
        raise ValueError(out["error"])
    return out


def import_market_pt(db: Session, pt_path: Path, scheme_id: Optional[int],
                     meta: Dict, duration_ms: int, csv_path: Path,
                     created_by: int = 1) -> int:
    """解析 market .pt（借 citideepalm venv 执行 torch.load），写入桥接包表"""
    info = _probe_pt(pt_path)
    metadata = info.get("metadata", {})

    # ★ 硬校验（与 citideepalm inference/common.py 同口径）
    for k, want in REQUIRED_META.items():
        got = metadata.get(k)
        if got != want:
            raise ValueError(f"market .pt metadata 校验失败：{k}={got!r}（要求 {want!r}）")

    shape = info["shape"]
    n_sc, n_t, n_m = shape

    pkg_code = f"BRG_{uuid.uuid4().hex[:12]}"
    params = {
        "package_code": pkg_code, "scheme_id": scheme_id,
        "source_csv_path": str(csv_path), "market_pt_path": str(pt_path),
        "generator": metadata.get("generator"),
        "currency": metadata.get("currency", "CNY"),
        "units": metadata.get("units"),
        "horizon_months": metadata.get("horizon_months", n_t - 1),
        "n_scenarios": metadata.get("scenarios", n_sc),
        "n_factors": metadata.get("factors"),
        "seed": metadata.get("seed"),
        "tenor_count": n_m,
        "paths_shape_json": json.dumps(shape),
        "metadata_json": json.dumps(metadata, ensure_ascii=False),
        "y1m_mean": info.get("y1m_mean"),
        "y30y_mean": info.get("y30y_mean"),
        "y1m_p10": info.get("y1m_p10"),
        "y1m_p50": info.get("y1m_p50"),
        "y1m_p90": info.get("y1m_p90"),
        "file_bytes": info.get("file_bytes"),
        "status": "SUCCESS", "duration_ms": duration_ms, "created_by": created_by,
    }
    r = db.execute(text("""
        INSERT INTO prcp_esg_bridge_package
        (package_code, scheme_id, source_csv_path, market_pt_path, generator, currency, units,
         horizon_months, n_scenarios, n_factors, seed, tenor_count, paths_shape_json,
         metadata_json, y1m_mean, y30y_mean, y1m_p10, y1m_p50, y1m_p90, file_bytes,
         status, duration_ms, created_by)
        VALUES (:package_code, :scheme_id, :source_csv_path, :market_pt_path, :generator, :currency, :units,
                :horizon_months, :n_scenarios, :n_factors, :seed, :tenor_count, :paths_shape_json,
                :metadata_json, :y1m_mean, :y30y_mean, :y1m_p10, :y1m_p50, :y1m_p90, :file_bytes,
                :status, :duration_ms, :created_by)
    """), params)
    db.commit()
    return int(r.lastrowid)


# ============================================================
# ⑤ 解析：推理输出 CSV → prcp_esg_bridge_month / _final
# ============================================================
def import_inference_output(db: Session, result_id: int, output_dir: Path) -> Dict:
    """解析 citideepalm 推理输出目录，写月度明细与期末摘要；返回统计

    实际 CSV 契约（inference/common.py write_month / final_balance_sheet）：
      months/month_NNN/post.csv:
        month, account_code, balance, p_i, principal_01..65, interest_01..65
        （账户含 35 末级 + cash + 权益 S030000000000，共 37 行/月）
      final_balance_sheet.csv（长格式）:
        scenario_index, month, account_code, field, bucket_index, value_CNY
        （__balance_sheet__ 行存 cash/assets/liabilities/equity 汇总；
         账户行 field=balance/… 带 bucket 展开行）
    """
    import pandas as pd
    months_dir = output_dir / "months"
    if not months_dir.exists():
        raise ValueError(f"推理输出缺 months/ 目录：{output_dir}")

    n_month_rows = 0
    for m_dir in sorted(months_dir.glob("month_*")):
        month_no = int(m_dir.name.replace("month_", ""))
        post_csv = m_dir / "post.csv"
        if not post_csv.exists():
            continue
        df = pd.read_csv(post_csv)
        int_cols = [c for c in df.columns if c.startswith("interest_")]
        rows = []
        for _, r in df.iterrows():
            bal = _num(r.get("balance"))
            p01 = _num(r.get("principal_01"))
            p65 = _num(r.get("principal_65"))
            interest = None
            if int_cols:
                interest = sum(_num(r.get(c)) or 0.0 for c in int_cols)
            rows.append({
                "result_id": result_id, "month_no": month_no,
                "account_code": str(r.get("account_code") or "?"),
                "account_id": None,
                "balance": bal, "principal_p01": p01, "principal_p65": p65,
                "interest_m": interest,
            })
        if rows:
            db.execute(text("""
                INSERT INTO prcp_esg_bridge_month
                (result_id, month_no, account_code, account_id, balance,
                 principal_p01, principal_p65, interest_m)
                VALUES (:result_id, :month_no, :account_code, :account_id, :balance,
                        :principal_p01, :principal_p65, :interest_m)
            """), rows)
            n_month_rows += len(rows)

    # 期末摘要（长格式 → 账户级汇总 + 资产负债表汇总行）
    n_final_rows = 0
    fbs = output_dir / "final_balance_sheet.csv"
    if fbs.exists():
        df = pd.read_csv(fbs)
        # 1) 资产负债表汇总（field 以 _CNY 结尾且 account_code=__balance_sheet__）
        summary_fields = ("cash", "assets", "liabilities", "equity",
                          "assets_p_i", "liabilities_p_i", "equity_p_i")
        for field in summary_fields:
            row = df[(df["account_code"] == "__balance_sheet__") &
                     (df["field"] == field + "_CNY")]
            if len(row):
                db.execute(text("""
                    INSERT INTO prcp_esg_bridge_final
                    (result_id, account_code, balance, principal_total, interest_total)
                    VALUES (:rid, :code, :bal, NULL, NULL)
                """), {"rid": result_id, "code": f"__{field}__",
                       "bal": _num(row.iloc[0]["value_CNY"])})
                n_final_rows += 1
        # 2) 账户级余额（field=balance / balance_CNY）
        acct = df[(df["account_code"] != "__balance_sheet__")]
        for code, grp in acct.groupby("account_code"):
            bal_rows = grp[grp["field"].isin(("balance", "balance_CNY"))]
            balance = _num(bal_rows.iloc[0]["value_CNY"]) if len(bal_rows) else None
            principal_total = None
            prin_rows = grp[grp["field"].isin(
                ("remaining_principal_65", "principal", "principal_CNY",
                 "remaining_principal_360", "remaining_principal_360_CNY"))]
            if len(prin_rows):
                principal_total = _num(prin_rows.iloc[0]["value_CNY"])
            interest_total = None
            int_rows = grp[grp["field"].isin(
                ("remaining_interest_65", "remaining_interest_360",
                 "remaining_interest_360_CNY", "p_i", "p_i_CNY"))]
            if len(int_rows):
                interest_total = _num(int_rows.iloc[0]["value_CNY"])
            db.execute(text("""
                INSERT INTO prcp_esg_bridge_final
                (result_id, account_code, balance, principal_total, interest_total)
                VALUES (:rid, :code, :bal, :prin, :intr)
            """), {"rid": result_id, "code": str(code), "bal": balance,
                   "prin": principal_total, "intr": interest_total})
            n_final_rows += 1

    db.commit()
    return {"month_rows": n_month_rows, "final_rows": n_final_rows}


def _num(v):
    try:
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return None
        return float(v)
    except Exception:
        return None


# ============================================================
# ④ 推理：subprocess 调 inference/run_bmd.py / run_neural.py
# ============================================================
def run_cda_inference(pt_path: Path, mode: str = "bmd",
                      checkpoint: Optional[Path] = None, scenario_index: int = 0,
                      out_dir: Optional[Path] = None, timeout: int = 1800,
                      t0_dir: Optional[Path] = None,
                      config: Optional[Path] = None) -> Dict:
    """调 citideepalm 推理入口；返回 {cmd, output_dir, duration_ms}

    前置：需要 T0 工作簿（engine/data/t0/ 下 .xlsx）与 checkpoint（bmd_policy.pt / mm_policy.pt）

    实现细节：走 /opt/citideepalm/prcp_infer_wrapper.py（PRCP 桥接专用包装器），
    其在启动时打 torch>=2.6 weights_only 兼容补丁后透传 run_bmd.py / run_neural.py，
    不改 citideepalm 仓库任何文件。
    """
    entry = "run_bmd.py" if mode == "bmd" else "run_neural.py"
    wrapper = Path("/opt/citideepalm/prcp_infer_wrapper.py")
    if wrapper.exists():
        script = wrapper
        argv = [str(script), entry]
    else:
        # 兜底直跑（旧环境无 wrapper 时）
        script = REPO / "inference" / entry
        argv = [str(script)]

    out_dir = out_dir or (WORK / f"inf_{mode}_{uuid.uuid4().hex[:8]}")
    out_dir.mkdir(parents=True, exist_ok=True)

    ckpt = checkpoint or _find_checkpoint(mode)
    if ckpt is None or not Path(ckpt).exists():
        raise FileNotFoundError(
            f"未找到 {mode} 模式 checkpoint（training/runs/*/bmd|mm/*_policy.pt）。"
            f"请先在 citideepalm 侧完成训练，或用 --checkpoint 指定路径"
        )

    cmd = [
        PY, *argv,
        "--market", str(pt_path),
        "--checkpoint", str(ckpt),
        "--output", str(out_dir),
        "--scenario", str(scenario_index),
    ]
    if config:
        cmd += ["--config", str(config)]
    if t0_dir:
        cmd += ["--t0", str(t0_dir)]

    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                          cwd=str(REPO / "inference"))
    dur = int((time.time() - t0) * 1000)
    if proc.returncode != 0:
        raise RuntimeError(f"citideepalm 推理失败: {proc.stderr[-800:] or proc.stdout[-800:]}")
    return {"cmd": " ".join(cmd), "output_dir": out_dir, "duration_ms": dur}


def _find_checkpoint(mode: str) -> Optional[Path]:
    """在 citideepalm 仓库找最近修改的 bmd/mm policy checkpoint"""
    patterns = (["bmd_policy.pt"] if mode == "bmd" else ["mm_policy.pt"])
    candidates = []
    for pat in patterns:
        candidates += list(REPO.glob(f"training/runs/**/{pat}"))
        candidates += list(REPO.glob(f"**/{pat}"))
    candidates = [c for c in candidates if c.is_file()]
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)
