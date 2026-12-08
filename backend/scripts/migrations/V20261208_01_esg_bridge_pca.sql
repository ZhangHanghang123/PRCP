-- V20261208_01_esg_bridge_pca.sql
-- ESG 桥接：PCA 因子分析落库（生成时一次性解析自 market.pt）
--
-- 数据来源：citideepalm market.pt 的 esg.policy_pca
--   components_  (3, 180)   三个主成分在 1~180 月期限上的载荷
--   mean_        (180,)     平均收益率曲线
--   _explained_variance_ratio_ (3,)  解释方差占比
--
-- 因子命名采用金融惯例（level/slope/curvature），实际符号由 PCA 决定，
-- 展示时以载荷形态为准。

SET @exist := 0;
SET @sql := IF(@exist=0,
'CREATE TABLE prcp_esg_bridge_pca (
    id                       BIGINT AUTO_INCREMENT PRIMARY KEY,
    package_id               INT            NOT NULL COMMENT ''桥接包 ID'',
    factor_index             TINYINT        NOT NULL COMMENT ''主成分序号 1..3'',
    factor_label             VARCHAR(32)    NOT NULL DEFAULT '''' COMMENT ''level/slope/curvature'',
    tenor_months             INT            NOT NULL COMMENT ''期限（月）1..180'',
    loading                  DECIMAL(20,10) NULL COMMENT ''主成分载荷'',
    mean_rate                DECIMAL(20,10) NULL COMMENT ''该期限平均收益率（小数）'',
    explained_variance_ratio DECIMAL(12,10) NULL COMMENT ''解释方差占比'',
    created_at               DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_pkg_factor (package_id, factor_index),
    KEY idx_pkg_tenor  (package_id, tenor_months)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT=''ESG桥接 PCA 因子分析''',
'SELECT 1');
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
