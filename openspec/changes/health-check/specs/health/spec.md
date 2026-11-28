## Purpose

Lets monitors, deploy tooling, and developers confirm that the backend API is running and can reach its database, without touching task data.

## ADDED Requirements

### Requirement: Health check endpoint
The system SHALL expose `GET /health`, which takes no input and answers `200` with the JSON body `{"status": "ok"}` when the API is running and its database answers a query.

#### Scenario: Healthy API
- **WHEN** a client sends `GET /health` and the database is reachable
- **THEN** the API answers 200 with `{"status": "ok"}`

#### Scenario: Database unreachable
- **WHEN** a client sends `GET /health` and the database cannot answer a query
- **THEN** the API answers 503 with `{"status": "unavailable"}`

### Requirement: Health check has no side effects
The health check SHALL NOT create, change, or delete any task.

#### Scenario: Tasks unchanged after a health check
- **WHEN** a client creates the task "Buy milk", sends `GET /health`, and then lists the tasks
- **THEN** the list is exactly "Buy milk" with `done` false

### Requirement: Health check is in the API schema
The health check SHALL appear in the API's OpenAPI schema with its response shape, so generated client types include it.

#### Scenario: Listed in the schema
- **WHEN** a client fetches the OpenAPI schema
- **THEN** it lists `GET /health` with a response whose `status` field is a string

#### Scenario: Wrong method
- **WHEN** a client sends `POST /health`
- **THEN** the API answers 405
