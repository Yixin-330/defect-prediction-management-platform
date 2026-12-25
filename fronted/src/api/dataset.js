import request from './request'

// 后端 GET /repos/{repo_id}/dataset.csv 导出完整数据集：
// 全量提交 + 14 维变更特征 + is_bug_inducing 标签列（UTF-8 BOM，Content-Disposition 附件）。
// 前端不在本地用 /repos/{id}/commits 拼接 4 列元信息，避免导出缺少特征与标签的伪数据集。
export function downloadRepoDataset(repoId) {
  return request.get(`/repos/${repoId}/dataset.csv`, {
    responseType: 'blob',
    timeout: 180000
  })
}

// POST /datasets/generate：后端对仓库执行启发式 SZZ 标注并生成带真实标签的训练数据集。
// SZZ 需逐提交执行 git blame，仓库较大时耗时较长，单独放宽超时。
export function generateDataset(repoId, datasetName) {
  return request.post('/datasets/generate', {
    repo_id: repoId,
    dataset_name: datasetName || undefined
  }, { timeout: 180000 })
}

// GET /datasets：列出已生成的仓库数据集及其可训练状态（trainable / train_blocker）。
export function listDatasets() {
  return request.get('/datasets')
}
