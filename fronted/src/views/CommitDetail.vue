<template>
  <div class="commit-detail">
    <div class="page-header">
      <div>
        <h1 class="page-title">提交详情与风险解释</h1>
        <p class="page-subtitle">提交ID: {{ id }}</p>
      </div>
      <div class="flex gap-12">
        <router-link to="/commits" class="btn btn-secondary">返回列表</router-link>
        <router-link :to="`/commits/${id}/arrange`" class="btn btn-primary">安排代码审查</router-link>
      </div>
    </div>

    <LoadingState v-if="loading" text="正在加载预测数据..." />

    <ErrorState v-else-if="error && !notFound" :message="error" @retry="loadData" />

    <div v-else-if="notFound" class="card p-20 mt-24 not-found-state">
      <div class="section-title mb-16">尚无预测结果</div>
      <InfoAlert type="warning">
        该提交尚未生成预测结果。请先在「批量预测」页面或「提交风险列表」中触发预测，再返回此页面查看风险解释。
      </InfoAlert>
      <div class="flex gap-12 mt-16">
        <router-link to="/batch-predict" class="btn btn-primary">前往批量预测</router-link>
        <router-link to="/commits" class="btn btn-secondary">返回风险列表</router-link>
      </div>
    </div>

    <template v-else>
      <div class="two-col mt-24">
        <div class="card p-20">
          <div class="section-title mb-16">提交信息</div>
          <div class="commit-meta">
            <div class="meta-row"><span class="meta-label">提交ID</span><span>{{ prediction.commit_id }}</span></div>
            <div class="meta-row"><span class="meta-label">预测时间</span><span>{{ formatDateTime(prediction.predicted_at) }}</span></div>
          </div>
        </div>

        <div class="card p-20 risk-score-card">
          <div class="section-title mb-16">预测风险信号</div>
          <div class="risk-score">{{ prediction.risk_score?.toFixed(4) }}</div>
          <RiskTag :level="levelFromBackend(prediction.level)" :score="prediction.risk_score" show-score />
          <p class="text-sm text-secondary mt-16">分数范围 0–1 · 仅供参考</p>
        </div>
      </div>

      <div class="card p-20 mt-24">
        <div class="section-title mb-16">算法模型信息</div>
        <div class="model-switch-row">
          <label class="field-label">切换预测模型（冻结模型 / 我的训练模型）</label>
          <select v-model="selectedModel" class="model-select" :disabled="switching" @change="handleModelChange">
            <optgroup v-for="g in modelGroups" :key="g.label" :label="g.label">
              <option v-for="m in g.options" :key="m.value" :value="m.value">{{ m.label }}</option>
            </optgroup>
          </select>
          <span v-if="switching" class="text-sm text-secondary">重新预测中...</span>
        </div>
        <p v-if="catalogError" class="text-sm text-secondary">模型目录加载失败（{{ catalogError }}）；仍可切换冻结模型，当前记录使用的模型已保留在下拉中。</p>
        <div class="model-info-grid">
          <div class="model-info-item">
            <span class="meta-label">模型来源</span>
            <span class="model-source" :class="isRealModel ? 'real' : 'unknown'">
              {{ isRealModel ? modelSourceLabel : '⚠️ 未知来源' }}
            </span>
          </div>
          <div class="model-info-item">
            <span class="meta-label">模型ID</span>
            <span>{{ prediction.model_id || '-' }}</span>
          </div>
          <div class="model-info-item">
            <span class="meta-label">风险等级</span>
            <span>{{ prediction.level || '-' }}</span>
          </div>
          <div class="model-info-item">
            <span class="meta-label">特征解释</span>
            <span>{{ prediction.explanation_available ? '可用' : '暂不支持' }}</span>
          </div>
        </div>
        <InfoAlert :type="isRealModel ? 'success' : 'warning'" class="mt-16">
          {{ modelDescription }}
        </InfoAlert>
      </div>

      <InfoAlert type="info" class="mt-24">风险分数用于安排审查优先级，不是缺陷认定。</InfoAlert>

      <div class="card p-20 mt-24">
        <div class="section-title mb-16">代码变更 (diff)</div>
        <LoadingState v-if="diffLoading" text="正在加载代码变更..." />
        <ErrorState v-else-if="diffError" :message="diffError" @retry="loadDiff" />
        <EmptyState v-else-if="!diffText" text="该提交无 diff 内容或暂无可定位的变更证据，仅提供审查范围建议" icon="📝" />
        <pre v-else class="diff-block"><code>{{ diffText }}</code></pre>
        <InfoAlert type="info" class="mt-16">diff 绑定固定提交及父版本；无独立位置证据时仅展示变更范围，修复建议需人工确认。</InfoAlert>
      </div>

      <div class="card p-20 mt-24" v-if="!prediction.explanation_available">
        <div class="section-title mb-8">风险解释</div>
        <InfoAlert type="warning">当前模型暂不支持特征级解释。请结合代码变更内容进行人工审查。</InfoAlert>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import RiskTag from '@/components/common/RiskTag.vue'
import InfoAlert from '@/components/common/InfoAlert.vue'
import LoadingState from '@/components/common/LoadingState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import { getPrediction } from '@/api/prediction'
import { fetchModelCatalog } from '@/api/model'
import { getCommitDiff } from '@/api/batch'
import { levelFromBackend, formatDateTime } from '@/utils/format'
import { PREDICT_MODELS, DEFAULT_MODEL_ID, buildModelGroups, isUserModelId, userModelLabel } from '@/utils/models'

const route = useRoute()
const id = route.params.id
const loading = ref(true)
const error = ref(null)
const notFound = ref(false)
const prediction = ref({})
const selectedModel = ref(DEFAULT_MODEL_ID)
const switching = ref(false)
const diffLoading = ref(false)
const diffError = ref(null)
const diffText = ref('')
const userModelIds = ref([])
const catalogError = ref('')

async function loadModelCatalog() {
  catalogError.value = ''
  try {
    const res = await fetchModelCatalog()
    userModelIds.value = Array.isArray(res && res.predictable_model_ids) ? res.predictable_model_ids : []
  } catch (e) {
    userModelIds.value = []
    catalogError.value = (e && e.message) || '模型目录加载失败'
  }
}

// 下拉分组：冻结模型包 + 我的训练模型；当前记录已使用的模型（即使目录尚未加载到）自动补入
const modelGroups = computed(() =>
  buildModelGroups(userModelIds.value, [prediction.value && prediction.value.model_id])
)
const modelValues = computed(() => modelGroups.value.flatMap(g => g.options.map(o => o.value)))
const modelSourceLabel = computed(() =>
  isUserModelId(prediction.value.model_id) ? '🤖 我的训练模型' : '🤖 机器学习模型'
)

async function loadDiff() {
  diffLoading.value = true
  diffError.value = null
  try {
    const res = await getCommitDiff(id)
    diffText.value = (res && res.diff) || ''
  } catch (e) {
    diffError.value = e.message || '加载 diff 失败'
    diffText.value = ''
  } finally {
    diffLoading.value = false
  }
}

const isRealModel = computed(() => {
  const mid = prediction.value.model_id || ''
  return PREDICT_MODELS.some(m => m.value === mid) || isUserModelId(mid)
})

const modelDescription = computed(() => {
  const mid = prediction.value.model_id || ''
  const hit = PREDICT_MODELS.find(m => m.value === mid)
  if (hit) {
    return `该预测由冻结模型包中的「${hit.label}」生成，基于提交的 14 维变更特征计算风险概率。`
  }
  if (isUserModelId(mid)) {
    return `该预测由「我的训练模型」生成（${userModelLabel(mid)}，模型标识 ${mid}）。该模型由你在「训练与模型库」页用仓库数据集训练得到，基于提交的 14 维变更特征计算风险概率；其标注为启发式 SZZ，指标与局限以训练页为准。`
  }
  return '该记录的模型 ID 不在冻结模型包内，请重新执行预测以获取后端真实检测结果。'
})

async function loadData(forceRefresh = false) {
  loading.value = true
  error.value = null
  notFound.value = false
  try {
    prediction.value = await getPrediction(id, selectedModel.value, forceRefresh)
    // 若返回的是缓存记录，同步下拉框到该记录真实使用的模型，避免显示与数据不一致
    const mid = prediction.value.model_id || ''
    if (mid && modelValues.value.includes(mid)) {
      selectedModel.value = mid
    }
    loadDiff()
  } catch (e) {
    if (e.code === 404 || (e.message || '').includes('404') || (e.message || '').includes('Not Found')) {
      notFound.value = true
    } else {
      error.value = e.detail || e.message || '加载失败'
    }
  } finally {
    loading.value = false
  }
}

async function handleModelChange() {
  switching.value = true
  // 后端缓存键已含 model_id，切换模型不会命中其他模型的缓存；
  // 这里仍传 force_refresh=true，强制重新推理以取该模型的最新结果。
  await loadData(true)
  switching.value = false
}

onMounted(() => {
  loadModelCatalog()
  loadData(false)
})
</script>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: flex-start; }
.two-col { display: grid; grid-template-columns: 1.5fr 1fr; gap: 16px; }
.p-20 { padding: 20px; }
.commit-meta { display: flex; flex-direction: column; gap: 8px; }
.meta-row { display: flex; gap: 12px; font-size: 14px; }
.meta-label { color: var(--text-tertiary); min-width: 80px; }
.risk-score-card { text-align: center; }
.risk-score { font-size: 48px; font-weight: 700; color: var(--color-high-risk); line-height: 1; margin: 8px 0 12px; }
.model-switch-row { margin-bottom: 16px; display: flex; flex-direction: column; gap: 6px; }
.field-label { font-size: 13px; color: var(--text-secondary); }
.model-select { max-width: 360px; padding: 8px 12px; border: 1px solid var(--border-color); border-radius: var(--radius-sm); background: var(--bg-input); color: var(--text-primary); font-size: 14px; }
.model-info-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.model-info-item { display: flex; flex-direction: column; gap: 4px; }
.model-source { font-size: 14px; font-weight: 500; }
.model-source.real { color: var(--color-success); }
.model-source.unknown { color: var(--color-warning); }
.mt-24 { margin-top: 24px; }
.mt-16 { margin-top: 16px; }
.diff-block { background: var(--bg-code, #0d1117); color: var(--text-primary); padding: 16px; border-radius: var(--radius-sm); overflow: auto; max-height: 480px; font-size: 12px; line-height: 1.6; font-family: ui-monospace, monospace; border: 1px solid var(--border-color); }
.diff-block code { white-space: pre; }
</style>