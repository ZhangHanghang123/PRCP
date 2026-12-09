"""ESG · 账户册 T0 视图（数据源：prcp_data_basic，全部从库取）"""
from __future__ import annotations

from typing import Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

# T0 桶序（与 citideepalm T0 工作簿一致，66 个）
BUCKET_ORDER: List[str] = (
    [f"m{i}" for i in range(1, 61)]
    + ["y10", "y15", "y20", "y25", "y30", "other"]
)


def _num(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def list_t0_accounts(db: Session, limit: int = 100) -> Dict:
    """T0 账户册摘要（prcp_data_basic，含 T0 与主数据双口径）"""
    rows = db.execute(text("""
        SELECT node_code, node_name, category, is_leaf, node_level, parent_code,
               current_balance, t0_current_balance, t0_weighted_rate,
               t0_avg_balance, t0_risk_weight, t0_asf_rsf, t0_hqla_factor,
               currency_code, item_no, recon_name,
               paper_role, business_growth_rate_annual,
               t0_source_file, t0_source_sha256, data_date,
               {orig_non_null}, {rem_non_null}, {rate_non_null}
        FROM prcp_data_basic
        WHERE is_deleted=0
        ORDER BY node_code
        LIMIT :lim
    """), {
        "lim": limit,
        "orig_non_null": "+".join(
            f"(orig_{b} IS NOT NULL)" for b in BUCKET_ORDER),
        "rem_non_null": "+".join(
            f"(rem_{b} IS NOT NULL)" for b in BUCKET_ORDER),
        "rate_non_null": "+".join(
            f"(orig_rate_{b} IS NOT NULL)" for b in BUCKET_ORDER),
    }).fetchall()

    items = []
    for r in rows:
        items.append({
            "node_code": r[0], "node_name": r[1], "category": r[2],
            "is_leaf": r[3], "node_level": r[4], "parent_code": r[5],
            "current_balance": _num(r[6]),
            "t0_current_balance": _num(r[7]),
            "t0_weighted_rate": _num(r[8]),
            "t0_avg_balance": _num(r[9]),
            "t0_risk_weight": _num(r[10]),
            "t0_asf_rsf": _num(r[11]),
            "t0_hqla_factor": _num(r[12]),
            "currency_code": r[13], "item_no": r[14], "recon_name": r[15],
            "paper_role": r[16],
            "business_growth_rate_annual": _num(r[17]),
            "t0_source_file": r[18], "t0_source_sha256": r[19],
            "data_date": r[20].isoformat() if r[20] else None,
            "n_orig_buckets": int(r[21] or 0),
            "n_rem_buckets": int(r[22] or 0),
            "n_rate_buckets": int(r[23] or 0),
        })

    meta = db.execute(text("""
        SELECT MAX(data_date), COUNT(*),
               MAX(t0_source_file), MAX(t0_source_sha256)
        FROM prcp_data_basic WHERE is_deleted=0
    """)).first()
    return {
        "items": items,
        "total": int(meta[1] or 0),
        "data_date": meta[0].isoformat() if meta and meta[0] else None,
        "source_file": meta[2] if meta else None,
        "source_sha256": meta[3] if meta else None,
    }


def get_t0_account_detail(db: Session, node_code: str) -> Dict:
    """单个账户的 66 桶明细（原始本金 / 剩余本金 / 原始利率）"""
    row = db.execute(text(f"""
        SELECT node_code, node_name, data_date, t0_current_balance,
               t0_weighted_rate, currency_code,
               {", ".join(f"orig_{b}" for b in BUCKET_ORDER)},
               {", ".join(f"rem_{b}" for b in BUCKET_ORDER)},
               {", ".join(f"orig_rate_{b}" for b in BUCKET_ORDER)}
        FROM prcp_data_basic
        WHERE node_code=:c AND is_deleted=0 LIMIT 1
    """), {"c": node_code}).first()
    if not row:
        raise ValueError(f"账户 {node_code} 不在 prcp_data_basic 中")

    n = len(BUCKET_ORDER)
    orig = [_num(v) for v in row[6:6 + n]]
    rem = [_num(v) for v in row[6 + n:6 + 2 * n]]
    rate = [_num(v) for v in row[6 + 2 * n:6 + 3 * n]]
    return {
        "node_code": row[0], "node_name": row[1],
        "data_date": row[2].isoformat() if row[2] else None,
        "t0_current_balance": _num(row[3]),
        "t0_weighted_rate": _num(row[4]),
        "currency_code": row[5],
        "buckets": BUCKET_ORDER,
        "original_principal": orig,
        "remaining_principal": rem,
        "original_rates": rate,
    }
