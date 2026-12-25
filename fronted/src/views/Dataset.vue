<template>
  <div class="dataset-page">
    <div class="page-header">
      <div>
        <h1 class="page-title">数据集与清洗</h1>
        <p class="page-subtitle">选定仓库 → 采集预览（后端真实提交记录）→ 生成 SZZ 训练数据集直接训练，或导出完整数据集 CSV 上传训练（14 维特征 + 标签）。</p>
      </div>
      <button class="btn btn-secondary" @click="loadRepos">↻ 刷新仓库</button>
    </div>

    <LoadingState v-if="repoLoading" text="正在加载仓库列表..." />
    <ErrorState v-else-if="repoError" :message="repoError" @retry="loadRepos" />

    <template v-else>
      <div class="card p-20 mt-16">
        <div class="section-title mb-16">选择仓库与数据集导出</div>
        <EmptyState v-if="!repos.length" text="暂无已连接仓库，请先在「仓库接入」页克隆仓库" icon="⬚" />
        <template v-else>
          <select v-model="selectedRepoId" class="repo-select" @change="onRepoChange">
            <option :value="null" disabled>请选择仓库</option>
            <option v-for="r in repos" :key="r.id" :value="r.id">{{ r.name || r.url }}（仓库ID: {{ r.id }}{{ r.commit_count != null ? ' · ' + r.commit_count + ' 条提交' : '' }}）</option>
          </select>

          <div v-if="previewLoading" class="mt-16">
            <LoadingState text="正在采集提交预览..." />
          </div>
          <div v-else-if="previewError" class="mt-16">
            <ErrorState :message="previewError" @retry="loadPreview" />
          </div>
          <div v-else-if="previewCommits.length" class="mt-16">
            <div class="preview-summary">
              <StatCard label="提交总数" :value="previewCommits.length" />
              <StatCard label="作者数" :value="authorCount" />
              <StatCard label="时间范围" :value="commitTimeRange" />
            </div>
            <div class="section-subtitle mt-16 mb-8">提交预览（前 10 条 · 后端真实记录）</div>
            <table class="data-table">
              <thead>
                <tr><th>提交哈希</th><th>作者</th><th>时间</th><th>信息</th></tr>
              </thead>
              <tbody>
                <tr v-for="c in previewCommits.slice(0, 10)" :key="c.id || c.hash">
                  <td class="mono">{{ (c.hash || '').slice(0, 8) }}</td>
                  <td>{{ c.author || '-' }}</td>
                  <td>{{ formatShortDateTime(c.date || c.committed_at) }}</td>
                  <td class="msg-cell">{{ c.message || '-' }}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="form-actions mt-16">
            <button class="btn btn-secondary" :disabled="!selectedRepoId || downloading" @click="handleDownload">
              {{ downloading ? '正在生成数据集...' : '↓ 下载完整数据集 CSV（14 维特征 + 标签）' }}
            </button>
          </div>
          <div v-if="downloadError" class="mt-8">
            <ErrorState :message="downloadError" @retry="handleDownload" />
          </div>
        </template>
      </div>

      <div class="card p-20 mt-16">
        <div class="section-title mb-8">生成训练数据集（SZZ 真实标签）</div>
        <p class="form-hint mb-16">
          由后端 POST /datasets/generate 对所选仓库执行启发式 SZZ 标注：识别修复提交，用 git blame 回溯被改/删行的来源提交并标为缺陷引入提交（is_bug_inducing=1），连同 14 维变更特征生成标准训练数据集。
          生成后可直接到「训练与模型库」页选择该数据集训练，无需下载再上传。SZZ 需逐提交执行 git blame，仓库较大时可能耗时较久。
        </p>
        <div class="generate-row">
          <input v-model.trim="datasetName" type="text" class="dataset-name-input" maxlength="60" placeholder="数据集名称（可选，留空默认 repo_<仓库ID>_szz）" :disabled="generating" />
          <button class="btn btn-primary" :disabled="!selectedRepoId || generating" @click="handleGenerate">
            {{ generating ? '正在执行 SZZ 标注并生成...' : '⚙ 生成 SZZ 训练数据集' }}
          </button>
        </div>
        <div v-if="!selectedRepoId" class="form-hint mt-8">请先在上方选择仓库。</div>
        <div v-if="generateError" class="mt-16">
          <ErrorState :message="generateError" @retry="handleGenerate" />
        </div>
        <div v-if="generateResult" class="result-card mt-16">
          <div class="result-grid">
            <StatCard label="数据集ID" :value="generateResult.dataset_id" />
            <StatCard label="样本总数" :value="generateResult.rows" />
            <StatCard label="正样本（缺陷引入）" :value="generateResult.positives" />
            <StatCard label="负样本" :value="generateResult.negatives" />
          </div>
          <InfoAlert :type="generateResult.trainable ? 'success' : 'warning'" class="mt-16">
            <template v-if="generateResult.trainable">数据集已保存并通过训练校验，可到「训练与模型库」页选择该数据集开始训练。</template>
            <template v-else>数据集已保存，但不满足训练校验，暂不能用于训练：{{ trainBlockerText(generateResult.train_blocker) }}</template>
          </InfoAlert>
          <p class="form-hint mt-8">
            标签来源：{{ generateResult.label_source || 'szz-heuristic-v1' }}（启发式 SZZ，标签含噪声，规则见「联调测试与启动说明」第 8 节）<template v-if="skippedText">；已跳过：{{ skippedText }}</template>
          </p>
          <div class="form-actions mt-16">
            <router-link v-if="generateResult.trainable" class="btn btn-primary" :to="{ path: '/train', query: { dataset_id: generateResult.dataset_id } }">去「训练与模型库」训练 →</router-link>
          </div>
        </div>
      </div>

      <InfoAlert type="info" class="mt-16">
        导出的 CSV 由后端 GET /repos/{id}/dataset.csv 生成，包含所选仓库的全部提交、14 维变更特征与 is_bug_inducing 标签列，可直接用于「训练与模型库」页上传训练；前端不在本地拼接或生成任何数据。上方「生成 SZZ 训练数据集」会把标签同时回写库内提交记录，供后续追溯查询。
      </InfoAlert>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import LoadingState from '@/components/common/LoadingState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import InfoAlert from '@/components/common/InfoAlert.vue'
import StatCard from '@/components/common/StatCard.vue'
import { getRepos, getRepoCommits } from '@/api/project'
import { downloadRepoDataset, generateDataset } from '@/api/dataset'
import { formatShortDateTime } from '@/utils/format'
import { trainBlockerText } from '@/utils/training'

const repos = ref([])
const repoLoading = ref(true)
const repoError = ref(null)
const selectedRepoId = ref(null)
const previewCommits = ref([])
const previewLoading = ref(false)
const previewError = ref(null)
const downloading = ref(false)
const downloadError = ref('')
const datasetName = ref('')
const generating = ref(false)
const generateError = ref('')
const generateResult = ref(null)

const skippedText = computed(() => {
  const skipped = generateResult.value && generateResult.value.skipped
  if (!skipped || typeof skipped !== 'object') return ''
  return Object.entries(skipped)
    .filter(([, n]) => Number(n) > 0)
    .map(([reason, n]) => `${reason} ${n} 条`)
    .join('、')
})

const authorCount = computed(() => {
  const set = new Set(previewCommits.value.map(c => c.author).filter(Boolean))
  return set.size
})
const commitTimeRange = computed(() => {
  if (!previewCommits.value.length) return '-'
  const times = previewCommits.value.map(c => c.date || c.committed_at || '').filter(Boolean).sort()
  if (!times.length) return '-'
  return `${formatShortDateTime(times[0])} ~ ${formatShortDateTime(times[times.length - 1])}`
})

async function loadRepos() {
  repoLoading.value = true
  repoError.value = null
  try {
    const list = await getRepos()
    repos.value = list || []
  } catch (e) {
    repoError.value = e.message || '加载仓库失败'
  } finally {
    repoLoading.value = false
  }
}

async function loadPreview() {
  if (!selectedRepoId.value) return
  previewLoading.value = true
  previewError.value = null
  try {
    const data = await getRepoCommits(selectedRepoId.value)
    previewCommits.value = data.commits || []
  } catch (e) {
    previewError.value = e.message || '采集预览失败'
  } finally {
    previewLoading.value = false
  }
}

function onRepoChange() {
  previewCommits.value = []
  downloadError.value = ''
  generateError.value = ''
  generateResult.value = null
  if (selectedRepoId.value) loadPreview()
}

async function handleGenerate() {
  if (!selectedRepoId.value || generating.value) return
  generating.value = true
  generateError.value = ''
  generateResult.value = null
  try {
    const name = datasetName.value || `repo_${selectedRepoId.value}_szz`
    generateResult.value = await generateDataset(selectedRepoId.value, name)
  } catch (e) {
    generateError.value = (e && e.message) || '数据集生成失败'
  } finally {
    generating.value = false
  }
}

async function handleDownload() {
  if (!selectedRepoId.value || downloading.value) return
  downloading.value = true
  downloadError.value = ''
  try {
    // 直接下载后端导出的完整数据集（全量提交 + 14 维特征 + 标签列），前端不再拼接 CSV
    const blob = await downloadRepoDataset(selectedRepoId.value)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `repo_${selectedRepoId.value}_dataset.csv`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  } catch (e) {
    downloadError.value = (e && e.message) || '数据集下载失败'
  } finally {
    downloading.value = false
  }
}

onMounted(loadRepos)
</script>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: flex-start; }
.p-20 { padding: 20px; }
.repo-select { width: 100%; padding: 8px 12px; border: 1px solid var(--border-color); border-radius: var(--radius-sm); background: var(--bg-input); color: var(--text-primary); font-size: 14px; }
.preview-summary { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
.section-subtitle { font-size: 13px; color: var(--text-secondary); font-weight: 500; }
.data-table { width: 100%; }
.data-table th, .data-table td { padding: 10px 14px; text-align: left; border-bottom: 1px solid var(--border-color); }
.data-table th { font-size: 12px; color: var(--text-tertiary); font-weight: 500; }
.data-table td { font-size: 13px; }
.mono { font-family: ui-monospace, monospace; }
.msg-cell { max-width: 320px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.form-actions { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.generate-row { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.dataset-name-input { flex: 1; min-width: 220px; padding: 8px 12px; border: 1px solid var(--border-color); border-radius: var(--radius-sm); background: var(--bg-input); color: var(--text-primary); font-size: 14px; }
.result-card { padding: 16px; border: 1px solid var(--border-color); border-radius: var(--radius-sm); background: var(--bg-card-hover); }
.result-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; }
.result-grid :deep(.stat-value) { font-size: 22px; line-height: 1.25; word-break: break-all; }
.mt-16 { margin-top: 16px; }
.mb-16 { margin-bottom: 16px; }
.mb-8 { margin-bottom: 8px; }
</style>
