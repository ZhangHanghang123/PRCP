"""torch>=2.6 checkpoint 兼容补丁（citideepalm venv 环境级）

背景：PyTorch 2.6 起 torch.load 默认 weights_only=True，会拒绝加载
legacy dict-of-tensors checkpoint（训练脚本 run_prcp_bme_bmc.py 自带
load_tensor_checkpoint 兼容，但推理入口 run_bmd.py / common.py 用裸
torch.load，没有兼容层）。

本补丁在 Python 解释器启动时（sitecustomize 机制）自动生效：
把 torch.load 的默认 weights_only 恢复为 False。仅影响本 venv，
不修改 citideepalm 仓库代码。

安全说明：本 venv 只跑本机受信的 checkpoint（训练脚本产出）。
"""
import torch

_orig_load = torch.load


def _patched_load(*args, **kwargs):
    if "weights_only" not in kwargs:
        kwargs["weights_only"] = False
    return _orig_load(*args, **kwargs)


torch.load = _patched_load
