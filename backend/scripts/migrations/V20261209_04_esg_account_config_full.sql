-- V20261209_04_esg_account_config_full.sql
-- 补齐 accounts.json 的全部字段，使引擎配置可从库完整重建（不依赖文件）
--
-- 新增：① prcp_esg_account_config 补全局标量与储备规则字段
--       ② 新表 prcp_esg_decision_bucket（decision_bucket_layout：65 个决策档）
--       ③ prcp_esg_account_config 补 decision_bucket_allocation

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN amount_unit                    VARCHAR(16)   NULL COMMENT ''金额单位''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN cash_topup_enabled             TINYINT(1)    NULL COMMENT ''是否允许现金补足''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN minimum_cash_cny               DECIMAL(20,4) NULL COMMENT ''最低现金保有(CNY元)''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN dividend_enabled               TINYINT(1)    NULL COMMENT ''是否分红''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN dividend_profit_threshold      DECIMAL(12,8) NULL COMMENT ''分红利润门槛''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN dividend_cap_to_available_cash TINYINT(1)    NULL COMMENT ''分红是否受可用现金上限约束''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN dividend_minimum_cash_retained DECIMAL(20,4) NULL COMMENT ''分红后最低留存现金''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN dividend_require_positive_equity TINYINT(1)  NULL COMMENT ''分红是否要求权益为正''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN reserve_account_code           VARCHAR(32)   NULL COMMENT ''准备金账户编码''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN reserve_deposit_account_codes  JSON          NULL COMMENT ''存款账户编码列表''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN reserve_principal_ratio        DECIMAL(12,8) NULL COMMENT ''准备金计提比例''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN reserve_annual_interest_rate   DECIMAL(12,8) NULL COMMENT ''准备金年化利率''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN decision_bucket_allocation     VARCHAR(64)   NULL COMMENT ''长桶本金分摊规则''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- ② 决策档（decision_bucket_layout）
SET @exist := 0;
SET @sql := IF(@exist=0,
'CREATE TABLE prcp_esg_decision_bucket (
    id                       BIGINT AUTO_INCREMENT PRIMARY KEY,
    config_version           VARCHAR(32)  NOT NULL DEFAULT ''v1'' COMMENT ''配置版本'',
    bucket_index             INT          NOT NULL COMMENT ''档位序号 1..65'',
    label                    VARCHAR(16)  NOT NULL COMMENT ''档位标签（1M..30Y）'',
    month_from               INT          NOT NULL COMMENT ''起始月'',
    month_to                 INT          NOT NULL COMMENT ''结束月'',
    is_long_bucket           TINYINT(1)   NOT NULL DEFAULT 0 COMMENT ''是否为长桶'',
    long_bucket_allocation   VARCHAR(64)  NULL COMMENT ''长桶分摊规则'',
    remark                   VARCHAR(255) NULL COMMENT ''备注'',
    is_deleted               TINYINT(1)   NOT NULL DEFAULT 0,
    created_by               BIGINT       NULL,
    updated_by               BIGINT       NULL,
    created_at               DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at               DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_cfg_bucket (config_version, bucket_index)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT=''ESG 决策档位配置（accounts.json decision_bucket_layout）''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
