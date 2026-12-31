#!/usr/bin/env python3
"""Benchmark end-to-end compilation and generated executable process runtime."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
import time

from check_samples import load_manifest


ROOT = Path(__file__).resolve().parents[1]


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def nonnegative_int(value):
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("must be nonnegative")
    return number


def stats(measurements):
    ordered = sorted(measurements)
    return {"measurements": measurements, "min": min(measurements),
            "median": statistics.median(measurements), "mean": statistics.mean(measurements),
            "p95": ordered[math.ceil(len(ordered) * 0.95) - 1], "max": max(measurements)}


def timed_command(command, timeout):
    start = time.perf_counter_ns()
    result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
    return result, elapsed_ms


def validate_execution(result, entry):
    for label, actual, expected in (("exit code", result.returncode, entry["exit_code"]),
                                    ("stdout", result.stdout, entry["stdout"]),
                                    ("stderr", result.stderr, entry["stderr"])):
        if actual != expected:
            raise ValueError(f"{entry['path']}: {label}: expected {expected!r}, got {actual!r}")


def metadata_command(command):
    try:
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=10)
        return result.stdout.strip() if result.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def benchmark_sample(entry, args, work_dir):
    source = (args.samples_dir / entry["path"]).resolve()
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    compile_measurements = []
    binary = None
    for iteration in range(args.warmups + args.compile_runs):
        directory = work_dir / f"compile-{iteration}"
        directory.mkdir()
        binary = directory / "program"
        build, elapsed = timed_command([str(args.launcher.resolve()), str(source), "-o", str(binary)], 120)
        if build.returncode != 0:
            raise ValueError(f"{entry['path']}: compilation failed ({build.returncode}):\n{build.stdout}{build.stderr}")
        if not binary.is_file():
            raise ValueError(f"{entry['path']}: compiler did not produce an executable")
        result, _ = timed_command([str(binary)], 10)
        validate_execution(result, entry)
        if iteration >= args.warmups:
            compile_measurements.append(elapsed)

    runtime_measurements = []
    for iteration in range(args.warmups + args.runtime_runs):
        result, elapsed = timed_command([str(binary)], 10)
        validate_execution(result, entry)
        if iteration >= args.warmups:
            runtime_measurements.append(elapsed)
    if hashlib.sha256(source.read_bytes()).hexdigest() != source_hash:
        raise ValueError(f"{entry['path']}: sample changed during benchmarking")
    return {"path": entry["path"], "source_sha256": source_hash,
            "expected_exit_code": entry["exit_code"],
            "compile_ms": stats(compile_measurements), "runtime_ms": stats(runtime_measurements)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples-dir", type=Path, default=ROOT / "samples")
    parser.add_argument("--manifest", type=Path, default=ROOT / "samples" / "manifest.json")
    parser.add_argument("--launcher", type=Path, default=ROOT / "scripts" / "hintz")
    parser.add_argument("--sample", action="append", help="native sample filename; repeat to select more than one")
    parser.add_argument("--compile-runs", type=positive_int, default=3)
    parser.add_argument("--runtime-runs", type=positive_int, default=20)
    parser.add_argument("--warmups", type=nonnegative_int, default=1)
    parser.add_argument("--output", type=Path, help="new JSON report path; existing files are not overwritten")
    args = parser.parse_args(argv)
    timestamp = datetime.now(timezone.utc)
    output = args.output or ROOT / "tools" / "benchmark-results" / (timestamp.strftime("%Y%m%dT%H%M%S.%fZ") + ".json")
    if output.exists():
        print(f"benchmark: report already exists: {output}", file=sys.stderr)
        return 1

    try:
        entries = load_manifest(args.manifest, args.samples_dir)
        available = {entry["path"]: entry for entry in entries if entry["status"] == "native"}
        if args.sample:
            unknown = sorted(set(args.sample) - available.keys())
            if unknown:
                raise ValueError(f"unknown or unsupported samples: {unknown}")
            if len(set(args.sample)) != len(args.sample):
                raise ValueError("each sample can be selected only once")
            selected = [available[name] for name in args.sample]
        else:
            selected = list(available.values())
        skipped = [entry["path"] for entry in entries if entry["status"] == "unsupported"]
        report = {"schema_version": 1, "timestamp_utc": timestamp.isoformat(),
                  "environment": {"platform": platform.platform(), "machine": platform.machine(),
                                  "processor": platform.processor() or None, "cpu_count": os.cpu_count(),
                                  "python": platform.python_version(),
                                  "git_commit": metadata_command(["git", "rev-parse", "HEAD"]),
                                  "git_status_porcelain": metadata_command(["git", "status", "--porcelain"]),
                                  "hintz_opt_version": metadata_command([str(ROOT / "hintz-mlir-dialect/build/bin/hintz-opt"), "--version"]),
                                  "clang_version": metadata_command([str(ROOT / "tools/clang"), "--version"])},
                  "configuration": {"warmups": args.warmups, "compile_runs": args.compile_runs,
                                    "runtime_runs": args.runtime_runs,
                                    "compile_scope": "wall time for scripts/hintz through executable linking, including process startup and file I/O",
                                    "runtime_scope": "wall time per executable process, including process startup and output capture"},
                  "unsupported_samples": skipped, "samples": []}
        with tempfile.TemporaryDirectory(prefix="hintz-benchmark-") as temp_dir:
            for index, entry in enumerate(selected):
                work_dir = Path(temp_dir) / str(index)
                work_dir.mkdir()
                print(f"Benchmarking {entry['path']}...", flush=True)
                result = benchmark_sample(entry, args, work_dir)
                report["samples"].append(result)
                print(f"  compile median {result['compile_ms']['median']:.3f} ms; "
                      f"process runtime median {result['runtime_ms']['median']:.3f} ms", flush=True)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"benchmark: {exc}", file=sys.stderr)
        return 1
    print(f"Report: {output}")
    print(f"Unsupported native samples not benchmarked: {len(skipped)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
