#!/usr/bin/env python3
"""BUDGET_2026_5Y 方案：新业务增长方式批量更新

用户指定（2026-12-15，附三张账户册编号截图）：
  模型决策（is_model_calc=1）—— 恰好 12 项：
    图1：2.1.2.1AC / 2.1.2.2FVOCI / 2.1.2.3FVTPL
    图2：2.2.1.1货币市场同业拆入(含FTU) / 2.2.1.2货币市场债券回购 /
         2.2.1.3同业存单(NCD) / 2.2.1.4同业存款 / 2.2.1.5票据转贴现回购
    图3：2.2.2.1公开市场回购(买断式和质押式) / 2.2.2.2中期借贷便利(MLF) /
         2.2.2.3结构性货币政策工具 / 2.2.2.4票据再贴现回购
  存量求解（is_model_calc=2）—— 其余全部节点

用法：
  python scripts/update_budget_growth_way.py            # 执行更新
  python scripts/update_budget_growth_way.py --dry-run  # 只看计划
  python scripts/update_budget_growth_way.py --backup   # 导出备份 SQL
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

import pymysql

DB_ENV = Path("/home/almd/prcp/backend/.env")
BACKUP_DIR = Path("/home/almd/prcp_backup")
SCHEME_CODE = "BUDGET_2026_5Y"

# 图中 12 项 = 模型决策
MODEL_DECISION_CODES = [
    # 图1 —— 2.1.2 司库债券
    "S010102010201",  # 2.1.2.1AC
    "S010102010202",  # 2.1.2.2FVOCI
    "S010102010203",  # 2.1.2.3FVTPL
    # 图2 —— 2.2.1 同业负债
    "S020102010100",  # 2.2.1.1货币市场同业拆入(含FTU)
    "S020102010200",  # 2.2.1.2货币市场债券回购
    "S020102010300",  # 2.2.1.3同业存单(NCD)
    "S020102010400",  # 2.2.1.4同业存款
    "S020102010500",  # 2.2.1.5票据转贴现回购
    # 图3 —— 2.2.2 央行借款
    "S020102020100",  # 2.2.2.1公开市场回购(买断式和质押式)
    "S020102020200",  # 2.2.2.2中期借贷便利(MLF)
    "S020102020300",  # 2.2.2.3结构性货币政策工具
    "S020102020400",  # 2.2.2.4票据再贴现回购
]


def env_get(key: str, path: Path = DB_ENV) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')
    raise KeyError(f"{key} not found in {path}")


def connect():
    return pymysql.connect(host="127.0.0.1", user="prcp",
                           password=env_get("MYSQL_PASSWORD"), database="prcp_db",
                           charset="utf8mb4")


def fetch_nodes(cur):
    cur.execute("""SELECT c.id, c.coa_node_code, b.recon_name, c.is_model_calc
                   FROM prcp_sim_node_config c
                   JOIN prcp_sim_scheme s ON s.id=c.scheme_id AND s.is_deleted=0
                   LEFT JOIN prcp_data_basic b
                          ON b.node_code=c.coa_node_code AND b.is_deleted=0
                   WHERE s.scheme_code=%s AND c.is_deleted=0
                   ORDER BY c.coa_node_code""", (SCHEME_CODE,))
    return cur.fetchall()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--backup", action="store_true", help="只导出备份 SQL")
    args = ap.parse_args()

    conn = connect()
    cur = conn.cursor()
    rows = fetch_nodes(cur)
    if not rows:
        print(f"方案 {SCHEME_CODE} 没有已配置节点")
        return 1

    fig_set = set(MODEL_DECISION_CODES)
    print(f"=== {SCHEME_CODE} 已配置节点 {len(rows)} 个 ===\n")
    print(f"{'cfg':<6}{'node_code':<16}{'账户册编号':<30}{'当前':<10}{'目标':<10}")
    to_model, to_stock, no_change = [], [], []
    for cid, code, recon, cur_val in rows:
        in_fig = code in fig_set
        tgt = 1 if in_fig else 2
        cur_flag = "模型决策" if cur_val == 1 else "存量求解"
        tgt_flag = "模型决策" if tgt == 1 else "存量求解"
        mark = ""
        if cur_val != tgt:
            mark = " ←改"
            (to_model if tgt == 1 else to_stock).append((cid, code, recon, cur_val))
        else:
            no_change.append((cid, code, recon, cur_val))
        print(f"#{cid:<5}{code:<16}{str(recon)[:28]:<30}{cur_flag:<10}{tgt_flag:<10}{mark}")

    print(f"\n计划：改 {len(to_model)} 项为模型决策，{len(to_stock)} 项为存量求解，"
          f"{len(no_change)} 项不变")

    # 图中 12 项是否都覆盖到
    missing = fig_set - {r[1] for r in rows}
    if missing:
        print(f"\n!! 图中节点未在方案中配置（跳过）：{sorted(missing)}")

    if args.dry_run:
        print("\n[dry-run] 未写库")
        conn.close()
        return 0

    if args.backup:
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out = BACKUP_DIR / f"budget_growth_way_before_{ts}.sql"
        lines = [
            f"-- BUDGET_2026_5Y 新业务增长方式变更前备份 {datetime.now()}",
            "-- 还原：UPDATE prcp_sim_node_config SET is_model_calc=<旧值> WHERE id=<cfg_id>;",
        ]
        for cid, code, recon, cur_val in rows:
            lines.append(f"UPDATE prcp_sim_node_config SET is_model_calc={cur_val} "
                         f"WHERE id={cid};  -- {code} {recon}")
        out.write_text("\n".join(lines), encoding="utf-8")
        print(f"\n备份已导出: {out}")
        conn.close()
        return 0

    # 执行
    upd_model = [(c[0],) for c in to_model]
    upd_stock = [(c[0],) for c in to_stock]
    if upd_model:
        cur.executemany("UPDATE prcp_sim_node_config SET is_model_calc=1, updated_by=1 WHERE id=%s",
                        upd_model)
    if upd_stock:
        cur.executemany("UPDATE prcp_sim_node_config SET is_model_calc=2, updated_by=1 WHERE id=%s",
                        upd_stock)
    conn.commit()
    print(f"\n已更新：{len(upd_model)} → 模型决策，{len(upd_stock)} → 存量求解")

    # 复核
    rows2 = fetch_nodes(cur)
    dist = {}
    for _, _, _, v in rows2:
        dist[v] = dist.get(v, 0) + 1
    print(f"复核分布: 模型决策 {dist.get(1, 0)} / 存量求解 {dist.get(2, 0)}")
    bad = [r for r in rows2 if r[1] in fig_set and r[3] != 1]
    print(f"图中 12 项校验: {'全部为模型决策 ✓' if not bad else '✗ ' + str(bad)}")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
