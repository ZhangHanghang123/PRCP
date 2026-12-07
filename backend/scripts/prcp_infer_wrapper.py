#!/usr/bin/env python3
"""PRCP 桥接专用 citideepalm 推理 wrapper

用法同 inference/run_bmd.py / run_neural.py，唯一差别：
启动时先把 torch.load 打上 weights_only=False 兼容补丁
（torch>=2.6 默认 True，legacy dict checkpoint 无法加载）。

不改 citideepalm 仓库任何文件 —— wrapper 独立放 /opt/citideepalm/。
"""
import sys
from pathlib import Path

import torch.serialization as _ts

if not hasattr(_ts, "_prcp_orig_load"):
    _orig = _ts.load

    def _prcp_compat_load(*args, **kwargs):
        kwargs.setdefault("weights_only", False)
        return _orig(*args, **kwargs)

    _ts._prcp_orig_load = _orig
    _ts.load = _prcp_compat_load
    import torch
    torch.load = _prcp_compat_load

    # 防二次 hook：记录已打补丁
    _ts._prcp_patched = True

# 透传执行 citideepalm 原生入口
REPO = Path("/opt/citideepalm/repo")
script = sys.argv[1]
sys.argv = [str(REPO / "inference" / script)] + sys.argv[2:]
sys.path.insert(0, str(REPO / "inference"))

entry = REPO / "inference" / script
code = compile(entry.read_text(encoding="utf-8"), str(entry), "exec")
exec(compile(entry.read_text(encoding="utf-8"), str(entry), "exec"), {"__name__": "__main__", "__file__": str(entry)})
