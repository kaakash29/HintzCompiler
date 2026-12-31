import subprocess

import pytest


@pytest.mark.parametrize("expression,expected", [
    ("-7 + 10", 3), ("-(-3)", 3), ("!0", 1), ("!5", 0), ("!!7", 1),
    ("17 % 5", 2), ("-17 % 5 + 3", 1), ("17 % -5", 2),
    ("0 && 7", 0), ("2 && 7", 1), ("2 && 0", 0),
    ("0 || 0", 0), ("0 || 7", 1), ("-2 || 0", 1),
    ("(0 || 2) && (3 && 4)", 1),
    ("1 + (0 || 3)", 2),
    ("-2 && -3", 1), ("(1 || 0) + (0 && 3)", 1),
    ("0 || 1 && 0", 0),
])
def test_expression_to_native(tmp_path, expression, expected):
    source = tmp_path / "expression.hz"
    source.write_text(f"int main() {{ return {expression}; }}")
    exe = tmp_path / "expression"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)],
                   check=True, capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


@pytest.mark.parametrize("op,left,expected", [("&&", 0, 0), ("||", 1, 1)])
def test_logical_short_circuit_skips_division_by_zero(tmp_path, op, left, expected):
    source = tmp_path / "short_circuit.hz"
    source.write_text(f"int main() {{ int zero; zero = 0; return {left} {op} (1 / zero); }}")
    exe = tmp_path / "short_circuit"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)],
                   check=True, capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


@pytest.mark.parametrize("op,left,expected", [("&&", 1, 1), ("||", 0, 1)])
def test_logical_evaluates_rhs_when_required(tmp_path, op, left, expected):
    source = tmp_path / "rhs.hz"
    source.write_text(f"int main() {{ int x; x = 2; return {left} {op} (x - 1); }}")
    exe = tmp_path / "rhs"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)],
                   check=True, capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


@pytest.mark.parametrize("left,expected", [(0, 7), (1, 42)])
def test_logical_expression_in_if_condition(tmp_path, left, expected):
    source = tmp_path / "logical_if.hz"
    source.write_text(f"int main() {{ int x; if ({left} && 5) {{ x = 42; }} else {{ x = 7; }} return x; }}")
    exe = tmp_path / "logical_if"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)],
                   check=True, capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


@pytest.mark.parametrize("op", ["&&", "||"])
def test_logical_ir_places_rhs_after_conditional_branch(tmp_path, op):
    source = tmp_path / "short_circuit_ir.hz"
    source.write_text(f"int main() {{ int x; x = 2; return x {op} (1 / x); }}")
    exe = tmp_path / "short_circuit_ir"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)],
                   check=True, capture_output=True, text=True)
    ir = exe.with_suffix(".hintz.mlir").read_text()
    assert ir.index("cf.cond_br") < ir.index("\n        ^logic_rhs_") < ir.index("hintz.div")
    assert ir.index("hintz.div") < ir.index("\n        ^logic_short_")


@pytest.mark.parametrize("sample,expected", [
    ("unary_expressions.hz", 5),
    ("signed_remainder.hz", 1),
    ("logical_short_circuit.hz", 42),
])
def test_expression_samples(tmp_path, sample, expected):
    exe = tmp_path / "sample"
    subprocess.run(["./scripts/hintz", f"samples/{sample}", "-o", str(exe)],
                   check=True, capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


@pytest.mark.parametrize("statement", [
    "1 && (x = 1);", "return 1 || (x = 1);", "return 0 && x++;",
    "return 1 || x++;", "return x++ || 0;", "return 0 && foo();",
    "if (0 && (x = 1)) { x = 2; }",
])
def test_logical_operands_with_unsupported_side_effects_are_rejected(tmp_path, statement):
    source = tmp_path / "side_effect.hz"
    source.write_text(f"int main() {{ int x; x = 0; {statement} return x; }}")
    result = subprocess.run(["./scripts/hintz", str(source), "-o", str(tmp_path / "out")],
                            check=False, capture_output=True, text=True)
    assert result.returncode != 0
    assert "side effects in logical operands are not supported" in result.stdout + result.stderr
