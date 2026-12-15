#!/usr/bin/env python3
"""浮动范围约束的引擎级验证：直接调 compute_month_new_v2 检验截断行为

注意：rhythm_weight 是百分比（8.3333 表示 8.3333%），
      add = year_target × rhythm_weight / 100
      故 year_target=1e9, weight=8.3333 → add = 83,333,000
"""
import sys

sys.path.insert(0, "/home/almd/prcp/backend")
from app.services.calculate_engine.new_business.engine import compute_month_new_v2

W = 8.3333
YT = 1_000_000_000        # 年目标增量 10 亿
BB = 1_000_000_000        # 上月末余额 10 亿
RAW = YT * W / 100.0      # 未约束时的当月投放 = 83,333,000

print("=== 浮动范围约束验证 ===")
print(f"基准：年目标 {YT:,} × 节奏 {W}% = 未约束投放 {RAW:,.2f}\n")

# 场景 1：不设浮动范围 → 不截断（存量方案行为不变）
add, rel, mn = compute_month_new_v2(
    growth_type=1, base_balance=BB, year_target=YT,
    rhythm_weight=W, release=0, float_value=None)
print(f"1) 无浮动范围      : add={add:,.2f}")
assert abs(add - RAW) < 1, "无约束时不应截断"

# 场景 2：浮动比例 5%（上限 = 10 亿 × 5% = 5000 万 < 投放 8333 万 → 截断）
add, _, _ = compute_month_new_v2(
    growth_type=1, base_balance=BB, year_target=YT,
    rhythm_weight=W, release=0, float_type=1, float_value=5)
print(f"2) 浮动比例 5%     : add={add:,.2f}  (上限 50,000,000)")
assert abs(add - 50_000_000) < 1, "应截断到上限"

# 场景 3：浮动比例 50%（上限 5 亿 > 投放 8333 万 → 不截断）
add, _, _ = compute_month_new_v2(
    growth_type=1, base_balance=BB, year_target=YT,
    rhythm_weight=W, release=0, float_type=1, float_value=50)
print(f"3) 浮动比例 50%    : add={add:,.2f}  (上限 500,000,000，未超限)")
assert abs(add - RAW) < 1, "未超限不应截断"

# 场景 4：绝对金额 1000 万（WAN → ×1e4 = 1 亿元上限 → 截断）
add, _, _ = compute_month_new_v2(
    growth_type=1, base_balance=BB, year_target=YT,
    rhythm_weight=W, release=0, float_type=2, float_value=1000,
    float_unit_scale=1e4)
print(f"4) 绝对金额 1000 万 : add={add:,.2f}  (上限 10,000,000)")
assert abs(add - 10_000_000) < 1, "应截断到 1000 万"

# 场景 5：绝对金额 1 亿元（YI → ×1e8 = 10 亿元上限 → 不截断）
add, _, _ = compute_month_new_v2(
    growth_type=1, base_balance=BB, year_target=YT,
    rhythm_weight=W, release=0, float_type=2, float_value=1,
    float_unit_scale=1e8)
print(f"5) 绝对金额 1 亿   : add={add:,.2f}  (上限 100,000,000，未超限)")
assert abs(add - RAW) < 1, "未超限不应截断"

# 场景 6：负向（缩表）同样受限 —— 上限对称
add, _, _ = compute_month_new_v2(
    growth_type=4, base_balance=BB, year_target=-YT,
    rhythm_weight=W, release=0, float_type=1, float_value=5)
print(f"6) 缩表 + 比例 5%  : add={add:,.2f}  (应为 -50,000,000，负向对称受限)")
assert abs(add + 50_000_000) < 1, "负向应截断到 -上限"

# 场景 7：float_value=0 → 不限制
add, _, _ = compute_month_new_v2(
    growth_type=1, base_balance=BB, year_target=YT,
    rhythm_weight=W, release=0, float_type=1, float_value=0)
print(f"7) float_value=0    : add={add:,.2f}  (0 视为不限制)")
assert abs(add - RAW) < 1, "0 应视为不限制"

# 场景 8：float_type=0（不限制）→ 即使 float_value 有值也不约束
add, _, _ = compute_month_new_v2(
    growth_type=1, base_balance=BB, year_target=YT,
    rhythm_weight=W, release=0, float_type=0, float_value=5)
print(f"8) float_type=0     : add={add:,.2f}  (类型=不限制，即使有值也不约束)")
assert abs(add - RAW) < 1, "float_type=0 应完全跳过约束"

print("\n✓ 全部 8 个场景通过：上下对称、不设即不限制、类型 0 明确跳过、比例/绝对额都生效")
