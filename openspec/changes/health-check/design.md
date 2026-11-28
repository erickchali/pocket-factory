## Context

The backend is a single FastAPI app in `backend/app/main.py`. Every route gets its database access through the `get_session` dependency (`backend/app/db.py`), and the tests swap that dependency for an in-memory SQLite engine (`backend/tests/conftest.py`). See proposal.md for why a health check is wanted; see `specs/health/spec.md` for the required behavior.

## Goals / Non-Goals

**Goals:**
- One route, `GET /health`, that proves the process is serving and the database answers a trivial query.
- A typed response model so the OpenAPI schema (and the generated frontend types) describe it.

**Non-Goals:**
- Separate liveness vs. readiness endpoints, version/uptime info, or metrics.
- Any frontend UI that calls the health check.
- Auth, rate limiting, or caching of the result.

## Decisions

**Path is `/health`, not `/healthz` or `/api/health`.** The existing routes sit at the root (`/tasks`), so `/health` matches. Alternatives were Kubernetes-style `/healthz` (less obvious for a small app) and an `/api` prefix (no other route uses one).

**Check the database with `SELECT 1` through the existing `get_session` dependency.** Reusing the dependency means the route checks the exact database the rest of the API uses, and the tests' override already applies to it. A pure liveness route that skips the database was rejected: it would report "ok" while every `/tasks` call fails. Querying the `task` table was rejected because it ties health to one table's schema.

**Failure is reported as 503 with `{"status": "unavailable"}`.** The route catches SQLAlchemy errors (`sqlalchemy.exc.SQLAlchemyError`) from the probe and answers 503, so monitors get a clear "not ready" signal instead of a generic 500. The error detail is not echoed back, so no paths or driver messages leak.

**Response model `HealthRead` in `backend/app/models.py`** with one field, `status: Literal["ok", "unavailable"]`. It is declared as the route's `response_model`, and the 503 is declared in the route's `responses` with the same model so the schema documents both. Returning a `JSONResponse` for the 503 keeps the body shape identical.

**Testing the failure without mocks:** the 503 test overrides `get_session` with a session on an engine that cannot connect (e.g. a SQLite file under a directory that does not exist), which raises a real `OperationalError`.

### Blast radius

- Endpoints: adds `GET /health`. No existing endpoint changes.
- Tables: none touched; no migration; existing rows are untouched.
- Backend modules: `backend/app/main.py` (route), `backend/app/models.py` (`HealthRead`), new `backend/tests/test_health.py`.
- Frontend: regenerated API types from `npm run gen:api` only; no components change.

## Risks / Trade-offs

- [A slow or locked database makes `/health` slow] → `SELECT 1` is the cheapest possible probe; SQLite's default busy timeout bounds the wait.
- [Monitors hitting `/health` often open many sessions] → Each request opens and closes one session, the same as any `/tasks` call; acceptable for a personal app.
- [Catching only SQLAlchemy errors lets other failures become 500] → Intended: a non-database bug should surface as a 500, not be hidden as "unavailable".
