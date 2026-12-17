import request from './request'

export function trainModel(data) {
  return request.post('/models/train', data)
}

export function trainModelUpload(file) {
  const formData = new FormData()
  formData.append('file', file)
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