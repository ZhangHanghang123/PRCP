-- V20261209_05_esg_t0_bank_batch.sql
-- 补 T0 的银行号与批次号（T0 工作簿 C/D 列），使导出的 T0 工作簿完全保真

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN bank_no   VARCHAR(32) NULL COMMENT ''银行号(T0 C列)''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN batch_no  VARCHAR(32) NULL COMMENT ''批次号(T0 D列)''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
