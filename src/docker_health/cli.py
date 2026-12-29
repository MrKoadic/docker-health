import argparse
import json
import math
import sys
import time
from dataclasses import asdict

from .snapshot import DockerError, collect, format_table


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inspect Docker health and resource usage")
    parser.add_argument("--format", choices=("table", "json"), default="table")
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--interval", type=float, default=5.0)
    args = parser.parse_args(argv)
    if not math.isfinite(args.interval) or args.interval < 0.1:
        print("Error: interval must be finite and at least 0.1 seconds", file=sys.stderr)
        return 2
    try:
        while True:
            rows = collect()
            output = (
                json.dumps({"schema_version": 1, "containers": [asdict(row) for row in rows]})
                if args.format == "json"
                else format_table(rows)
            )
            print(output, flush=True)
            if not args.watch:
                return 0
            time.sleep(args.interval)
    except DockerError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0 if args.watch else 130
    except (BrokenPipeError, OSError):
        return 1
