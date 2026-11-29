"""Run the identical web workflow from a terminal."""

import argparse
import json
from pathlib import Path
from agent.graph import run_review


def main():
    parser = argparse.ArgumentParser(description="Sankalp evidence-backed review")
    parser.add_argument("--task", choices=["claims", "inventory", "schemes", "batch"], default="claims")
    parser.add_argument("--reference", default="")
    parser.add_argument("--location", default="CF-N02")
    parser.add_argument("--snapshot", default="2026-09-30")
    parser.add_argument("--quarter", default="FY27Q2")
    parser.add_argument("--use-model", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    r = run_review(
        {
            "task": args.task,
            "reference": args.reference.upper(),
            "cnf_code": args.location,
            "snapshot_date": args.snapshot,
            "quarter": args.quarter,
            "use_model": args.use_model,
        }
    )
    text = json.dumps(r, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
        print(f"Saved {args.output}; result: {r['status']}")
    else:
        print(text)


if __name__ == "__main__":
    main()
