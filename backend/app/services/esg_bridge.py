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
import logging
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

logger = logging.getLogger(__name__)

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
# 中债曲线已落库（prcp_esg_curve_point, source='CNYBOND', curve_type='SPOT'），
# 不再依赖 citideepalm 仓库里的 CSV 文件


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
        # 从库里取中债点值（prcp_esg_curve_point，SPOT 口径），
        # 不再直接读 citideepalm 仓库的 CSV —— 文件已落库为表
        rows = db.execute(text("""
            SELECT curve_date, tenor_months, spot_percent
            FROM prcp_esg_curve_point
            WHERE source='CNYBOND' AND curve_type='SPOT' AND is_deleted=0
              AND curve_date BETWEEN :d1 AND :d2
            ORDER BY curve_date, tenor_months
        """), {"d1": start_date, "d2": end_date}).fetchall()
        if len(rows) < 30:
            raise ValueError(
                f"中债曲线数据不足（{len(rows)} 行）：{start_date} ~ {end_date}。"
                f"请先执行 scripts/import_cn_curve.py 导入")
        import pandas as pd
        df = pd.DataFrame(rows, columns=["date", "tenor_months", "spot_percent"])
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
    # ── PCA 因子（esg.policy_pca）：components_ / mean_ / 解释方差 ──
    "esg = pack.get(\"esg\", {}) if isinstance(pack, dict) else {}\n"
    "pca = esg.get(\"policy_pca\") if isinstance(esg, dict) else None\n"
    "if pca is not None:\n"
    "    comp = np.asarray(pca[\"components_\"], dtype=\"float64\")\n"
    "    mean = np.asarray(pca[\"mean_\"], dtype=\"float64\").ravel()\n"
    "    evr = np.asarray(pca.get(\"_explained_variance_ratio_\",\n"
    "                          pca.get(\"_explained_variance_ratio\", [])),\n"
    "                      dtype=\"float64\").ravel()\n"
    "    out[\"pca\"] = {\"components\": comp.round(10).tolist(),\n"
    "                   \"mean\": mean.round(10).tolist(),\n"
    "                   \"explained_variance_ratio\": evr.round(10).tolist(),\n"
    "                   \"n_factors\": int(comp.shape[0]),\n"
    "                   \"n_tenors\": int(comp.shape[1])}\n"
    # ── 策略因子时间序列 esg.factors [scenario, month, 3]（抽样存前若干情景）──
    "fac = esg.get(\"factors\") if isinstance(esg, dict) else None\n"
    "if fac is not None:\n"
    "    f = np.asarray(fac, dtype=\"float64\")\n"
    "    out[\"factor_shape\"] = list(f.shape)\n"
    "    out[\"factor_stats\"] = {\"min\": float(f.min()), \"max\": float(f.max()),\n"
    "                           \"mean\": float(f.mean()), \"std\": float(f.std())}\n"
    "print(json.dumps(out))\n"
)


# PCA 主成分命名（金融惯例：水平/斜率/曲率；实际符号由 PCA 决定）
PCA_FACTOR_LABELS = ("level 水平", "slope 斜率", "curvature 曲率")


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
    package_id = int(r.lastrowid)
    db.commit()

    # PCA 因子落库（失败不阻断主流程）
    try:
        n_pca = save_pca_factors(db, package_id, info.get("pca") or {})
        params["_pca_rows"] = n_pca
    except Exception as exc:  # noqa: BLE001
        logger.warning("PCA 因子落库失败（不影响桥接包）: %s", exc)

    # 后台预热情景解析缓存（让「结果分析」首屏不用等 10~20 秒）
    try:
        _warm_scenario_cache(pt_path)
    except Exception as exc:  # noqa: BLE001
        logger.warning("情景缓存预热启动失败: %s", exc)

    return package_id


def save_pca_factors(db: Session, package_id: int, pca: Dict) -> int:
    """把 market.pt 的 PCA 数据写入 prcp_esg_bridge_pca

    pca 结构：{components: [[...]] (n_factors × n_tenors),
               mean: [...] (n_tenors),
               explained_variance_ratio: [...] (n_factors)}
    """
    comps = pca.get("components") or []
    mean = pca.get("mean") or []
    evr = pca.get("explained_variance_ratio") or []
    if not comps or not mean:
        return 0

    rows = []
    for fi, comp in enumerate(comps, start=1):
        label = PCA_FACTOR_LABELS[fi - 1] if fi <= len(PCA_FACTOR_LABELS) else f"factor {fi}"
        ratio = evr[fi - 1] if fi - 1 < len(evr) else None
        for ti, loading in enumerate(comp):
            rows.append({
                "package_id": package_id, "factor_index": fi, "factor_label": label,
                "tenor_months": ti + 1,
                "loading": float(loading),
                "mean_rate": float(mean[ti]) if ti < len(mean) else None,
                "explained_variance_ratio": float(ratio) if ratio is not None else None,
            })
    if not rows:
        return 0
    db.execute(text("""
        INSERT INTO prcp_esg_bridge_pca
        (package_id, factor_index, factor_label, tenor_months, loading, mean_rate,
         explained_variance_ratio)
        VALUES (:package_id, :factor_index, :factor_label, :tenor_months, :loading, :mean_rate,
                :explained_variance_ratio)
    """), rows)
    db.commit()
    return len(rows)


def load_pca_factors(db: Session, package_id: int) -> Dict:
    """读取 PCA 因子 → {factors:[{index,label,ratio,loadings:[...]}], mean_curve:[...]}"""
    rows = db.execute(text("""
        SELECT factor_index, factor_label, tenor_months, loading, mean_rate,
               explained_variance_ratio
        FROM prcp_esg_bridge_pca
        WHERE package_id=:p
        ORDER BY factor_index, tenor_months
    """), {"p": package_id}).fetchall()
    if not rows:
        return {"factors": [], "mean_curve": [], "tenors": []}

    by_factor: Dict[int, Dict] = {}
    mean_map: Dict[int, float] = {}
    for r in rows:
        fi = int(r[0])
        item = by_factor.setdefault(fi, {
            "index": fi, "label": r[1], "ratio": float(r[5]) if r[5] is not None else None,
            "loadings": [],
        })
        item["loadings"].append(float(r[3]) if r[3] is not None else 0.0)
        if r[4] is not None:
            mean_map[int(r[2])] = float(r[4])

    tenors = sorted(mean_map.keys())
    return {
        "factors": [by_factor[k] for k in sorted(by_factor)],
        "mean_curve": [mean_map[t] for t in tenors],
        "tenors": tenors,
    }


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
                      config: Optional[Path] = None,
                      db: Optional[Session] = None) -> Dict:
    """调 citideepalm 推理入口；返回 {cmd, output_dir, duration_ms}

    前置：需要 checkpoint（bmd_policy.pt / mm_policy.pt）

    T0 与账户配置来源：**默认从数据库导出**
      prcp_data_basic（T0 扩展列）        → T0 工作簿 xlsx
      prcp_esg_account_config / _decision_bucket → accounts.json
      导出物落在 WORK/engine_inputs/ 下，推理时用 --t0 / --config 指定，
      使推理链不再直接依赖 citideepalm 仓库里的数据文件。
      若显式传入 t0_dir / config 则优先用传入值。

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

    # ── T0 与配置：默认从库导出 ──
    inputs_info = None
    if db is not None and not (t0_dir and config):
        from app.services import esg_t0_export
        eng_dir = WORK / "engine_inputs"
        try:
            inputs_info = esg_t0_export.export_engine_inputs(db, eng_dir)
            t0_dir = Path(inputs_info["t0"]["path"])
            config = Path(inputs_info["config"]["path"])
        except Exception as exc:  # noqa: BLE001
            logger.warning("从库导出引擎输入失败，回退到 citideepalm 默认文件: %s", exc)
            t0_dir, config = None, None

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
    return {"cmd": " ".join(cmd), "output_dir": out_dir, "duration_ms": dur,
            "engine_inputs": inputs_info}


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


# ============================================================
# ⑥ 情景分析：利率曲线族 / 分位数带 / 期限结构 / 因子时间序列
# ============================================================
# market.pt 的 yields 是 [50 情景 × 37 期 × 360 期限]（float32 ≈ 2.6MB），
# 全量返回前端太大 → 实时解析 + 按需裁剪 + 进程内缓存。
#
# 曲线条数控制：前端传 curve_limit（5/10/20/50），
# 服务端只取前 N 个情景计算曲线族（其余仅参与分位数统计）。
_SCENARIO_CACHE: Dict[str, Dict] = {}

# 常用期限展示点（月）：1M 3M 6M 1Y 2Y 3Y 5Y 7Y 10Y 15Y 20Y 30Y
KEY_TENORS = (1, 3, 6, 12, 24, 36, 60, 84, 120, 180, 240, 360)


def _load_scenarios_cached(pt_path: Path) -> Dict:
    """解析 market.pt 的 yields + esg.factors，带进程内缓存（按 mtime 失效）"""
    key = str(pt_path)
    try:
        mtime = pt_path.stat().st_mtime
    except OSError:
        mtime = 0
    cached = _SCENARIO_CACHE.get(key)
    if cached and cached["mtime"] == mtime:
        return cached

    script = (
        "import json, sys\n"
        "import numpy as np\n"
        "import torch\n"
        "pack = torch.load(sys.argv[1], map_location=\"cpu\", weights_only=False)\n"
        "y = pack[\"yields\"].numpy()\n"
        "esg = pack.get(\"esg\", {}) or {}\n"
        "f = esg.get(\"factors\")\n"
        "out = {\"yields\": y.astype(\"float32\").tolist()}\n"
        "if f is not None:\n"
        "    out[\"factors\"] = np.asarray(f, dtype=\"float32\").tolist()\n"
        "print(json.dumps(out))\n"
    )
    proc = subprocess.run([PY, "-c", script, str(pt_path)],
                          capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        raise RuntimeError(f"market.pt 情景解析失败: {proc.stderr[-400:]}")
    raw = json.loads(proc.stdout.strip().splitlines()[-1])

    data = {
        "mtime": mtime,
        "yields": np.asarray(raw["yields"], dtype="float64"),   # [S, T, M]
        "factors": (np.asarray(raw["factors"], dtype="float64")
                    if raw.get("factors") is not None else None),
    }
    _SCENARIO_CACHE[key] = data
    return data


def _warm_scenario_cache(pt_path: Path) -> None:
    """后台预热 market.pt 解析缓存

    market.pt 解析（torch.load + numpy 换算）约 10~20 秒，若等用户点开
    「结果分析」才解析，首屏会长时间转圈。这里在生成包后就后台解析好。
    """
    import threading

    def _run():
        try:
            _load_scenarios_cached(pt_path)
        except Exception as exc:  # noqa: BLE001
            logger.warning("情景缓存预热失败: %s", exc)

    threading.Thread(target=_run, daemon=True).start()


def warm_all_scenario_caches() -> None:
    """后台预热所有成功情景包的 market.pt 解析缓存（服务启动时调用）"""
    import threading

    def _run():
        try:
            from app.database import SessionLocal
            from sqlalchemy import text as _t
            with SessionLocal() as s:
                rows = s.execute(_t(
                    "SELECT market_pt_path FROM prcp_esg_bridge_package "
                    "WHERE status='SUCCESS'")).fetchall()
            for (p,) in rows:
                try:
                    _load_scenarios_cached(Path(p))
                    logger.info("情景缓存预热完成: %s", p)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("情景缓存预热失败 %s: %s", p, exc)
        except Exception as exc:  # noqa: BLE001
            logger.warning("批量预热失败: %s", exc)

    threading.Thread(target=_run, daemon=True).start()


def analyze_scenarios(pt_path: Path, curve_limit: int = 10,
                      month: int = 0, scenario: int = 0,
                      tenors: Optional[List[int]] = None,
                      quantile_tenors: Optional[List[int]] = None) -> Dict:
    """利率情景图形化分析

    返回：
      curve_family : 指定 month 的前 curve_limit 条情景曲线（横轴期限）
      quantile_band: 指定期限在各月份上的 P10/P50/P90（横轴月份）
      term_structure: 指定 scenario 在若干代表月份的整条曲线（横轴期限）
      factor_series: 指定 scenario 的 3 因子时间序列（横轴月份）
    """
    data = _load_scenarios_cached(pt_path)
    yields = data["yields"]          # [S, T, M]
    factors = data["factors"]        # [S, T, 3] 或 None
    n_sc, n_t, n_ten = yields.shape

    month = max(0, min(int(month), n_t - 1))
    scenario = max(0, min(int(scenario), n_sc - 1))
    curve_limit = max(1, min(int(curve_limit), n_sc))

    # ── 曲线族：指定月份的 N 条情景曲线 ──
    slice_month = yields[:, month, :]                     # [S, M]
    fam_idx = list(range(min(curve_limit, n_sc)))
    curve_family = {
        "month": month,
        "scenario_ids": fam_idx,
        "tenors": list(range(1, n_ten + 1)),
        "curves": [[round(float(v), 6) for v in slice_month[i]] for i in fam_idx],
    }

    # ── 分位数带：选定期限在各月份上的 P10/P50/P90 ──
    qt = quantile_tenors or [t for t in KEY_TENORS if t <= n_ten]
    qt = [int(t) for t in qt if 1 <= int(t) <= n_ten]
    band = {"months": list(range(n_t)), "series": {}}
    for t in qt:
        idx = t - 1
        col = yields[:, :, idx]                            # [S, T]
        band["series"][str(t)] = {
            "p10": [round(float(v), 6) for v in np.percentile(col, 10, axis=0)],
            "p50": [round(float(v), 6) for v in np.percentile(col, 50, axis=0)],
            "p90": [round(float(v), 6) for v in np.percentile(col, 90, axis=0)],
        }

    # ── 期限结构：指定情景在代表月份的曲线 ──
    ts_months = sorted({0, min(6, n_t - 1), min(12, n_t - 1),
                        min(24, n_t - 1), n_t - 1})
    term_structure = {
        "scenario": scenario,
        "months": ts_months,
        "tenors": list(range(1, n_ten + 1)),
        "curves": {str(m): [round(float(v), 6) for v in yields[scenario, m, :]]
                   for m in ts_months},
    }

    # ── 因子时间序列：指定情景的 3 因子 ──
    factor_series = None
    if factors is not None and factors.ndim == 3:
        f = factors[scenario]                               # [T, K]
        factor_series = {
            "scenario": scenario,
            "months": list(range(f.shape[0])),
            "names": [f"F{i+1}" for i in range(f.shape[1])],
            "values": [[round(float(v), 8) for v in f[:, k]] for k in range(f.shape[1])],
        }

    return {
        "n_scenarios": n_sc, "n_months": n_t, "n_tenors": n_ten,
        "month": month, "scenario": scenario, "curve_limit": curve_limit,
        "curve_family": curve_family,
        "quantile_band": band,
        "term_structure": term_structure,
        "factor_series": factor_series,
    }
