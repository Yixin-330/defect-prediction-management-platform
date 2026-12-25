import request from './request'

export function batchPredict(repoId, modelId) {
  const params = modelId ? { model_id: modelId } : {}
  // 批量预测是同步长任务（大仓库可能数千条提交），单独放宽超时，
  // 避免默认 30 秒超时被误判成"后端服务未启动"。
  // 后端按「提交 + 模型」保留历史：只替换当前 model_id 且本次推理成功的提交分值，
  // 其他模型、本次失败提交与既有历史预测均不受影响（返回 total/successful/failed/failures）。
  return request.post(`/repos/${repoId}/batch-predict`, null, { params, timeout: 180000 })
}

export function getCommitDiff(commitId) {
  return request.get(`/commits/${commitId}/diff`)
}