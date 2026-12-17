"""线上/离线特征与预测一致性检查。

核对三条链路是否一致：
1. 离线 CSV（backen/data/feature_dataset_all.csv）与线上数据库 commits 表的 14 维原始特征逐维一致；
2. 对同一提交，离线特征与线上特征送入同一冻结模型后 risk_score 一致；
3. 交付包样例（sample_request.json / sample_response.json）仍可复现。

失败时以非 0 退出码结束并打印差异明细，可直接用于 openspec 2.4 的回归检查。
不修改数据库，不修改任何模型文件。

运行（项目根目录）：
    ./.venv/Scripts/python.exe backen/check_feature_consistency.py
"""
import csv
import json
import sys
from pathlib import Path

BACKEN = Path(__file__).resolve().parent
ROOT = BACKEN.parent
DB_PATH = BACKEN / "sql_app.db"
OFFLINE_CSV = BACKEN / "data" / "feature_dataset_all.csv"
HANDOFF = BACKEN / "jit-model-handoff-v1"
SAMPLE_REQ = HANDOFF / "sample_request.json"
SAMPLE_RESP = HANDOFF / "sample_response.json"
REPORT_PATH = BACKEN / "reports" / "feature_consistency_report.json"

FEATURES = ["ns", "nd", "nf", "entropy", "la", "ld", "lt", "fix",
            "ndev", "age", "nuc", "exp", "rexp", "sexp"]
TOL = 1e-9  # 浮点字段比较容差


def load_offline():
    """commit_sha(lower) -> {feature: float}，跳过无 14 维特征的坏行。"""
    import sqlite3  # noqa: F401  (仅占位，保持函数独立)
    data = {}
    bad = 0
    with OFFLINE_CSV.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            sha = (row.get("commit_hash") or "").strip().lower()
            if not sha:
                bad += 1
                continue
            try:
                vec = {k: float(row[k]) for k in FEATURES}
            except (KeyError, ValueError, TypeError):
                bad += 1
                continue
            data[sha] = vec
    return data, bad


def load_online():
    import sqlite3
    con = sqlite3.connect(DB_PATH)
    cols = ", ".join(FEATURES)
    rows = con.execute(f"SELECT hash, {cols} FROM commits").fetchall()
    con.close()
    return {h.lower(): dict(zip(FEATURES, vals)) for h, *vals in rows}


def diff_features(offline_vec, online_vec):
    return [
        {"feature": k, "offline": offline_vec[k], "online": online_vec[k]}
        for k in FEATURES
        if abs(float(offline_vec[k]) - float(online_vec[k])) > TOL
    ]


def main():
    sys.path.insert(0, str(HANDOFF))
    from adapter import Predictor  # noqa: E402

    errors = []
    report = {
        "check": "online_offline_feature_and_prediction_consistency",
        "feature_schema_version": "jit14-v5-preliminary",
        "feature_count": len(FEATURES),
    }

    offline, offline_bad = load_offline()
    online = load_online()
    report["offline_rows"] = len(offline)
    report["online_rows"] = len(online)
    report["offline_skipped_bad_rows"] = offline_bad

    # 只核对离线数据集覆盖到的提交；线上多出的提交不属于本批次，单独列出
    common = sorted(set(offline) & set(online))
    online_only = sorted(set(online) - set(offline))
    report["compared_commits"] = len(common)
    report["online_only_commits"] = len(online_only)

    feature_ok = 0
    feature_diff = []
    for sha in common:
        diffs = diff_features(offline[sha], online[sha])
        if diffs:
            feature_diff.append({"commit_sha": sha, "diffs": diffs})
        else:
            feature_ok += 1
    report["feature_identical_commits"] = feature_ok
    report["feature_mismatch_commits"] = len(feature_diff)
    if feature_diff:
        errors.append(f"{len(feature_diff)} 条提交的 14 维特征不一致")
        report["feature_diff_samples"] = feature_diff[:20]

    # 预测一致性：同一提交、同一模型，离线/在线两条特征路径 risk_score 必须相同
    predictor = Predictor(str(HANDOFF))
    pred_checked = 0
    pred_diff = []
    for sha in common[:200]:  # 抽样 200 条，覆盖足够且不拖慢检查
        req_off = {"feature_schema_version": "jit14-v5-preliminary",
                   "model_id": "logistic_regression",
                   "records": [{"project_id": "consistency-check", "commit_sha": sha,
                                "features": offline[sha]}]}
        req_on = dict(req_off)
        req_on["records"] = [{"project_id": "consistency-check", "commit_sha": sha,
                              "features": online[sha]}]
        a = predictor.predict_batch(req_off)["results"][0]
        b = predictor.predict_batch(req_on)["results"][0]
        if a.get("status") != "success" or b.get("status") != "success":
            pred_diff.append({"commit_sha": sha, "reason": "inference_failed",
                              "offline": a, "online": b})
            continue
        pred_checked += 1
        if abs(a["risk_score"] - b["risk_score"]) > 1e-12 or \
           a["predicted_label"] != b["predicted_label"]:
            pred_diff.append({"commit_sha": sha,
                              "offline_score": a["risk_score"],
                              "online_score": b["risk_score"],
                              "offline_label": a["predicted_label"],
                              "online_label": b["predicted_label"]})
    report["prediction_sampled_commits"] = pred_checked
    report["prediction_mismatch_commits"] = len(pred_diff)
    if pred_diff:
        errors.append(f"{len(pred_diff)} 条提交的预测结果不一致")
        report["prediction_diff_samples"] = pred_diff[:20]

    # 样例可复现性
    golden = json.loads(SAMPLE_RESP.read_text(encoding="utf-8"))
    sample_req = json.loads(SAMPLE_REQ.read_text(encoding="utf-8"))
    sample_out = predictor.predict_batch(sample_req)
    sample_ok = sample_out == golden
    report["golden_sample_reproducible"] = sample_ok
    if not sample_ok:
        errors.append("交付包样例输出与 sample_response.json 不一致")

    report["passed"] = not errors
    report["errors"] = errors

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "passed": report["passed"],
        "offline_rows": report["offline_rows"],
        "online_rows": report["online_rows"],
        "compared_commits": report["compared_commits"],
        "feature_identical_commits": report["feature_identical_commits"],
        "feature_mismatch_commits": report["feature_mismatch_commits"],
        "prediction_sampled_commits": report["prediction_sampled_commits"],
        "prediction_mismatch_commits": report["prediction_mismatch_commits"],
        "golden_sample_reproducible": report["golden_sample_reproducible"],
        "errors": errors,
        "report": str(REPORT_PATH),
    }, ensure_ascii=False, indent=2))

    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
