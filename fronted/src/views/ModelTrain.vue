<template>
  <div class="model-train-page">
    <div class="page-header">
      <div>
        <h1 class="page-title">训练与模型库</h1>
        <p class="page-subtitle">上传 CSV 使用后端真实训练引擎 → 查看任务状态与验证指标 → 浏览后端模型目录。</p>
      </div>
    </div>

    <div class="card p-20 mt-16">
      <div class="section-title mb-8">数据集训练（模拟接口，暂不可用）</div>
      <InfoAlert type="warning" class="mb-16">
        该入口当前调用的是后端模拟训练接口，返回的指标不是真实结果。真实训练请使用下方「CSV 上传训练」。
      </InfoAlert>
      <EmptyState v-if="!datasets.length" text="暂无可用数据集，请先在「数据集与清洗」页生成" icon="📁" />
      <template v-else>
        <div class="form-grid">
          <div class="form-item">
            <label>数据集版本 <span class="required">*</span></label>
            <select v-model="form.dataset_id" class="mt-8">
              <option value="" disabled>请选择数据集</option>
              <option v-for="d in datasets" :key="d.dataset_id || d.task_id" :value="d.dataset_id || d.task_id">
                {{ d.dataset_id || d.task_id.slice(0, 8) }}（{{ d.repo_name || '未知仓库' }}）
              </option>
            </select>
          </div>
          <div class="form-item">
            <label>模型类型</label>
            <select v-model="form.model_type" class="mt-8">
              <option value="logistic_regression">逻辑回归（Logistic Regression）</option>
            </select>
          </div>
        </div>
        <div class="ratio-row mt-16">
          <div class="ratio-item">
            <label>训练集</label>
            <input v-model.number="form.train_ratio" type="number" step="0.05" readonly />
          </div>
          <div class="ratio-item">
            <label>验证集</label>
            <input v-model.number="form.val_ratio" type="number" step="0.05" readonly />
          </div>
          <div class="ratio-item">
            <label>测试集</label>
            <input v-model.number="form.test_ratio" type="number" step="0.05" readonly />
          </div>
        </div>
        <button class="btn btn-secondary mt-16" disabled>模拟训练（不可用）</button>
      </template>
    </div>

    <div class="card p-20 mt-16">
      <div class="section-title mb-8">CSV 上传训练（真实训练）</div>
      <p class="form-hint mb-16">上传本地 CSV 数据集直接训练。任务进度由后端返回，指标来自本次训练产物，不做数值估算。</p>
      <div class="upload-row">
        <input ref="fileInputRef" type="file" accept=".csv,.CSV" class="upload-input" @change="onFileChange" />
        <button class="btn btn-primary" :disabled="!uploadFile || uploading" @click="handleUpload">
          {{ uploading ? '上传中...' : '上传并训练' }}
        </button>
      </div>
      <div v-if="uploadFileName" class="text-sm text-secondary mt-8">已选择：{{ uploadFileName }}</div>
      <div v-if="isUploadTaskRunning" class="progress-track mt-8"><div class="progress-bar"></div></div>
      <div v-if="uploadTaskState" class="task-status mt-16">
        <StatusTag :status="uploadTaskStatusKind" />
        <span class="text-sm text-secondary ml-8">{{ uploadTaskState.message || uploadTaskState.status }}</span>
      </div>

      <div v-if="uploadResult" class="metrics-card mt-16">
        <div class="section-subtitle mb-8">验证集指标 · 模型 {{ uploadResult.modelId || '-' }}</div>
        <div class="metrics-grid">
          <StatCard label="AP" :value="fmtMetric(uploadMetric && uploadMetric.ap)" />
          <StatCard label="ROC AUC" :value="fmtMetric(uploadMetric && uploadMetric.roc_auc)" />
          <StatCard label="F1" :value="fmtMetric(uploadMetric && uploadMetric.f1)" />
          <StatCard label="Precision" :value="fmtMetric(uploadMetric && uploadMetric.precision)" />
          <StatCard label="Recall" :value="fmtMetric(uploadMetric && uploadMetric.recall)" />
        </div>
        <div v-if="uploadBudget" class="config-row mt-16">
          <div class="config-item">
            <span class="config-label">审查预算</span>
            <span class="config-value">{{ uploadBudget.budget ?? '-' }}</span>
          </div>
          <div class="config-item">
            <span class="config-label">预算内召回</span>
            <span class="config-value">{{ fmtMetric(uploadBudget.results?.skip_over_budget?.recall) }}</span>
          </div>
          <div class="config-item">
            <span class="config-label">严格前缀召回</span>
            <span class="config-value">{{ fmtMetric(uploadBudget.results?.strict_prefix?.recall) }}</span>
          </div>
        </div>
        <InfoAlert type="info" class="mt-16">
          以上为本次训练返回的验证集指标；后端未返回测试集评估结果，请勿当作测试成绩。缺失指标显示「-」。
        </InfoAlert>
        <div v-if="uploadResult.outputDir" class="form-hint mt-8">产物目录：{{ uploadResult.outputDir }}</div>
      </div>
    </div>

    <div class="card p-20 mt-16">
      <div class="table-header">
        <span class="section-title">模型库</span>
        <span class="text-sm text-secondary">服务端目录 {{ catalogModels.length }} 条 · 本地记录 {{ localModels.length }} 条</span>
      </div>
      <p class="form-hint mb-8">服务端记录来自 GET /models/；本地记录仅存于当前浏览器，删除本地记录不会删除服务端模型。</p>
      <InfoAlert v-if="catalogError" type="error" class="mb-16">
        {{ catalogError }}
        <button class="btn btn-secondary ml-8" :disabled="catalogLoading" @click="loadCatalog">重试</button>
      </InfoAlert>
      <div v-if="catalogLoading" class="text-sm text-secondary mb-8">正在加载后端模型目录...</div>
      <EmptyState v-if="!allModels.length" text="暂无模型记录，训练完成后将在此展示" icon="🤖" />
      <table v-else class="data-table">
        <thead>
          <tr><th>来源</th><th>模型ID</th><th>算法</th><th>数据集</th><th>验证 AP</th><th>验证 F1</th><th>操作</th></tr>
        </thead>
        <tbody>
          <tr v-for="m in allModels" :key="m.key">
            <td><span class="source-tag" :class="m.source">{{ m.source === 'server' ? '服务端' : '仅本地' }}</span></td>
            <td class="mono">{{ m.modelId || m.id || '-' }}</td>
            <td>{{ m.algorithm || '-' }}</td>
            <td class="mono">{{ (m.datasetId || '-').slice(0, 12) }}</td>
            <td>{{ fmtMetric(m.metrics && m.metrics.ap) }}</td>
            <td>{{ fmtMetric(m.metrics && m.metrics.f1) }}</td>
            <td class="action-cell">
              <button class="btn btn-link btn-view" @click="openView(m)">查看</button>
              <button v-if="m.source === 'local'" class="btn btn-link" @click="removeLocalModel(m.id)">移除本地记录</button>
              <span v-else class="text-sm text-secondary">服务端记录不可删</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="viewVisible" class="modal-mask" @click.self="closeView">
      <div class="modal-box">
        <div class="modal-header">
          <span class="modal-title">模型详情 · {{ viewModel && (viewModel.modelId || viewModel.id || '-') }}</span>
          <button class="modal-close" @click="closeView">×</button>
        </div>
        <div class="modal-body" v-if="viewModel">
          <div class="meta-grid">
            <StatCard label="模型ID" :value="viewModel.modelId || viewModel.id || '-'" />
            <StatCard label="来源" :value="viewModel.source === 'server' ? '服务端目录' : '仅本地'" />
            <StatCard label="算法" :value="viewModel.algorithm || '-'" />
            <StatCard label="数据集" :value="(viewModel.datasetId || '-').slice(0, 12)" />
            <StatCard v-if="viewModel.source === 'local'" label="状态" :value="viewModel.status || '-'" />
            <StatCard v-if="viewModel.source === 'local'" label="更新时间" :value="formatShortDateTime(viewModel.updatedAt)" />
            <StatCard v-else label="划分模式" :value="viewModel.splitMode || '-'" />
          </div>

          <div class="section-subtitle mt-16 mb-8">验证集指标</div>
          <div v-if="viewModel.metrics" class="metrics-grid">
            <StatCard label="AP" :value="fmtMetric(viewModel.metrics.ap)" />
            <StatCard label="ROC AUC" :value="fmtMetric(viewModel.metrics.roc_auc)" />
            <StatCard label="F1" :value="fmtMetric(viewModel.metrics.f1)" />
            <StatCard label="Precision" :value="fmtMetric(viewModel.metrics.precision)" />
            <StatCard label="Recall" :value="fmtMetric(viewModel.metrics.recall)" />
          </div>
          <EmptyState v-else text="该模型暂无验证集指标" icon="📊" />

          <div v-if="viewModel.budget" class="section-subtitle mt-16 mb-8">预算评估</div>
          <div v-if="viewModel.budget" class="config-row">
            <div class="config-item"><span class="config-label">审查预算</span><span class="config-value">{{ viewModel.budget.budget ?? '-' }}</span></div>
            <div class="config-item"><span class="config-label">预算内召回</span><span class="config-value">{{ fmtMetric(viewModel.budget.results?.skip_over_budget?.recall) }}</span></div>
            <div class="config-item"><span class="config-label">严格前缀召回</span><span class="config-value">{{ fmtMetric(viewModel.budget.results?.strict_prefix?.recall) }}</span></div>
          </div>

          <div class="section-subtitle mt-16 mb-8">训练配置</div>
          <div class="config-row">
            <template v-if="viewModel.ratios && viewModel.ratios.length === 3">
              <div class="config-item"><span class="config-label">训练集比例</span><span class="config-value">{{ fmtRatio(viewModel.ratios[0]) }}</span></div>
              <div class="config-item"><span class="config-label">验证集比例</span><span class="config-value">{{ fmtRatio(viewModel.ratios[1]) }}</span></div>
              <div class="config-item"><span class="config-label">测试集比例</span><span class="config-value">{{ fmtRatio(viewModel.ratios[2]) }}</span></div>
            </template>
            <span v-else class="text-sm text-secondary">后端未提供划分比例</span>
            <div v-if="viewModel.source === 'server'" class="config-item">
              <span class="config-label">测试集评估</span>
              <span class="config-value">{{ viewModel.testEvaluated ? '已执行' : '未执行' }}</span>
            </div>
          </div>
          <ul v-if="viewModel.notes && viewModel.notes.length" class="notes-list mt-16">
            <li v-for="(note, i) in viewModel.notes" :key="i" class="form-hint">{{ note }}</li>
          </ul>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="closeView">关闭</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import EmptyState from '@/components/common/EmptyState.vue'
import InfoAlert from '@/components/common/InfoAlert.vue'
import StatCard from '@/components/common/StatCard.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import { trainModelUpload, fetchModelCatalog } from '@/api/model'
import { useTaskPolling } from '@/composables/useTaskPolling'
import { listDatasets, listModels, removeModel } from '@/utils/localStore'
import { formatShortDateTime } from '@/utils/format'

const datasets = ref([])
const catalogModels = ref([])
const localModels = ref([])
const catalogLoading = ref(false)
const catalogError = ref('')
const viewVisible = ref(false)
const viewModel = ref(null)
const form = ref({
  dataset_id: '',
  model_type: 'logistic_regression',
  train_ratio: 0.7,
  val_ratio: 0.15,
  test_ratio: 0.15
})

const { taskState: uploadTaskState, poll: uploadPoll } = useTaskPolling()

const uploadFile = ref(null)
const uploadFileName = ref('')
const uploading = ref(false)
const fileInputRef = ref(null)
const uploadResult = ref(null)

const allModels = computed(() => [
  ...catalogModels.value.map(m => ({ ...m, key: `server_${m.id}` })),
  ...localModels.value.map(m => ({ ...normalizeLocalModel(m), key: `local_${m.task_id}` }))
])

const isUploadTaskRunning = computed(() => {
  const s = (uploadTaskState.value && uploadTaskState.value.status) || ''
  return uploading.value || s === 'pending' || s === 'processing'
})

const uploadTaskStatusKind = computed(() => {
  const s = (uploadTaskState.value && uploadTaskState.value.status) || ''
  if (s === 'success') return 'done'
  if (s === 'failed' || s === 'error') return 'failed'
  if (s === 'processing' || s === 'pending') return 'reviewing'
  return 'waiting'
})

const uploadMetric = computed(() => resolveMetricSet(uploadResult.value?.metrics, uploadResult.value?.modelId))
const uploadBudget = computed(() => uploadMetric.value?.budget || null)

function fmtMetric(v) {
  if (v == null || v === '' || isNaN(v)) return '-'
  return Number(v).toFixed(4)
}

function fmtRatio(v) {
  if (v == null || isNaN(v)) return '-'
  return Number(v).toFixed(2)
}

function inferModelId(metrics) {
  if (!metrics || typeof metrics !== 'object') return ''
  const keys = Object.keys(metrics)
  if (!keys.length) return ''
  if (keys.includes('ap') || keys.includes('roc_auc') || keys.includes('f1')) return ''
  return keys[0]
}

function resolveMetricSet(metrics, modelId) {
  if (!metrics || typeof metrics !== 'object') return null
  if (['ap', 'roc_auc', 'f1'].some(k => k in metrics)) return metrics
  const key = modelId && metrics[modelId] ? modelId : Object.keys(metrics)[0]
  const set = key ? metrics[key] : null
  return set && typeof set === 'object' ? set : null
}

function normalizeServerModel(m) {
  const metricSet = resolveMetricSet(m.metrics, m.model_id)
  return {
    source: 'server',
    id: m.run_id || m.model_id || inferModelId(m.metrics) || '-',
    modelId: m.model_id || inferModelId(m.metrics),
    algorithm: m.model_id || inferModelId(m.metrics),
    datasetId: m.dataset_version || (m.source_sha256 || '').slice(0, 12),
    metrics: metricSet,
    budget: metricSet?.budget || null,
    ratios: Array.isArray(m.ratios) ? m.ratios : null,
    splitMode: m.split_mode || '',
    testEvaluated: m.test_evaluated,
    notes: Array.isArray(m.notes) ? m.notes : []
  }
}

function normalizeLocalModel(m) {
  const metricSet = resolveMetricSet(m.metrics, m.model_id)
  const hasRatios = [m.train_ratio, m.val_ratio, m.test_ratio].some(v => v != null)
  return {
    source: 'local',
    id: m.task_id,
    modelId: m.model_id,
    algorithm: m.model_type,
    datasetId: m.dataset_id,
    metrics: metricSet,
    budget: metricSet?.budget || null,
    ratios: hasRatios ? [m.train_ratio, m.val_ratio, m.test_ratio] : null,
    status: m.status,
    updatedAt: m.updated_at
  }
}

async function loadCatalog() {
  catalogLoading.value = true
  catalogError.value = ''
  try {
    const res = await fetchModelCatalog()
    const list = Array.isArray(res && res.models) ? res.models : []
    catalogModels.value = list.map(normalizeServerModel)
  } catch (e) {
    catalogModels.value = []
    catalogError.value = (e && e.message) || '后端模型目录加载失败'
  } finally {
    catalogLoading.value = false
  }
}

function openView(m) {
  viewModel.value = m
  viewVisible.value = true
}

function closeView() {
  viewVisible.value = false
  viewModel.value = null
}

function removeLocalModel(taskId) {
  removeModel(taskId)
  localModels.value = listModels()
  if (viewModel.value && viewModel.value.id === taskId) closeView()
}

function onFileChange(e) {
  const f = e.target.files && e.target.files[0]
  if (!f) {
    uploadFile.value = null
    uploadFileName.value = ''
    return
  }
  if (!f.name.toLowerCase().endsWith('.csv')) {
    uploadFile.value = null
    uploadFileName.value = ''
    uploadTaskState.value = { status: 'failed', message: '只支持 CSV 格式的文件' }
    if (fileInputRef.value) fileInputRef.value.value = ''
    return
  }
  uploadFile.value = f
  uploadFileName.value = f.name
  uploadTaskState.value = null
  uploadResult.value = null
}

async function handleUpload() {
  if (!uploadFile.value) return
  uploading.value = true
  uploadResult.value = null
  try {
    const res = await trainModelUpload(uploadFile.value)
    const taskId = res && res.task_id
    if (!taskId) throw new Error('后端未返回任务 ID，请稍后重试')
    uploadPoll(taskId, async (finalState) => {
      const status = (finalState && finalState.status) || 'failed'
      if (status === 'success') {
        const modelId = finalState.model_id || inferModelId(finalState.metrics)
        uploadResult.value = {
          status,
          modelId,
          metrics: resolveMetricSet(finalState.metrics, finalState.model_id),
          outputDir: finalState.output_dir || ''
        }
        await loadCatalog()
      } else {
        uploadResult.value = null
      }
      localModels.value = listModels()
    })
  } catch (e) {
    uploadResult.value = null
    uploadTaskState.value = { status: 'failed', message: (e && e.message) || '上传训练失败' }
  } finally {
    uploading.value = false
  }
}

onMounted(() => {
  datasets.value = listDatasets().filter(d => d.status === 'success')
  localModels.value = listModels()
  loadCatalog()
})
</script>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: flex-start; }
.p-20 { padding: 20px; }
.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.form-item { display: flex; flex-direction: column; }
.form-item label { font-size: 13px; color: var(--text-secondary); }
.required { color: var(--color-error); }
.form-hint { font-size: 12px; color: var(--text-tertiary); }
select, input { padding: 8px 12px; border: 1px solid var(--border-color); border-radius: var(--radius-sm); background: var(--bg-input); color: var(--text-primary); font-size: 14px; }
.section-subtitle { font-size: 13px; color: var(--text-secondary); font-weight: 500; }
.ratio-row { display: flex; gap: 16px; align-items: flex-end; flex-wrap: wrap; }
.ratio-item { display: flex; flex-direction: column; gap: 4px; }
.ratio-item label { font-size: 12px; color: var(--text-tertiary); }
.ratio-item input { width: 100px; }
.task-status { display: flex; align-items: center; }
.ml-8 { margin-left: 8px; }
.metrics-card { padding: 16px; border: 1px solid var(--border-color); border-radius: var(--radius-sm); background: var(--bg-card-hover); }
.metrics-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; }
.table-header { display: flex; justify-content: space-between; align-items: center; padding-bottom: 12px; }
.data-table { width: 100%; }
.data-table th, .data-table td { padding: 10px 14px; text-align: left; border-bottom: 1px solid var(--border-color); }
.data-table th { font-size: 12px; color: var(--text-tertiary); font-weight: 500; }
.data-table td { font-size: 13px; }
.mono { font-family: ui-monospace, monospace; }
.btn-link { background: none; border: none; color: var(--color-error); cursor: pointer; font-size: 13px; }
.action-cell { display: flex; gap: 12px; align-items: center; }
.btn-view { color: var(--color-primary, #4c8dff); }
.mt-16 { margin-top: 16px; }
.mt-8 { margin-top: 8px; }
.mb-16 { margin-bottom: 16px; }
.mb-8 { margin-bottom: 8px; }

.modal-mask { position: fixed; inset: 0; background: rgba(0,0,0,0.55); display: flex; align-items: center; justify-content: center; z-index: 1000; }
.modal-box { width: 640px; max-width: 92vw; max-height: 86vh; display: flex; flex-direction: column; background: var(--bg-card, #1e2330); border: 1px solid var(--border-color); border-radius: 8px; overflow: hidden; }
.modal-header { display: flex; justify-content: space-between; align-items: center; padding: 14px 20px; border-bottom: 1px solid var(--border-color); }
.modal-title { font-size: 15px; color: var(--text-primary); font-weight: 600; }
.modal-close { background: none; border: none; color: var(--text-secondary); font-size: 22px; cursor: pointer; line-height: 1; }
.modal-body { padding: 16px 20px; overflow: auto; flex: 1; }
.meta-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
.config-row { display: flex; gap: 24px; flex-wrap: wrap; }
.config-item { display: flex; flex-direction: column; gap: 4px; }
.config-label { font-size: 12px; color: var(--text-tertiary); }
.config-value { font-size: 14px; color: var(--text-primary); font-family: ui-monospace, monospace; }
.notes-list { margin: 0; padding-left: 18px; }
.modal-footer { display: flex; justify-content: flex-end; gap: 10px; padding: 12px 20px; border-top: 1px solid var(--border-color); }
.upload-row { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.upload-input { flex: 1; min-width: 240px; }
.progress-track { height: 4px; background: var(--bg-tag); border-radius: 2px; overflow: hidden; }
.progress-bar { height: 100%; width: 30%; background: var(--color-primary, #4c8dff); animation: indeterminate 1.2s infinite ease-in-out; }
@keyframes indeterminate { 0% { transform: translateX(-100%); } 100% { transform: translateX(400%); } }
.source-tag { display: inline-flex; padding: 2px 8px; border-radius: 10px; font-size: 12px; }
.source-tag.server { background: var(--color-info-bg); color: var(--color-info); }
.source-tag.local { background: var(--bg-tag); color: var(--text-tertiary); }
</style>
