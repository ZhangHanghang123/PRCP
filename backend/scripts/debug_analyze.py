#!/usr/bin/env python3
"""直接调 analyze_scenarios 看真实报错"""
import sys
import traceback
from pathlib import Path

sys.path.insert(0, "/home/almd/prcp/backend")
from app.services import esg_bridge

pt = Path("/var/lib/prcp/esg_bridge/gen_1cf175d6/hjm_5f_36m_50.pt")
if not pt.exists():
    import pymysql
    def env_get(k, path="/home/almd/prcp/backend/.env"):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line.startswith(k + "="):
                return line.split("=", 1)[1].strip().strip('"')
        return None
    conn = pymysql.connect(host="127.0.0.1", user="prcp",
                           password=env_get("MYSQL_PASSWORD"), database="prcp_db")
    cur = conn.cursor()
    cur.execute("SELECT market_pt_path FROM prcp_esg_bridge_package WHERE id=14")
    pt = Path(cur.fetchone()[0])
    conn.close()
print("pt:", pt, "exists:", pt.exists())

try:
    out = esg_bridge.analyze_scenarios(pt, curve_limit=10, month=0, scenario=0)
    print("OK:", out["n_scenarios"], out["n_months"], out["n_tenors"])
except Exception:
    traceback.print_exc()
