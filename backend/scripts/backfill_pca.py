#!/usr/bin/env python3
"""重刷演示包的 PCA 因子（清掉旧行重写，确保解释方差正确）"""
import sys
from pathlib import Path

sys.path.insert(0, "/home/almd/prcp/backend")
from app.database import engine
from sqlalchemy import text
from app.services import esg_bridge

with engine.begin() as conn:
    rows = conn.execute(text(
        "SELECT id, package_code, market_pt_path FROM prcp_esg_bridge_package "
        "WHERE status='SUCCESS'")).fetchall()
    for pid, code, pt in rows:
        conn.execute(text("DELETE FROM prcp_esg_bridge_pca WHERE package_id=:p"),
                     {"p": pid})
        info = esg_bridge._probe_pt(Path(pt))
        pca = info.get("pca") or {}
        if not pca:
            print(f"  {code}: .pt 内无 PCA 数据")
            continue
        cnt = esg_bridge.save_pca_factors(conn, pid, pca)
        evr = pca.get("explained_variance_ratio") or []
        print(f"  {code}: 写入 {cnt} 行，解释方差 {[round(v, 4) for v in evr]}")
    conn.execute(text("""
        SELECT factor_index, factor_label, COUNT(*),
               MAX(explained_variance_ratio), MIN(loading), MAX(loading)
        FROM prcp_esg_bridge_pca GROUP BY factor_index, factor_label
    """)).fetchall()
    for r in conn.execute(text("""
        SELECT factor_index, factor_label, COUNT(*),
               MAX(explained_variance_ratio), MIN(loading), MAX(loading)
        FROM prcp_esg_bridge_pca GROUP BY factor_index, factor_label
    """)).fetchall():
        print(" ", r)
print("完成")
