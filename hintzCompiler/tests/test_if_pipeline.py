import subprocess

import pytest


@pytest.mark.parametrize("sample,expected", [
    ("if_else.hz", 42), ("if_without_else.hz", 7), ("if_nested.hz", 9),
    ("grade_band.hz", 3), ("order_discount.hz", 43), ("below_freezing.hz", 1),
])
def test_if_samples(tmp_path, sample, expected):
    exe = tmp_path / "sample"
    subprocess.run(["./scripts/hintz", f"samples/{sample}", "-o", str(exe)],
                   check=True, capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


@pytest.mark.parametrize("condition,expected", [("3 < 5", 42), ("5 < 3", 7), ("0", 7), ("2", 42)])
def test_if_else_selects_value(tmp_path, condition, expected):
    source = tmp_path / "branch.hz"
    source.write_text(f"""int main() {{
        int result;
        if ({condition}) {{ result = 42; }} else {{ result = 7; }}
        return result;
    }}""")
    exe = tmp_path / "branch"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)], check=True,
                   capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


@pytest.mark.parametrize("condition,expected", [("0", 7), ("1", 42)])
def test_if_without_else_preserves_value(tmp_path, condition, expected):
    source = tmp_path / "branch.hz"
    source.write_text(f"int main() {{ int x; x = 7; if ({condition}) {{ x = 42; }} return x; }}")
    exe = tmp_path / "branch"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)], check=True,
                   capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


def test_unselected_branch_is_not_executed(tmp_path):
    source = tmp_path / "branch.hz"
    source.write_text("int main() { int x; if (1) { x = 42; } else { x = 1 / 0; } return x; }")
    exe = tmp_path / "branch"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)], check=True,
                   capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == 42


@pytest.mark.parametrize("outer,inner,expected", [(0, 0, 7), (0, 1, 7), (1, 0, 9), (1, 1, 42)])
def test_nested_if_and_phi(tmp_path, outer, inner, expected):
    source = tmp_path / "nested.hz"
    source.write_text(f"""int main() {{ int x; x = 7;
        if ({outer}) {{ if ({inner}) {{ x = 42; }} else {{ x = 9; }} }}
        return x; }}""")
    exe = tmp_path / "nested"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)], check=True,
                   capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


@pytest.mark.parametrize("condition,expected", [(0, 7), (1, 42)])
def test_dead_statements_on_branch_edges(tmp_path, condition, expected):
    source = tmp_path / "dead.hz"
    source.write_text(f"""int main() {{ int x; int unused;
        if ({condition}) {{ unused = 3; x = 42; unused = 4; }} else {{ x = 7; }}
        return x; }}""")
    exe = tmp_path / "dead"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)], check=True,
                   capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


@pytest.mark.parametrize("condition,expected", [(0, 3), (1, 5)])
def test_two_values_cross_join(tmp_path, condition, expected):
    source = tmp_path / "multi.hz"
    source.write_text(f"""int main() {{ int x; int y;
        if ({condition}) {{ x = 2; y = 3; }} else {{ x = 1; y = 2; }}
        return x + y; }}""")
    exe = tmp_path / "multi"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)], check=True,
                   capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


def test_uninitialized_branch_value_is_rejected(tmp_path):
    source = tmp_path / "uninitialized.hz"
    source.write_text("int main() { int x; if (0) { x = 42; } return x; }")
    result = subprocess.run(["./scripts/hintz", str(source), "-o", str(tmp_path / "out")],
                            capture_output=True, text=True)
    assert result.returncode != 0
    assert "uninitialized" in result.stdout + result.stderr


@pytest.mark.parametrize("first,second,expected", [(0, 0, 6), (0, 1, 5), (1, 0, 5), (1, 1, 4)])
def test_consecutive_if_joins(tmp_path, first, second, expected):
    source = tmp_path / "consecutive.hz"
    source.write_text(f"""int main() {{ int x;
        if ({first}) {{ x = 1; }} else {{ x = 2; }}
        if ({second}) {{ x = x + 3; }} else {{ x = x + 4; }}
        return x; }}""")
    exe = tmp_path / "consecutive"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)], check=True,
                   capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


@pytest.mark.parametrize("condition,expected", [(0, 7), (1, 42)])
def test_early_return_in_branch(tmp_path, condition, expected):
    source = tmp_path / "early.hz"
    source.write_text(f"int main() {{ if ({condition}) {{ return 42; }} return 7; }}")
    exe = tmp_path / "early"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)], check=True,
                   capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


@pytest.mark.parametrize("condition,expected", [(0, 7), (1, 42)])
def test_both_branches_return(tmp_path, condition, expected):
    source = tmp_path / "returns.hz"
    source.write_text(f"int main() {{ if ({condition}) {{ return 42; }} else {{ return 7; }} }}")
    exe = tmp_path / "returns"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)], check=True,
                   capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


@pytest.mark.parametrize("condition,expected", [(0, 7), (1, 42)])
def test_return_in_one_branch_and_value_from_other(tmp_path, condition, expected):
    source = tmp_path / "mixed.hz"
    source.write_text(f"int main() {{ int x; x = 9; if ({condition}) {{ return 42; }} else {{ x = 7; }} return x; }}")
    exe = tmp_path / "mixed"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)], check=True,
                   capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


def test_negative_integer_condition_is_true(tmp_path):
    source = tmp_path / "negative.hz"
    source.write_text("int main() { int x; x = 0 - 2; if (x) { return 42; } return 7; }")
    exe = tmp_path / "negative"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)], check=True,
                   capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == 42


def test_branch_control_flow_is_lowered_to_llvm(tmp_path):
    source = tmp_path / "lowering.hz"
    source.write_text("int main() { int x; if (1) { x = 42; } else { x = 7; } return x; }")
    exe = tmp_path / "lowering"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)], check=True,
                   capture_output=True, text=True)
    hintz_ir = exe.with_suffix(".hintz.mlir").read_text()
    lowered_ir = exe.with_suffix(".lowered.mlir").read_text()
    llvm_ir = exe.with_suffix(".llvm.mlir").read_text()
    assert "cf.cond_br" in hintz_ir
    assert "hintz." not in lowered_ir
    assert "llvm.cond_br" in llvm_ir
    assert "cf.cond_br" not in llvm_ir


@pytest.mark.parametrize("condition,expected", [(0, 7), (1, 42)])
def test_empty_else_branch(tmp_path, condition, expected):
    source = tmp_path / "empty.hz"
    source.write_text(f"int main() {{ int x; x = 7; if ({condition}) {{ x = 42; }} else {{ }} return x; }}")
    exe = tmp_path / "empty"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)], check=True,
                   capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


@pytest.mark.parametrize("condition,expected", [(0, 42), (1, 7)])
def test_empty_then_branch(tmp_path, condition, expected):
    source = tmp_path / "empty_then.hz"
    source.write_text(f"int main() {{ int x; x = 7; if ({condition}) {{ }} else {{ x = 42; }} return x; }}")
    exe = tmp_path / "empty_then"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)], check=True,
                   capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == expected


@pytest.mark.parametrize("condition", [0, 1])
def test_both_branches_empty(tmp_path, condition):
    source = tmp_path / "empty_both.hz"
    source.write_text(f"int main() {{ if ({condition}) {{ }} else {{ }} return 7; }}")
    exe = tmp_path / "empty_both"
    subprocess.run(["./scripts/hintz", str(source), "-o", str(exe)], check=True,
                   capture_output=True, text=True)
    assert subprocess.run([str(exe)], check=False).returncode == 7
