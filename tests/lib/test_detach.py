# デシジョンテーブル
#
# A. 関数: claq.lib.detach.detached_spawn_kwargs
# | ID | os.setsid | 期待値                                          | 備考                                       |
# |----|-----------|-------------------------------------------------|--------------------------------------------|
# | A1 | ある      | {"start_new_session": True}                     | capability で分岐                          |
# | A2 | 無い      | {"creationflags": NEW_PROCESS_GROUP|DETACHED}   | start_new_session は Windows で ValueError |
#
# B. 軸: claq.lib.detach._WATCHDOG_SCRIPT（実プロセス: watchdog → 子 → 孫）
# | ID | 事象                              | 期待値                         | 備考                         |
# |----|-----------------------------------|--------------------------------|------------------------------|
# | B1 | 子が timeout を超える             | プロセスグループごと SIGTERM   | killpg で孫まで届く          |
# | B2 | 子孫が SIGTERM を無視             | kill_after 後に SIGKILL        |                              |
# | B3 | watchdog 自身が SIGTERM を受ける  | 子孫へ停止を cascade           | ハンドラ内で wait を再入しない |
#
# C. 関数: claq.lib.detach.gc_detach_stdin_orphans
# | ID | ~/.claq | エントリ             | stat | 期待値          | 備考                         |
# |----|---------|----------------------|------|-----------------|------------------------------|
# | C1 | 無い    | -                    | -    | 何もしない      |                              |
# | C2 | ある    | 猶予超の `*.stdin`   | 成功 | 消す            |                              |
# | C3 | ある    | 猶予内の `*.stdin`   | 成功 | 残す            | 実行中の detach を奪わない   |
# | C4 | ある    | 古い別拡張子         | 成功 | 残す            |                              |
# | C5 | ある    | 猶予超の `*.stdin`   | 失敗 | 残し走査を続ける |                             |
#
# D. 関数: claq.lib.detach.detach_process
# | ID | 一時ファイル | ログディレクトリ | Popen | unlink | 期待値                                                   | 備考                          |
# |----|--------------|------------------|-------|--------|----------------------------------------------------------|-------------------------------|
# | D1 | 作れる       | 作れる           | 成功  | 成功   | watchdog 越しに起動・stdin を継承・env に CLAQ_BG_LOG_PATH・一時ファイルを残さない |  |
# | D2 | 作れない     | -                | -     | -      | OSError をそのまま                                       | launcher が原因を表示         |
# | D3 | 作れる       | 作れる           | 失敗  | 成功   | OSError をそのまま・一時ファイルを残さない               | finally で unlink             |
# | D4 | 作れる       | 作れない         | -     | 成功   | OSError（起動しない）                                    | 出力を観測できない起動はしない |
# | D5 | 作れる       | 作れる           | 成功  | 失敗   | 起動成功のまま・一時ファイルが残る                       | 次回の gc で消える            |
# | D6 | 作れる       | 作れる           | 成功  | 成功   | ~/.claq を 0700（新規作成・既存 0755 とも）              | ensure_private_dir            |
#
# E. 関数: claq.lib.detach.recent_bg_failure_notice
# | ID | 当日のログ   | 前日のログ | 期待値                           | 備考                              |
# |----|--------------|------------|----------------------------------|-----------------------------------|
# | E1 | ディレクトリ無し | -      | ""                               |                                   |
# | E2 | 空           | 無い       | ""                               | 正常系はログが空                  |
# | E3 | 内容あり     | -          | 当日のファイル名 + 末尾 1 行     |                                   |
# | E4 | 無い         | 内容あり   | 前日のファイル名 + 末尾 1 行     |                                   |
# | E5 | 無い         | 無い（2 日前だけある） | ""                   | 当日と前日の 2 ファイルだけ読む   |
# | E6 | 読めない     | 無い       | ""                               | 読み取り失敗はそのファイルを飛ばす |

"""detach 起動（``--bg`` の子プロセス起動・stdin 孤児の回収・bg ログ末尾の通知）のテスト。"""

from __future__ import annotations

import os
import signal
import stat
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from claq.lib import detach
from claq.lib.detach import detach_process

from ._support import _failing, _raise


@pytest.fixture(autouse=True)
def _home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """HOME を tmp_path へ向けて CLAQ_HOME を外し、`~/.claq` を tmp_path 配下に閉じる。"""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CLAQ_HOME", raising=False)


@pytest.mark.parametrize(
    ("has_setsid", "expected"),
    [(True, {"start_new_session": True}), (False, {"creationflags": 0x208})],
    ids=["A1-posix-new-session", "A2-windows-creation-flags"],
)
def test_detached_spawn_kwargs(monkeypatch: pytest.MonkeyPatch, has_setsid: bool, expected: dict) -> None:
    """A1, A2: プラットフォーム名ではなく `os.setsid` の有無で分岐すること（start_new_session は Windows で ValueError になる）。"""
    if has_setsid:
        monkeypatch.setattr(os, "setsid", lambda: None, raising=False)
    else:
        monkeypatch.delattr(os, "setsid", raising=False)
    monkeypatch.setattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200, raising=False)
    monkeypatch.setattr(subprocess, "DETACHED_PROCESS", 0x8, raising=False)

    assert detach.detached_spawn_kwargs() == expected


def _wait_until_dead(pid: int, deadline_seconds: float = 10.0) -> bool:
    """PID が消えるまでポーリングし、期限内に消えたかを返す。"""
    limit = time.monotonic() + deadline_seconds
    while time.monotonic() < limit:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.05)
    return False


@pytest.mark.parametrize(
    ("timeout", "ignore_sigterm", "signal_watchdog"),
    [(0.3, False, False), (0.3, True, False), (60, False, True)],
    ids=["B1-timeout-kills-grandchild", "B2-sigterm-ignoring-escalated-to-sigkill", "B3-watchdog-sigterm-cascades"],
)
def test_watchdog_kills_process_group(
    tmp_path: Path, timeout: float, ignore_sigterm: bool, signal_watchdog: bool
) -> None:
    """B1, B2, B3: timeout・SIGTERM を無視する子孫・watchdog 自身への SIGTERM のいずれでも、孫が仕事を終える前に殺すこと。

    Popen.terminate()/kill() は直接の子にしか届かず、孫（子が起動する `git` 等）が残るため、argv の一致では
    なく watchdog → 子 → 孫の実プロセスを起動して確かめる。
    """
    marker = tmp_path / "grandchild-marker"
    pid_file = tmp_path / "grandchild-pid"
    guard = "import signal;signal.signal(signal.SIGTERM, signal.SIG_IGN);" if ignore_sigterm else ""
    # 孫は 5 秒後にマーカーを書く。マーカーが無いことが「仕事を終える前に殺された」証跡になる。
    grandchild = f"{guard}import time;time.sleep(5);open({str(marker)!r},'w').write('alive')"
    child = (
        f"{guard}import subprocess,sys,time;"
        f"p=subprocess.Popen([sys.executable,'-c',{grandchild!r}]);"
        f"open({str(pid_file)!r},'w').write(str(p.pid));"
        "time.sleep(60)"
    )
    proc = subprocess.Popen(
        [sys.executable, "-c", detach._WATCHDOG_SCRIPT, str(timeout), "0.3", sys.executable, "-c", child],
        env={**os.environ, "CLAQ_BG_LOG_PATH": str(tmp_path / "bg.log")},
    )
    limit = time.monotonic() + 10.0
    while time.monotonic() < limit and not (pid_file.exists() and pid_file.read_text()):
        time.sleep(0.02)
    assert pid_file.exists(), "孫プロセスが起動しなかった"
    assert pid_file.read_text(), "孫プロセスが起動しなかった"
    grandchild_pid = int(pid_file.read_text())

    if signal_watchdog:
        proc.send_signal(signal.SIGTERM)
    proc.wait(timeout=30)

    assert _wait_until_dead(grandchild_pid), "孫プロセスが生存し続けた"
    assert not marker.exists(), "孫プロセスが仕事を完了してしまった"


def test_gc_without_claq_dir_is_noop() -> None:
    """C1: `~/.claq` が無くても例外を送出しないこと。"""
    detach.gc_detach_stdin_orphans()


@pytest.mark.parametrize(
    ("name", "stale", "stat_fails", "survives"),
    [
        ("tmpstale.stdin", True, False, False),
        # 実行中の detach が握る新しい孤児と、拡張子が違うファイル（古くても）は残す。
        ("tmpfresh.stdin", False, False, True),
        ("mem.db", True, False, True),
        # エントリの stat 失敗は無視して走査を続ける（古くても消さない）。
        ("tmpfail.stdin", True, True, True),
    ],
    ids=["C2-stale-orphan-removed", "C3-fresh-orphan-kept", "C4-other-suffix-kept", "C5-stat-failure-ignored"],
)
def test_gc_detach_stdin_orphans(tmp_path: Path, name: str, stale: bool, stat_fails: bool, survives: bool) -> None:
    """C2, C3, C4, C5: 猶予を過ぎた `*.stdin` 孤児だけを回収すること（Windows は開いたファイルを消せず SessionEnd ごとに積み上がる）。"""
    entry = tmp_path / ".claq" / name
    entry.parent.mkdir()
    entry.write_text("payload", encoding="utf-8")
    if stale:
        old = time.time() - detach._DETACH_STDIN_GRACE_SECONDS - 60
        os.utime(entry, (old, old))

    with _failing("stat", lambda path: stat_fails and path == entry, OSError("boom")):
        detach.gc_detach_stdin_orphans()

    assert os.path.exists(entry) is survives


@pytest.fixture
def popen_calls(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    """subprocess.Popen を記録係に替え、呼び出しごとの argv・キーワード引数・継承した stdin の中身を返す。"""
    calls: list[dict] = []

    def _record(cmd: list[str], **kwargs: object) -> None:
        """呼び出しを記録し、子へ継承される stdin を先頭から読む。"""
        kwargs["stdin"].seek(0)
        calls.append({"cmd": cmd, "stdin_text": kwargs["stdin"].read(), **kwargs})

    monkeypatch.setattr(subprocess, "Popen", _record)
    return calls


def test_detach_process_launches_watchdog(tmp_path: Path, popen_calls: list[dict]) -> None:
    """D1: watchdog 越しに起動して stdin を一時ファイルで渡し、子の env へ bg ログのパスを足すこと。"""
    env = {"X": "1"}
    detach_process(["python3", "-m", "claq.mem.cli", "observe"], "raw-payload", env=env)

    [call] = popen_calls
    assert call["cmd"] == [
        sys.executable,
        "-c",
        detach._WATCHDOG_SCRIPT,
        str(detach.DETACH_TIMEOUT_SECONDS),
        str(detach._DETACH_KILL_AFTER_SECONDS),
        "python3",
        "-m",
        "claq.mem.cli",
        "observe",
    ]
    assert call["stdin_text"] == "raw-payload"
    assert call["start_new_session"] is True
    child_env = dict(call["env"])
    log_path = child_env.pop("CLAQ_BG_LOG_PATH")
    assert child_env == env
    assert Path(log_path).parent == tmp_path / ".claq" / "logs"
    assert Path(log_path).name.startswith("bg-")
    assert log_path.endswith(".log")
    # 起動直後に unlink 済みで、一時ファイルが残らないこと。
    assert list((tmp_path / ".claq").glob("*.stdin")) == []


@pytest.mark.parametrize(
    ("target", "name"),
    [(tempfile, "NamedTemporaryFile"), (subprocess, "Popen")],
    ids=["D2-tempfile-fails", "D3-popen-fails"],
)
@pytest.mark.usefixtures("popen_calls")
def test_detach_process_failures_are_raised(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, target: object, name: str
) -> None:
    """D2, D3: 一時ファイル作成・起動の失敗は OSError をそのまま伝え（launcher が原因を表示する）、一時ファイルは残さない。"""
    monkeypatch.setattr(target, name, _raise(OSError("injected")))

    with pytest.raises(OSError, match="injected"):
        detach_process(["true"], "raw", env={})
    assert list((tmp_path / ".claq").glob("*.stdin")) == []


@pytest.mark.usefixtures("popen_calls")
def test_detach_process_log_dir_failure_is_raised(tmp_path: Path) -> None:
    """D4: bg ログのディレクトリを作れなければ起動せずに失敗を伝える（子の出力が観測できない起動はしない）。"""
    (tmp_path / ".claq").mkdir()
    (tmp_path / ".claq" / "logs").write_text("not a directory", encoding="utf-8")

    with pytest.raises(OSError):
        detach_process(["true"], "raw", env={})


@pytest.mark.usefixtures("popen_calls")
def test_detach_process_unlink_failure_keeps_the_launch(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """D5: 起動後の unlink 失敗は起動成功のまま（孤児の一時ファイルは次回の掃除で消える）。"""
    monkeypatch.setattr(os, "unlink", _raise(OSError("injected")))

    detach_process(["true"], "raw", env={})
    assert len(list((tmp_path / ".claq").glob("*.stdin"))) == 1


@pytest.mark.parametrize("existing_mode", [None, 0o755], ids=["D6-created-under-umask-022", "D6-existing-0755-tightened"])
@pytest.mark.usefixtures("popen_calls")
def test_detach_process_keeps_claq_dir_private(tmp_path: Path, existing_mode: int | None) -> None:
    """D6: umask 022 で作るときも既存 0755 のときも、`~/.claq` を 0700 にすること。"""
    claq = tmp_path / ".claq"
    old_umask = os.umask(0o022)
    try:
        if existing_mode is not None:
            claq.mkdir()
            claq.chmod(existing_mode)
        detach_process(["true"], "raw", env={})
    finally:
        os.umask(old_umask)

    assert stat.S_IMODE(claq.stat().st_mode) == 0o700


@pytest.mark.parametrize(
    ("logs", "expected"),
    [
        pytest.param(None, None, id="E1-no-log-dir"),
        # 正常系（対象プロセスが何も出力しない）はログが空になり通知しない。
        pytest.param({0: ""}, None, id="E2-empty-today"),
        pytest.param(
            {0: "Traceback (most recent call last):\nModuleNotFoundError: No module named 'x'\n"},
            (0, "ModuleNotFoundError: No module named 'x'"),
            id="E3-today-last-line",
        ),
        pytest.param({1: "boom\n"}, (1, "boom"), id="E4-yesterday-when-today-missing"),
        pytest.param({2: "ancient failure\n"}, None, id="E5-older-than-two-days"),
    ],
)
def test_recent_bg_failure_notice(
    tmp_path: Path, logs: dict[int, str] | None, expected: tuple[int, str] | None
) -> None:
    """E1, E2, E3, E4, E5: 当日→前日の順にログの末尾 1 行をファイル名つきの 1 行で通知し、空・2 日前・ディレクトリ無しは通知しないこと。"""
    names = {offset: f"bg-{datetime.now() - timedelta(days=offset):%Y-%m-%d}.log" for offset in range(3)}
    if logs is not None:
        log_dir = tmp_path / ".claq" / "logs"
        log_dir.mkdir(parents=True)
        for offset, text in logs.items():
            (log_dir / names[offset]).write_text(text, encoding="utf-8")

    notice = detach.recent_bg_failure_notice()

    if expected is None:
        assert notice == ""
    else:
        offset, last_line = expected
        assert notice == f"前回のバックグラウンド起動でエラーの痕跡があります（{names[offset]}）: {last_line}"


def test_unreadable_bg_log_is_skipped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """E6: 読めない bg ログは通知材料にせず読み飛ばすこと。"""
    log_dir = tmp_path / ".claq" / "logs"
    log_dir.mkdir(parents=True)
    (log_dir / f"bg-{datetime.now():%Y-%m-%d}.log").write_text("boom\n", encoding="utf-8")
    monkeypatch.setattr(detach, "read_tail_text", _raise(OSError("injected")))

    assert detach.recent_bg_failure_notice() == ""
