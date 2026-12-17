## Context

See `proposal.md` for motivation. The frontend already submits CSV files to `POST /models/train-upload` and polls `GET /tasks/{task_id}`. The training page's other training action still calls the mock-backed `/models/train`, metrics are read as flat `accuracy`/`f1_score`/`auc` values, and the model table is populated from local storage. The existing model-list response is `{ total, models }`; each run includes a `run_id`, run metadata, and algorithm-keyed validation metrics.

The backend reports task stages rather than numeric progress. Its metrics include fields such as `ap`, `roc_auc`, and `f1`, and its training artifact marks test evaluation as not performed. Backend behavior and contracts are fixed for this frontend-only change.

## Goals / Non-Goals

**Goals:**
- Keep the existing CSV upload and task-polling endpoints as the real training path.
- Present backend task stages honestly without fabricating a percentage.
- Adapt the existing validation metric payload to a readable result view.
- Fetch and refresh the model catalog through the existing backend endpoint.
- Make the remaining mock path and local-only actions explicit to users.

**Non-Goals:**
- Changing backend endpoints, training behavior, validation, persistence, or deletion.
- Claiming test-set metrics or numeric training progress that the backend does not provide.
- Implementing server-side model deletion.

## Decisions

- **Use the CSV endpoint as the real training action.** The current `/models/train` route is mock-backed and cannot be made real from the frontend alone. Disable that action with a clear explanation and direct users to CSV upload rather than silently presenting mock output as real.
- **Render backend task stages, not a percentage.** Poll the existing task endpoint and show its pending/processing/terminal message. A progress bar may be indeterminate; do not infer a numeric percentage from elapsed time.
- **Normalize actual validation metrics at the view boundary.** Select the requested model's metric object from the algorithm-keyed payload and map its available `ap`, `roc_auc`, `f1`, precision, recall, and budget fields into a result summary. Label these as validation metrics and preserve missing values instead of substituting accuracy or fabricated defaults.
- **Treat `/models/` as the catalog source.** Add a frontend API wrapper, normalize the `{ total, models }` response for display, and refresh after mount and successful training. Do not merge server models into local storage as if they were persisted remotely.
- **Keep local-only deletion explicit.** Do not issue or imply a server deletion. Restrict any local removal action to records owned by local storage and label it as local-only; server catalog entries remain unaffected.

## Risks / Trade-offs

- [The backend catalog does not expose a uniform status or timestamp for every run] -> Display only fields supported by the response and avoid inventing status/date values.
- [The backend may return incomplete metric data or a task error] -> Show available values and the backend error message; do not render success-shaped defaults.
- [The catalog endpoint or task status can be unavailable] -> Preserve the error visibly and allow the user to retry loading the catalog.
- [The normal dataset training flow remains unavailable as real training] -> Explain why and direct users to the CSV workflow until a real backend route is provided.
