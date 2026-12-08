#!/usr/bin/env python3
"""为已有桥接包补解析 PCA 因子（老包是在加 PCA 解析前生成的）"""
import sys
from pathlib import Path

sys.path.insert(0, "/home/almd/prcp/backend")
from app.database import engine
from sqlalchemy import text
from app.services import esg_bridge

with engine.begin() as conn:
    rows = conn.execute(text(
        "SELECT id, package_code, market_pt_path FROM prcp_esg_bridge_package "
        "WHERE status='SUCCESS' ORDER BY id")).fetchall()
    print(f"待处理桥接包 {len(rows)} 个")
    for pid, code, pt in rows:
        n = conn.execute(text(
            "SELECT COUNT(*) FROM prcp_esg_bridge_pca WHERE package_id=:p"),
            {"p": pid}).scalar() or 0
        if n > 0:
            print(f"  {code}: 已有 {n} 行 PCA，跳过")
            continue
        info = esg_bridge._probe_pt(Path(pt))
        pca = info.get("pca") or {}
        if not pca:
            print(f"  {code}: .pt 内无 PCA 数据，跳过")
            continue
        cnt = esg_bridge.save_pca_factors(conn, pid, pca)
        print(f"  {code}: 写入 PCA {cnt} 行")
print("完成")
