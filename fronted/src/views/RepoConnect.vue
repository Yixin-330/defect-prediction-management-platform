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
      <div v-if="generating" class="text-sm text-secondary mt-8">
        ⏳ 正在生成风险预测...（{{ generateProgress }}/{{ generateTotal }}）
      </div>
      <div v-if="generateDone" class="text-sm mt-8" style="color:var(--color-success)">
        ✅ 已为 {{ generateDoneCount }} 条提交生成风险预测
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
import { cloneRepoAsync, getRepoCommits } from '@/api/project'
import { getPrediction } from '@/api/prediction'
import { useTaskPolling } from '@/composables/useTaskPolling'
import { ensureProject } from '@/utils/dataSync'

const repoUrl = ref('')
const submitting = ref(false)
const result = ref(null)
const generating = ref(false)
const generateProgress = ref(0)
const generateTotal = ref(0)
const generateDone = ref(false)
const generateDoneCount = ref(0)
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
      const repoId = finalState.repository_id
      if (repoId) {
        generating.value = true
        try {
          const repoData = await getRepoCommits(repoId)
          const commits = repoData.commits || []
          result.value.total_commits_saved = commits.length
          generateTotal.value = commits.length
          generateProgress.value = 0
          let count = 0
          for (const commit of commits) {
            try {
              await getPrediction(commit.id)
              count++
            } catch (e) {
              // 单条预测失败不影响其余提交
            }
            generateProgress.value++
          }
          generateDoneCount.value = count
          generateDone.value = true
        } catch (e) {
          result.value.message += `（读取提交列表失败：${e.message || '未知错误'}）`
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
