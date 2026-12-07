"""在服务器上执行桥接建表 DDL —— 从 PRCP .env 读连接，逐条执行"""
import sys
from pathlib import Path

sys.path.insert(0, '/home/almd/prcp/backend')
from app.database import engine
from sqlalchemy import text

sql_file = Path(sys.argv[1])
sql = sql_file.read_text(encoding='utf-8')

# 按 PREPARE/EXECUTE 分块，把每个 CREATE 的 @sql 提取出来直接执行
import re
blocks = re.findall(
    r"SET @sql := IF\(@exist=0,\s*\n?\s*'(.*?)',\s*\n?\s*'SELECT 1'\);",
    sql, re.S)
print(f'提取到 {len(blocks)} 个建表块')
with engine.begin() as conn:
    for i, ddl in enumerate(blocks, 1):
        # SQL 单引号转义还原
        ddl = ddl.replace("''", "'")
        tname = re.search(r'CREATE TABLE (\w+)', ddl)
        try:
            conn.execute(text(ddl))
            print(f'  [{i}] 建表 {tname.group(1) if tname else "?"} OK')
        except Exception as e:
            msg = str(e)
            if 'already exists' in msg or '1050' in msg:
                print(f'  [{i}] {tname.group(1) if tname else "?"} 已存在，跳过')
            else:
                print(f'  [{i}] 失败: {msg[:120]}')
print('完成')
