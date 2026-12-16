-- =====================================================================
-- 运营成本补录表（按月）
-- ---------------------------------------------------------------------
-- 用途：按月补录运营成本值与运营成本比例
--       供 citideepalm 账本引擎的 operating_cost 消费（引擎当前仅支持
--       固定月额 monthly_total，按月差异化需扩展引擎接口，见页面说明）
-- 口径：
--   period_month          月份（存当月 1 号，YYYY-MM-01）
--   operating_cost        运营成本值（元/月）
--   operating_cost_ratio  运营成本比例（小数，0.05 = 5%）
--   scheme_code           方案编码，GLOBAL = 全行通用
-- =====================================================================

SET @sql := IF(@exist=0,
'CREATE TABLE IF NOT EXISTS `prcp_operating_cost` (
  `id` VARCHAR(64) NOT NULL COMMENT ''主键 {scheme_code}_{YYYYMM}'',
  `scheme_id` BIGINT NULL COMMENT ''账户册方案ID'',
  `scheme_code` VARCHAR(32) NOT NULL DEFAULT ''GLOBAL'' COMMENT ''方案编码，GLOBAL=全行通用'',
  `period_month` DATE NOT NULL COMMENT ''月份（当月1号）'',
  `operating_cost` DECIMAL(20,4) NOT NULL DEFAULT 0.0000 COMMENT ''运营成本值（元/月）'',
  `operating_cost_ratio` DECIMAL(12,8) NULL COMMENT ''运营成本比例（小数，0.05=5%）'',
  `remark` VARCHAR(255) NULL COMMENT ''备注'',
  `status` VARCHAR(16) NOT NULL DEFAULT ''ACTIVE'' COMMENT ''状态'',
  `is_deleted` TINYINT(1) NOT NULL DEFAULT 0 COMMENT ''逻辑删除'',
  `created_by` BIGINT NULL COMMENT ''创建人'',
  `updated_by` BIGINT NULL COMMENT ''更新人'',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT ''创建时间'',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT ''更新时间'',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_scheme_month` (`scheme_code`, `period_month`, `is_deleted`),
  KEY `idx_period` (`period_month`),
  KEY `idx_scheme` (`scheme_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT=''运营成本补录表（按月）''',
'SELECT 1');

PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SELECT '建表 prcp_operating_cost' AS result;

SELECT COUNT(*) AS total_rows FROM prcp_operating_cost;
