-- ═══════════════════════════════════════════════════════════════════════════
-- V20261215_02_sim_growth_float_range.sql
-- 新业务模拟 · 增长配置增加「浮动范围」
--
-- 需求（2026-12-15）：
--   「上栏 · 新业务增长配置」中增加一个浮动范围：下拉选择
--     1 = 浮动比例（后跟百分比输入）
--     2 = 绝对金额（后跟金额输入）
--   该选项框住未来的业务浮动范围，上下浮动不能超过控制。
--
-- 语义定义（本实现的口径，与前端 Tooltip 一致）：
--   约束对象 = **每月新业务净投放额**（add，可正可负；负数 = 缩表场景）
--   浮动比例(1)：|add| ≤ 上月末该节点余额 × float_value%
--   绝对金额(2)：|add| ≤ float_value × float_unit 换算系数
--   超限时截断到 ±上限（上下浮动对称受限）。
--   float_value 为空或 0 → 不限制（保证存量方案行为完全不变）。
--
-- 三列独立于增长方式：
--   float_type / float_value / float_unit
--   （amount_unit 仍只服务于增长方式 2/4 的绝对值参数，避免口径串味）
-- ═══════════════════════════════════════════════════════════════════════════

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_sim_growth_config
   ADD COLUMN float_type  TINYINT(1)   NOT NULL DEFAULT 1 COMMENT ''浮动范围类型 (1=浮动比例, 2=绝对金额)''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_sim_growth_config
   ADD COLUMN float_value DECIMAL(20,4) NULL COMMENT ''浮动范围值（比例%或金额），NULL/0 表示不限制''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_sim_growth_config
   ADD COLUMN float_unit  VARCHAR(16)  NULL COMMENT ''浮动范围金额单位 (WAN=万元 / YI=亿元)，float_type=2 时有效''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- ── 字典：浮动范围类型 ───────────────────────────────────────────────────────
DELETE FROM sys_dict WHERE dict_type = 'PRCP_SIM_FLOAT_TYPE';

INSERT INTO sys_dict
  (dict_type, dict_key, dict_label, color, sort_order, status, description, created_by, updated_by)
VALUES
  ('PRCP_SIM_FLOAT_TYPE', '1', '浮动比例', 'blue',   10, 'ACTIVE',
   '浮动范围类型1：浮动比例 — 每月新业务净投放额上限 = 上月末该节点余额 × 本比例%', 1, 1),
  ('PRCP_SIM_FLOAT_TYPE', '2', '绝对金额', 'orange', 20, 'ACTIVE',
   '浮动范围类型2：绝对金额 — 每月新业务净投放额上限 = 本金额（按 WAN/YI 换算）', 1, 1);

-- ── 校验 ────────────────────────────────────────────────────────────────────
SELECT 'sys_dict PRCP_SIM_FLOAT_TYPE' AS chk, COUNT(*) AS cnt,
       '2 项：1=浮动比例 2=绝对金额' AS expect
FROM sys_dict WHERE dict_type = 'PRCP_SIM_FLOAT_TYPE' AND is_deleted = 0;

SELECT dict_key, dict_label, color, description FROM sys_dict
WHERE dict_type = 'PRCP_SIM_FLOAT_TYPE' AND is_deleted = 0 ORDER BY sort_order;

SELECT COUNT(*) AS total_growth_cfg,
       SUM(float_value IS NOT NULL AND float_value > 0) AS limited_nodes
FROM prcp_sim_growth_config WHERE is_deleted = 0;
