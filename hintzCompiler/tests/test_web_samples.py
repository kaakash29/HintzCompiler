# Copyright (c) 2024–2025 Kumar Aakash. Released under the MIT License.

import os
from types import SimpleNamespace

import hintzCompiler.hintz_web.app as web_app


def test_extract_code_snippets_from_text():
    text = (
        "def test_a():\n"
        "    code = \"\"\"\n"
        "    int foo() {\n"
        "        return 1;\n"
        "    }\n"
        "    \"\"\"\n\n"
        "def test_b():\n"
        "    code = '''\n"
        "    int bar() {\n"
        "        return 2;\n"
        "    }\n"
        "    '''\n"
    )
    snippets = web_app._extract_code_snippets_from_text(text)
    assert len(snippets) == 2
    assert "int foo()" in snippets[0]
    assert "int bar()" in snippets[1]


def test_random_sample_endpoint_returns_sample(monkeypatch):
    monkeypatch.setattr(web_app, "SAMPLE_PROGRAMS", ["int main() { return 0; }"])
    client = web_app.app.test_client()
    response = client.get("/random-sample")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["code"] == "int main() { return 0; }"
    assert payload["count"] == 1


def test_rwa_action_renders_output(monkeypatch):
    fake_cctx = SimpleNamespace(_ast={}, cfgs=[], bbgs=[])
    monkeypatch.setattr(web_app, "get_cached_cctx", lambda code: fake_cctx)
    monkeypatch.setattr(web_app, "_rwa_as_text", lambda cctx: "[0] reads: [a], writes: [b]")

    client = web_app.app.test_client()
    response = client.post("/", data={"code": "int main(){ }", "action": "rwa"})
    assert response.status_code == 200
    assert b"[0] reads: [a], writes: [b]" in response.data


def test_index_renders_default_simple_mlir_sample():
    client = web_app.app.test_client()
    response = client.get("/")

    assert response.status_code == 200
    assert b"return 1 + 2;" in response.data
    assert response.data.index(b"Run ssaDCE") < response.data.index(b"Show MLIR")


def test_mlir_action_renders_output(monkeypatch):
    fake_cctx = SimpleNamespace(_ast={}, cfgs=[], bbgs=[])
    monkeypatch.setattr(web_app, "get_cached_cctx", lambda code: fake_cctx)
    monkeypatch.setattr(web_app, "emit_mlir", lambda cctx: "module {\n  func.func @main() -> i64\n}")

    client = web_app.app.test_client()
    response = client.post("/", data={"code": "int main(){ return 1 + 2; }", "action": "mlir"})

    assert response.status_code == 200
    assert b"func.func @main()" in response.data


def test_render_dot_uses_checked_argument_vector(monkeypatch):
    calls = []
    monkeypatch.setattr(
        web_app.subprocess,
        "run",
        lambda *args, **kwargs: calls.append((args, kwargs)),
    )

    web_app._render_dot("input path.dot", "output path.svg")

    assert calls == [
        ((["dot", "-Tsvg", "input path.dot", "-o", "output path.svg"],), {"check": True})
    ]


def test_cfg_action_uses_app_static_directory_from_another_cwd(monkeypatch, tmp_path):
    graph_paths = []
    render_paths = []

    class FakeCfg:
        def to_graphviz(self, path):
            graph_paths.append(path)

    fake_cctx = SimpleNamespace(_ast={}, cfgs=[FakeCfg()], bbgs=[])
    monkeypatch.setattr(web_app, "get_cached_cctx", lambda code: fake_cctx)
    monkeypatch.setattr(
        web_app,
        "_render_dot",
        lambda dot_path, svg_path: render_paths.append((dot_path, svg_path)),
    )
    monkeypatch.chdir(tmp_path)

    response = web_app.app.test_client().post(
        "/", data={"code": "int main(){ return 0; }", "action": "cfg"}
    )

    dot_path = os.path.join(web_app.UPLOAD_DIR, "cfg.dot")
    svg_path = os.path.join(web_app.UPLOAD_DIR, "cfg.svg")
    assert response.status_code == 200
    assert os.path.isabs(dot_path)
    assert graph_paths == [dot_path]
    assert render_paths == [(dot_path, svg_path)]
