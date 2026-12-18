<template>
  <div class="dataset-page">
    <div class="page-header">
      <div>
        <h1 class="page-title">数据集与清洗</h1>
        <p class="page-subtitle">选定仓库 → 采集预览（后端真实提交记录）→ 导出 CSV。SZZ 标注与 14 维特征提取尚未实现，本页不生成任何模拟数据集；真实训练请使用「训练与模型库」页的 CSV 上传。</p>
      </div>
      <button class="btn btn-secondary" @click="loadRepos">↻ 刷新仓库</button>
    </div>

    <LoadingState v-if="repoLoading" text="正在加载仓库列表..." />
    <ErrorState v-else-if="repoError" :message="repoError" @retry="loadRepos" />

    <template v-else>
      <div class="card p-20 mt-16">
        <div class="section-title mb-16">选择仓库与采集预览</div>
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
            <div class="form-actions mt-16">
              <button class="btn btn-secondary" :disabled="!previewCommits.length" @click="handleDownload">
                ↓ 下载完整提交记录 CSV
              </button>
            </div>
          </div>
        </template>
      </div>

      <InfoAlert type="info" class="mt-16">
        导出的是所选仓库的真实提交元信息（哈希、作者、时间、信息），并非含 14 维特征的训练数据集。后端未提供「生成数据集」能力时，本页不会保存任何本地占位记录。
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
import { formatShortDateTime } from '@/utils/format'

const repos = ref([])
const repoLoading = ref(true)
const repoError = ref(null)
const selectedRepoId = ref(null)
const previewCommits = ref([])
const previewLoading = ref(false)
const previewError = ref(null)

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
  if (selectedRepoId.value) loadPreview()
}

function buildCsv(rows) {
  const headers = ['hash', 'author', 'date', 'message']
  const escape = (v) => {
    const s = String(v == null ? '' : v)
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
  }
  const lines = [headers.join(',')]
  for (const r of rows) {
    lines.push([
      escape(r.hash),
      escape(r.author),
      escape(r.date || r.committed_at),
      escape(r.message)
    ].join(','))
  }
  return lines.join('\n')
}

function handleDownload() {
  if (!previewCommits.value.length) return
  const csv = buildCsv(previewCommits.value)
  const blob = new Blob([`\uFEFF${csv}`], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `repo_${selectedRepoId.value}_commits.csv`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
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
.form-actions { display: flex; gap: 12px; }
.mt-16 { margin-top: 16px; }
.mb-16 { margin-bottom: 16px; }
.mb-8 { margin-bottom: 8px; }
</style>
