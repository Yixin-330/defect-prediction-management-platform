import request from './request'

// 后端对已有预测会走缓存（不看 model_id），切换模型时必须同时 force_refresh=true 才会重新推理。
export function getPrediction(commitId, modelId, forceRefresh = false) {
  const params = {}
  if (modelId) params.model_id = modelId
  if (forceRefresh) params.force_refresh = true
  return request.get(`/predictions/${commitId}`, { params })
}

