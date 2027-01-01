"""用临时进程核验 Ruff 管道、限时和缺测处理。"""
import os
import subprocess
import sys

import pytest
from conftest import commit, git_init, write
from test_cleanup_report import NODE, SCRIPT, inspect
from test_cleanup_report import pytestmark as pytestmark

PROBE = SCRIPT.with_name("complexity-report.mjs")

STUB = """
import os, signal, sys, time
from pathlib import Path

mode = os.environ["PROBE_CASE"]
version = "--version" in sys.argv
hard = "--isolated" in sys.argv
stage = "version" if version else "hard" if hard else "soft"
if mode == stage:
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    Path(os.environ["PID_FILE"]).write_text(str(os.getpid()))
    print("ruff test" if version else "[]", flush=True)
    time.sleep(12)
    sys.exit(0)
if version:
    print("ruff test")
    sys.exit(0)
if mode == "early":
    sys.stdin.close()
    print("[]")
    sys.exit(0)
if mode == "duplex":
    sys.stdout.write(" " * 524288)
    sys.stdout.flush()
if not sys.stdin.buffer.read().endswith(b"# end"):
    sys.exit(2)
print("[]")
if mode == "overflow":
    for _ in range(33):
        sys.stdout.write(" " * 1048576)
if mode == "signal":
    os.kill(os.getpid(), signal.SIGKILL)
"""


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    if os.name == "nt":
        pytest.skip("模拟 POSIX 可执行文件")
    repo = tmp_path / "repo"
    repo.mkdir()
    git_init(repo)
    write(repo, "demo.py", "# input\n" * 131072 + "# end")
    commit(repo)
    write(tmp_path, "ruff", f"#!{sys.executable}\n" + STUB)
    (tmp_path / "ruff").chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("PID_FILE", str(tmp_path / "pid"))
    return repo


def assert_stopped(repo):
    pid = int((repo.parent / "pid").read_text())
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


@pytest.mark.parametrize("mode", ["hard", "soft", "early", "signal", "duplex", "overflow"])
def test_queue_pipe(sandbox, monkeypatch, mode):
    monkeypatch.setenv("PROBE_CASE", mode)
    result = inspect(sandbox, "queue")
    row, = result["queue"]
    if mode == "duplex":
        assert row["over"] == row["soft"] == 0 and result["next"]["code"] == "cleanup"
        return
    if mode in ("hard", "soft"):
        assert_stopped(sandbox)
        assert "超时" in row["softGaps" if mode == "soft" else "gaps"][0]["reason"]
    if mode == "soft":
        assert row["over"] == 0 and row["soft"] is None and not row["gaps"]
    else:
        assert row["over"] is None and result["next"]["code"] == "review"


@pytest.mark.parametrize("mode", ["version", "hard"])
def test_incremental_timeout(sandbox, monkeypatch, mode):
    monkeypatch.setenv("PROBE_CASE", mode)
    write(sandbox, "demo.py", "x = 1\n# end")
    result = subprocess.run([NODE, PROBE, "--changes", "ruff", "10", "HEAD"], cwd=sandbox,
                            text=True, capture_output=True, timeout=18, check=True)
    assert_stopped(sandbox)
    assert "未测" in result.stdout and "超时" in result.stdout and "无增量提醒" not in result.stdout


def test_real_ruff_large_streams(tmp_path):
    git_init(tmp_path)
    source = "    if x: return x\n" * 10
    write(tmp_path, "large.py", "".join(f"def f{i}(x):\n{source}    print(x)\n" for i in range(850)))
    commit(tmp_path)
    row, = inspect(tmp_path, "queue")["queue"]
    assert row["over"] == row["soft"] == 850 and not row["gaps"] and not row["softGaps"]
