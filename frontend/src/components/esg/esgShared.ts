/** ESG 场景工厂 · 共享常量与工具 */

export const fmtNum = (v?: number | null, d = 4) =>
  v == null ? '-' : Number(v).toFixed(d)

export const fmtMs = (v?: number | null) =>
  v == null ? '-' : v >= 1000 ? `${(v / 1000).toFixed(1)}s` : `${v}ms`

export const fmtBytes = (v?: number | null) => {
  if (v == null) return '-'
  if (v >= 1048576) return `${(v / 1048576).toFixed(2)} MB`
  if (v >= 1024) return `${(v / 1024).toFixed(1)} KB`
  return `${v} B`
}

export const STATUS_TAG: Record<string, { c: string; t: string }> = {
  SUCCESS: { c: 'green', t: '成功' },
  FAILED: { c: 'red', t: '失败' },
  RUNNING: { c: 'blue', t: '运行中' },
  DRAFT: { c: 'default', t: '草稿' },
  READY: { c: 'cyan', t: '就绪' },
  ARCHIVED: { c: 'default', t: '归档' },
}

/** 期限（月）→ 可读标签 */
export const tenorLabel = (m: number) => {
  if (m < 12) return `${m}M`
  const y = m / 12
  return Number.isInteger(y) ? `${y}Y` : `${y.toFixed(1)}Y`
}
