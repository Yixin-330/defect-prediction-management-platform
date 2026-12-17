## Purpose

The training page gives users a truthful frontend workflow for submitting CSV model training, following backend task states, reviewing validation results, and browsing models returned by the backend catalog.

## ADDED Requirements

### Requirement: CSV training uses the real backend workflow
The training page SHALL submit a selected CSV through the existing upload-training endpoint and display the task status and backend-provided message while the task is pending or processing. It SHALL show a clear failure state when submission or task polling fails, and SHALL NOT present the mock dataset-training endpoint as real training.

#### Scenario: CSV training is submitted
- **WHEN** a user submits a supported CSV file
- **THEN** the page submits it to the existing upload-training endpoint and shows the returned task's pending or processing state

#### Scenario: Training is rejected or fails
- **WHEN** upload submission or task polling returns an error, or the task reaches a failed state
- **THEN** the page shows an error state using the available backend message and does not display successful metrics

#### Scenario: User selects the dataset-based mock workflow
- **WHEN** a user encounters the dataset-based training action
- **THEN** the page identifies it as unavailable for real training and directs the user to CSV training instead of presenting mock results as real

### Requirement: Training results reflect backend validation metrics
After successful CSV training, the page SHALL display the validation metrics actually returned by the backend, identify them as validation results, and omit unavailable values rather than inventing substitutes. The page SHALL NOT claim that test-set evaluation was performed when the backend reports that it was not.

#### Scenario: Backend returns validation metrics
- **WHEN** a successful task includes metrics for a trained model
- **THEN** the page displays the available returned metrics and identifies their evaluation split as validation

#### Scenario: Backend returns incomplete metrics
- **WHEN** a successful task omits one or more metrics
- **THEN** the page leaves those metrics unavailable and does not replace them with fabricated values

### Requirement: Model catalog is sourced from the backend
The model library SHALL load and refresh records from the existing backend model-list endpoint. It SHALL distinguish server catalog records from local-only records and SHALL NOT imply that a local-only removal deletes a server model.

#### Scenario: Model catalog loads
- **WHEN** the training page opens or a training run completes successfully
- **THEN** the page requests the backend model catalog and displays the returned records

#### Scenario: Model catalog request fails
- **WHEN** the backend model-list request fails
- **THEN** the page communicates the loading error and does not silently substitute local records as the server catalog

#### Scenario: User removes a local-only record
- **WHEN** a user removes a record that exists only in local storage
- **THEN** the page labels the action as local-only and does not claim that a server model was deleted
