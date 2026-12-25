import request from './request'

// 后端 GET /repos/{repo_id}/dataset.csv 导出完整数据集：
// 全量提交 + 14 维变更特征 + is_bug_inducing 标签列（UTF-8 BOM，Content-Disposition 附件）。
// 前端不再用 /repos/{id}/commits 在本地拼接 4 列元信息，避免导出缺少特征与标签的伪数据集。
// 该接口与 /datasets/generate（仍返回 501）无关，是本页唯一的导出来源。
export function downloadRepoDataset(repoId) {
  return request.get(`/repos/${repoId}/dataset.csv`, {
    responseType: 'blob',
    timeout: 180000
  })
}
