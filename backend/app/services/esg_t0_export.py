"""ESG 桥接 · 从数据库导出 citideepalm 引擎输入（T0 工作簿 + 账户配置）

背景
  citideepalm 推理引擎的输入原本是两个文件：
    engine/data/t0/*.xlsx          账户册 T0 快照
    engine/config/accounts.json    账户策略与全局参数
  二者已落库（prcp_data_basic 扩展列 / prcp_esg_account_config /
  prcp_esg_decision_bucket），本模块负责从库还原成引擎可读的文件，
  使推理链不再直接依赖文件。

T0 工作簿列契约（engine/src/prcp_alm/workbook_layout.py::_read_initialized_source）
  引擎按固定列位置读取，要求：
    · sheet 至少 215 列，行从第 3 行开始
    · H 列(8) 账户码，须覆盖 accounts.json 的账户码 ∪ {CASH}
    · B 列(2) 数据日期（8 位数字或日期串）
    · J(10) 名称 K(11) 余额 L(12) 加权利率
    · R..CF  (18..84)  原始期限 66 桶本金
    · CF..ES (84..150) 原始期限 66 桶对应利率
    · ET..HG (150..216)剩余期限 66 桶本金
  桶序：1月..60月、10年、15年、20年、25年、30年、其他
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

# ── T0 桶序（与 citideepalm T0 工作簿表头一致，66 个）──
BUCKET_ORDER: List[str] = (
    [f"m{i}" for i in range(1, 61)]
    + ["y10", "y15", "y20", "y25", "y30", "other"]
)

# ── Excel 列位置（1-based）──
COL_DATA_DATE = 2        # B
COL_BANK_NO = 3          # C
COL_BATCH_NO = 4         # D
COL_CURRENCY = 5         # E
COL_ITEM_NO = 6          # F
COL_ITEM_SEQ = 7         # G
COL_CODE = 8             # H
COL_RECON_NAME = 9       # I
COL_NAME = 10            # J
COL_BALANCE = 11         # K
COL_RATE = 12            # L
COL_AVG_BAL = 13         # M
COL_INTEREST = 14        # N
COL_RISK_WEIGHT = 15     # O
COL_ASF = 16             # P
COL_HQLA = 17            # Q
COL_ORIG_START = 18      # R  原始本金 66 桶 → 18..83
COL_RATE_START = 84      # CF 原始利率 66 桶 → 84..149
COL_REM_START = 150      # ET 剩余本金 66 桶 → 150..215
TOTAL_COLS = 215

T0_SHEET_NAME = "资负测算数据表-初始化"

# accounts.json 里 65 个决策档（长桶 61..65 的月区间为区间而非单月）
_DECISION_BUCKET_FALLBACK = None


def _num(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f


def _latest_data_date(db: Session) -> Optional[str]:
    row = db.execute(text(
        "SELECT MAX(data_date) FROM prcp_data_basic WHERE is_deleted=0")).first()
    return str(row[0]) if row and row[0] else None


def export_t0_workbook(db: Session, out_path: Path) -> Dict:
    """从 prcp_data_basic 导出引擎可读的 T0 工作簿

    金额/利率用 t0_* 列（T0 快照口径），桶分布用 orig_*/rem_*/orig_rate_* 列。
    """
    from openpyxl import Workbook

    data_date = _latest_data_date(db)
    if not data_date:
        raise ValueError("prcp_data_basic 无有效数据，无法导出 T0")

    rows = db.execute(text("""
        SELECT node_code, node_name, currency_code, item_no, item_seq,
               recon_name, bank_no, batch_no,
               t0_current_balance, t0_weighted_rate, t0_avg_balance,
               t0_interest_amount, t0_risk_weight, t0_asf_rsf, t0_hqla_factor
               {extra}
        FROM prcp_data_basic
        WHERE data_date=:d AND is_deleted=0
        ORDER BY node_code
    """), {
        "d": data_date,
        "extra": ",".join(
            [f"orig_{b}" for b in BUCKET_ORDER]
            + [f"rem_{b}" for b in BUCKET_ORDER]
            + [f"orig_rate_{b}" for b in BUCKET_ORDER]
        ),
    }).fetchall()

    if not rows:
        raise ValueError(f"prcp_data_basic 在 {data_date} 无数据")

    n_fixed = 16
    n_cols = len(rows[0])
    names = []
    for i in range(n_fixed):
        names.append(f"col{i+1}")
    # 展开桶列名（与 SELECT 顺序一致：orig* → rem* → orig_rate*）
    bucket_cols = ([f"orig_{b}" for b in BUCKET_ORDER]
                   + [f"rem_{b}" for b in BUCKET_ORDER]
                   + [f"orig_rate_{b}" for b in BUCKET_ORDER])
    names += bucket_cols

    wb = Workbook()
    ws = wb.active
    ws.title = T0_SHEET_NAME

    # 第 1 行：留空（引擎从第 3 行读）
    ws.cell(1, 1, "T0 账户册（自 PRCP 数据库导出）")
    # 第 2 行：表头（与源工作簿同名，便于人工核对）
    headers = ["分区日期", "数据日期", "银行号", "批次号", "币种代码",
               "项目编号", "项目序号", "系统编码", "核对名称", "项目名称",
               "当前余额", "加权平均利率", "平均余额（月）", "平均利息收支",
               "风险权重", "可用稳定资金比率", "合格优质流动性资产折算系数"]
    headers += [f"原始期限{i}M" for i in range(1, 61)]
    headers += ["原始期限10年", "原始期限15年", "原始期限20年",
                "原始期限25年", "原始期限30年", "原始期限其他"]
    headers += [f"原始期限{i}M-对应加权平均利率" for i in range(1, 61)]
    headers += ["原始期限10年-对应加权平均利率", "原始期限15年-对应加权平均利率",
                "原始期限20年-对应加权平均利率", "原始期限25年-对应加权平均利率",
                "原始期限30年-对应加权平均利率", "原始期限其他-对应加权平均利率"]
    headers += [f"剩余期限{i}M" for i in range(1, 61)]
    headers += ["剩余期限10年", "剩余期限15年", "剩余期限20年",
                "剩余期限25年", "剩余期限30年", "剩余期限其他"]
    for c, h in enumerate(headers, start=1):
        ws.cell(2, c, h)

    date_compact = data_date.replace("-", "")
    written = 0
    for r, row in enumerate(rows, start=3):
        vals = list(row)
        # 前 16 列按引擎契约重排
        ws.cell(r, COL_DATA_DATE, date_compact)
        ws.cell(r, COL_BANK_NO, vals[6])
        ws.cell(r, COL_BATCH_NO, vals[7])
        ws.cell(r, COL_CURRENCY, vals[2])
        ws.cell(r, COL_ITEM_NO, vals[3])
        ws.cell(r, COL_ITEM_SEQ, vals[4])
        ws.cell(r, COL_CODE, vals[0])
        ws.cell(r, COL_RECON_NAME, vals[5])
        ws.cell(r, COL_NAME, vals[1])
        ws.cell(r, COL_BALANCE, _num(vals[8]))
        ws.cell(r, COL_RATE, _num(vals[9]))
        ws.cell(r, COL_AVG_BAL, _num(vals[10]))
        ws.cell(r, COL_INTEREST, _num(vals[11]))
        ws.cell(r, COL_RISK_WEIGHT, _num(vals[12]))
        ws.cell(r, COL_ASF, _num(vals[13]))
        ws.cell(r, COL_HQLA, _num(vals[14]))
        # 桶：orig 66 / rem 66 / rate 66
        base = n_fixed
        for i in range(66):
            ws.cell(r, COL_ORIG_START + i, _num(vals[base + i]))
        for i in range(66):
            ws.cell(r, COL_RATE_START + i, _num(vals[base + 66 + i]))
        for i in range(66):
            ws.cell(r, COL_REM_START + i, _num(vals[base + 132 + i]))
        written += 1

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    return {"path": str(out_path), "data_date": data_date,
            "accounts": written, "columns": TOTAL_COLS}


def export_accounts_config(db: Session, out_path: Path,
                           config_version: str = "v1") -> Dict:
    """从 prcp_esg_account_config + prcp_esg_decision_bucket 重建 accounts.json"""
    head = db.execute(text("""
        SELECT horizon_months, valuation_basis, growth_convention, interest_mode,
               new_business_interest_rule, roe_add_dividends,
               operating_cost_monthly, dividend_payout_ratio,
               amount_unit, cash_topup_enabled, minimum_cash_cny,
               dividend_enabled, dividend_profit_threshold,
               dividend_cap_to_available_cash, dividend_minimum_cash_retained,
               dividend_require_positive_equity,
               reserve_account_code, reserve_deposit_account_codes,
               reserve_principal_ratio, reserve_annual_interest_rate,
               decision_bucket_allocation
        FROM prcp_esg_account_config
        WHERE config_version=:v AND is_deleted=0 LIMIT 1
    """), {"v": config_version}).first()
    if not head:
        raise ValueError(f"prcp_esg_account_config 无版本 {config_version} 的配置")

    acc_rows = db.execute(text("""
        SELECT account_code, paper_role, business_growth_rate_annual, model_controlled
        FROM prcp_esg_account_config
        WHERE config_version=:v AND is_deleted=0
        ORDER BY id
    """), {"v": config_version}).fetchall()

    buckets = db.execute(text("""
        SELECT bucket_index, label, month_from, month_to, long_bucket_allocation
        FROM prcp_esg_decision_bucket
        WHERE config_version=:v AND is_deleted=0
        ORDER BY bucket_index
    """), {"v": config_version}).fetchall()

    deposit_codes = head[18]
    if isinstance(deposit_codes, str):
        try:
            deposit_codes = json.loads(deposit_codes)
        except Exception:
            deposit_codes = []

    layout = {
        "labels": [b[1] for b in buckets],
        "month_ranges": [[int(b[2]), int(b[3])] for b in buckets],
        "long_bucket_allocation": head[21] or "uniform_monthly_contract_principal",
    }

    cfg = {
        "horizon_months": head[0],
        "valuation_basis": head[1],
        "roe_add_dividends": bool(head[5]),
        "growth_convention": head[2],
        "operating_cost": {"monthly_total": float(head[6]) if head[6] is not None else None},
        "accounts": [
            {
                "account_code": a[0],
                "paper_role": a[1],
                "business_growth_rate_annual": (
                    float(a[2]) if a[2] is not None else None),
            }
            for a in acc_rows
        ],
        "interest_mode": head[3],
        "decision_bucket_layout": layout,
        "new_business_interest_rule": head[4],
        "dividends": {
            "enabled": bool(head[11]),
            "payout_ratio": float(head[7]) if head[7] is not None else 0.0,
            "profit_threshold": float(head[12]) if head[12] is not None else 0.0,
            "cap_to_available_cash": bool(head[13]),
            "minimum_cash_retained": float(head[14]) if head[14] is not None else 0.0,
            "require_positive_equity": bool(head[15]),
        },
        "amount_unit": head[8] or "CNY",
        "cash_topup_enabled": bool(head[9]),
        "minimum_cash_cny": float(head[10]) if head[10] is not None else None,
        "reserve_rule": {
            "reserve_account_code": head[16],
            "deposit_account_codes": deposit_codes or [],
            "principal_ratio": (float(head[19]) if head[19] is not None else None),
            "annual_interest_rate": (float(head[20]) if head[20] is not None else None),
        },
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    return {"path": str(out_path), "accounts": len(cfg["accounts"]),
            "buckets": len(layout["labels"])}


def export_engine_inputs(db: Session, out_dir: Path,
                         config_version: str = "v1") -> Dict:
    """一次导出 T0 工作簿 + accounts.json，返回两个路径"""
    out_dir = Path(out_dir)
    t0 = export_t0_workbook(db, out_dir / "t0_from_db.xlsx")
    cfg = export_accounts_config(db, out_dir / "accounts_from_db.json",
                                  config_version)
    return {"t0": t0, "config": cfg, "dir": str(out_dir)}
