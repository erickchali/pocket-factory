## Why

Nothing outside the API can currently ask "is the backend up and able to serve requests?" without touching real task data. A dedicated health check gives deploy tooling, uptime monitors, and developers a cheap, side-effect-free way to confirm the API is alive and can reach its database.

## What Changes

- Add a new `GET /health` endpoint on the backend API.
- When the API is running and the database answers a trivial query, it responds `200` with `{"status": "ok"}`.
- When the database cannot be reached, it responds `503` with `{"status": "unavailable"}` instead of an unhandled 500.
- The endpoint takes no input, needs no auth (the app has none), and never reads or writes task rows.
- The new endpoint and its response schema appear in the OpenAPI schema, so the frontend's generated API types are regenerated (`npm run gen:api`). No frontend UI uses it.

What the user will see change: nothing in the tasks page; a new `/health` URL on the API.

What must stay the same: all existing `/tasks` endpoints, their responses, and the tasks page behave exactly as before. No table or data changes.

## Capabilities

### New Capabilities
- `health`: An API health check that reports whether the backend is running and can reach its database.

### Modified Capabilities
<!-- None: the tasks capability's requirements are unchanged. -->

## Impact

- Code: `backend/app/main.py` (new route), possibly a small response model in `backend/app/models.py`; new tests in `backend/tests/`.
- API: new `GET /health` route in the OpenAPI schema; no existing routes change.
- Frontend: regenerated API types only; no component changes.
- Data: none. No schema or row changes; no migrations needed.
- Dependencies: none new.
