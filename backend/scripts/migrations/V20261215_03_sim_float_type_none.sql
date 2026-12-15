-- ═══════════════════════════════════════════════════════════════════════════
-- V20261215_03_sim_float_type_none.sql
-- 浮动范围类型增加第 3 个选项：0 = 不限制；默认值改为 0
--
-- 需求（2026-12-15 追加）：
--   下拉选项在 1=浮动比例、2=绝对金额 的基础上增加 0=不限制，默认值给「不限制」。
--
-- 口径：
--   float_type=0 → 不限制，float_value / float_unit 强制清空（NULL）
--   float_type=1 → 浮动比例，float_value 为百分数
--   float_type=2 → 绝对金额，float_value 为金额（按 float_unit 换算）
--   注：float_value 为空或 0 时引擎同样视为不限制（双保险）
-- ═══════════════════════════════════════════════════════════════════════════

-- 列默认值 1 → 0
SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_sim_growth_config
   MODIFY COLUMN float_type TINYINT(1) NOT NULL DEFAULT 0
   COMMENT ''浮动范围类型 (0=不限制, 1=浮动比例, 2=绝对金额)''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 字典：重建为三项（含 0=不限制）
DELETE FROM sys_dict WHERE dict_type = 'PRCP_SIM_FLOAT_TYPE';

INSERT INTO sys_dict
  (dict_type, dict_key, dict_label, color, sort_order, status, description, created_by, updated_by)
VALUES
  ('PRCP_SIM_FLOAT_TYPE', '0', '不限制',   'default', 5,  'ACTIVE',
   '浮动范围类型0：不限制 — 每月新业务净投放额不受约束（默认）', 1, 1),
  ('PRCP_SIM_FLOAT_TYPE', '1', '浮动比例', 'blue',    10, 'ACTIVE',
   '浮动范围类型1：浮动比例 — 每月新业务净投放额上限 = 上月末该节点余额 × 本比例%', 1, 1),
  ('PRCP_SIM_FLOAT_TYPE', '2', '绝对金额', 'orange',  20, 'ACTIVE',
   '浮动范围类型2：绝对金额 — 每月新业务净投放额上限 = 本金额（按 WAN/YI 换算）', 1, 1);

-- ── 校验（字典部分独立提交，避免后续校验失败牵连回滚）──
SELECT 'sys_dict PRCP_SIM_FLOAT_TYPE' AS chk, COUNT(*) AS cnt,
       '3 项：0=不限制 1=浮动比例 2=绝对金额' AS expect
FROM sys_dict WHERE dict_type = 'PRCP_SIM_FLOAT_TYPE' AND is_deleted = 0;

SELECT dict_key, dict_label, color, sort_order FROM sys_dict
WHERE dict_type = 'PRCP_SIM_FLOAT_TYPE' AND is_deleted = 0 ORDER BY sort_order;

SELECT float_type, COUNT(*) AS cnt
FROM prcp_sim_growth_config WHERE is_deleted = 0 GROUP BY float_type ORDER BY float_type;
