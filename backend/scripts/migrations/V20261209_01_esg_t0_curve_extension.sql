-- V20261209_01_esg_t0_curve_extension.sql
-- ESG 场景工厂 · 文件数据落库（T0 工作簿 / 中债曲线 / 账户配置）
--
-- 设计原则（按需求）：
--   1) T0 数据不新建表，在 prcp_data_basic 上做维度扩展
--   2) 曲线数据统一落在 prcp_esg_curve_point，扩表兼容参数化与点值两种口径
--   3) 文件存储的配置（accounts.json）必须有对应表
--
-- ═══════════════════════════════════════════════════════════════
-- ① prcp_data_basic 扩展：T0 维度
-- ═══════════════════════════════════════════════════════════════
-- 来源：citideepalm engine/data/t0/t0_correct_restored_checked.xlsx
--       sheet「资负测算数据表-初始化」(62 × 215)
-- 引擎读取契约（engine/src/prcp_alm/workbook_layout.py::_read_initialized_source）：
--   B 列(2)=数据日期  H 列(8)=系统编码  J 列(10)=项目名称
--   K 列(11)=当前余额  L 列(12)=加权平均利率
--   R..CF (18..84)   = 原始期限 66 桶本金
--   CF..ES (84..150) = 原始期限 66 桶对应加权平均利率
--   ET..HG (150..216)= 剩余期限 66 桶本金
-- 桶标签：1月..60月、10年、15年、20年、25年、30年、其他（66 个）
--
-- 存量 orig_*/rem_* 为 m1..m60 + y10/y15/y20/y30（64 桶），
-- 缺 25年 与 其他 → 本次补齐为 66 桶，与 T0 一一对应，无需分摊。

SET @exist := 0;

-- 1.1 补齐期限桶：25年 + 其他（其余桶已存在）
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN orig_y25    DECIMAL(20,4) NULL COMMENT ''原始期限25年本金'' AFTER orig_y30,
   ADD COLUMN orig_other  DECIMAL(20,4) NULL COMMENT ''原始期限其他本金'' AFTER orig_y25,
   ADD COLUMN rem_y25     DECIMAL(20,4) NULL COMMENT ''剩余期限25年本金'' AFTER rem_y30,
   ADD COLUMN rem_other   DECIMAL(20,4) NULL COMMENT ''剩余期限其他本金'' AFTER rem_y25',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 1.2 T0 期限利率分布（66 列）—— 引擎 t0_rates_65 的数据底座
SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN orig_rate_m1     DECIMAL(12,8) NULL COMMENT ''原始期限1月对应利率(小数)'',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN orig_rate_m2     DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m3     DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m4     DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m5     DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m6     DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m7     DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m8     DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m9     DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m10    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m11    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m12    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m13    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m14    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m15    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m16    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m17    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m18    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m19    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m20    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m21    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m22    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m23    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m24    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m25    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m26    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m27    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m28    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m29    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m30    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m31    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m32    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m33    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m34    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m35    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m36    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m37    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m38    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m39    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m40    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m41    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m42    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m43    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m44    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m45    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m46    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m47    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m48    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m49    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m50    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m51    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m52    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m53    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m54    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m55    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m56    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m57    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m58    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m59    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_m60    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_y10    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_y15    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_y20    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_y25    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_y30    DECIMAL(12,8) NULL,
   ADD COLUMN orig_rate_other  DECIMAL(12,8) NULL',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 1.3 T0 属性列 + 策略配置 + 溯源
SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN currency_code              VARCHAR(8)   NULL COMMENT ''币种代码(T0 E列)'',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN item_no                    VARCHAR(32)  NULL COMMENT ''项目编号(T0 F列)'',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN item_seq                   VARCHAR(32)  NULL COMMENT ''项目序号(T0 G列)''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN recon_name                 VARCHAR(128) NULL COMMENT ''核对名称(T0 I列)''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN paper_role                 VARCHAR(32)  NULL COMMENT ''策略角色(enterprise/liability...)''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN business_growth_rate_annual DECIMAL(12,8) NULL COMMENT ''年度业务增长率''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN t0_source_file             VARCHAR(255) NULL COMMENT ''T0 来源文件''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN t0_source_sheet            VARCHAR(64)  NULL COMMENT ''T0 来源 sheet''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_data_basic
   ADD COLUMN t0_source_sha256           CHAR(64)     NULL COMMENT ''T0 文件指纹''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- ═══════════════════════════════════════════════════════════════
-- ② prcp_esg_curve_point 扩展：兼容「参数化」与「点值」两种曲线口径
-- ═══════════════════════════════════════════════════════════════
-- 存量：curve_type 隐含 = SVENSSON（theta0..3 + lambda1..2），613 行
-- 新增：SPOT 点值行（中债 CSV：date, tenor_months, spot_percent，75459 行）
-- 约定：SVENSSON 行 tenor_months/spot_percent 为 NULL；SPOT 行 theta* 为 NULL

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_curve_point
   ADD COLUMN curve_type      VARCHAR(16)  NOT NULL DEFAULT ''SVENSSON'' COMMENT ''曲线口径：SVENSSON 参数化 / SPOT 点值''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_curve_point
   ADD COLUMN tenor_months    INT          NULL COMMENT ''期限（月），SPOT 行有效''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_curve_point
   ADD COLUMN spot_percent    DECIMAL(20,9) NULL COMMENT ''即期收益率（%），SPOT 行有效''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_curve_point
   ADD COLUMN quote_convention VARCHAR(128) NULL COMMENT ''报价口径声明''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_curve_point
   ADD COLUMN source_file     VARCHAR(255) NULL COMMENT ''来源文件''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_curve_point
   ADD COLUMN source_sha256   CHAR(64)     NULL COMMENT ''来源文件指纹''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 唯一键：同一日期 + 源 + 口径 + 期限不重复（参数化行 tenor_months 为 NULL，MySQL 唯一索引允许多个 NULL）
SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_curve_point
   ADD UNIQUE KEY uk_curve_point (curve_date, source, curve_type, tenor_months)''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_curve_point
   ADD KEY idx_curve_src_type (source, curve_type, tenor_months, curve_date)',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- ═══════════════════════════════════════════════════════════════
-- ③ 新建 prcp_esg_account_config：citideepalm accounts.json 的系统表
-- ═══════════════════════════════════════════════════════════════
-- 来源：citideepalm engine/config/accounts.json
--   全局：horizon_months / valuation_basis / growth_convention /
--         interest_mode / roe_add_dividends / operating_cost / dividends
--   账户：account_code / paper_role / business_growth_rate_annual / model_controlled

SET @exist := 0;
SET @sql := IF(@exist=0,
'CREATE TABLE prcp_esg_account_config (
    id                          BIGINT AUTO_INCREMENT PRIMARY KEY,
    config_version              VARCHAR(32)  NOT NULL DEFAULT ''v1'' COMMENT ''配置版本'',
    horizon_months              INT          NULL COMMENT ''模拟期限（月）'',
    valuation_basis             VARCHAR(32)  NULL COMMENT ''估值基准'',
    growth_convention           VARCHAR(64)  NULL COMMENT ''增长约定'',
    interest_mode               VARCHAR(64)  NULL COMMENT ''计息模式'',
    new_business_interest_rule  VARCHAR(128) NULL COMMENT ''新业务计息规则'',
    roe_add_dividends            TINYINT(1)   NULL COMMENT ''ROE 是否含分红'',
    operating_cost_monthly      DECIMAL(20,4) NULL COMMENT ''月度经营成本'',
    dividend_payout_ratio       DECIMAL(12,8) NULL COMMENT ''派息率''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN account_code             VARCHAR(32)  NOT NULL COMMENT ''账户/科目编码'',
   ADD COLUMN paper_role               VARCHAR(32)  NULL COMMENT ''策略角色''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN business_growth_rate_annual DECIMAL(12,8) NULL COMMENT ''年度业务增长率''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN model_controlled         TINYINT(1)   NULL COMMENT ''是否模型受控账户''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN config_file              VARCHAR(255) NULL COMMENT ''来源配置文件''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN config_sha256            CHAR(64)     NULL COMMENT ''配置文件指纹''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN remark                   VARCHAR(255) NULL COMMENT ''备注''',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @exist := 0;
SET @sql := IF(@exist=0,
'ALTER TABLE prcp_esg_account_config
   ADD COLUMN is_deleted               TINYINT(1)   NOT NULL DEFAULT 0,
   ADD COLUMN created_by               BIGINT       NULL,
   ADD COLUMN updated_by               BIGINT       NULL,
   ADD COLUMN created_at               DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
   ADD COLUMN updated_at               DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
   ADD UNIQUE KEY uk_cfg_account (config_version, account_code),
   ADD KEY idx_cfg_role (config_version, paper_role)',
'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
