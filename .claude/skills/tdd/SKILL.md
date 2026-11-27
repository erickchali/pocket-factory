---
name: tdd
description: Red, green, refactor for every behavior change. Use whenever you implement a task from tasks.md, and for every bug fix.
---
# Test first

For each task that changes behavior:

1. **Red.** Write one test for the behavior the task describes. Run only that
   test and watch it fail. Check that it fails for the reason you expect (the
   behavior is missing), not because of a typo or a bad import.
2. **Green.** Write the least code that makes it pass. Run it again.
3. **Refactor.** Tidy names and remove duplication, with the tests still green.
4. Tick the task in tasks.md and move on.

A bug fix starts with a test that reproduces the bug.

## Running one test

- Backend: `cd backend && uv run pytest -q tests/test_tasks.py::test_name`
- Frontend: `cd frontend && npx vitest run src/App.test.tsx -t "test name"`

## Never

- Change a test to make it pass, unless the spec changed. If you think a test
  is wrong, say so and stop.
- Skip, xfail or comment out a test.
- Mock the thing you are testing. Mock only what crosses a boundary (the
  network, the clock).
