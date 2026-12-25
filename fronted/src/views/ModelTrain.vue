<template>
  <div class="model-train-page">
    <div class="page-header">
      <div>
        <h1 class="page-title">训练与模型库</h1>
        <p class="page-subtitle">上传 CSV 或用仓库数据集（SZZ 真实标签）训练 → 查看任务状态与验证指标 → 浏览后端模型目录。</p>
      </div>
    </div>

    <div class="card p-20 mt-16">
      <div class="section-title mb-8">CSV 上传训练（真实训练）</div>
      <p class="form-hint mb-16">上传本地 CSV 数据集直接训练。任务进度由后端返回，指标来自本次训练产物，不做数值估算。</p>
      <div class="model-select mb-16">
        <div class="section-subtitle mb-8">训练模型 <span class="required">*</span>（可多选，对应后端训练引擎注册的 8 个算法）</div>
        <div class="model-options">
          <label v-for="m in PREDICT_MODELS" :key="m.value" class="model-option" :class="{ checked: selectedModels.includes(m.value) }">
            <input type="checkbox" :value="m.value" v-model="selectedModels" />
            <span>{{ m.label }}</span>
          </label>
        </div>
        <div class="form-hint mt-8">已选 {{ selectedModels.length }} 个；默认仅逻辑回归，与后端原有行为一致。</div>
      </div>
      <div class="upload-row">
        <input ref="fileInputRef" type="file" accept=".csv,.CSV" class="upload-input" @change="onFileChange" />
        <button class="btn btn-primary" :disabled="!uploadFile || uploading || !selectedModels.length" @click="handleUpload">
          {{ uploading ? '上传中...' : '上传并训练' }}
        </button>
      </div>
      <div v-if="uploadFileName" class="text-sm text-secondary mt-8">已选择：{{ uploadFileName }}</div>
      <div v-if="isUploadTaskRunning" class="progress-track mt-8"><div class="progress-bar"></div></div>
      <div v-if="uploadTaskState" class="task-status mt-16">
        <StatusTag :status="uploadTaskStatusKind" />
        <span class="text-sm text-secondary ml-8">{{ uploadTaskState.message || uploadTaskState.status }}</span>
      </div>

      <TrainingMetricsCard v-if="uploadResult" :result="uploadResult" class="mt-16" />
    </div>

    <div class="card p-20 mt-16">
      <div class="table-header">
        <span class="section-title">仓库数据集训练（SZZ 真实标签）</span>
        <button class="btn btn-secondary" :disabled="datasetsLoading" @click="loadDatasets()">{{ datasetsLoading ? '加载中...' : '↻ 刷新数据集' }}</button>
      </div>
      <p class="form-hint mb-16">先到「数据集与清洗」页对仓库执行 SZZ 标注生成数据集，再在此选择数据集直接训练。标签来自启发式 SZZ（非人工标注），指标以本次训练返回为准。</p>
      <InfoAlert v-if="datasetsError" type="error" class="mb-16">
        {{ datasetsError }}
        <button class="btn btn-secondary ml-8" :disabled="datasetsLoading" @click="loadDatasets()">重试</button>
      </InfoAlert>
      <div v-if="datasetsLoading && !datasets.length" class="text-sm text-secondary mb-8">正在加载已生成的仓库数据集...</div>
      <EmptyState v-if="!datasets.length && !datasetsLoading && !datasetsError" text="暂无仓库数据集，请先到「数据集与清洗」页生成" icon="📦" />
      <template v-if="datasets.length">
        <div class="form-item mb-16">
          <label>选择数据集（来自 GET /datasets，最近生成在前）</label>
          <select v-model="selectedDatasetId" :disabled="trainingFromDataset">
            <option v-for="d in datasets" :key="d.dataset_id" :value="d.dataset_id">{{ datasetOptionLabel(d) }}</option>
          </select>
        </div>
        <div class="section-subtitle mb-8">训练算法（单选，训练产物统一以 run_&lt;任务ID&gt;:&lt;算法&gt; 注册为可预测模型）</div>
        <div class="model-options mb-16">
          <label v-for="m in PREDICT_MODELS" :key="m.value" class="model-option" :class="{ checked: datasetModelType === m.value }">
            <input type="radio" :value="m.value" v-model="datasetModelType" />
            <span>{{ m.label }}</span>
          </label>
        </div>
        <InfoAlert v-if="selectedDataset && !isDatasetSelectable(selectedDataset)" type="warning">
          该数据集当前不可训练：{{ selectedDataset.trainable === false ? trainBlockerText(selectedDataset.train_blocker) : '数据集 CSV 文件已丢失，请到「数据集与清洗」页重新生成' }}
        </InfoAlert>
        <div v-else-if="selectedDataset" class="form-actions">
          <button class="btn btn-primary" :disabled="isDatasetTaskRunning" @click="handleDatasetTrain">
            {{ trainingFromDataset ? '提交中...' : (isDatasetTaskRunning ? '训练中...' : '用该数据集开始训练') }}
          </button>
        </div>
        <div v-if="isDatasetTaskRunning" class="progress-track mt-8"><div class="progress-bar"></div></div>
        <div v-if="datasetTaskState" class="task-status mt-16">
          <StatusTag :status="datasetTaskStatusKind" />
          <span class="text-sm text-secondary ml-8">{{ datasetTaskState.message || datasetTaskState.status }}</span>
        </div>
        <TrainingMetricsCard v-if="datasetTrainResult" :result="datasetTrainResult" class="mt-16" />
        <div v-if="datasetTrainResult && datasetTrainResult.modelKey" class="form-hint mt-8">
          训练产物已注册为可预测模型：<span class="mono">{{ datasetTrainResult.modelKey }}</span>。可在「批量预测」页的「我的训练模型」分组中选用。
        </div>
      </template>
    </div>

    <div class="card p-20 mt-16">
      <div class="table-header">
        <span class="section-title">模型库</span>
        <span class="text-sm text-secondary">服务端目录 {{ catalogModels.length }} 条 · 后端真实训练产物</span>
      </div>
      <p class="form-hint mb-8">记录来自 GET /models/ 读取的服务端训练产物与验证指标，页面不保存任何本地占位记录。</p>
      <InfoAlert v-if="catalogError" type="error" class="mb-16">
        {{ catalogError }}
        <button class="btn btn-secondary ml-8" :disabled="catalogLoading" @click="loadCatalog">重试</button>
      </InfoAlert>
      <div v-if="catalogLoading" class="text-sm text-secondary mb-8">正在加载后端模型目录...</div>
      <EmptyState v-if="!catalogModels.length" text="暂无模型记录，训练完成后将在此展示" icon="🤖" />
      <table v-else class="data-table">
        <thead>
          <tr><th>来源</th><th>模型ID</th><th>算法</th><th>预测模型ID</th><th>数据集</th><th>验证 AP</th><th>验证 F1</th><th>操作</th></tr>
        </thead>
        <tbody>
          <tr v-for="m in catalogModels" :key="m.key">
            <td><span class="source-tag server">服务端</span></td>
            <td class="mono">{{ m.modelId || m.id || '-' }}</td>
            <td>{{ m.algorithm || '-' }}</td>
            <td class="mono">{{ m.predictKey || '-' }}</td>
            <td class="mono">{{ (m.datasetId || '-').slice(0, 12) }}</td>
            <td>{{ fmtMetric(m.metrics && m.metrics.ap) }}</td>
            <td>{{ fmtMetric(m.metrics && m.metrics.f1) }}</td>
            <td class="action-cell">
              <button class="btn btn-link btn-view" @click="openView(m)">查看</button>
              <router-link v-if="m.predictKey" class="btn btn-link btn-view" :to="{ path: '/batch-predict', query: { model_id: m.predictKey } }">去批量预测</router-link>
              <span class="text-sm text-secondary">服务端记录不可删</span>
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
            <StatCard label="预测模型ID" :value="viewModel.predictKey || '-'" />
            <StatCard label="来源" value="服务端目录" />
            <StatCard label="算法" :value="viewModel.algorithm || '-'" />
            <StatCard label="数据集" :value="(viewModel.datasetId || '-').slice(0, 12)" />
            <StatCard label="划分模式" :value="viewModel.splitMode || '-'" />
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
            <div class="config-item">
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
import { useRoute } from 'vue-router'
import EmptyState from '@/components/common/EmptyState.vue'
import InfoAlert from '@/components/common/InfoAlert.vue'
import StatCard from '@/components/common/StatCard.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import TrainingMetricsCard from '@/components/TrainingMetricsCard.vue'
import { trainModelUpload, trainModelFromDataset, fetchModelCatalog } from '@/api/model'
import { listDatasets } from '@/api/dataset'
import { useTaskPolling } from '@/composables/useTaskPolling'
import { PREDICT_MODELS, DEFAULT_MODEL_ID } from '@/utils/models'
import { trainBlockerText } from '@/utils/training'

const route = useRoute()
const predictableIds = ref([])
const catalogModels = ref([])
const catalogLoading = ref(false)
const catalogError = ref('')
const viewVisible = ref(false)
const viewModel = ref(null)

const { taskState: uploadTaskState, poll: uploadPoll } = useTaskPolling()

const uploadFile = ref(null)
const uploadFileName = ref('')
const uploading = ref(false)
const fileInputRef = ref(null)
const uploadResult = ref(null)
const selectedModels = ref([DEFAULT_MODEL_ID])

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

function taskStatusKind(status) {
  if (status === 'success') return 'done'
  if (status === 'failed' || status === 'error') return 'failed'
  if (status === 'processing' || status === 'pending') return 'reviewing'
  return 'waiting'
}

// ===== 仓库数据集训练（POST /models/train，数据集来自 POST /datasets/generate）=====
const datasets = ref([])
const datasetsLoading = ref(false)
const datasetsError = ref('')
const selectedDatasetId = ref('')
const datasetModelType = ref(DEFAULT_MODEL_ID)
const trainingFromDataset = ref(false)
const datasetTrainResult = ref(null)
const { taskState: datasetTaskState, poll: datasetPoll } = useTaskPolling()

const selectedDataset = computed(() => datasets.value.find(d => d.dataset_id === selectedDatasetId.value) || null)

function isDatasetSelectable(d) {
  return !!(d && d.trainable !== false && d.csv_exists !== false)
}

const isDatasetTaskRunning = computed(() => {
  const s = (datasetTaskState.value && datasetTaskState.value.status) || ''
  return trainingFromDataset.value || s === 'pending' || s === 'processing'
})

const datasetTaskStatusKind = computed(() => taskStatusKind((datasetTaskState.value && datasetTaskState.value.status) || ''))

function datasetOptionLabel(d) {
  const state = isDatasetSelectable(d) ? '可训练' : '不可训练'
  return `${d.dataset_id} · ${d.dataset_name || '未命名'} · ${d.repo_name || '仓库#' + d.repo_id} · ${d.rows ?? '-'} 条 / 正样本 ${d.positives ?? '-'} · ${state}`
}

async function loadDatasets(preferId) {
  datasetsLoading.value = true
  datasetsError.value = ''
  try {
    const res = await listDatasets()
    const list = Array.isArray(res && res.datasets) ? res.datasets : []
    datasets.value = list
    const wanted = preferId || selectedDatasetId.value || route.query.dataset_id
    if (wanted && list.some(d => d.dataset_id === wanted)) {
      selectedDatasetId.value = wanted
    } else if (!list.some(d => d.dataset_id === selectedDatasetId.value)) {
      const firstTrainable = list.find(isDatasetSelectable)
      selectedDatasetId.value = (firstTrainable || list[0] || {}).dataset_id || ''
    }
  } catch (e) {
    datasetsError.value = (e && e.message) || '数据集列表加载失败'
  } finally {
    datasetsLoading.value = false
  }
}

async function handleDatasetTrain() {
  const ds = selectedDataset.value
  if (!ds || !isDatasetSelectable(ds) || isDatasetTaskRunning.value) return
  trainingFromDataset.value = true
  datasetTrainResult.value = null
  datasetTaskState.value = { status: 'pending', message: '正在提交训练任务...' }
  try {
    const res = await trainModelFromDataset(ds.dataset_id, datasetModelType.value)
    const taskId = res && res.task_id
    if (!taskId) throw new Error('后端未返回任务 ID，请稍后重试')
    datasetPoll(taskId, async (finalState) => {
      const status = (finalState && finalState.status) || 'failed'
      if (status === 'success') {
        const modelId = finalState.model_id || inferModelId(finalState.metrics)
        datasetTrainResult.value = {
          status,
          modelId,
          models: Array.isArray(finalState.models) ? finalState.models : [modelId],
          metrics: finalState.metrics || {},
          outputDir: finalState.output_dir || '',
          modelKey: Array.isArray(finalState.model_ids) && finalState.model_ids.length ? finalState.model_ids[0] : ''
        }
        await Promise.all([loadCatalog(), loadDatasets(ds.dataset_id)])
      } else {
        datasetTrainResult.value = null
      }
    })
  } catch (e) {
    datasetTrainResult.value = null
    datasetTaskState.value = { status: 'failed', message: (e && e.message) || '数据集训练失败' }
  } finally {
    trainingFromDataset.value = false
  }
}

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
  const algorithm = m.model_id || inferModelId(m.metrics)
  // 可预测标识：训练产物统一注册为 run_<run_id>:<算法>，仅当后端 /models/ 的
  // predictable_model_ids 包含它时才展示（避免给不可推理的产物伪造入口）。
  const candidate = m.run_id && algorithm ? `run_${m.run_id}:${algorithm}` : ''
  return {
    source: 'server',
    id: m.run_id || m.model_id || inferModelId(m.metrics) || '-',
    modelId: m.model_id || inferModelId(m.metrics),
    algorithm,
    predictKey: candidate && predictableIds.value.includes(candidate) ? candidate : '',
    datasetId: m.dataset_version || (m.source_sha256 || '').slice(0, 12),
    metrics: metricSet,
    budget: metricSet?.budget || null,
    ratios: Array.isArray(m.ratios) ? m.ratios : null,
    splitMode: m.split_mode || '',
    testEvaluated: m.test_evaluated,
    notes: Array.isArray(m.notes) ? m.notes : []
  }
}

async function loadCatalog() {
  catalogLoading.value = true
  catalogError.value = ''
  try {
    const res = await fetchModelCatalog()
    const list = Array.isArray(res && res.models) ? res.models : []
    predictableIds.value = Array.isArray(res && res.predictable_model_ids) ? res.predictable_model_ids : []
    catalogModels.value = list.map((m, i) => ({
      ...normalizeServerModel(m),
      key: `server_${m.run_id || m.model_id || i}`
    }))
  } catch (e) {
    catalogModels.value = []
    predictableIds.value = []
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
  if (!selectedModels.value.length) {
    uploadTaskState.value = { status: 'failed', message: '请至少选择一个训练模型' }
    return
  }
  uploading.value = true
  uploadResult.value = null
  try {
    const res = await trainModelUpload(uploadFile.value, selectedModels.value)
    const taskId = res && res.task_id
    if (!taskId) throw new Error('后端未返回任务 ID，请稍后重试')
    uploadPoll(taskId, async (finalState) => {
      const status = (finalState && finalState.status) || 'failed'
      if (status === 'success') {
        const modelId = finalState.model_id || inferModelId(finalState.metrics)
        uploadResult.value = {
          status,
          modelId,
          models: Array.isArray(finalState.models) ? finalState.models : [modelId],
          metrics: finalState.metrics || {},
          outputDir: finalState.output_dir || ''
        }
        await loadCatalog()
      } else {
        uploadResult.value = null
      }
    })
  } catch (e) {
    uploadResult.value = null
    uploadTaskState.value = { status: 'failed', message: (e && e.message) || '上传训练失败' }
  } finally {
    uploading.value = false
  }
}

onMounted(() => {
  loadCatalog()
  loadDatasets()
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
.model-options { display: grid; grid-template-columns: repeat(2, minmax(240px, 1fr)); gap: 8px; }
.model-option { display: flex; gap: 8px; align-items: center; padding: 8px 12px; border: 1px solid var(--border-color); border-radius: var(--radius-sm); font-size: 13px; color: var(--text-primary); cursor: pointer; }
.model-option.checked { border-color: var(--color-primary, #4c8dff); background: var(--bg-card-hover); }
.model-option input { width: auto; padding: 0; }
.metric-block + .metric-block { margin-top: 16px; padding-top: 16px; border-top: 1px solid var(--border-color); }
.progress-track { height: 4px; background: var(--bg-tag); border-radius: 2px; overflow: hidden; }
.progress-bar { height: 100%; width: 30%; background: var(--color-primary, #4c8dff); animation: indeterminate 1.2s infinite ease-in-out; }
@keyframes indeterminate { 0% { transform: translateX(-100%); } 100% { transform: translateX(400%); } }
.source-tag { display: inline-flex; padding: 2px 8px; border-radius: 10px; font-size: 12px; }
.source-tag.server { background: var(--color-info-bg); color: var(--color-info); }
.source-tag.local { background: var(--bg-tag); color: var(--text-tertiary); }
</style>
