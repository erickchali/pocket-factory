# How to work in this repo

These rules are for the agent that builds the app: Claude Code or Codex.
(Claude Code reads them through CLAUDE.md; Codex reads this file directly.)

- No code without an OpenSpec change that has a tasks.md. Use the OpenSpec skills:
  plan with openspec-propose, build with openspec-apply-change, close with
  openspec-archive-change. (Claude Code: /opsx:propose, /opsx:apply,
  /opsx:archive. Codex: $openspec-propose, $openspec-apply-change,
  $openspec-archive-change.)
- Every behavior starts with a failing test. Follow the tdd skill.
- Backend lives in backend/app, its tests in backend/tests. Use uv.
- Frontend lives in frontend/src. Never hand-write API types:
  run npm run gen:api after any backend schema change.
- You are done when factory/check.sh prints PASS. Paste its output under
  the last task in tasks.md.
- Never edit factory/, dashboard/, .claude/, .agents/, .codex/, .github/,
  AGENTS.md, CLAUDE.md or openspec/config.yaml. If a gate looks wrong, say so and stop.
