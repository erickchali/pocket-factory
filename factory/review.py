"""factory/review.py: Station 5 from the command line, through OpenRouter.

The same review the Level 5 worker runs: one API call per reviewer, each to the
model family set in factory/llm.py. factory/review.sh hands off to this when
FACTORY_REVIEW_VIA=openrouter, which factory.yml sets in GitHub Actions.

Usage: uv run python -m factory.review add-due-dates
"""

import asyncio
import sys

from factory import worker


def main(change: str) -> int:
    verdicts = asyncio.run(worker.review(change, worker.ROOT))
    for v in verdicts:
        print(f"{v['reviewer']}: {v['decision']}  ({v['model']}, ${v['cost_usd']:.4f})")
        if v["decision"] != "GO":
            for r in v["reasons"]:
                where = f"{r['file']}:{r['line']} " if r.get("file") else ""
                print(f"  - {where}{r['issue']}")
    passed = all(v["decision"] == "GO" for v in verdicts)
    print("PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
