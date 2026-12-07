import torch
print("load name:", torch.load.__name__)
state = torch.load("/opt/citideepalm/repo/training/runs/bmd/bmd_policy.pt",
                   map_location="cpu")
print("bmd keys:", list(state.keys())[:4])
print("patch OK, checkpoint loadable")
