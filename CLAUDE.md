# How to work in this repo

- No code without an OpenSpec change that has a tasks.md.
  Plan with /opsx:propose, build with /opsx:apply, close with /opsx:archive.
- Every behavior starts with a failing test. Follow the tdd skill.
- Backend lives in backend/app, its tests in backend/tests. Use uv.
- Frontend lives in frontend/src. Never hand-write API types:
  run npm run gen:api after any backend schema change.
- You are done when factory/check.sh prints PASS. Paste its output under
  the last task in tasks.md.
- Never edit factory/, dashboard/ or .claude/. If a gate looks wrong, say so and stop.
