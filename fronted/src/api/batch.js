import request from './request'

export function batchPredict(repoId, modelId) {
  const params = modelId ? { model_id: modelId } : {}
  // 批量预测是同步长任务（大仓库可能数千条提交），单独放宽超时，
  // 避免默认 30 秒超时被误判成"后端服务未启动"。
  return request.post(`/repos/${repoId}/batch-predict`, null, { params, timeout: 180000 })
}

export function getCommitDiff(commitId) {
  return request.get(`/commits/${commitId}/diff`)
}