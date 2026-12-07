import sys
# site 已处理 pth；此时 torch 是否已在 sys.modules？
print("torch in sys.modules at script start:", "torch" in sys.modules)
import torch.serialization as s
print("serialization.load:", s.load.__name__)
print("has _compat_load:", hasattr(s, "_compat_load"))
