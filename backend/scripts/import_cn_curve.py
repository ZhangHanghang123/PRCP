#!/usr/bin/env python3
"""中债国债即期曲线 CSV → prcp_esg_curve_point（SPOT 点值口径）

数据源
  /opt/citideepalm/repo/esg/data/CNY/chinabond_spot_20000101_20251231.csv
  格式: date,tenor_months,spot_percent   （spot_percent 为百分比，不除 100）

落库
  prcp_esg_curve_point  source='CNYBOND'  curve_type='SPOT'
  tenor_months = CSV 的 tenor_months
  spot_percent = CSV 的 spot_percent（原值）
  quote_convention 记录原始口径声明（与 citideepalm market.pt 一致）

用法
  /home/almd/venv/bin/python scripts/import_cn_curve.py
  /home/almd/venv/bin/python scripts/import_cn_curve.py --dry-run
"""
import argparse
import csv
import hashlib
import sys
from pathlib import Path

import pymysql

DEFAULT_CSV = Path("/opt/citideepalm/repo/esg/data/CNY/"
                   "chinabond_spot_20000101_20251231.csv")
DB_ENV = Path("/home/almd/prcp/backend/.env")
SOURCE = "CNYBOND"
QUOTE_CONVENTION = ("UNCONFIRMED: quote percent / 100 treated as continuous spot")


def env_get(key: str, path: Path = DB_ENV) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')
    raise KeyError(f"{key} not found in {path}")


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--batch", type=int, default=2000)
    args = ap.parse_args()

    if not args.csv.exists():
        print(f"中债 CSV 不存在: {args.csv}")
        return 1
    sha = sha256_of(args.csv)
    print(f"中债曲线: {args.csv}\n        sha256={sha}")

    rows = []
    with args.csv.open(encoding="utf-8-sig", newline="") as fh:
        for rec in csv.DictReader(fh):
            d = (rec.get("date") or "").strip()
            t = rec.get("tenor_months")
            s = rec.get("spot_percent")
            if not d or t in (None, "") or s in (None, ""):
                continue
            rows.append((d, int(t), float(s)))
    print(f"        读入 {len(rows)} 行点值")

    dates = sorted({r[0] for r in rows})
    tenors = sorted({r[1] for r in rows})
    print(f"        日期 {len(dates)} 个（{dates[0]} ~ {dates[-1]}）")
    print(f"        期限 {len(tenors)} 个: {tenors}")

    # 单日全期限数校验
    from collections import Counter
    cnt = Counter(r[0] for r in rows)
    per_day = Counter(cnt.values())
    print(f"        每日点值个数分布: {dict(per_day)}")

    if args.dry_run:
        print("\n[dry-run] 不写库")
        for r in rows[:3]:
            print("  ", r)
        return 0

    conn = pymysql.connect(
        host="127.0.0.1", user="prcp", password=env_get("MYSQL_PASSWORD"),
        database="prcp_db", charset="utf8mb4", autocommit=False)
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM prcp_esg_curve_point "
                        "WHERE source=%s AND curve_type='SPOT'", (SOURCE,))
            print(f"\n清理旧 SPOT 行 {cur.rowcount}")

            ins = """
                INSERT INTO prcp_esg_curve_point
                (curve_date, source, curve_type, tenor_months, spot_percent,
                 quote_convention, source_file, source_sha256,
                 description, is_deleted, created_by, updated_by)
                VALUES (%s, %s, 'SPOT', %s, %s, %s, %s, %s, %s, 0, 1, 1)
                ON DUPLICATE KEY UPDATE
                    spot_percent=VALUES(spot_percent),
                    quote_convention=VALUES(quote_convention),
                    source_file=VALUES(source_file),
                    source_sha256=VALUES(source_sha256),
                    description=VALUES(description)
            """
            desc = "中债国债即期曲线点值导入"
            n = 0
            for i in range(0, len(rows), args.batch):
                chunk = rows[i:i + args.batch]
                cur.executemany(ins, [
                    (d, SOURCE, t, s, QUOTE_CONVENTION, str(args.csv), sha, desc)
                    for d, t, s in chunk])
                n += len(chunk)
            conn.commit()
            print(f"写入 {n} 行")

            # ── 校验 ──
            print("\n=== 校验 ===")
            cur.execute(
                "SELECT COUNT(*), COUNT(DISTINCT curve_date), "
                "COUNT(DISTINCT tenor_months), MIN(curve_date), MAX(curve_date) "
                "FROM prcp_esg_curve_point WHERE source=%s AND curve_type='SPOT'",
                (SOURCE,))
            got = cur.fetchone()
            print(f"  DB: {got[0]} 行 / {got[1]} 日期 / {got[2]} 期限 "
                  f"({got[3]} ~ {got[4]})")
            expect_dates = len(dates)
            expect_tenors = len(tenors)
            ok = (got[0] == len(rows) and got[1] == expect_dates
                  and got[2] == expect_tenors)
            print(f"  {'✓' if ok else '✗'} 行数/日期数/期限数与源文件一致")

            # 抽样逐点比对
            import random
            random.seed(20261209)
            sample = random.sample(rows, min(50, len(rows)))
            bad = 0
            for d, t, s in sample:
                cur.execute(
                    "SELECT spot_percent FROM prcp_esg_curve_point "
                    "WHERE source=%s AND curve_type='SPOT' AND curve_date=%s "
                    "AND tenor_months=%s", (SOURCE, d, t))
                hit = cur.fetchone()
                if not hit or abs(float(hit[0]) - s) > 1e-9:
                    bad += 1
                    if bad <= 5:
                        print(f"    ✗ {d} {t}M: db={hit[0] if hit else None} csv={s}")
            print(f"  抽样 {len(sample)} 点比对，不一致 {bad} 点 "
                  f"{'✓' if bad == 0 else '✗'}")

            # SVENSSON 行不受影响
            cur.execute("SELECT COUNT(*) FROM prcp_esg_curve_point "
                        "WHERE curve_type='SVENSSON'")
            print(f"  SVENSSON 参数行保持 {cur.fetchone()[0]} 行")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
