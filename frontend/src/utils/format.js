/**
 * Number and date formatting utilities for the dashboard.
 */

/**
 * Format a number with thousands separators.
 * 12345 -> "12,345"
 */
export function formatNumber(num) {
  if (num == null) return '0'
  return Number(num).toLocaleString('zh-CN')
}

/**
 * Format currency (CNY).
 * 12345.67 -> "¥12,345.67"
 */
export function formatCurrency(num) {
  if (num == null) return '¥0.00'
  return '¥' + Number(num).toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
}

/**
 * Format a percentage.
 * 0.1234 -> "12.34%"
 */
export function formatPercent(num, decimals = 2) {
  if (num == null) return '0%'
  return (Number(num) * 100).toFixed(decimals) + '%'
}

/**
 * Format large numbers with K/M/B suffixes.
 * 1234567 -> "123.46万"
 */
export function formatLargeNum(num) {
  if (num == null) return '0'
  num = Number(num)
  if (num >= 100000000) {
    return (num / 100000000).toFixed(2) + '亿'
  }
  if (num >= 10000) {
    return (num / 10000).toFixed(2) + '万'
  }
  return num.toLocaleString()
}

/**
 * Format seconds to human-readable duration.
 * 3665 -> "1小时1分5秒"
 */
export function formatDuration(seconds) {
  if (seconds < 60) return Math.floor(seconds) + '秒'
  if (seconds < 3600) {
    const m = Math.floor(seconds / 60)
    const s = Math.floor(seconds % 60)
    return `${m}分${s}秒`
  }
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  return `${h}时${m}分`
}

/**
 * Format an ISO timestamp to readable time.
 */
export function formatTime(isoStr) {
  if (!isoStr) return ''
  const d = new Date(isoStr)
  const h = d.getHours().toString().padStart(2, '0')
  const m = d.getMinutes().toString().padStart(2, '0')
  const s = d.getSeconds().toString().padStart(2, '0')
  return `${h}:${m}:${s}`
}
