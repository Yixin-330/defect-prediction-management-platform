import request from './request'

// 后端缓存键已包含 model_id，不同模型的预测各自独立缓存，切换模型不会串缓存。
// force_refresh=true 仅用于强制重新推理（详情页切换模型时仍传入以取最新结果），不再是区分模型的必要条件。
export function getPrediction(commitId, modelId, forceRefresh = false) {
  const params = {}
  if (modelId) params.model_id = modelId
  if (forceRefresh) params.force_refresh = true
  return request.get(`/predictions/${commitId}`, { params })
}

