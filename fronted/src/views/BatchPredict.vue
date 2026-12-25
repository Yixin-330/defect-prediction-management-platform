<template>
  <div class="batch-predict-page">
    <div class="page-header">
      <div>
        <h1 class="page-title">批量预测与评估</h1>
        <p class="page-subtitle">选择仓库 → 对全部提交批量预测 → 按风险降序查看结果 → 进入提交详情查看 diff 与解释。</p>
      </div>
      <button class="btn btn-secondary" @click="loadRepos">↻ 刷新仓库</button>
    </div>

    <LoadingState v-if="repoLoading" text="正在加载仓库列表..." />
    <ErrorState v-else-if="repoError" :message="repoError" @retry="loadRepos" />

    <template v-else>
      <div class="card p-20 mt-16">
        <div class="section-title mb-16">选择仓库并执行批量预测</div>
        <EmptyState v-if="!repos.length" text="暂无已连接仓库，请先在「仓库接入」页克隆仓库" icon="⬚" />
        <template v-else>
          <label class="field-label">目标仓库</label>
          <select v-model="selectedRepoId" class="repo-select">
            <option :value="null" disabled>请选择仓库</option>
            <option v-for="r in repos" :key="r.id" :value="r.id">{{ r.name || r.url }}（仓库ID: {{ r.id }}{{ r.commit_count != null ? ' · ' + r.commit_count + ' 条提交' : '' }}）</option>
          </select>
          <label class="field-label mt-16">预测模型</label>
          <select v-model="selectedModel" class="repo-select">
            <optgroup v-for="g in modelGroups" :key="g.label" :label="g.label">
              <option v-for="m in g.options" :key="m.value" :value="m.value">{{ m.label }}</option>
            </optgroup>
          </select>
          <p class="form-hint mt-8">可选冻结模型包（8 个，value 为英文 model_id）或「我的训练模型」（在「训练与模型库」页用仓库数据集训练得到，标识 run_&lt;任务ID&gt;:&lt;算法&gt;）。仓库接入时后端已在线提取 14 维特征，可直接批量预测。重跑按「提交 + 模型」保留历史，仅替换当前模型本次成功提交的分值，其他模型与既有预测不受影响。</p>
          <p v-if="catalogError" class="form-hint mt-8">我的训练模型加载失败（{{ catalogError }}），当前仅显示冻结模型。</p>
          <div class="form-actions mt-16">
            <button class="btn btn-primary" :disabled="!selectedRepoId || predicting" @click="handleBatchPredict">
              {{ predicting ? '批量预测中...' : '执行批量预测' }}
            </button>
          </div>
          <div v-if="batchMessage" class="mt-16">
            <InfoAlert :type="batchError ? 'error' : 'success'">{{ batchMessage }}</InfoAlert>
          </div>
        </template>
      </div>

      <div class="card p-20 mt-16">
        <div class="table-header">
          <span class="section-title">预测结果</span>
          <span class="text-sm text-secondary">
            共 {{ results.length }} 条 · 按风险降序
            <template v-if="batchStats.total">｜总计 {{ batchStats.total }} · 成功 {{ batchStats.successful }} · 失败 {{ batchStats.failed }}</template>
          </span>
        </div>
        <EmptyState v-if="!results.length" text="暂无预测结果，执行批量预测后将在此展示" icon="📋" />
        <table v-else class="data-table">
          <thead>
            <tr><th>提交ID</th><th>风险分数</th><th>风险等级</th><th>操作</th></tr>
          </thead>
          <tbody>
            <tr v-for="row in results" :key="row.commit_id">
              <td class="mono">{{ row.commit_id }}</td>
              <td>
                <div class="score-bar-wrap">
                  <div class="score-bar" :style="scoreBarStyle(row.risk_score)"></div>
                  <span class="score-text">{{ fmtScore(row.risk_score) }}</span>
                </div>
              </td>
              <td><RiskTag :level="levelFromBackend(row.level)" :score="row.risk_score" show-score /></td>
              <td><router-link :to="`/commits/${row.commit_id}`" class="text-sm">查看详情与 diff</router-link></td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="card p-20 mt-16" v-if="batchStats.failed > 0">
        <div class="table-header">
          <span class="section-title">失败明细</span>
          <span class="text-sm text-secondary">{{ batchStats.failed }} 条提交被模型拒绝</span>
        </div>
        <InfoAlert v-if="!failures.length" type="warning">
          后端返回了 {{ batchStats.failed }} 条失败记录，但本次响应未包含逐条失败明细。
        </InfoAlert>
        <template v-else>
          <table class="data-table">
            <thead>
              <tr><th>提交ID</th><th>错误码</th><th>失败原因</th></tr>
            </thead>
            <tbody>
              <tr v-for="(row, i) in failures" :key="`${row.commit_id}-${i}`">
                <td class="mono">{{ row.commit_id }}</td>
                <td>
                  <span class="error-code">{{ row.error_code || '-' }}</span>
                  <span v-if="errorCodeLabel(row.error_code)" class="error-code-label">{{ errorCodeLabel(row.error_code) }}</span>
                </td>
                <td class="error-message">{{ row.error_message || '未提供原因' }}</td>
              </tr>
            </tbody>
          </table>
          <p class="failure-note" v-if="failures.length < batchStats.failed">
            后端最多返回 50 条逐条明细，此处展示前 {{ failures.length }} 条；其余 {{ batchStats.failed - failures.length }} 条仅计入失败数。
          </p>
        </template>
      </div>

      <InfoAlert type="info" class="mt-16">
        风险等级由后端按模型分数固定阈值划分（≥0.7 高 / ≥0.4 中），与模型包冻结阈值口径不同。无标签提交可预测但不可评估；模型分数是预测概率，不等于已确认缺陷。
      </InfoAlert>
    </template>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import LoadingState from '@/components/common/LoadingState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import InfoAlert from '@/components/common/InfoAlert.vue'
import RiskTag from '@/components/common/RiskTag.vue'
import { getRepos } from '@/api/project'
import { fetchModelCatalog } from '@/api/model'
import { batchPredict } from '@/api/batch'
import { levelFromBackend } from '@/utils/format'
import { DEFAULT_MODEL_ID, buildModelGroups } from '@/utils/models'

const route = useRoute()
const repos = ref([])
const repoLoading = ref(true)
const repoError = ref(null)
const selectedRepoId = ref(null)
const selectedModel = ref(DEFAULT_MODEL_ID)
const modelGroups = ref(buildModelGroups([]))
const catalogError = ref('')
const predicting = ref(false)
const results = ref([])
const failures = ref([])
const batchStats = ref({ total: 0, successful: 0, failed: 0 })
const batchMessage = ref('')
const batchError = ref(false)

const ERROR_CODE_LABELS = {
  INVALID_FEATURES: '特征不合规',
  INFERENCE_FAILED: '推理失败',
  INVALID_SCHEMA: '特征契约不符',
  MODEL_NOT_FOUND: '模型不存在'
}
function errorCodeLabel(code) { return ERROR_CODE_LABELS[code] || '' }

function scoreBarStyle(score) {
  const pct = Math.max(0, Math.min(1, score || 0)) * 100
  let color = '#22c55e'
  if (score >= 0.7) color = '#ef4444'
  else if (score >= 0.4) color = '#f97316'
  return { width: pct + '%', background: color }
}
function fmtScore(v) { return v == null ? '-' : Number(v).toFixed(4) }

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

async function handleBatchPredict() {
  if (!selectedRepoId.value) return
  predicting.value = true
  batchMessage.value = ''
  batchError.value = false
  results.value = []
  failures.value = []
  batchStats.value = { total: 0, successful: 0, failed: 0 }
  try {
    const res = await batchPredict(selectedRepoId.value, selectedModel.value)
    batchMessage.value = res.message || '批量预测完成'
    const data = res.data || []
    data.sort((a, b) => (b.risk_score || 0) - (a.risk_score || 0))
    results.value = data
    // 后端返回逐条失败明细 failures[]（commit_id / error_code / error_message），
    // 最多 50 条；同时用 total/successful/failed 展示完整统计，避免只看到"N 条被拒绝"。
    failures.value = Array.isArray(res.failures) ? res.failures : []
    batchStats.value = {
      total: res.total ?? data.length,
      successful: res.successful ?? data.length,
      failed: res.failed ?? failures.value.length
    }
  } catch (e) {
    batchMessage.value = e.detail || e.message || '批量预测失败'
    batchError.value = true
    failures.value = []
    batchStats.value = { total: 0, successful: 0, failed: 0 }
  } finally {
    predicting.value = false
  }
}

async function loadModelCatalog() {
  catalogError.value = ''
  try {
    const res = await fetchModelCatalog()
    const ids = Array.isArray(res && res.predictable_model_ids) ? res.predictable_model_ids : []
    modelGroups.value = buildModelGroups(ids)
  } catch (e) {
    modelGroups.value = buildModelGroups([])
    catalogError.value = (e && e.message) || '模型目录加载失败'
  }
  // 预选模型：来自模型库的「去批量预测」链接 ?model_id=...
  const q = typeof route.query.model_id === 'string' ? route.query.model_id : ''
  const valid = modelGroups.value.some(g => g.options.some(o => o.value === q))
  if (q && valid) selectedModel.value = q
}

onMounted(() => {
  loadRepos()
  loadModelCatalog()
})
</script>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: flex-start; }
.p-20 { padding: 20px; }
.repo-select { width: 100%; padding: 8px 12px; border: 1px solid var(--border-color); border-radius: var(--radius-sm); background: var(--bg-input); color: var(--text-primary); font-size: 14px; }
.form-actions { display: flex; gap: 12px; }
.table-header { display: flex; justify-content: space-between; align-items: center; padding-bottom: 12px; }
.data-table { width: 100%; }
.data-table th, .data-table td { padding: 10px 14px; text-align: left; border-bottom: 1px solid var(--border-color); }
.data-table th { font-size: 12px; color: var(--text-tertiary); font-weight: 500; }
.data-table td { font-size: 13px; }
.mono { font-family: ui-monospace, monospace; }
.score-bar-wrap { display: flex; align-items: center; gap: 8px; min-width: 120px; }
.score-bar { height: 6px; border-radius: 3px; min-width: 20px; transition: width 0.3s; }
.score-text { font-size: 13px; font-weight: 500; }
.mt-16 { margin-top: 16px; }
.mt-8 { margin-top: 8px; }
.mb-16 { margin-bottom: 16px; }
.field-label { display: block; font-size: 13px; color: var(--text-secondary); margin-bottom: 6px; }
.form-hint { font-size: 12px; color: var(--text-tertiary); line-height: 1.5; }
.error-code { font-family: ui-monospace, monospace; font-size: 12px; color: var(--color-high-risk, #ef4444); }
.error-code-label { margin-left: 8px; font-size: 12px; color: var(--text-tertiary); }
.error-message { color: var(--text-secondary); word-break: break-word; }
.failure-note { font-size: 12px; color: var(--text-tertiary); margin-top: 12px; }
</style>