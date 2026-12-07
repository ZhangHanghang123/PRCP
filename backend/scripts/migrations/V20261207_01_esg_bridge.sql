-- ============================================================
-- PRCP ↔ citideepalm ESG 桥接表  V20261207_01
-- 幂等：可重复执行（information_schema 判断）
-- ============================================================

-- ① 桥接包：一次「导出→生成→落库」的产物（market .pt）
SET @t := 'prcp_esg_bridge_package';
SET @exist := (SELECT COUNT(*) FROM information_schema.tables
               WHERE table_schema=DATABASE() AND table_name=@t);
SET @sql := IF(@exist=0,
  'CREATE TABLE prcp_esg_bridge_package (
     id                BIGINT AUTO_INCREMENT PRIMARY KEY,
     package_code      VARCHAR(40)  NOT NULL COMMENT '桥接包编码 BRG_xxx',
     scheme_id         BIGINT       NULL     COMMENT '关联 PRCP ESG 方案（可空=手工触发）',
     source_csv_path   VARCHAR(512) NOT NULL COMMENT '导出的 16 期限历史 CSV 路径',
     market_pt_path    VARCHAR(512) NULL     COMMENT 'citideepalm 产出的 market .pt 路径',
     generator         VARCHAR(64)  NULL     COMMENT 'CNY_forward_HJM_PCA_5f_research',
     currency          VARCHAR(8)   NOT NULL DEFAULT ''CNY'' ,
     units             VARCHAR(32)  NULL     COMMENT 'annual_decimal_yield',
     horizon_months    INT          NULL,
     n_scenarios       INT          NULL,
     n_factors         INT          NULL,
     seed              BIGINT       NULL,
     tenor_count       INT          NULL     COMMENT '产出期限点数（360）',
     paths_shape_json  JSON         NULL     COMMENT '[N, T+1, 360]',
     metadata_json     JSON         NULL     COMMENT 'citideepalm metadata 全量',
     y1m_mean          DOUBLE       NULL     COMMENT '抽检：1M 期限终值均值（年化小数）',
     y30y_mean         DOUBLE       NULL     COMMENT '抽检：30Y 期限终值均值',
     y1m_p10           DOUBLE       NULL,
     y1m_p50           DOUBLE       NULL,
     y1m_p90           DOUBLE       NULL,
     file_bytes        BIGINT       NULL,
     status            VARCHAR(16)  NOT NULL DEFAULT ''RUNNING'' COMMENT 'RUNNING/SUCCESS/FAILED',
     error_message     TEXT         NULL,
     duration_ms       INT          NULL,
     created_by        BIGINT       NULL,
     created_at        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
     UNIQUE KEY uk_pkg_code (package_code),
     KEY idx_scheme (scheme_id),
     KEY idx_status (status)
   ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT=''citideepalm 情景包（PRCP 桥接）''',
  'SELECT 1');
PREPARE st FROM @sql; EXECUTE st; DEALLOCATE PREPARE st;

-- ② 推理结果：一次 citideepalm 推理的解析结果
SET @t := 'prcp_esg_bridge_result';
SET @exist := (SELECT COUNT(*) FROM information_schema.tables
               WHERE table_schema=DATABASE() AND table_name=@t);
SET @sql := IF(@exist=0,
  'CREATE TABLE prcp_esg_bridge_result (
     id              BIGINT AUTO_INCREMENT PRIMARY KEY,
     result_code     VARCHAR(40)  NOT NULL COMMENT 'BRGR_xxx',
     package_id      BIGINT       NOT NULL COMMENT '关联桥接包',
     run_mode        VARCHAR(16)  NOT NULL DEFAULT ''bmd'' COMMENT 'bmd / neural',
     scenario_index  INT          NOT NULL DEFAULT 0,
     horizon_months  INT          NULL,
     output_dir      VARCHAR(512) NULL     COMMENT 'citideepalm 输出目录',
     status          VARCHAR(16)  NOT NULL DEFAULT ''RUNNING'',
     error_message   TEXT         NULL,
     duration_ms     INT          NULL,
     created_by      BIGINT       NULL,
     created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
     UNIQUE KEY uk_res_code (result_code),
     KEY idx_package (package_id)
   ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT=''citideepalm 推理结果（PRCP 桥接）''',
  'SELECT 1');
PREPARE st FROM @sql; EXECUTE st; DEALLOCATE PREPARE st;

-- ③ 推理月度明细：解析 post.csv（每账户每月一行）
SET @t := 'prcp_esg_bridge_month';
SET @exist := (SELECT COUNT(*) FROM information_schema.tables
               WHERE table_schema=DATABASE() AND table_name=@t);
SET @sql := IF(@exist=0,
  'CREATE TABLE prcp_esg_bridge_month (
     id              BIGINT AUTO_INCREMENT PRIMARY KEY,
     result_id       BIGINT       NOT NULL,
     month_no        INT          NOT NULL COMMENT '引擎月份（1..H）',
     account_code    VARCHAR(32)  NOT NULL COMMENT '引擎账户代码',
     account_id      VARCHAR(64)  NULL,
     balance         DOUBLE       NULL     COMMENT '月末余额（元）',
     principal_p01   DOUBLE       NULL,
     principal_p65   DOUBLE       NULL     COMMENT '第 65 桶（30Y）本金',
     interest_m      DOUBLE       NULL     COMMENT '当月利息',
     created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
     KEY idx_result (result_id, month_no),
     KEY idx_acct (account_code)
   ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT=''推理月度账户明细''',
  'SELECT 1');
PREPARE st FROM @sql; EXECUTE st; DEALLOCATE PREPARE st;

-- ④ 期末摘要：解析 final_balance_sheet.csv
SET @t := 'prcp_esg_bridge_final';
SET @exist := (SELECT COUNT(*) FROM information_schema.tables
               WHERE table_schema=DATABASE() AND table_name=@t);
SET @sql := IF(@exist=0,
  'CREATE TABLE prcp_esg_bridge_final (
     id              BIGINT AUTO_INCREMENT PRIMARY KEY,
     result_id       BIGINT       NOT NULL,
     account_code    VARCHAR(32)  NOT NULL,
     balance         DOUBLE       NULL,
     principal_total DOUBLE       NULL,
     interest_total  DOUBLE       NULL,
     created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
     KEY idx_result (result_id)
   ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT=''推理期末账户摘要''',
  'SELECT 1');
PREPARE st FROM @sql; EXECUTE st; DEALLOCATE PREPARE st;
