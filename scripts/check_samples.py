#!/usr/bin/env python3
"""Compile and run the native sample corpus against its expected results."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def load_manifest(manifest_path, samples_dir):
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = data.get("samples") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not entries:
        raise ValueError("manifest must contain a non-empty samples list")

    seen = set()
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            raise ValueError("each manifest entry must have a sample path")
        path = entry["path"]
        relative = Path(path)
        if relative.is_absolute() or ".." in relative.parts or relative.suffix != ".hz" or relative.as_posix() != path:
            raise ValueError(f"invalid sample path: {path}")
        if path in seen:
            raise ValueError(f"duplicate sample entry: {path}")
        seen.add(path)
        if entry.get("status") == "native":
            code = entry.get("exit_code")
            if type(code) is not int or not 0 <= code <= 255:
                raise ValueError(f"{path}: expected exit_code must be an integer from 0 to 255")
            if not isinstance(entry.get("stdout"), str) or not isinstance(entry.get("stderr"), str):
                raise ValueError(f"{path}: expected stdout and stderr must be strings")
        elif entry.get("status") == "unsupported":
            if not isinstance(entry.get("reason"), str) or not entry["reason"].strip():
                raise ValueError(f"{path}: unsupported samples need a reason")
        else:
            raise ValueError(f"{path}: status must be native or unsupported")

    actual = {p.relative_to(samples_dir).as_posix() for p in samples_dir.rglob("*.hz") if p.is_file()}
    if actual != seen:
        raise ValueError(f"sample manifest mismatch: unclassified={sorted(actual - seen)}, missing={sorted(seen - actual)}")
    if not any(entry["status"] == "native" for entry in entries):
        raise ValueError("manifest must contain at least one native sample")
    return entries


def check_sample(entry, samples_dir, launcher, work_dir):
    source = samples_dir / entry["path"]
    binary = work_dir / "sample"
    try:
        build = subprocess.run([str(launcher), str(source), "-o", str(binary)],
                               capture_output=True, text=True, timeout=120)
        if build.returncode != 0:
            return f"compilation failed ({build.returncode}):\n{build.stdout}{build.stderr}"
        if not binary.is_file():
            return "compilation did not produce an executable"
        run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"could not compile or run sample: {exc}"
    differences = []
    for label, actual, expected in (("exit code", run.returncode, entry["exit_code"]),
                                    ("stdout", run.stdout, entry["stdout"]),
                                    ("stderr", run.stderr, entry["stderr"])):
        if actual != expected:
            differences.append(f"{label}: expected {expected!r}, got {actual!r}")
    return "; ".join(differences) if differences else None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples-dir", type=Path, default=ROOT / "samples")
    parser.add_argument("--manifest", type=Path, default=ROOT / "samples" / "manifest.json")
    parser.add_argument("--launcher", type=Path, default=ROOT / "scripts" / "hintz")
    parser.add_argument("--report", type=Path, help="write machine-readable results as JSON")
    parser.add_argument("--require-all", action="store_true", help="fail if any samples are unsupported")
    args = parser.parse_args(argv)

    try:
        entries = load_manifest(args.manifest, args.samples_dir)
    except (OSError, ValueError) as exc:
        print(f"sample check: {exc}", file=sys.stderr)
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps({"summary": {"passed": 0, "failed": 1, "unsupported": 0},
                                               "samples": [], "error": str(exc)}, indent=2) + "\n",
                                   encoding="utf-8")
        return 1

    summary = {"passed": 0, "failed": 0, "unsupported": 0}
    results = []
    with tempfile.TemporaryDirectory(prefix="hintz-samples-") as temp_dir:
        for index, entry in enumerate(entries):
            if entry["status"] == "unsupported":
                summary["unsupported"] += 1
                results.append({"path": entry["path"], "status": "unsupported", "reason": entry["reason"]})
                print(f"UNSUPPORTED {entry['path']}: {entry['reason']}")
                continue
            work_dir = Path(temp_dir) / str(index)
            work_dir.mkdir()
            error = check_sample(entry, args.samples_dir, args.launcher, work_dir)
            status = "failed" if error else "passed"
            summary[status] += 1
            results.append({"path": entry["path"], "status": status, "detail": error})
            print(f"{status.upper()} {entry['path']}" + (f": {error}" if error else ""))

    print(f"Samples: {summary['passed']} passed, {summary['failed']} failed, {summary['unsupported']} unsupported")
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps({"summary": summary, "samples": results}, indent=2) + "\n", encoding="utf-8")
    return int(summary["failed"] > 0 or (args.require_all and summary["unsupported"] > 0))


if __name__ == "__main__":
    sys.exit(main())
