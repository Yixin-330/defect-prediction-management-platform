import request from './request'

export function getProjects() {
  return request.get('/projects/')
}

export function registerProject(data) {
  return request.post('/projects/', data)
}

export function getProject(projectId) {
  return request.get(`/projects/${projectId}`)
}

export function getDashboardSummary() {
  return request.get('/dashboard/summary')
}

export function getRiskRanking(projectId) {
  return request.get(`/projects/${projectId}/risk-ranking`)
}

export function getProjectPredictions(projectId) {
  return request.get(`/projects/${projectId}/predictions`)
}

// 同步克隆返回：message / repository_id / total_commits_saved / inserted / updated。
// total_commits_saved 语义不变（本次解析到的全量提交数）；inserted、updated 是后端按 hash
// upsert 后新增的两个统计字段，供前端展示"新增 X 条 / 更新 Y 条"。
export function cloneRepo(repoUrl) {
  return request.post('/repos/clone', { repo_url: repoUrl })
}

// 异步克隆：project_id 是后端要求的 query 参数，不传会导致新建仓库不属于任何项目，
// /projects/{id}/predictions、/projects/{id}/risk-ranking 等接口都查不到它。
export function cloneRepoAsync(repoUrl, projectId) {
  const params = projectId ? { project_id: projectId } : {}
  return request.post('/repos/clone-async', { repo_url: repoUrl }, { params })
}

export function getRepoCommits(repoId) {
  return request.get(`/repos/${repoId}/commits`)
}

export function getRepos() {
  return request.get('/repos/')
}
export function updateProject(projectId, data) {
  return request.put(`/projects/${projectId}`, data)
}

export function deleteProject(projectId) {
  return request.delete(`/projects/${projectId}`)
}
