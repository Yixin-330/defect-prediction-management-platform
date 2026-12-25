import request from './request'

export function trainModelUpload(file, modelIds = []) {
  const formData = new FormData()
  formData.append('file', file)
  // 后端按逗号分隔解析，只允许训练引擎注册表里的 8 个算法
  formData.append('model_ids', modelIds.join(','))
  return request.post('/models/train-upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 60000
  })
}

export function getModelTaskStatus(taskId) {
  return request.get(`/tasks/${taskId}`)
}

export function fetchModelCatalog() {
  return request.get('/models/')
}

// POST /models/train：用已生成的仓库数据集（dataset_id）触发真实训练，返回 task_id 供轮询。
export function trainModelFromDataset(datasetId, modelType) {
  return request.post('/models/train', {
    dataset_id: datasetId,
    model_type: modelType
  }, { timeout: 60000 })
}