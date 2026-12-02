"""桌面启动器 launcher.py 的离线测试。"""

import os
import socket

import launcher


def test_entry_path_uses_setup_without_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert launcher._entry_path() == "/setup"

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert launcher._entry_path() == "/"


def test_pick_port_skips_occupied_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        occupied = sock.getsockname()[1]
        chosen = launcher._pick_port(occupied)
    assert chosen != occupied


def test_apply_bundled_paths_sets_absolute_paths_when_frozen(
    tmp_path, monkeypatch
):
    kb = tmp_path / "kb"
    kb.mkdir()
    monkeypatch.setattr(launcher, "_is_frozen", lambda: True)
    monkeypatch.setattr(launcher, "bundle_dir", lambda: tmp_path)
    monkeypatch.setenv("CMC_INDEX_PATH", "kb/problems.jsonl")
    monkeypatch.setenv("CMC_RETRIEVER", "auto")

    launcher._apply_bundled_paths()

    assert os.environ["CMC_INDEX_PATH"] == str(kb / "problems.jsonl")
    assert os.environ["CMC_RETRIEVER"] == "bm25"


def test_ensure_env_file_copies_example(tmp_path, monkeypatch):
    example = tmp_path / ".env.example"
    example.write_text("OPENAI_MODEL=deepseek-flash\n", encoding="utf-8")
    monkeypatch.setattr(launcher, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(launcher, "bundle_dir", lambda: tmp_path)

    env_path = launcher._ensure_env_file()

    assert env_path.exists()
    assert "OPENAI_MODEL=deepseek-flash" in env_path.read_text(encoding="utf-8")
