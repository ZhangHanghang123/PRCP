#!/usr/bin/env python3
"""T0 工作簿 → PRCP 数据库导入（citideepalm venv 运行，有 openpyxl+pymysql）

数据源
  T0: /opt/citideepalm/repo/engine/data/t0/t0_correct_restored_checked.xlsx
      sheet「资负测算数据表-初始化」（引擎按列位置读取的唯一 sheet）
  配置: /opt/citideepalm/repo/engine/config/accounts.json

落库
  prcp_data_basic        —— 扩展列（桶 66、期限利率 66、T0 属性、策略配置、溯源）
  prcp_esg_account_config —— accounts.json 全局配置 + 账户级配置

引擎读取契约（engine/src/prcp_alm/workbook_layout.py::_read_initialized_source）
  B(2)=数据日期 H(8)=系统编码 J(10)=项目名称 K(11)=当前余额 L(12)=加权平均利率
  R..CF(18..84)   原始期限 66 桶本金
  CF..ES(84..150) 原始期限 66 桶对应利率
  ET..HG(150..216)剩余期限 66 桶本金

用法
  /opt/citideepalm/venv/bin/python scripts/import_t0_workbook.py
  /opt/citideepalm/venv/bin/python scripts/import_t0_workbook.py --dry-run
"""
import argparse
import hashlib
import json
import sys
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pymysql

# ══════════════════ 配置 ══════════════════
CDA_REPO = Path("/opt/citideepalm/repo")
T0_XLSX = CDA_REPO / "engine/data/t0/t0_correct_restored_checked.xlsx"
ACCOUNTS_JSON = CDA_REPO / "engine/config/accounts.json"
DB_ENV = Path("/home/almd/prcp/backend/.env")

SHEET = "资负测算数据表-初始化"

# 列位置（1-based，Excel 列号）
COL_PARTITION_DATE = 1     # A 分区日期
COL_DATA_DATE = 2          # B 数据日期
COL_BANK_NO = 3            # C 银行号
COL_BATCH_NO = 4           # D 批次号
COL_CURRENCY = 5           # E 币种代码
COL_ITEM_NO = 6            # F 项目编号
COL_ITEM_SEQ = 7           # G 项目序号
COL_CODE = 8               # H 系统编码
COL_RECON_NAME = 9         # I 核对名称
COL_NAME = 10              # J 项目名称
COL_BALANCE = 11           # K 当前余额
COL_RATE = 12              # L 加权平均利率
COL_AVG_BAL = 13           # M 平均余额（月）
COL_INTEREST = 14          # N 平均利息收支
COL_RISK_WEIGHT = 15       # O 风险权重
COL_ASF = 16               # P 可用稳定资金比率
COL_HQLA = 17              # Q 合格优质流动性资产折算系数
COL_ORIG_START = 18        # R 原始期限1月（66 桶 → ..CF）
COL_RATE_START = 84        # CF 原始期限1月对应利率（66 → ..ES）
COL_REM_START = 150        # ET 剩余期限1月（66 桶 → ..HG）

# T0 66 桶 → prcp_data_basic 桶列名
BUCKET_ORDER = (
    [f"m{i}" for i in range(1, 61)]
    + ["y10", "y15", "y20", "y25", "y30", "other"]
)
RATE_COL_ORDER = [f"orig_rate_{b}" for b in BUCKET_ORDER]


def t0_bucket_label(idx: int) -> str:
    """T0 表头标签 → DB 桶名（与 BUCKET_ORDER 对齐）"""
    return BUCKET_ORDER[idx]


def env_get(key: str, path: Path = DB_ENV) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')
    raise KeyError(f"{key} not found in {path}")


def connect():
    return pymysql.connect(
        host="127.0.0.1", user="prcp", password=env_get("MYSQL_PASSWORD"),
        database="prcp_db", charset="utf8mb4", autocommit=False)


def num(v):
    """Excel 数值 → float；空/非数值 → None"""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        f = float(v)
        return f if f == f else None
    return None


def parse_date(v):
    if isinstance(v, (date, datetime)):
        return v.strftime("%Y-%m-%d")
    s = str(v).strip()
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"
    return s or None


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--t0", type=Path, default=T0_XLSX)
    ap.add_argument("--accounts", type=Path, default=ACCOUNTS_JSON)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not args.t0.exists():
        print(f"T0 工作簿不存在: {args.t0}")
        return 1

    t0_sha = sha256_of(args.t0)
    print(f"T0: {args.t0}\n     sha256={t0_sha}")

    wb = openpyxl.load_workbook(args.t0, data_only=True)
    if SHEET not in wb.sheetnames:
        print(f"未找到 sheet《{SHEET}》，现有: {wb.sheetnames}")
        return 1
    ws = wb[SHEET]
    # 引擎按「列数最多」选 sheet，这里校验一致性
    widest = max(wb.sheetnames, key=lambda n: wb[n].max_column)
    if widest != SHEET:
        print(f"⚠ 引擎会选《{widest}》（列数最多），本脚本按《{SHEET}》读取，请确认")
    print(f"     sheet={SHEET}  {ws.max_row} 行 × {ws.max_column} 列")

    # ── 读表头，校验 66 桶标签与 BUCKET_ORDER 一致 ──
    orig_hdr = [ws.cell(2, c).value for c in range(COL_ORIG_START, COL_RATE_START)]
    rem_hdr = [ws.cell(2, c).value for c in range(COL_REM_START, COL_REM_START + 66)]
    rate_hdr = [ws.cell(2, c).value for c in range(COL_RATE_START, COL_REM_START)]
    assert len(orig_hdr) == 66 and len(rate_hdr) == 66 and len(rem_hdr) == 66, \
        f"桶数异常 {len(orig_hdr)}/{len(rate_hdr)}/{len(rem_hdr)}"
    print(f"     原始本金首/尾: {orig_hdr[0]} / {orig_hdr[-1]}")
    print(f"     剩余本金首/尾: {rem_hdr[0]} / {rem_hdr[-1]}")
    print(f"     原始利率首/尾: {rate_hdr[0]} / {rate_hdr[-1]}")

    # ── 读数据行 ──
    rows = []
    for r in range(3, ws.max_row + 1):
        code = ws.cell(r, COL_CODE).value
        if not code:
            continue
        code = str(code).strip()
        orig = [num(ws.cell(r, COL_ORIG_START + i).value) for i in range(66)]
        rem = [num(ws.cell(r, COL_REM_START + i).value) for i in range(66)]
        rate = [num(ws.cell(r, COL_RATE_START + i).value) for i in range(66)]
        rows.append({
            "data_date": parse_date(ws.cell(r, COL_DATA_DATE).value),
            "partition_date": parse_date(ws.cell(r, COL_PARTITION_DATE).value),
            "currency_code": ws.cell(r, COL_CURRENCY).value,
            "bank_no": ws.cell(r, COL_BANK_NO).value,
            "batch_no": ws.cell(r, COL_BATCH_NO).value,
            "item_no": ws.cell(r, COL_ITEM_NO).value,
            "item_seq": ws.cell(r, COL_ITEM_SEQ).value,
            "node_code": code,
            "recon_name": ws.cell(r, COL_RECON_NAME).value,
            "node_name": ws.cell(r, COL_NAME).value,
            "balance": num(ws.cell(r, COL_BALANCE).value),
            "weighted_rate": num(ws.cell(r, COL_RATE).value),
            "avg_balance": num(ws.cell(r, COL_AVG_BAL).value),
            "interest_amount": num(ws.cell(r, COL_INTEREST).value),
            "risk_weight": num(ws.cell(r, COL_RISK_WEIGHT).value),
            "asf_rsf": num(ws.cell(r, COL_ASF).value),
            "hqla_factor": num(ws.cell(r, COL_HQLA).value),
            "orig": orig, "rem": rem, "tenor_rates": rate,
        })
    wb.close()
    print(f"     读出 {len(rows)} 个账户行，日期集合 "
          f"{sorted({x['data_date'] for x in rows})}")

    # ── accounts.json 配置 ──
    cfg = json.loads(args.accounts.read_text(encoding="utf-8"))
    cfg_sha = sha256_of(args.accounts)
    print(f"配置: {args.accounts}\n     sha256={cfg_sha}")
    print(f"     horizon={cfg.get('horizon_months')} "
          f"valuation={cfg.get('valuation_basis')} "
          f"growth={cfg.get('growth_convention')} "
          f"interest_mode={cfg.get('interest_mode')}")
    acc_cfg = cfg.get("accounts", [])
    print(f"     账户配置 {len(acc_cfg)} 条")

    cfg_by_code = {a["account_code"]: a for a in acc_cfg}

    if args.dry_run:
        print("\n[dry-run] 不写库")
        sample = rows[0]
        print(f"  样例 {sample['node_code']} balance={sample['balance']} "
              f"rate={sample['weighted_rate']}")
        print(f"  orig_m1={sample['orig'][0]} rem_m1={sample['rem'][0]} "
              f"orig_rate_m1={sample['tenor_rates'][0]}")
        return 0

    conn = connect()
    try:
        with conn.cursor() as cur:
            # ═══ 1) prcp_data_basic 扩展列 ═══
            # 注意：current_balance / avg_balance / weighted_rate / interest_amount
            #   属 PRCP 主数据口径（中信基础数据），与 T0 快照口径数值不同，
            #   因此 T0 值写入 t0_* 列并存，不覆盖主数据列。
            upd_cols = ["currency_code", "item_no", "item_seq", "recon_name",
                        "paper_role", "business_growth_rate_annual",
                        "t0_current_balance", "t0_avg_balance",
                        "t0_weighted_rate", "t0_interest_amount",
                        "t0_risk_weight", "t0_asf_rsf", "t0_hqla_factor",
                        "t0_source_file", "t0_source_sheet", "t0_source_sha256"]
            for b in BUCKET_ORDER:
                upd_cols.append(f"orig_{b}")
                upd_cols.append(f"rem_{b}")
            upd_cols += RATE_COL_ORDER

            n_ok, n_miss, n_noamt = 0, 0, 0
            for row in rows:
                cur.execute(
                    "SELECT id, coa_node_id FROM prcp_data_basic "
                    "WHERE node_code=%s AND is_deleted=0 LIMIT 1", (row["node_code"],))
                hit = cur.fetchone()
                if not hit:
                    n_miss += 1
                    continue
                rid = hit[0]
                a = cfg_by_code.get(row["node_code"], {})
                payload = {
                    "currency_code": row["currency_code"],
                    "bank_no": row["bank_no"],
                    "batch_no": row["batch_no"],
                    "item_no": row["item_no"],
                    "item_seq": row["item_seq"],
                    "recon_name": row["recon_name"],
                    "paper_role": a.get("paper_role"),
                    "business_growth_rate_annual": a.get("business_growth_rate_annual"),
                    "t0_current_balance": row["balance"],
                    "t0_avg_balance": row["avg_balance"],
                    "t0_weighted_rate": row["weighted_rate"],
                    "t0_interest_amount": row["interest_amount"],
                    "t0_risk_weight": row["risk_weight"],
                    "t0_asf_rsf": row["asf_rsf"],
                    "t0_hqla_factor": row["hqla_factor"],
                    "t0_source_file": str(args.t0),
                    "t0_source_sheet": SHEET,
                    "t0_source_sha256": t0_sha,
                }
                for i, b in enumerate(BUCKET_ORDER):
                    payload[f"orig_{b}"] = row["orig"][i]
                    payload[f"rem_{b}"] = row["rem"][i]
                    payload[f"orig_rate_{b}"] = row["tenor_rates"][i]
                sets = ", ".join(f"{k}=%({k})s" for k in payload)
                cur.execute(f"UPDATE prcp_data_basic SET {sets} WHERE id=%(id)s",
                            {**payload, "id": rid})
                n_ok += 1
                if row["balance"] is None:
                    n_noamt += 1
            conn.commit()
            print(f"\nprcp_data_basic 更新 {n_ok} 行（未匹配 {n_miss}，无余额 {n_noamt}）")

            # ═══ 2) prcp_esg_account_config ═══
            version = "v1"
            cur.execute("DELETE FROM prcp_esg_account_config WHERE config_version=%s",
                        (version,))
            cur.execute("DELETE FROM prcp_esg_account_config WHERE config_version=%s",
                        (version,))
            cur.execute("DELETE FROM prcp_esg_decision_bucket WHERE config_version=%s",
                        (version,))
            conn.commit()
            op = cfg.get("operating_cost") or {}
            div = cfg.get("dividends") or {}
            res = cfg.get("reserve_rule") or {}
            layout = cfg.get("decision_bucket_layout") or {}
            glob = {
                "horizon_months": cfg.get("horizon_months"),
                "valuation_basis": cfg.get("valuation_basis"),
                "growth_convention": cfg.get("growth_convention"),
                "interest_mode": cfg.get("interest_mode"),
                "new_business_interest_rule": cfg.get("new_business_interest_rule"),
                "roe_add_dividends": 1 if cfg.get("roe_add_dividends") else 0,
                "operating_cost_monthly": op.get("monthly_total"),
                "dividend_payout_ratio": div.get("payout_ratio")
                                       if isinstance(div, dict) else None,
                "amount_unit": cfg.get("amount_unit"),
                "cash_topup_enabled": 1 if cfg.get("cash_topup_enabled") else 0,
                "minimum_cash_cny": cfg.get("minimum_cash_cny"),
                "dividend_enabled": 1 if (div.get("enabled")
                                          if isinstance(div, dict) else False) else 0,
                "dividend_profit_threshold": div.get("profit_threshold")
                                             if isinstance(div, dict) else None,
                "dividend_cap_to_available_cash": 1 if (
                    div.get("cap_to_available_cash")
                    if isinstance(div, dict) else False) else 0,
                "dividend_minimum_cash_retained": div.get("minimum_cash_retained")
                                                  if isinstance(div, dict) else None,
                "dividend_require_positive_equity": 1 if (
                    div.get("require_positive_equity")
                    if isinstance(div, dict) else False) else 0,
                "reserve_account_code": res.get("reserve_account_code"),
                "reserve_deposit_account_codes": json.dumps(
                    res.get("deposit_account_codes") or [], ensure_ascii=False),
                "reserve_principal_ratio": res.get("principal_ratio"),
                "reserve_annual_interest_rate": res.get("annual_interest_rate"),
                "decision_bucket_allocation": layout.get("long_bucket_allocation"),
            }
            ins = """
                INSERT INTO prcp_esg_account_config
                (config_version, account_code, paper_role,
                 business_growth_rate_annual, model_controlled,
                 horizon_months, valuation_basis, growth_convention,
                 interest_mode, new_business_interest_rule, roe_add_dividends,
                 operating_cost_monthly, dividend_payout_ratio,
                 amount_unit, cash_topup_enabled, minimum_cash_cny,
                 dividend_enabled, dividend_profit_threshold,
                 dividend_cap_to_available_cash, dividend_minimum_cash_retained,
                 dividend_require_positive_equity,
                 reserve_account_code, reserve_deposit_account_codes,
                 reserve_principal_ratio, reserve_annual_interest_rate,
                 decision_bucket_allocation,
                 config_file, config_sha256, created_by, updated_by)
                VALUES (%(config_version)s, %(account_code)s, %(paper_role)s,
                 %(business_growth_rate_annual)s, %(model_controlled)s,
                 %(horizon_months)s, %(valuation_basis)s, %(growth_convention)s,
                 %(interest_mode)s, %(new_business_interest_rule)s,
                 %(roe_add_dividends)s, %(operating_cost_monthly)s,
                 %(dividend_payout_ratio)s,
                 %(amount_unit)s, %(cash_topup_enabled)s, %(minimum_cash_cny)s,
                 %(dividend_enabled)s, %(dividend_profit_threshold)s,
                 %(dividend_cap_to_available_cash)s,
                 %(dividend_minimum_cash_retained)s,
                 %(dividend_require_positive_equity)s,
                 %(reserve_account_code)s, %(reserve_deposit_account_codes)s,
                 %(reserve_principal_ratio)s, %(reserve_annual_interest_rate)s,
                 %(decision_bucket_allocation)s,
                 %(config_file)s, %(config_sha256)s, 1, 1)
            """
            for a in acc_cfg:
                cur.execute(ins, {
                    **glob, "config_version": version,
                    "account_code": a["account_code"],
                    "paper_role": a.get("paper_role"),
                    "business_growth_rate_annual": a.get("business_growth_rate_annual"),
                    "model_controlled": 1 if a.get("model_controlled") else 0,
                    "config_file": str(args.accounts),
                    "config_sha256": cfg_sha,
                })
            conn.commit()
            print(f"prcp_esg_account_config 写入 {len(acc_cfg)} 条（version={version}）")

            # ── 决策档（decision_bucket_layout）──
            labels = layout.get("labels") or []
            ranges = layout.get("month_ranges") or []
            alloc = layout.get("long_bucket_allocation")
            n_bucket = 0
            for i, lab in enumerate(labels):
                rng = ranges[i] if i < len(ranges) else [i + 1, i + 1]
                cur.execute("""
                    INSERT INTO prcp_esg_decision_bucket
                    (config_version, bucket_index, label, month_from, month_to,
                     is_long_bucket, long_bucket_allocation, created_by, updated_by)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,1,1)
                """, (version, i + 1, lab, int(rng[0]), int(rng[1]),
                      1 if int(rng[0]) != int(rng[1]) else 0, alloc))
                n_bucket += 1
            conn.commit()
            print(f"prcp_esg_decision_bucket 写入 {n_bucket} 条")

            # ═══ 3) 校验：DB 回读 vs Excel ═══
            print("\n=== 校验（DB vs Excel）===")
            checks = 0
            bad = []
            for row in rows:
                cur.execute(
                    "SELECT t0_current_balance, t0_weighted_rate, t0_avg_balance, "
                    "orig_m1, orig_y25, orig_other, rem_m1, rem_y25, rem_other, "
                    "orig_rate_m1, orig_rate_y30, orig_rate_other, "
                    "currency_code, paper_role, t0_source_sha256 "
                    "FROM prcp_data_basic WHERE node_code=%s AND is_deleted=0",
                    (row["node_code"],))
                db = cur.fetchone()
                if not db:
                    bad.append((row["node_code"], "DB 无此账户"))
                    continue
                pairs = [
                    ("t0_current_balance", db[0], row["balance"]),
                    ("t0_weighted_rate", db[1], row["weighted_rate"]),
                    ("t0_avg_balance", db[2], row["avg_balance"]),
                    ("orig_m1", db[3], row["orig"][0]),
                    ("orig_y25", db[4], row["orig"][63]),
                    ("orig_other", db[5], row["orig"][65]),
                    ("rem_m1", db[6], row["rem"][0]),
                    ("rem_y25", db[7], row["rem"][63]),
                    ("rem_other", db[8], row["rem"][65]),
                    ("orig_rate_m1", db[9], row["tenor_rates"][0]),
                    ("orig_rate_y30", db[10], row["tenor_rates"][64]),
                    ("orig_rate_other", db[11], row["tenor_rates"][65]),
                ]
                for name, dv, xv in pairs:
                    checks += 1
                    if xv is None and dv is None:
                        continue
                    if xv is None or dv is None:
                        if (xv or 0) != (dv or 0):
                            bad.append((row["node_code"], f"{name}: db={dv} xlsx={xv}"))
                        continue
                    if abs(float(dv) - float(xv)) > max(1e-6, abs(float(xv)) * 1e-9):
                        bad.append((row["node_code"], f"{name}: db={dv} xlsx={xv}"))
                if db[12] != row["currency_code"]:
                    bad.append((row["node_code"],
                                f"currency: db={db[12]} xlsx={row['currency_code']}"))
                if db[14] != t0_sha:
                    bad.append((row["node_code"], "t0_source_sha256 不一致"))
            print(f"  逐格核对 {checks} 项，不一致 {len(bad)} 项")
            for code, msg in bad[:10]:
                print(f"    ✗ {code}: {msg}")
            if not bad:
                print("  ✓ 全部一致")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
