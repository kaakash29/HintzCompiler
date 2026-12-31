import json
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
BENCHMARK = ROOT / "scripts" / "benchmark.py"


def benchmark_fixture(tmp_path, *, build_exit=0, program_exit=42, program_stdout="", program_stderr="", fail_run_number=None):
    samples = tmp_path / "samples"
    samples.mkdir()
    (samples / "answer.hz").write_text("int main() { return 42; }", encoding="utf-8")
    manifest = samples / "manifest.json"
    manifest.write_text(json.dumps({"samples": [{"path": "answer.hz", "status": "native",
        "exit_code": 42, "stdout": "", "stderr": ""}]}), encoding="utf-8")
    builds = tmp_path / "builds"
    runs = tmp_path / "runs"
    program = (f"#!{sys.executable}\nfrom pathlib import Path\nimport sys\n"
               f"with Path({str(runs)!r}).open('a') as f: f.write('run\\n')\n"
               f"count = len(Path({str(runs)!r}).read_text().splitlines())\n"
               f"sys.stdout.write({program_stdout!r})\nsys.stderr.write({program_stderr!r})\n"
               f"sys.exit(41 if count == {fail_run_number!r} else {program_exit})\n")
    launcher = tmp_path / "fake-hintz"
    launcher.write_text(
        f"#!{sys.executable}\nfrom pathlib import Path\nimport sys\n"
        f"with Path({str(builds)!r}).open('a') as f: f.write('build\\n')\n"
        f"sys.exit({build_exit}) if {build_exit} else None\n"
        "out = Path(sys.argv[sys.argv.index('-o') + 1])\n"
        f"out.write_text({program!r}, encoding='utf-8')\nout.chmod(0o755)\n",
        encoding="utf-8",
    )
    launcher.chmod(0o755)
    output = tmp_path / "benchmark.json"
    command = [sys.executable, str(BENCHMARK), "--samples-dir", str(samples),
               "--manifest", str(manifest), "--launcher", str(launcher),
               "--compile-runs", "2", "--runtime-runs", "3", "--warmups", "1",
               "--output", str(output)]
    return command, output, builds, runs


def test_benchmark_records_measurements_and_checks_each_run(tmp_path):
    command, output, builds, runs = benchmark_fixture(tmp_path)
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    report = json.loads(output.read_text())
    sample = report["samples"][0]
    assert sample["path"] == "answer.hz"
    assert len(sample["compile_ms"]["measurements"]) == 2
    assert len(sample["runtime_ms"]["measurements"]) == 3
    assert sample["compile_ms"]["median"] >= 0
    assert sample["runtime_ms"]["median"] >= 0
    assert report["environment"]["platform"]
    assert len(builds.read_text().splitlines()) == 3
    # One correctness run after every build, then a runtime warmup and three runs.
    assert len(runs.read_text().splitlines()) == 7


@pytest.mark.parametrize("kwargs", [{"build_exit": 1}, {"program_exit": 41},
                                   {"program_stdout": "wrong"}, {"program_stderr": "wrong"}])
def test_benchmark_fails_without_success_report_for_incorrect_work(tmp_path, kwargs):
    command, output, _, _ = benchmark_fixture(tmp_path, **kwargs)
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode != 0
    assert not output.exists()


def test_benchmark_rejects_unknown_sample(tmp_path):
    command, output, builds, _ = benchmark_fixture(tmp_path)
    result = subprocess.run(command + ["--sample", "missing.hz"], capture_output=True, text=True)
    assert result.returncode != 0
    assert "unknown or unsupported samples" in result.stderr
    assert not output.exists()
    assert not builds.exists()


def test_benchmark_does_not_overwrite_existing_report(tmp_path):
    command, output, builds, _ = benchmark_fixture(tmp_path)
    output.write_text("existing data", encoding="utf-8")
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode != 0
    assert output.read_text() == "existing data"
    assert not builds.exists()


def test_benchmark_checks_measured_executions_not_just_warmups(tmp_path):
    command, output, _, runs = benchmark_fixture(tmp_path, fail_run_number=6)
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode != 0
    assert "exit code" in result.stderr
    assert len(runs.read_text().splitlines()) == 6
    assert not output.exists()
