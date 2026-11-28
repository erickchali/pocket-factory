## 1. Backend

- [x] 1.1 Write a failing test in `backend/tests/test_health.py` that `GET /health` answers 200 with `{"status": "ok"}`; see it fail (404), then add `HealthRead` to `backend/app/models.py` and the `GET /health` route in `backend/app/main.py` doing `SELECT 1` through `get_session`; verify `uv run pytest tests/test_health.py` passes
- [x] 1.2 Write a failing test that overrides `get_session` with a session on an engine that cannot connect (SQLite file under a missing directory) and expects 503 with `{"status": "unavailable"}`; see it fail, then catch `SQLAlchemyError` in the route and return a 503 `JSONResponse`; verify the test passes
- [x] 1.3 Write a test that creates "Buy milk", calls `GET /health`, then lists tasks and gets exactly "Buy milk" with `done` false, and a test that `POST /health` answers 405; verify both pass
- [x] 1.4 Run `uv run pytest`, `uv run ruff check`, `uv run ruff format --check` and `uv run mypy` in `backend/`; verify all pass and the existing `tests/test_tasks.py` is unchanged and green

## 2. API contract

- [x] 2.1 Write a failing test that the OpenAPI schema (`GET /openapi.json`) lists `GET /health` with a 200 and a 503 response whose schema has a string `status` field; see it pass once the route declares `response_model` and `responses={503: ...}`
- [x] 2.2 Run `npm run gen:api` in `frontend/`; verify `frontend/src/api/openapi.json` and `frontend/src/api/schema.ts` now include `/health` and `HealthRead`, with no hand edits

## 3. Frontend

- [x] 3.1 No UI changes. Run `npx tsc --noEmit`, `npm run lint` and `npm test` in `frontend/`; verify all pass with the regenerated types

## 4. Verify

- [x] 4.1 Run `factory/check.sh`; verify it prints PASS and paste its output below this task

```
✓ ruff
✓ mypy
✓ pytest
✓ pip-audit
✓ eslint
✓ api-contract
✓ tsc
✓ vitest
✓ npm-audit
✓ secrets
✓ openspec
PASS
```
