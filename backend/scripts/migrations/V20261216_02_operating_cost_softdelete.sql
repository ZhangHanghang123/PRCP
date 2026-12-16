-- =====================================================================
-- 运营成本补录表：软删后可重录同月
-- ---------------------------------------------------------------------
-- 问题：原唯一键 uk_scheme_month(scheme_code, period_month, is_deleted)
--       在「软删后重录同月」场景下，主键 id = {scheme_code}_{YYYYMM}
--       未变，导致 INSERT 直接撞主键（1062），用户无法重录被删过的月份。
--
-- 修法：
--   1) 唯一键纳入 id 段，允许同一 scheme+month 下存在多条软删记录
--   2) 软删时把 id 改写为 {原id}#DEL{时间戳}，主键不冲突且历史可追溯
-- =====================================================================

SET @sql := IF(@exist=0,
'ALTER TABLE `prcp_operating_cost`
   DROP INDEX `uk_scheme_month`,
   ADD UNIQUE KEY `uk_scheme_month_id` (`scheme_code`, `period_month`, `is_deleted`, `id`)',
'SELECT 1');

PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SELECT '唯一键改为 uk_scheme_month_id' AS result;

SHOW INDEX FROM prcp_operating_cost;
