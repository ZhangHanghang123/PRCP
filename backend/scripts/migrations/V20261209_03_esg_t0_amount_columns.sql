-- V20261209_03_esg_t0_amount_columns.sql
-- T0 口径金额与利率独立成列（与 PRCP 现有主数据口径并存，不互相覆盖）
--
-- 背景：prcp_data_basic 的 current_balance / avg_balance / weighted_rate /
--   interest_amount 来自中信基础数据（PRCP 权威口径），与 T0 快照口径数值不同
--   （例：S010101040000  DB 201,340,076,281.32 vs T0 201,348,873,699.38）。
--   若直接覆盖会污染 PRCP 主数据，故新增 t0_* 列并存，保留双口径可追溯。

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN t0_current_balance DECIMAL(20,4) NULL COMMENT ''T0 口径当前余额(元)''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN t0_avg_balance     DECIMAL(20,4) NULL COMMENT ''T0 口径月均余额''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN t0_weighted_rate   DECIMAL(12,8) NULL COMMENT ''T0 口径加权平均利率(小数)''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN t0_interest_amount DECIMAL(20,4) NULL COMMENT ''T0 口径平均利息收支''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN t0_risk_weight    DECIMAL(12,8) NULL COMMENT ''T0 口径风险权重''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN t0_asf_rsf        DECIMAL(12,8) NULL COMMENT ''T0 口径可用稳定资金比率''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN t0_hqla_factor    DECIMAL(12,8) NULL COMMENT ''T0 口径合格优质流动性资产折算系数''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
