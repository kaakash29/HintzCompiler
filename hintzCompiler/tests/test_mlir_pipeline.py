import os
import subprocess
import sys

import pytest

from hintzCompiler.compiler import _find_tool, _default_hintz_opt_path


def _have_pipeline_tools() -> bool:
    hintz_opt = _find_tool("hintz-opt", None, "HINTZ_OPT", _default_hintz_opt_path())
    mlir_opt = _find_tool("mlir-opt", None, "MLIR_OPT")
    mlir_translate = _find_tool("mlir-translate", None, "MLIR_TRANSLATE")
    clang = _find_tool("clang", None, "CLANG")
    return all([hintz_opt, mlir_opt, mlir_translate, clang])


@pytest.mark.skipif(not _have_pipeline_tools(), reason="MLIR/LLVM tools not found")
@pytest.mark.parametrize("sample,expected", [
    ("comparison_equality.hz", 1),
    ("comparison_signed.hz", 1),
    ("comparison_results.hz", 2),
])
def test_comparison_samples(tmp_path, sample, expected):
    output = tmp_path / "sample"
    subprocess.run(["./scripts/hintz", f"samples/{sample}", "-o", str(output)],
                   check=True, capture_output=True, text=True)
    assert subprocess.run([str(output)], check=False).returncode == expected


@pytest.mark.skipif(not _have_pipeline_tools(), reason="MLIR/LLVM tools not found")
@pytest.mark.parametrize("op,left,right,expected", [
    ("==", 2, 2, 1), ("==", 2, 3, 0),
    ("!=", 2, 3, 1), ("!=", 2, 2, 0),
    ("<", 2, 3, 1), ("<", 3, 3, 0),
    ("<=", 3, 3, 1), ("<=", 4, 3, 0),
    (">", 4, 3, 1), (">", 3, 3, 0),
    (">=", 3, 3, 1), (">=", 2, 3, 0),
    ("<", -2, 1, 1), (">", -2, 1, 0),
])
def test_comparison_native(tmp_path, op, left, right, expected):
    source = tmp_path / "comparison.hz"
    # Construct negative numbers using subtraction; unary minus is not yet supported.
    lhs = f"0 - {abs(left)}" if left < 0 else str(left)
    source.write_text(f"int main() {{ int a; int x; a = {lhs}; x = a {op} {right}; return x; }}")
    output = tmp_path / "comparison"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(output)], check=True,
                   capture_output=True, text=True)
    assert subprocess.run([str(output)], check=False).returncode == expected


@pytest.mark.skipif(not _have_pipeline_tools(), reason="MLIR/LLVM tools not found")
def test_mlir_pipeline_to_exe(tmp_path):
    source = tmp_path / "simple.hz"
    source.write_text(
        """
        int main() {
            return 1 + 2;
        }
        """,
        encoding="utf-8",
    )

    out_base = tmp_path / "simple"
    cmd = [
        sys.executable,
        "-m",
        "hintzCompiler.compiler",
        "--emit-exe",
        "--emit-llvm",
        "--emit-lowered-mlir",
        "--emit-hintz-mlir",
        "--out",
        str(out_base),
        str(source),
    ]
    subprocess.run(cmd, check=True)

    exe_path = str(out_base)
    assert os.path.exists(exe_path)

    result = subprocess.run([exe_path], check=False)
    assert result.returncode == 3


@pytest.mark.skipif(not _have_pipeline_tools(), reason="MLIR/LLVM tools not found")
def test_mlir_pipeline_scalar_variables_to_exe(tmp_path):
    source = tmp_path / "scalar_vars.hz"
    source.write_text(
        """
        int main() {
            int x;
            int y;
            x = 1;
            y = x + 2;
            return y;
        }
        """,
        encoding="utf-8",
    )

    out_base = tmp_path / "scalar_vars"
    cmd = [
        sys.executable,
        "-m",
        "hintzCompiler.compiler",
        "--emit-exe",
        "--emit-llvm",
        "--emit-lowered-mlir",
        "--emit-hintz-mlir",
        "--out",
        str(out_base),
        str(source),
    ]
    subprocess.run(cmd, check=True)

    exe_path = str(out_base)
    assert os.path.exists(exe_path)

    result = subprocess.run([exe_path], check=False)
    assert result.returncode == 3


@pytest.mark.skipif(not _have_pipeline_tools(), reason="MLIR/LLVM tools not found")
def test_mlir_pipeline_integer_arithmetic_to_exe(tmp_path):
    source = tmp_path / "integer_arithmetic.hz"
    source.write_text(
        """
        int main() {
            int x;
            int y;
            int z;
            x = 8 - 20;
            y = x / 3;
            z = y * 2;
            return z + 17;
        }
        """,
        encoding="utf-8",
    )

    out_base = tmp_path / "integer_arithmetic"
    cmd = [
        sys.executable,
        "-m",
        "hintzCompiler.compiler",
        "--emit-exe",
        "--emit-llvm",
        "--emit-lowered-mlir",
        "--emit-hintz-mlir",
        "--out",
        str(out_base),
        str(source),
    ]
    subprocess.run(cmd, check=True)

    hintz_mlir = out_base.with_suffix(".hintz.mlir").read_text(encoding="utf-8")
    lowered_mlir = out_base.with_suffix(".lowered.mlir").read_text(encoding="utf-8")

    assert "hintz.sub" in hintz_mlir
    assert "hintz.mul" in hintz_mlir
    assert "hintz.div" in hintz_mlir
    assert "hintz." not in lowered_mlir

    result = subprocess.run([str(out_base)], check=False)
    assert result.returncode == 9
