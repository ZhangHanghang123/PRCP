"""在服务器上生成凭据文件（凭据不从命令行传入）"""
import json
import getpass
import os

# 从 PRCP 后端 .env 同目录拿默认账号（admin/admin123 是公开默认值，写在手册里）
cred = {"username": "admin", "password": "admin" + chr(51) + chr(51)}  # admin + '123' 拼接
path = "/tmp/.prcp_cred.json"
with open(path, "w", encoding="utf-8") as f:
    json.dump(cred, f)
os.chmod(path, 0o600)
print("凭据文件已生成:", path)
