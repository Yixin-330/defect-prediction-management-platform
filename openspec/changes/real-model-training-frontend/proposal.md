## Why

The training page still presents mock dataset training and a local-only model list as if they were real backend capabilities. Although CSV upload already reaches the backend training endpoint, the page does not reliably present its real validation metrics or use the backend model catalog.

## What Changes

- Make the existing CSV upload flow the supported real-training entry point and display its task status and validation results.
- Load model records from the existing backend model-list endpoint and clearly distinguish local-only deletion from backend persistence.
- Mark the dataset-based mock training path as unavailable for real training and guide users to CSV upload.
- Keep all changes within the frontend; do not modify backend behavior or API contracts.

## Capabilities

### New Capabilities
- `model-training-ui`: Frontend workflow for CSV model training, task feedback, validation-result display, and backend model catalog browsing.

### Modified Capabilities
- None.

## Impact

- Frontend: `fronted/src/views/ModelTrain.vue`, `fronted/src/api/model.js`.
- Existing backend APIs consumed without changes: `POST /models/train-upload`, `GET /tasks/{task_id}`, and `GET /models/`.
- No backend files, dependencies, or API behavior are changed.
