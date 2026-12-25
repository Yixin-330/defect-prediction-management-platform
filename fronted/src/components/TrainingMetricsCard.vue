<template>
  <div class="metrics-card">
    <div class="section-subtitle mb-8">验证集指标 · 本次训练 {{ modelCount }} 个模型</div>
    <div v-for="item in metricsList" :key="item.name" class="metric-block">
      <div class="text-sm text-secondary mb-8">{{ modelLabel(item.name) }}</div>
      <div class="metrics-grid">
        <StatCard label="AP" :value="fmtMetric(item.set.ap)" />
        <StatCard label="ROC AUC" :value="fmtMetric(item.set.roc_auc)" />
        <StatCard label="F1" :value="fmtMetric(item.set.f1)" />
        <StatCard label="Precision" :value="fmtMetric(item.set.precision)" />
        <StatCard label="Recall" :value="fmtMetric(item.set.recall)" />
      </div>
    </div>
    <div v-if="budget" class="config-row mt-16">
      <div class="config-item">
        <span class="config-label">审查预算</span>
        <span class="config-value">{{ budget.budget ?? '-' }}</span>
      </div>
      <div class="config-item">
        <span class="config-label">预算内召回</span>
        <span class="config-value">{{ fmtMetric(budget.results?.skip_over_budget?.recall) }}</span>
      </div>
      <div class="config-item">
        <span class="config-label">严格前缀召回</span>
        <span class="config-value">{{ fmtMetric(budget.results?.strict_prefix?.recall) }}</span>
      </div>
    </div>
    <InfoAlert type="info" class="mt-16">
      以上为本次训练返回的验证集指标；后端未返回测试集评估结果，请勿当作测试成绩。缺失指标显示「-」。
    </InfoAlert>
    <div v-if="result.outputDir" class="form-hint mt-8">产物目录：{{ result.outputDir }}</div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import StatCard from '@/components/common/StatCard.vue'
import InfoAlert from '@/components/common/InfoAlert.vue'
import { PREDICT_MODELS } from '@/utils/models'

const props = defineProps({
  // { modelId, models: [], metrics: {}, outputDir }
  result: { type: Object, required: true }
})

function fmtMetric(v) {
  if (v == null || v === '' || isNaN(v)) return '-'
  return Number(v).toFixed(4)
}

function modelLabel(value) {
  const hit = PREDICT_MODELS.find(m => m.value === value)
  return hit ? hit.label : (value || '-')
}

function resolveMetricSet(metrics, modelId) {
  if (!metrics || typeof metrics !== 'object') return null
  if (['ap', 'roc_auc', 'f1'].some(k => k in metrics)) return metrics
  const key = modelId && metrics[modelId] ? modelId : Object.keys(metrics)[0]
  const set = key ? metrics[key] : null
  return set && typeof set === 'object' ? set : null
}

const modelCount = computed(() => (props.result.models && props.result.models.length) || 1)

const metricsList = computed(() => {
  const m = props.result.metrics
  if (!m || typeof m !== 'object') return []
  if (['ap', 'roc_auc', 'f1'].some(k => k in m)) {
    return [{ name: props.result.modelId || '-', set: m }]
  }
  return Object.entries(m)
    .filter(([, set]) => set && typeof set === 'object')
    .map(([name, set]) => ({ name, set }))
})

const budget = computed(() => {
  const metric = resolveMetricSet(props.result.metrics, props.result.modelId)
  return metric?.budget || null
})
</script>

<style scoped>
.metrics-card { padding: 16px; border: 1px solid var(--border-color); border-radius: var(--radius-sm); background: var(--bg-card-hover); }
.section-subtitle { font-size: 13px; color: var(--text-secondary); font-weight: 500; }
.metrics-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; }
.metric-block + .metric-block { margin-top: 16px; padding-top: 16px; border-top: 1px solid var(--border-color); }
.config-row { display: flex; gap: 24px; flex-wrap: wrap; }
.config-item { display: flex; flex-direction: column; gap: 4px; }
.config-label { font-size: 12px; color: var(--text-tertiary); }
.config-value { font-size: 14px; color: var(--text-primary); font-family: ui-monospace, monospace; }
.form-hint { font-size: 12px; color: var(--text-tertiary); }
.mt-16 { margin-top: 16px; }
.mt-8 { margin-top: 8px; }
.mb-8 { margin-bottom: 8px; }
</style>
