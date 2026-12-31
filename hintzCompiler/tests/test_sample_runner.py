import json
import subprocess
import sys
from pathlib import Path

import pytest


RUNNER = Path(__file__).resolve().parents[2] / "scripts" / "check_samples.py"


def run_runner(tmp_path, entries, *, extra_files=(), launcher_exit=0, program_exit=42,
               program_stdout="", program_stderr="", produce_binary=True, extra_args=()):
    samples = tmp_path / "samples"
    samples.mkdir()
    for name in {entry["path"] for entry in entries} | set(extra_files):
        (samples / name).write_text("int main() { return 42; }", encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"samples": entries}), encoding="utf-8")
    launcher = tmp_path / "fake-hintz"
    program = (f"#!{sys.executable}\nimport sys\n"
               f"sys.stdout.write({program_stdout!r})\n"
               f"sys.stderr.write({program_stderr!r})\nsys.exit({program_exit})\n")
    failure = f"sys.exit({launcher_exit})\n" if launcher_exit or not produce_binary else ""
    launcher.write_text(
        f"#!{sys.executable}\n"
        "import pathlib, sys\n"
        f"{failure}"
        "output = pathlib.Path(sys.argv[sys.argv.index('-o') + 1])\n"
        f"output.write_text({program!r}, encoding='utf-8')\n"
        "output.chmod(0o755)\n",
        encoding="utf-8",
    )
    launcher.chmod(0o755)
    report = tmp_path / "report.json"
    result = subprocess.run(
        [sys.executable, str(RUNNER), "--samples-dir", str(samples), "--manifest", str(manifest),
         "--launcher", str(launcher), "--report", str(report), *extra_args],
        capture_output=True, text=True,
    )
    return result, report


def native(name="answer.hz", expected=42, stdout=""):
    return {"path": name, "status": "native", "exit_code": expected, "stdout": stdout, "stderr": ""}


def test_runner_checks_exit_and_output_and_reports_unsupported(tmp_path):
    entries = [native(stdout="answer\n"), {"path": "loop.hz", "status": "unsupported", "reason": "loops"}]
    result, report = run_runner(tmp_path, entries, program_stdout="answer\n")
    assert result.returncode == 0, result.stdout + result.stderr
    data = json.loads(report.read_text())
    assert data["summary"] == {"passed": 1, "failed": 0, "unsupported": 1}
    assert "loop.hz" in result.stdout and "loops" in result.stdout


@pytest.mark.parametrize("kwargs", [
    {"program_exit": 41}, {"program_stdout": "unexpected"},
    {"program_stderr": "unexpected"}, {"launcher_exit": 1}, {"produce_binary": False},
])
def test_runner_fails_on_wrong_result_or_compilation_failure(tmp_path, kwargs):
    result, report = run_runner(tmp_path, [native()], **kwargs)
    assert result.returncode != 0
    assert json.loads(report.read_text())["summary"]["failed"] == 1


def test_runner_fails_for_unclassified_sample(tmp_path):
    result, report = run_runner(tmp_path, [native()], extra_files=["new.hz"])
    assert result.returncode != 0
    assert "new.hz" in result.stdout + result.stderr
    assert json.loads(report.read_text())["summary"]["failed"] == 1


def test_runner_rejects_duplicate_sample_entries(tmp_path):
    result, report = run_runner(tmp_path, [native(), native()])
    assert result.returncode != 0
    assert "duplicate" in result.stderr
    assert json.loads(report.read_text())["summary"]["failed"] == 1


def test_runner_rejects_invalid_expected_exit_code(tmp_path):
    result, _ = run_runner(tmp_path, [native(expected=256)])
    assert result.returncode != 0
    assert "exit_code" in result.stderr


def test_require_all_fails_if_any_sample_is_unsupported(tmp_path):
    entries = [native(), {"path": "loop.hz", "status": "unsupported", "reason": "loops"}]
    result, report = run_runner(tmp_path, entries, extra_args=["--require-all"])
    assert result.returncode != 0
    assert json.loads(report.read_text())["summary"]["unsupported"] == 1
