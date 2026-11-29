# デシジョンテーブル
#
# A. 関数: claq.lib.grok_plugin_root.is_grok_installed_plugin_root
# | ID | resolve 後のパス                          | 期待値         | 備考                                 |
# |----|-------------------------------------------|----------------|--------------------------------------|
# | A1 | .grok/installed-plugins/claq-*            | True           |                                      |
# | A2 | .grok を含まない（開発チェックアウト）    | False          | 開発ツリーはリンク先にしない         |
# | A3 | .grok の次が installed-plugins でない     | False          | ~/.grok/plugins/claq 自身            |
# | A4 | .grok の後に 2 段が無い                   | False          | grok_index + 2 >= len                |
# | A5 | installed-plugins の次が claq- で始まらない | False        |                                      |
# | A6 | resolve が OSError                        | 例外をそのまま | grok.sh が原因を表示する             |
#
# B. 関数: claq.lib.grok_plugin_root.find_latest_installed_claq
# | ID | 探索先     | 候補                                         | 期待値          | 備考                                 |
# |----|------------|----------------------------------------------|-----------------|--------------------------------------|
# | B1 | 無い       | -                                            | None            |                                      |
# | B2 | 読めない   | -                                            | OSError         |                                      |
# | B3 | ある       | launcher 無し・claq- 以外の名前・ファイルだけ | None           | 各条件が単独で除外する               |
# | B4 | ある       | launcher 付き claq-* が複数                  | mtime が最新のもの | 名前順・列挙順では決めない         |
# | B5 | ある       | 一部が列挙の後に消える                       | 残りの最新      | TOCTOU（FileNotFoundError を除外）   |
# | B6 | ある       | 全部が列挙の後に消える                       | None            | IndexError にしない                  |
#
# C. 関数: claq.lib.grok_plugin_root.ensure_grok_plugin_root_symlink（_resolve_symlink_target を含む）
# | ID | CLAUDE_PLUGIN_ROOT              | installed-plugins       | 期待値                      | 備考                                     |
# |----|---------------------------------|-------------------------|-----------------------------|------------------------------------------|
# | C1 | installed かつ launcher 付き    | 他により新しい候補      | 環境変数の root へリンク    | 実行中のホストの root を優先             |
# | C2 | 開発ツリー                      | 候補あり                | 最新の候補へリンク          | ADR plugin-root-resolution: 推測で開発ツリーを採らない |
# | C3 | installed だが launcher 無し    | 候補あり                | 最新の候補へリンク          |                                          |
# | C4 | 未設定                          | 候補あり                | 最新の候補へリンク          |                                          |
# | C5 | 未設定                          | 無い                    | None・リンクを作らない      |                                          |
# | C6 | 未設定                          | 唯一の候補が列挙後に消える | None                     |                                          |
#
# D. 関数: claq.lib.grok_plugin_root._ensure_symlink（_clear_existing・_is_link_to を含む）
# | ID | リンク位置の既存物            | 期待値                        | 備考                            |
# |----|-------------------------------|-------------------------------|---------------------------------|
# | D1 | 無い                          | 張る                          | unlink(missing_ok=True)         |
# | D2 | 同じ target への symlink      | そのまま target を返す        |                                 |
# | D3 | 別の場所への symlink          | 張り替える                    |                                 |
# | D4 | 空ディレクトリ                | rmdir して張る                |                                 |
# | D5 | 通常ファイル                  | unlink して張る               |                                 |
# | D6 | 空でないディレクトリ（launcher 付きツリー含む） | None・触らない |                          |
# | D7 | 解決できない symlink          | 張り替える                    | _is_link_to が OSError で False |
#
# E. 軸: ensure_grok_plugin_root_symlink の OSError の伝播
# | ID | 失敗する操作                         | 期待値         | 備考                    |
# |----|--------------------------------------|----------------|-------------------------|
# | E1 | 見つけた候補の resolve               | OSError        | grok.sh が原因を表示する |
# | E2 | symlink_to                           | OSError        |                         |
# | E3 | 既存ディレクトリの iterdir           | OSError        |                         |

"""claq.lib.grok_plugin_root のテスト。"""

from __future__ import annotations

import contextlib
import os
from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import pytest

from claq.lib import grok_plugin_root as mod

from ._support import _failing


@pytest.fixture
def link(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """``$HOME`` を ``tmp_path`` に差し替え、既定位置 ``~/.grok/plugins/claq`` に当たるリンクのパスを返す。"""
    monkeypatch.setenv("HOME", str(tmp_path))
    return tmp_path / ".grok" / "plugins" / "claq"


def _write(path: Path, text: str = "#\n") -> Path:
    """親ディレクトリごと ``path`` にテキストを書いて返す。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _installed_dir(home: Path) -> Path:
    """``home/.grok/installed-plugins`` を返す。"""
    return home / ".grok" / "installed-plugins"


def _make_installed_plugin(home: Path, name: str = "claq-abc123", mtime: float | None = None) -> Path:
    """``home/.grok/installed-plugins/<name>`` に launcher 付きツリーを作り、``mtime`` があれば設定する。"""
    root = _installed_dir(home) / name
    _write(root / "src" / "claq" / "launcher.py")
    if mtime is not None:
        os.utime(root, (mtime, mtime))
    return root


def _vanishes_after_listing(should_fail: Callable[[Path], bool], hits: list[Path]) -> contextlib.ExitStack:
    """一覧と ``is_dir`` は通り、``stat`` の時点で消えている候補を再現するパッチ（コンテキストマネージャ）。

    3.12/3.13 の ``Path.is_dir`` は ``Path.stat`` を通るので、``stat`` だけを失敗させると候補は ``is_dir``
    で落ち、``_mtime_or_none`` まで届かない。呼ばれた ``stat`` を ``hits`` に記録する。
    """
    real_is_dir, real_stat = Path.is_dir, Path.stat

    def fake_stat(self: Path, *args: object, **kwargs: object) -> object:
        """対象の self なら FileNotFoundError を送出し、それ以外は元の実装へ委ねる。"""
        if should_fail(self):
            hits.append(self)
            raise FileNotFoundError(2, "gone")
        return real_stat(self, *args, **kwargs)

    stack = contextlib.ExitStack()
    stack.enter_context(
        patch.object(Path, "is_dir", lambda self, *a, **k: True if should_fail(self) else real_is_dir(self, *a, **k))
    )
    stack.enter_context(patch.object(Path, "stat", fake_stat))
    return stack


@pytest.mark.parametrize(
    ("relative", "expected"),
    [
        (".grok/installed-plugins/claq-abc123", True),
        ("dev/claq-dev/plugins/claq", False),
        (".grok/plugins/claq", False),
        (".grok", False),
        (".grok/installed-plugins", False),
        (".grok/installed-plugins/other-abc123", False),
    ],
    ids=["A1-installed-claq-hash", "A2-dev-checkout", "A3-grok-plugins-link-path", "A4-grok-only",
         "A4-installed-plugins-only", "A5-other-plugin-name"],
)
def test_is_grok_installed_plugin_root(tmp_path: Path, relative: str, expected: bool) -> None:
    """A1, A2, A3, A4, A5: ``.grok/installed-plugins/claq-*`` 配下だけが installed と判定される。"""
    path = tmp_path / relative
    path.mkdir(parents=True)
    assert mod.is_grok_installed_plugin_root(path) is expected


def test_is_grok_installed_plugin_root_propagates_resolve_oserror(tmp_path: Path) -> None:
    """A6: resolve の失敗は False にせず、そのまま伝える（grok.sh が原因を表示する）。"""
    with patch.object(Path, "resolve", side_effect=OSError("loop")), pytest.raises(OSError, match="loop"):
        mod.is_grok_installed_plugin_root(tmp_path)


class TestFindLatestInstalledClaq:
    """find_latest_installed_claq のテスト。

    列挙と stat の間で候補が消える（Grok が同時に古い ``claq-<hash>`` を消す）と、stat を try の外で
    行う実装では FileNotFoundError が ensure_grok_plugin_root_symlink（「OSError は握りつぶす」）を
    貫通し、``scripts/grok.sh`` が traceback で異常終了する。
    """

    def test_missing_dir_returns_none(self, tmp_path: Path) -> None:
        """B1: 探索先が無ければ None。"""
        assert mod.find_latest_installed_claq(tmp_path / "nope") is None

    def test_iterdir_oserror_is_propagated(self, tmp_path: Path) -> None:
        """B2: 探索先を読めなければ、None にせずそのまま伝える。"""
        installed = tmp_path / "installed"
        installed.mkdir()

        with _failing("iterdir", lambda path: path == installed, OSError("denied")), pytest.raises(OSError):
            mod.find_latest_installed_claq(installed)

    def test_ignores_non_candidates(self, tmp_path: Path) -> None:
        """B3: launcher の無い claq-*・claq- 以外の名前のディレクトリ・ファイルは、それぞれ単独の条件で除外される。"""
        (tmp_path / "claq-empty").mkdir()
        _write(tmp_path / "other" / "src" / "claq" / "launcher.py")
        _write(tmp_path / "file.txt", "x")

        assert mod.find_latest_installed_claq(tmp_path) is None

    @pytest.mark.parametrize("newer_name", ["claq-a", "claq-b"], ids=["B4-a-newer", "B4-b-newer"])
    def test_returns_newest_with_launcher(self, tmp_path: Path, newer_name: str) -> None:
        """B4: mtime が最も新しい claq-* を返す（名前順・列挙順では決まらない）。

        どちらを新しくしても対応する側が返ることを表として固定する（片側だけだと「常に片方を返す」実装が素通りする）。
        """
        roots = {
            name: _make_installed_plugin(tmp_path, name, 2_000_000_000.0 if name == newer_name else 1_000_000_000.0)
            for name in ("claq-a", "claq-b")
        }

        assert mod.find_latest_installed_claq(_installed_dir(tmp_path)) == roots[newer_name]

    def test_vanished_candidate_is_excluded(self, tmp_path: Path) -> None:
        """B5: stat に失敗した候補は除外し、残りから最新を返す（消える側を新しくして、除外されなければ選ばれる状況にする）。"""
        survivor = _make_installed_plugin(tmp_path, "claq-survivor", 1_000)
        vanished = _make_installed_plugin(tmp_path, "claq-vanished", 2_000)

        hits: list[Path] = []
        with _vanishes_after_listing(lambda path: path == vanished, hits):
            assert mod.find_latest_installed_claq(_installed_dir(tmp_path)) == survivor
        assert hits

    def test_all_candidates_vanished_returns_none(self, tmp_path: Path) -> None:
        """B6: 全候補の stat が失敗しても None を返す（IndexError にしない）。"""
        only = _make_installed_plugin(tmp_path, "claq-only")

        hits: list[Path] = []
        with _vanishes_after_listing(lambda path: path == only, hits):
            assert mod.find_latest_installed_claq(_installed_dir(tmp_path)) is None
        assert hits


@pytest.mark.parametrize(
    ("env_root", "expected"),
    [("claq-env", "claq-env"), ("dev", "claq-newest"), ("claq-empty", "claq-newest"), (None, "claq-newest")],
    ids=["C1-env-installed", "C2-dev-tree-ignored", "C3-env-without-launcher", "C4-no-env"],
)
def test_symlink_target_resolution_order(
    tmp_path: Path, link: Path, monkeypatch: pytest.MonkeyPatch, env_root: str | None, expected: str
) -> None:
    """C1, C2, C3, C4: リンク先は CLAUDE_PLUGIN_ROOT → 最新インストールの順で、installed かつ launcher 付きだけを採る。

    最新の claq-newest を囮にして、環境変数の行が「最新を選んだだけ」で通らないようにする。
    """
    _make_installed_plugin(tmp_path, "claq-env", 1_000)
    _make_installed_plugin(tmp_path, "claq-newest", 3_000)
    (_installed_dir(tmp_path) / "claq-empty").mkdir()
    dev = _write(tmp_path / "dev" / "plugins" / "claq" / "src" / "claq" / "launcher.py").parents[2]

    def locate(name: str) -> Path:
        """行の名前を dev ツリーまたは installed-plugins 配下のパスへ変換する。"""
        return dev if name == "dev" else _installed_dir(tmp_path) / name

    if env_root is not None:
        monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", str(locate(env_root)))

    result = mod.ensure_grok_plugin_root_symlink()

    assert result == locate(expected).resolve()
    assert link.resolve() == result


def test_returns_none_without_installed(link: Path) -> None:
    """C5: installed-plugins が無ければ None で、リンクも作らない（開発ツリーへは落ちない）。"""
    assert mod.ensure_grok_plugin_root_symlink() is None
    assert not link.exists()


def test_vanished_candidate_returns_none(tmp_path: Path, link: Path) -> None:
    """C6: 列挙の後に唯一の候補が消えていたら None を返す（stat 競合を入口まで貫通させない）。"""
    target = _make_installed_plugin(tmp_path)
    hits: list[Path] = []

    with _vanishes_after_listing(lambda path: path == target, hits):
        assert mod.ensure_grok_plugin_root_symlink() is None
    assert hits


@pytest.mark.parametrize(
    ("prepare", "replaced"),
    [
        (None, True),
        (lambda link, target: link.symlink_to(target, target_is_directory=True), True),
        (lambda link, target: link.symlink_to(target.parent, target_is_directory=True), True),
        (lambda link, _target: link.mkdir(), True),
        (lambda link, _target: _write(link, "not a dir"), True),
        (lambda link, _target: _write(link / "readme", "x"), False),
        (lambda link, _target: _write(link / "src" / "claq" / "launcher.py"), False),
    ],
    ids=["D1-absent", "D2-already-linked", "D3-wrong-symlink", "D4-empty-dir", "D5-regular-file", "D6-nonempty-dir", "D6-launcher-tree"],
)
def test_existing_link_state(
    tmp_path: Path, link: Path, prepare: Callable[[Path, Path], object] | None, replaced: bool
) -> None:
    """D1, D2, D3, D4, D5, D6: リンク位置の既存物ごとに、張る・張り替える・触らないが決まる（空でない実体ディレクトリは触らない）。"""
    target = _make_installed_plugin(tmp_path)
    if prepare is not None:
        link.parent.mkdir(parents=True)
        prepare(link, target)

    result = mod.ensure_grok_plugin_root_symlink()

    if replaced:
        assert result == target.resolve()
        assert link.is_symlink()
        assert link.resolve() == target.resolve()
    else:
        assert result is None
        assert link.is_dir()
        assert not link.is_symlink()


def test_unresolvable_existing_symlink_is_replaced(tmp_path: Path, link: Path) -> None:
    """D7: 解決できない既存の symlink（リンク先が無い・ループ）は張り替える。"""
    target = _make_installed_plugin(tmp_path)
    link.parent.mkdir(parents=True)
    link.symlink_to(link.parent / "missing")

    with _failing("resolve", lambda path: path == link, OSError()):
        result = mod.ensure_grok_plugin_root_symlink()

    assert result == target.resolve()
    assert link.is_symlink()
    assert link.resolve() == target.resolve()


@pytest.mark.parametrize(
    ("prepare", "method", "should_fail"),
    [
        (None, "resolve", lambda path, _link: path.name.startswith("claq-")),
        (None, "symlink_to", lambda _path, _link: True),
        (lambda link: link.mkdir(), "iterdir", lambda path, link: path == link),
    ],
    ids=["E1-found-resolve-fails", "E2-symlink-to-fails", "E3-dir-iterdir-fails"],
)
def test_os_errors_are_propagated(
    tmp_path: Path,
    link: Path,
    prepare: Callable[[Path], object] | None,
    method: str,
    should_fail: Callable[[Path, Path], bool],
) -> None:
    """E1, E2, E3: 解決・リンク作成の OSError は None にせず、そのまま伝える（grok.sh が原因を表示する）。"""
    _make_installed_plugin(tmp_path)
    if prepare is not None:
        link.parent.mkdir(parents=True)
        prepare(link)

    with _failing(method, lambda path: should_fail(path, link), OSError("injected")), pytest.raises(OSError):
        mod.ensure_grok_plugin_root_symlink()
