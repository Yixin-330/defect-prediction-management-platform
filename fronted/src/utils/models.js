// B 同学冻结模型包提供的 8 个可预测模型。
// value 必须是后端 manifest 中的英文 model_id，不能填中文名。
// 用于 GET /predictions/{commit_id}?model_id=... 与 POST /repos/{repo_id}/batch-predict?model_id=...
export const PREDICT_MODELS = [
  { value: 'logistic_regression', label: '逻辑回归（Logistic Regression）' },
  { value: 'decision_tree', label: '决策树（Decision Tree）' },
  { value: 'random_forest', label: '随机森林（Random Forest）' },
  { value: 'gradient_boosting', label: '梯度提升（Gradient Boosting）' },
  { value: 'knn', label: 'K 近邻（KNN）' },
  { value: 'rbf_svm', label: 'RBF 支持向量机（RBF SVM）' },
  { value: 'gaussian_nb', label: '高斯朴素贝叶斯（Gaussian NB）' },
  { value: 'deep_mlp', label: '深度多层感知机（Deep MLP）' }
]

export const DEFAULT_MODEL_ID = 'logistic_regression'

// 「我的训练模型」标识形如 run_<task_id>:<algorithm>（后端 GET /models/ 的 predictable_model_ids）。
export function parseUserModelId(value) {
  const s = String(value || '')
  const idx = s.indexOf(':')
  if (!s.startsWith('run_') || idx <= 4 || idx === s.length - 1) return null
  return { runId: s.slice(4, idx), algorithm: s.slice(idx + 1) }
}

export function isUserModelId(value) {
  return parseUserModelId(value) !== null
}

function frozenModelLabel(value) {
  const hit = PREDICT_MODELS.find(m => m.value === value)
  return hit ? hit.label : ''
}

export function userModelLabel(value) {
  const parsed = parseUserModelId(value)
  if (!parsed) return value || '-'
  const algorithm = frozenModelLabel(parsed.algorithm) || parsed.algorithm
  return `我的训练模型 · ${algorithm}（${parsed.runId.slice(0, 8)}）`
}

// 合并「冻结模型包」与「我的训练模型」为下拉分组（optgroup）。
// extraIds 用于补全当前记录已使用的模型（目录加载失败或尚未刷新时仍能正确回显）。
export function buildModelGroups(userModelIds = [], extraIds = []) {
  const frozen = PREDICT_MODELS.map(m => ({ ...m }))
  const seen = new Set(frozen.map(m => m.value))
  const userOptions = []
  for (const id of [...(userModelIds || []), ...(extraIds || [])]) {
    if (!id || seen.has(id) || !isUserModelId(id)) continue
    seen.add(id)
    userOptions.push({ value: id, label: userModelLabel(id) })
  }
  const groups = [{ label: '冻结模型包（8 个）', options: frozen }]
  if (userOptions.length) groups.push({ label: '我的训练模型', options: userOptions })
  return groups
}
