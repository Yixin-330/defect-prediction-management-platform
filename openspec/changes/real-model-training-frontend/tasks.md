## 1. Frontend API and Training Feedback

- [x] 1.1 Add a frontend wrapper for the existing model-list endpoint and verify it returns the backend catalog response without changing API contracts
- [x] 1.2 Update the training page to guide users from the mock dataset action to CSV upload, submit CSV training, and show pending/processing/failure states; verify each state is visible and no mock result is presented as real
- [x] 1.3 Map returned model validation metrics into the results view and label them as validation-only; verify missing metrics remain unavailable rather than receiving fabricated values

## 2. Model Catalog

- [x] 2.1 Load and refresh backend model records on page entry and after successful CSV training; verify the displayed catalog matches the `/models/` response
- [x] 2.2 Clearly distinguish local-only records and removal from server catalog entries; verify removing a local record does not imply server deletion

## 3. Verification

- [x] 3.1 Run the frontend production build and verify it completes successfully with no backend files changed
