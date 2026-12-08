#!/usr/bin/env python3
"""清理调试残留桥接包（只留演示包 14），并为其补齐 PCA"""
import sys
from pathlib import Path

sys.path.insert(0, "/home/almd/prcp/backend")
from app.database import engine
from sqlalchemy import text
from app.services import esg_bridge

KEEP_PACKAGE_ID = 14

with engine.begin() as conn:
    # 清理非演示包及其 PCA
    conn.execute(text("DELETE FROM prcp_esg_bridge_pca WHERE package_id != :k"),
                 {"k": KEEP_PACKAGE_ID})
    conn.execute(text("DELETE FROM prcp_esg_bridge_package WHERE id != :k"),
                 {"k": KEEP_PACKAGE_ID})
    # 清理挂在其他包上的推理结果
    conn.execute(text("""
        DELETE m FROM prcp_esg_bridge_month m
        JOIN prcp_esg_bridge_result r ON m.result_id = r.id
        WHERE r.package_id != :k
    """), {"k": KEEP_PACKAGE_ID})
    conn.execute(text("""
        DELETE f FROM prcp_esg_bridge_final f
        JOIN prcp_esg_bridge_result r ON f.result_id = r.id
        WHERE r.package_id != :k
    """), {"k": KEEP_PACKAGE_ID})
    conn.execute(text("""
        DELETE FROM prcp_esg_bridge_result WHERE package_id != :k
    """), {"k": KEEP_PACKAGE_ID})
    conn.execute(text("""
        DELETE FROM prcp_esg_run WHERE run_type='CDA_GENERATE' AND scheme_id != 1
    """))

    rows = conn.execute(text(
        "SELECT id, package_code, market_pt_path FROM prcp_esg_bridge_package "
        "WHERE status='SUCCESS'")).fetchall()
    print(f"保留桥接包 {len(rows)} 个")
    for pid, code, pt in rows:
        n = conn.execute(text(
            "SELECT COUNT(*) FROM prcp_esg_bridge_pca WHERE package_id=:p"),
            {"p": pid}).scalar() or 0
        if n > 0:
            print(f"  {code}: 已有 {n} 行 PCA")
            continue
        info = esg_bridge._probe_pt(Path(pt))
        pca = info.get("pca") or {}
        if not pca:
            print(f"  {code}: .pt 内无 PCA 数据")
            continue
        cnt = esg_bridge.save_pca_factors(conn, pid, pca)
        print(f"  {code}: 写入 PCA {cnt} 行")

    # 结果包状态统计
    print("\n推理结果:")
    for r in conn.execute(text(
            "SELECT id, result_code, run_mode, status FROM prcp_esg_bridge_result "
            "ORDER BY id")).fetchall():
        print(" ", r)
print("完成")
