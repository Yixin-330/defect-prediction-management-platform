// 把训练引擎返回的英文校验错误转成可读中文提示；始终保留后端原始信息，便于排查。
const BLOCKER_HINTS = [
  { key: 'must have both classes', text: '训练集与验证集需同时包含正/负两类样本（当前某一侧只有单一类别）' },
  { key: 'not enough', text: '样本数不足，无法完成训练/验证切分' },
  { key: 'need at least', text: '样本数不足，无法完成训练/验证切分' }
]

export function trainBlockerText(message) {
  const raw = String(message || '').trim()
  if (!raw) return '样本数不足或切分只含单一类别，暂不能用于训练'
  const lower = raw.toLowerCase()
  const hit = BLOCKER_HINTS.find(h => lower.includes(h.key))
  return hit ? `${hit.text}（后端信息：${raw}）` : raw
}
