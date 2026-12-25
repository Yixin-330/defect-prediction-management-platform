<template>
  <div class="repo-connect">
    <div class="page-header">
      <div>
        <h1 class="page-title">连接团队项目仓库</h1>
        <p class="page-subtitle">克隆Git仓库，同步提交记录并请求风险预测。</p>
      </div>
    </div>

    <div class="card p-20 mt-24 form-card">
      <div class="section-title mb-24">仓库连接</div>
      <div class="form-body">
        <div class="form-item mb-24">
          <label>仓库地址 <span class="required">*</span></label>
          <input v-model="repoUrl" type="text" placeholder="https://github.com/team/project.git" class="mt-8" />
          <p class="form-hint mt-8">仅需要代码读取权限</p>
        </div>

        <div v-if="projectName" class="text-sm text-secondary mb-16">
          将归属项目：{{ projectName }}（项目 ID {{ projectId }}）
        </div>

        <div class="form-actions">
          <button class="btn btn-primary" :disabled="submitting || polling" @click="handleClone">
            {{ buttonText }}
          </button>
        </div>
      </div>
    </div>

    <div v-if="result" class="card p-20 mt-16">
      <div class="section-title mb-16">连接结果</div>
      <InfoAlert :type="result.error ? 'error' : (result.pending ? 'info' : 'success')">{{ result.message }}</InfoAlert>
      <div v-if="taskState" class="text-sm text-secondary mt-8">
        后台任务状态：{{ statusLabel }}<span v-if="taskState.message"> · {{ taskState.message }}</span>
      </div>
      <div v-if="result.total_commits_saved" class="text-sm text-secondary mt-8">
        共保存 {{ result.total_commits_saved }} 条提交记录
      </div>
      <div v-if="result.inserted != null || result.updated != null" class="text-sm text-secondary mt-8">
        新增 {{ result.inserted || 0 }} 条 · 更新 {{ result.updated || 0 }} 条提交
      </div>
      <div v-if="generating" class="text-sm text-secondary mt-8">
        ⏳ 正在批量生成风险预测...（全量提交由后端按模型包分批推理，一次请求完成）
      </div>
      <div v-if="generateDone" class="text-sm mt-8" style="color:var(--color-success)">
        ✅ 已为 {{ generateDoneCount }} 条提交生成风险预测<span v-if="generateFailed">（失败 {{ generateFailed }} 条，可在批量预测页查看失败明细）</span>
      </div>
      <router-link v-if="generateDone" to="/commits" class="btn btn-primary mt-16">查看提交列表</router-link>
    </div>

    <div class="card p-20 mt-16">
      <div class="section-title mb-16">数据隐私与安全</div>
      <div class="privacy-list">
        <div class="privacy-item">
          <span class="privacy-icon">🔒</span>
          <div>
            <div class="privacy-title">源代码不持久化</div>
            <div class="text-sm text-secondary">系统仅读取提交元数据与变更统计，不存储完整源代码内容。</div>
          </div>
        </div>
        <div class="privacy-item">
          <span class="privacy-icon">👥</span>
          <div>
            <div class="privacy-title">团队数据隔离</div>
            <div class="text-sm text-secondary">每个团队的项目数据相互隔离，仅团队成员可访问。</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import InfoAlert from '@/components/common/InfoAlert.vue'
import { cloneRepoAsync } from '@/api/project'
import { batchPredict } from '@/api/batch'
import { useTaskPolling } from '@/composables/useTaskPolling'
import { ensureProject } from '@/utils/dataSync'
import { DEFAULT_MODEL_ID } from '@/utils/models'

const repoUrl = ref('')
const submitting = ref(false)
const result = ref(null)
const generating = ref(false)
const generateDone = ref(false)
const generateDoneCount = ref(0)
const generateFailed = ref(0)
const projectId = ref(null)
const projectName = ref('')

const { taskState, polling, poll } = useTaskPolling()

const statusText = {
  pending: '排队中',
  processing: '克隆解析中',
  success: '已完成',
  failed: '失败',
  error: '失败'
}
const statusLabel = computed(() => statusText[(taskState.value && taskState.value.status) || ''] || '未知')
const buttonText = computed(() => {
  if (polling.value) return `后台${statusLabel.value}...`
  return submitting.value ? '提交中...' : '连接仓库'
})

onMounted(async () => {
  try {
    const project = await ensureProject()
    projectId.value = project && project.id
    projectName.value = (project && project.name) || ''
  } catch (e) {
    // 项目获取失败时仍允许提交，下方会再次尝试
  }
})

async function handleClone() {
  if (!repoUrl.value) return
  submitting.value = true
  result.value = null
  generating.value = false
  generateDone.value = false
  generateDoneCount.value = 0
  generateFailed.value = 0
  taskState.value = null
  try {
    // 先确定项目，把 project_id 作为 query 参数传给后端，保证仓库归属正确
    const project = await ensureProject(repoUrl.value)
    projectId.value = project && project.id
    projectName.value = (project && project.name) || ''

    const res = await cloneRepoAsync(repoUrl.value, projectId.value)
    if (!res || !res.task_id) throw new Error('后端未返回任务号')
    result.value = {
      message: `克隆任务已提交（任务号 ${res.task_id.slice(0, 8)}），正在后台处理`,
      error: false,
      pending: true
    }

    poll(res.task_id, async (finalState) => {
      if (!finalState || finalState.status !== 'success') {
        result.value = { message: (finalState && finalState.message) || '克隆失败', error: true }
        submitting.value = false
        return
      }
      result.value = { message: finalState.message || '仓库解析并保存成功', error: false }
      // 后端 /repos/clone 返回 total_commits_saved（语义不变）与新增的 inserted / updated；
      // 异步任务状态若带上这些字段则兼容展示，不硬依赖，未带时用批量预测结果兜底提交数。
      if (finalState.total_commits_saved != null) result.value.total_commits_saved = finalState.total_commits_saved
      if (finalState.inserted != null) result.value.inserted = finalState.inserted
      if (finalState.updated != null) result.value.updated = finalState.updated
      const repoId = finalState.repository_id
      if (repoId) {
        generating.value = true
        try {
          // 提交数已放开 50 条上限，逐条调用 /predictions/{id} 会很慢；
          // 改为一次 POST /repos/{id}/batch-predict?model_id=... 由后端分批推理。
          const batch = await batchPredict(repoId, DEFAULT_MODEL_ID)
          if (result.value.total_commits_saved == null && batch.total != null) {
            result.value.total_commits_saved = batch.total
          }
          generateDoneCount.value = batch.successful || 0
          generateFailed.value = batch.failed || 0
          generateDone.value = true
        } catch (e) {
          result.value.message += `（批量预测失败：${e.message || '未知错误'}）`
        } finally {
          generating.value = false
        }
      }
      submitting.value = false
    })
  } catch (e) {
    result.value = { message: e.message || '连接失败', error: true }
    submitting.value = false
  }
}
</script>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: flex-start; }
.p-20 { padding: 20px; }
.form-card { max-width: 700px; }
.form-item { display: flex; flex-direction: column; }
.form-item label { font-size: 13px; color: var(--text-secondary); }
.required { color: var(--color-error); }
.form-hint { font-size: 12px; color: var(--text-tertiary); }
.form-actions { display: flex; gap: 12px; }
.privacy-list { display: flex; flex-direction: column; gap: 16px; }
.privacy-item { display: flex; gap: 12px; align-items: flex-start; }
.privacy-icon { font-size: 20px; flex-shrink: 0; }
.privacy-title { font-size: 14px; font-weight: 500; margin-bottom: 4px; }
.mb-24 { margin-bottom: 24px; }
</style>
