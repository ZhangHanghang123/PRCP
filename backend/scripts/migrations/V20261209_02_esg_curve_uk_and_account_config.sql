-- V20261209_02_esg_curve_uk_and_account_config.sql
-- 修正 V20261209_01 的两处问题：
--   ① prcp_esg_curve_point 存量唯一键 uk_curve(source, curve_date, is_deleted)
--      与 SPOT 点值行冲突（同日期同源 16 个期限）→ 扩展 tenor_months
--   ② prcp_esg_account_config 建表语句缺右括号 → 重建

-- ① 唯一键扩展
SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_curve_point DROP INDEX uk_curve',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_curve_point ADD UNIQUE KEY uk_curve (source, curve_date, is_deleted, tenor_months)',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- ② 账户配置表（整体建表）
SET @exist := 0;
SET @sql := IF(@exist=0,
'CREATE TABLE prcp_esg_account_config (
    id                          BIGINT AUTO_INCREMENT PRIMARY KEY,
    config_version              VARCHAR(32)   NOT NULL DEFAULT ''v1'' COMMENT ''配置版本'',
    account_code                VARCHAR(32)   NOT NULL COMMENT ''账户/科目编码'',
    paper_role                  VARCHAR(32)   NULL COMMENT ''策略角色'',
    business_growth_rate_annual DECIMAL(12,8) NULL COMMENT ''年度业务增长率'',
    model_controlled            TINYINT(1)    NULL COMMENT ''是否模型受控账户'',
    horizon_months              INT           NULL COMMENT ''模拟期限（月）'',
    valuation_basis             VARCHAR(32)   NULL COMMENT ''估值基准'',
    growth_convention           VARCHAR(64)   NULL COMMENT ''增长约定'',
    interest_mode               VARCHAR(64)   NULL COMMENT ''计息模式'',
    new_business_interest_rule  VARCHAR(128)  NULL COMMENT ''新业务计息规则'',
    roe_add_dividends           TINYINT(1)    NULL COMMENT ''ROE 是否含分红'',
    operating_cost_monthly      DECIMAL(20,4) NULL COMMENT ''月度经营成本'',
    dividend_payout_ratio       DECIMAL(12,8) NULL COMMENT ''派息率'',
    config_file                 VARCHAR(255)  NULL COMMENT ''来源配置文件'',
    config_sha256               CHAR(64)      NULL COMMENT ''配置文件指纹'',
    remark                      VARCHAR(255)  NULL COMMENT ''备注'',
    is_deleted                  TINYINT(1)    NOT NULL DEFAULT 0,
    created_by                  BIGINT        NULL,
    updated_by                  BIGINT        NULL,
    created_at                  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at                  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_cfg_account (config_version, account_code),
    KEY idx_cfg_role (config_version, paper_role)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT=''ESG 账户策略配置（citideepalm accounts.json）''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
