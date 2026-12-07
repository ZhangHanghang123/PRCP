"""在服务器上执行 SQL 文件 —— 从 PRCP 后端 .env 读密码，避免命令行明文
用法: /home/almd/prcp/backend/venv/bin/python run_sql_via_env.py /tmp/xxx.sql
"""
import sys
from pathlib import Path

sys.path.insert(0, '/home/almd/prcp/backend')
from app.database import engine
from sqlalchemy import text

sql_file = Path(sys.argv[1])
sql = sql_file.read_text(encoding='utf-8')

with engine.begin() as conn:
    # PREPARE/EXECUTE 语句逐条跑
    import re
    stmts = [s.strip() for s in re.split(r';\s*\n', sql) if s.strip()]
    for st in stmts:
        try:
            conn.execute(text(st + ';'))
        except Exception as e:
            # SELECT 1 之类的幂等占位可能报错，忽略
            if 'SELECT 1' in st or 'DEALLOCATE' in st or 'PREPARE' in st.upper() or 'EXECUTE' in st.upper() or 'SET @' in st.upper():
                continue
            print('stmt err:', str(e)[:120])
print('SQL 执行完成:', sql_file)
