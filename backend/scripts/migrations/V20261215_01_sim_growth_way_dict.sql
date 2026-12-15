-- ═══════════════════════════════════════════════════════════════════════════
-- V20261215_01_sim_growth_way_dict.sql
-- 新业务模拟 · 「是否模型测算」改名为「新业务增长方式」
--
-- 背景（与 Java 版 prcp-java 对齐）：
--   Java 版 v2.1 起，prcp_sim_node_config.is_model_calc 的业务语义不再是
--   「是否参与测算」这种布尔含义，而是「增长方式」的二选一：
--     1 = 模型决策 —— 节点进入新业务模型测算分支，生成 prcp_sim_result 快照
--     2 = 存量求解 —— 节点按存量保持，只做时间桶滚动，不投放新业务
--   引擎分支判定：is_configured = (cfg_id != null) && (is_model_calc == 1)
--   （原先只看 cfg_id != null，会把「存量求解」节点误判为「模型决策」节点）
--
-- 本脚本只做「展示层改名 + 字典新增」，不改字段名、不改取值、不改引擎逻辑：
--   · 字段仍是 prcp_sim_node_config.is_model_calc（1/2）
--   · 语义等价：旧 1(=是, 参与测算) → 新 1(=模型决策)；旧 2(=否, 不参与) → 新 2(=存量求解)
--   · 存量 38 行数据无需迁移
--
-- 字典：新增 PRCP_SIM_GROWTH_WAY（不复用通用 PRCP_BIZ_YES_NO，避免污染其他页面）
-- ═══════════════════════════════════════════════════════════════════════════

DELETE FROM sys_dict WHERE dict_type = 'PRCP_SIM_GROWTH_WAY';

INSERT INTO sys_dict
  (dict_type, dict_key, dict_label, color, sort_order, status, description, created_by, updated_by)
VALUES
  ('PRCP_SIM_GROWTH_WAY', '1', '模型决策', 'blue',   10, 'ACTIVE',
   '新业务增长方式1：模型决策 — 节点进入新业务模型测算分支，生成 prcp_sim_result 余额快照', 1, 1),
  ('PRCP_SIM_GROWTH_WAY', '2', '存量求解', 'default', 20, 'ACTIVE',
   '新业务增长方式2：存量求解 — 节点按存量保持，仅做时间桶滚动，不投放新业务', 1, 1);

-- ── 校验 ────────────────────────────────────────────────────────────────────
SELECT 'sys_dict PRCP_SIM_GROWTH_WAY' AS chk, COUNT(*) AS cnt,
       '2 项：1=模型决策 2=存量求解' AS expect
FROM sys_dict WHERE dict_type = 'PRCP_SIM_GROWTH_WAY' AND is_deleted = 0;

SELECT dict_key, dict_label, color, description FROM sys_dict
WHERE dict_type = 'PRCP_SIM_GROWTH_WAY' AND is_deleted = 0 ORDER BY sort_order;

-- 存量数据分布确认（语义不变，仅标签变化）
SELECT is_model_calc, rhythm_type, COUNT(*) AS cnt
FROM prcp_sim_node_config WHERE is_deleted = 0
GROUP BY is_model_calc, rhythm_type ORDER BY is_model_calc, rhythm_type;
