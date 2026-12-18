// B 同学冻结模型包提供的 8 个可预测模型。
// value 必须是后端 manifest 中的英文 model_id，不能填中文名。
// 用于 GET /predictions/{commit_id}?model_id=... 与 POST /repos/{repo_id}/batch-predict?model_id=...
export const PREDICT_MODELS = [
  { value: 'logistic_regression', label: '逻辑回归（Logistic Regression）' },
  { value: 'decision_tree', label: '决策树（Decision Tree）' },
  { value: 'random_forest', label: '随机森林（Random Forest）' },
  { value: 'gradient_boosting', label: '梯度提升（Gradient Boosting）' },
  { value: 'knn', label: 'K 近邻（KNN）' },
  { value: 'rbf_svm', label: 'RBF 支持向量机（RBF SVM）' },
  { value: 'gaussian_nb', label: '高斯朴素贝叶斯（Gaussian NB）' },
  { value: 'deep_mlp', label: '深度多层感知机（Deep MLP）' }
]

export const DEFAULT_MODEL_ID = 'logistic_regression'
