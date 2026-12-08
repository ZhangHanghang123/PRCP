import json
import torch

pack = torch.load("/opt/citideepalm/repo/engine/data/hjm_5f_36m_50.pt",
                   map_location="cpu", weights_only=False)
print("顶层 keys:", list(pack.keys()))
md = pack.get("metadata", {})
print("\nmetadata keys:", sorted(md.keys()))
print("factors:", md.get("factors"), "scenarios:", md.get("scenarios"),
      "months:", md.get("months"))

y = pack["yields"]
print("\nyields:", tuple(y.shape), y.dtype)

esg = pack.get("esg", {})
print("\nesg keys:", list(esg.keys()))
f = esg.get("factors")
if f is not None:
    print("esg.factors:", tuple(f.shape), f.dtype,
          "min=%.6f max=%.6f" % (float(f.min()), float(f.max())))
pca = esg.get("policy_pca")
if pca is not None:
    print("policy_pca keys:", list(pca.keys())[:10])
    for k, v in list(pca.items())[:4]:
        try:
            print("  ", k, tuple(v.shape), v.dtype)
        except Exception:
            print("  ", k, type(v))
print("\n其他 metadata 值:")
for k in ("initial_date", "calibration_start", "calibration_end",
          "calibration_weekly_label_start", "calibration_weekly_label_end",
          "source_quote_tenor_months", "reported_spot_grid_months",
          "internal_forward_grid_months", "policy_feature_count",
          "policy_pca_tenors", "quote_convention", "scenario_use",
          "production_approved", "real_bank_accepted"):
    if k in md:
        print(f"  {k} = {md[k]}")
