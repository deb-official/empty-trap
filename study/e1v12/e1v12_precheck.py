"""E1 addendum v1.2: v1.1's pre-run checks (e1_precheck.py, unchanged) with the addendum's run counts (three runs per
model). Pass --lock-file e1/e1v12-lock.json; every other argument is e1_precheck.py's."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e1_precheck as P  # noqa: E402

P.PLANNED = {"Qwen3-0.6B": 3, "Qwen3-1.7B": 3, "Qwen3-4B": 3, "SmolLM3-3B": 3}
if __name__ == "__main__":
    sys.exit(P.main())
