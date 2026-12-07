"""打通验证脚本：PRCP 曲线库 → citideepalm 16 期限 CSV → load_history 校验"""
import sys, os
sys.path.insert(0, '/opt/citideepalm/repo/esg/src')
sys.path.insert(0, '/opt/citideepalm/repo/engine/src')

import numpy as np
import pandas as pd
from prcp_esg.curves import load_history
from prcp_esg import QUOTE_TENORS_MONTHS

import pymysql

DB = dict(host='localhost', user='prcp', password=os.environ.get('PRCP_DB_PW', 'Prcp@2026'),
          database='prcp_db', charset='utf8mb4')
conn = pymysql.connect(**DB)
rows = pd.read_sql(
    'SELECT curve_date, theta0, theta1, theta2, theta3, lambda1, lambda2 '
    'FROM prcp_esg_curve_point WHERE source="ECB" AND is_deleted=0 ORDER BY curve_date', conn)
print('ECB 曲线日期数:', len(rows), '| 期限要求:', QUOTE_TENORS_MONTHS)


def svensson(r, T_months):
    T = np.asarray(T_months, dtype=float) / 12.0
    l1 = float(max(r['lambda1'], 1e-9))
    l2 = float(max(r['lambda2'], 1e-9))
    x1 = np.where(T > 1e-12, T / l1, 1e-12)
    x2 = np.where(T > 1e-12, T / l2, 1e-12)
    e1, e2 = np.exp(-x1), np.exp(-x2)
    H1 = np.where(x1 > 1e-12, (1 - e1) / x1, 1.0)
    H2 = np.where(x2 > 1e-12, (1 - e2) / x2, 1.0)
    return (float(r['theta0']) + float(r['theta1']) * H1
            + float(r['theta2']) * (H1 - e1) + float(r['theta3']) * (H2 - e2))


records = []
for _, r in rows.iterrows():
    pct = svensson(r, QUOTE_TENORS_MONTHS)
    for t, v in zip(QUOTE_TENORS_MONTHS, pct):
        records.append({'date': r['curve_date'], 'tenor_months': int(t), 'spot_percent': float(v)})

df = pd.DataFrame(records)
df['date'] = pd.to_datetime(df['date'])
df = df.sort_values(['date', 'tenor_months']).reset_index(drop=True)
df.to_csv('/tmp/cny_history_from_prcp.csv', index=False)
print('CSV 行数:', len(df), '| 日期数:', df.date.nunique(), '| 期限数:', df.tenor_months.nunique())

hist, obs = load_history('/tmp/cny_history_from_prcp.csv', grid_months=600,
                         max_source_tenor_months=600)
print('load_history OK: 网格期限数 =', hist.shape[1], '| 观测日期 =', hist.shape[0])
print('首行曲线（前 8 期限小数）:', np.round(hist.iloc[0, :8].values, 4).tolist())
