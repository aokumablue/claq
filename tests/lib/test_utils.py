# デシジョンテーブル
#
# A. 関数: claq.lib.core_utils.get_home_dir
# | ID | CLAQ_HOME | HOME   | USERPROFILE | Path.home()  | 期待値          | 備考                                 |
# |----|-----------|--------|-------------|--------------|-----------------|--------------------------------------|
# | A1 | 設定      | 任意   | 任意        | -            | CLAQ_HOME       | 最初に非空の環境変数                 |
# | A2 | 未設定    | 設定   | 任意        | -            | HOME            |                                      |
# | A3 | 未設定    | 未設定 | 設定        | -            | USERPROFILE     |                                      |
# | A4 | 未設定    | 未設定 | 未設定      | RuntimeError | OSError         | cwd の `.claq/mem.db` へ逃げない     |
#
# B. 関数: claq.lib.core_utils.read_tail_text
# | ID | ファイル            | 大きさ       | 期待値                            | 備考                 |
# |----|---------------------|--------------|-----------------------------------|----------------------|
# | B1 | 読める              | 上限以内     | 全体                              | seek(max(0, …))      |
# | B2 | 読める              | 上限超       | 末尾の上限バイトだけ              |                      |
# | B3 | 読める              | 文字の途中で切れる | 切れた文字を U+FFFD に置換    | errors="replace"     |
# | B4 | 無い                | -            | OSError をそのまま                | 扱いは呼び出し側     |
#
# C. 関数: claq.lib.core_utils.get_plugin_root / get_claq_dir / get_sessions_dir
# | ID | 対象              | 期待値                                         | 備考                  |
# |----|-------------------|------------------------------------------------|-----------------------|
# | C1 | get_plugin_root   | `<root>/src/claq/lib` の 3 つ上（runtime を持つ） | launcher.PLUGIN_ROOT と同じ |
# | C2 | get_claq_dir / get_sessions_dir | ホーム/.claq と その下の session-data |                 |
#
# D. 関数: claq.lib.core_utils.ensure_private_dir（make_private_dirs を含む）
# | ID | 対象                     | ~/.claq 配下 | 期待値                                   | 備考                           |
# |----|--------------------------|--------------|------------------------------------------|--------------------------------|
# | D1 | 無い（祖先も無い）       | はい         | 祖先ごと 0700 で作り ~/.claq も 0700     | umask 022 でも                 |
# | D2 | 既存 0755 の ~/.claq     | はい（自身） | 0700 に締め直す                          | chmod は是正用                 |
# | D3 | 無い                     | いいえ       | 対象は 0700、~/.claq は触らない          | is_relative_to 偽              |
# | D4 | ディレクトリへの symlink | いいえ       | リンク先を 0700                          |                                |
# | D5 | ファイル・ファイルへの symlink・壊れた symlink・祖先がファイル | - | FileExistsError、ファイルを chmod しない |  |
#
# E. 関数: claq.lib.core_utils.unlink_stale_entries
# | ID | iterdir  | cutoff_for(name) | stat/unlink | mtime と期限 | 期待値            | 備考                   |
# |----|----------|------------------|-------------|--------------|-------------------|------------------------|
# | E1 | OSError  | -                | -           | -            | 何もしない        | 次回の起動でやり直す   |
# | E2 | 成功     | None             | -           | -            | 残す              | 回収対象でない名前     |
# | E3 | 成功     | 期限             | 成功        | 古い         | 消す              |                        |
# | E4 | 成功     | 期限             | 成功        | 期限以後     | 残す              |                        |
# | E5 | 成功     | 期限             | OSError     | -            | 飛ばして次へ進む  |                        |
#
# F. 関数: claq.lib.core_utils.actor_identity
# | ID | os.getuid | getpass.getuser | 期待値               | 備考                          |
# |----|-----------|-----------------|----------------------|-------------------------------|
# | F1 | ある      | -               | "uid=<uid>"          | getuser を呼ばない            |
# | F2 | 無い      | 成功            | 利用者名             | Windows                       |
# | F3 | 無い      | OSError         | 例外をそのまま       | promote は DB を変える前に止まる |
#
# G. 関数: claq.lib.core_utils の小関数（get_datetime_string / log / append_file / strip_ansi）
# | ID | 対象                | 入力                                     | 期待値                                   | 備考                    |
# |----|---------------------|------------------------------------------|------------------------------------------|-------------------------|
# | G1 | get_datetime_string | -                                        | YYYY-MM-DD HH:MM:SS                      |                         |
# | G2 | log                 | 文字列                                   | stderr に 1 行                           |                         |
# | G3 | append_file         | ~/.claq 配下の未作成パスへ 2 回          | 親を 0700 で作り、後ろへ追記             | ensure_private_dir 経由 |
# | G4 | strip_ansi          | CSI・OSC（BEL/ST）・文字セット・単独 ESC | 除去する                                 |                         |
# | G5 | strip_ansi          | エスケープなし                           | そのまま                                 |                         |

"""claq.lib.core_utils モジュールのテスト。"""

import os
import re
import stat
from pathlib import Path

import pytest

from claq.lib import core_utils
from claq.lib.core_utils import (
    append_file,
    ensure_private_dir,
    get_claq_dir,
    get_datetime_string,
    get_home_dir,
    get_plugin_root,
    get_sessions_dir,
    log,
    read_tail_text,
    strip_ansi,
    unlink_stale_entries,
)

from ._support import _failing, _raise


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """HOME を tmp へ向け、ディレクトリ種別ごとの見本を置く。

    file（0644・中身 data）・filelink（file への symlink）・dangling（壊れた symlink）・
    realdir（0755）・dirlink（realdir への symlink）。
    """
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CLAQ_HOME", raising=False)
    (tmp_path / "file").write_text("data")
    (tmp_path / "file").chmod(0o644)
    (tmp_path / "filelink").symlink_to(tmp_path / "file")
    (tmp_path / "dangling").symlink_to(tmp_path / "missing")
    (tmp_path / "realdir").mkdir()
    (tmp_path / "realdir").chmod(0o755)
    (tmp_path / "dirlink").symlink_to(tmp_path / "realdir", target_is_directory=True)
    return tmp_path


def _clear_home_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """ホームを決める環境変数をすべて外す。"""
    for name in ("CLAQ_HOME", "HOME", "USERPROFILE"):
        monkeypatch.delenv(name, raising=False)


def _mode(path: Path) -> int:
    """パーミッションビットを返す。"""
    return stat.S_IMODE(path.stat().st_mode)


@pytest.mark.parametrize(
    ("set_vars", "expected"),
    [(("CLAQ_HOME", "HOME"), "CLAQ_HOME"), (("HOME", "USERPROFILE"), "HOME"), (("USERPROFILE",), "USERPROFILE")],
    ids=["A1-claq-home-first", "A2-home-next", "A3-userprofile-last"],
)
def test_get_home_dir_env_priority(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, set_vars: tuple[str, ...], expected: str
) -> None:
    """A1, A2, A3: CLAQ_HOME → HOME → USERPROFILE の順で、最初に設定された環境変数を使う。"""
    _clear_home_env(monkeypatch)
    for name in set_vars:
        monkeypatch.setenv(name, str(tmp_path / name))

    assert get_home_dir() == tmp_path / expected


def test_get_home_dir_raises_oserror_when_home_is_unavailable(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A4: HOME を決められないときは cwd へ逃げず OSError を送出する（cwd の `.claq/mem.db` を読んで注入しない）。"""
    _clear_home_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Path, "home", _raise(RuntimeError("boom")))

    with pytest.raises(OSError):
        get_home_dir()


@pytest.mark.parametrize(
    ("content", "max_bytes", "expected"),
    [(b"hello\n", 4096, "hello\n"), (b"A" * 100 + b"TAIL", 4, "TAIL"), (b"\xe3\x81\x82x", 2, "\ufffdx")],
    ids=["B1-within-limit", "B2-tail-only", "B3-split-multibyte-replaced"],
)
def test_read_tail_text(tmp_path: Path, content: bytes, max_bytes: int, expected: str) -> None:
    """B1, B2, B3: 上限以内なら全体、超えれば末尾の上限バイトだけを返し、途中で切れた文字は置換すること。"""
    target = tmp_path / "f.log"
    target.write_bytes(content)

    assert read_tail_text(target, max_bytes) == expected


def test_read_tail_text_propagates_oserror(tmp_path: Path) -> None:
    """B4: 読めないファイルは OSError をそのまま呼び出し側へ伝えること。"""
    with pytest.raises(OSError):
        read_tail_text(tmp_path / "missing.log", 4096)


def test_get_plugin_root_is_three_levels_above_lib() -> None:
    """C1: ``src/claq/lib`` の 3 つ上を返し、そこに runtime ディレクトリがある。"""
    root = get_plugin_root()

    assert Path(core_utils.__file__).resolve().parents[3] == root
    assert (root / "runtime").is_dir()


def test_claq_and_sessions_dirs(home: Path) -> None:
    """C2: claq ディレクトリはホーム配下の .claq、セッションはその下の session-data。"""
    assert get_claq_dir() == home / ".claq"
    assert get_sessions_dir() == home / ".claq" / "session-data"


@pytest.mark.parametrize(
    ("relative", "precreate_claq", "expected_modes"),
    [
        (".claq/nested", False, {".claq/nested": 0o700, ".claq": 0o700}),
        (".claq", True, {".claq": 0o700}),
        ("other", True, {"other": 0o700, ".claq": 0o755}),
        ("dirlink", False, {"realdir": 0o700}),
    ],
    ids=["D1-creates-and-tightens-claq", "D2-tightens-existing-0755", "D3-outside-claq-keeps-claq", "D4-dir-symlink-tightens-target"],
)
def test_ensure_private_dir(
    home: Path, relative: str, precreate_claq: bool, expected_modes: dict[str, int]
) -> None:
    """D1, D2, D3, D4: umask 022 でも対象を 0700 にし、~/.claq 配下なら ~/.claq も締める（配下でなければ触らない）。"""
    if precreate_claq:
        (home / ".claq").mkdir()
        (home / ".claq").chmod(0o755)
    old_umask = os.umask(0o022)
    try:
        assert ensure_private_dir(home / relative) == home / relative
    finally:
        os.umask(old_umask)

    assert {name: _mode(home / name) for name in expected_modes} == expected_modes


@pytest.mark.parametrize("relative", ["file", "filelink", "dangling", "file/sub"], ids=lambda r: f"D5-{r}")
def test_ensure_private_dir_non_directory_raises_without_chmod(home: Path, relative: str) -> None:
    """D5: 自身や祖先がディレクトリ以外なら FileExistsError を伝え、ファイル（symlink のリンク先）を chmod しない。"""
    with pytest.raises(FileExistsError):
        ensure_private_dir(home / relative)
    assert _mode(home / "file") == 0o644


def _stale_dir(tmp_path: Path) -> Path:
    """古い ``old.tmp``・新しい ``new.tmp``・対象外の ``keep.txt`` を置いたディレクトリを返す（期限は epoch 1000）。"""
    directory = tmp_path / "stale"
    directory.mkdir()
    for name, mtime in (("old.tmp", 500), ("new.tmp", 2000), ("keep.txt", 500)):
        (directory / name).write_text("x")
        os.utime(directory / name, (mtime, mtime))
    return directory


def _tmp_cutoff(name: str) -> float | None:
    """``.tmp`` だけを epoch 1000 を期限に回収対象にする。"""
    return 1000.0 if name.endswith(".tmp") else None


def test_unlink_stale_entries_ignores_unreadable_directory(tmp_path: Path) -> None:
    """E1: 走査できないディレクトリ（存在しない）では何もせず例外も出さない。"""
    unlink_stale_entries(tmp_path / "missing", _tmp_cutoff)


def test_unlink_stale_entries_removes_only_expired_targets(tmp_path: Path) -> None:
    """E2, E3, E4: 期限が None の名前は残し、期限より古いものだけを消し、期限以後のものは残す。"""
    directory = _stale_dir(tmp_path)

    unlink_stale_entries(directory, _tmp_cutoff)

    assert sorted(p.name for p in directory.iterdir()) == ["keep.txt", "new.tmp"]


def test_unlink_stale_entries_skips_entry_that_fails(tmp_path: Path) -> None:
    """E5: 1 件の stat/unlink が失敗しても、飛ばして残りを回収する。"""
    directory = _stale_dir(tmp_path)
    (directory / "older.tmp").write_text("x")
    os.utime(directory / "older.tmp", (100, 100))

    with _failing("unlink", lambda p: p.name == "old.tmp", PermissionError("busy")):
        unlink_stale_entries(directory, _tmp_cutoff)

    assert sorted(p.name for p in directory.iterdir()) == ["keep.txt", "new.tmp", "old.tmp"]


def test_actor_identity_is_uid_on_posix(monkeypatch: pytest.MonkeyPatch) -> None:
    """F1: os.getuid がある環境では uid を返し、利用者名は引かない（passwd に無い uid でも失敗しない）。"""
    monkeypatch.setattr(core_utils.os, "getuid", lambda: 4242, raising=False)
    monkeypatch.setattr(core_utils.getpass, "getuser", lambda: pytest.fail("getuser を呼んだ"))

    assert core_utils.actor_identity() == "uid=4242"


def test_actor_identity_uses_user_name_without_uid(monkeypatch: pytest.MonkeyPatch) -> None:
    """F2: os.getuid の無い環境（Windows）では利用者名を返す。"""
    monkeypatch.delattr(core_utils.os, "getuid", raising=False)
    monkeypatch.setattr(core_utils.getpass, "getuser", lambda: "someone")

    assert core_utils.actor_identity() == "someone"


def test_actor_identity_propagates_unresolvable_user(monkeypatch: pytest.MonkeyPatch) -> None:
    """F3: os.getuid が無く利用者名も引けなければ、例外をそのまま伝える（promote は DB を変える前に止まる）。"""
    monkeypatch.delattr(core_utils.os, "getuid", raising=False)
    monkeypatch.setattr(core_utils.getpass, "getuser", _raise(OSError("no user")))

    with pytest.raises(OSError, match="no user"):
        core_utils.actor_identity()


def test_get_datetime_string_format() -> None:
    """G1: YYYY-MM-DD HH:MM:SS 形式で返す。"""
    assert re.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$", get_datetime_string())


def test_log_writes_to_stderr(capsys: pytest.CaptureFixture[str]) -> None:
    """G2: stderr に 1 行書き込む。"""
    log("test message")
    assert capsys.readouterr().err == "test message\n"


def test_append_file_creates_private_parent_dirs_and_appends(home: Path) -> None:
    """G3: umask 022 でも ~/.claq と親ディレクトリを 0700 で作り、既存内容の後ろへ追記する。"""
    test_file = home / ".claq" / "session-data" / "append.txt"
    old_umask = os.umask(0o022)
    try:
        append_file(test_file, "first")
        append_file(test_file, "second")
    finally:
        os.umask(old_umask)

    assert test_file.read_text(encoding="utf-8") == "firstsecond"
    assert {name: _mode(home / name) for name in (".claq", ".claq/session-data")} == {
        ".claq": 0o700,
        ".claq/session-data": 0o700,
    }


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("\x1b[31mred text\x1b[0m", "red text"),
        ("\x1b[?25lcursor", "cursor"),
        ("\x1b]0;title\x07body", "body"),
        ("\x1b]8;;https://x\x1b\\link", "link"),
        ("\x1b(Bascii", "ascii"),
        ("\x1bMup", "up"),
        ("plain text", "plain text"),
    ],
    ids=["G4-csi-color", "G4-csi-private", "G4-osc-bel", "G4-osc-st", "G4-charset", "G4-single-esc", "G5-plain"],
)
def test_strip_ansi(value: str, expected: str) -> None:
    """G4, G5: CSI・OSC・文字セット選択・単独 ESC を除去し、通常テキストはそのまま返す。"""
    assert strip_ansi(value) == expected
