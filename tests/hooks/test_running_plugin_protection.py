# デシジョンテーブル
#
# A. 関数: claq.hooks.config_protection.running_plugin_guarded_dir（Write / Edit は配下だけ、Bash は自身・祖先も）
# | ID | 書込み先の実体                                         | 経路           | 期待値                    | 備考                                  |
# |----|--------------------------------------------------------|----------------|---------------------------|---------------------------------------|
# | A1 | `runtime/` / `src/claq/` の配下                        | Write・Edit・Bash | deny（表示名）         | 全保護フックの起動元                  |
# | A2 | 配下を大小違いの綴りで書く                             | Write          | deny                      | APFS / NTFS は同じ場所                |
# | A3 | 配下を指す symlink                                     | Write          | deny                      | 実体パスで照合                        |
# | A4 | 保護ディレクトリ自身・祖先                             | Bash           | deny（表示名）            | 削除・退避                            |
# | A5 | `_RUNNING_PLUGIN_GUARDED_DIRS` の全要素 / 同名の別の場所 | Write・Bash  | deny / allow              | 層1                                   |
# | A6 | 似た名前・root の外・保護外のディレクトリ              | Write・Bash    | allow                     |                                       |
# | A7 | 実体を解決できない                                     | Write          | 位置照合をしない          | 名前の判定に任せる                    |
#
# B. 関数: claq.hooks.config_protection.running_plugin_root_is_guarded
# | ID | 作業中リポジトリの toplevel                | ランタイムの追跡 | 期待値（保護するか） | 備考                                      |
# |----|--------------------------------------------|------------------|----------------------|-------------------------------------------|
# | B1 | 決まらない                                 | -                | True                 |                                           |
# | B2 | plugin root を含まない                     | -                | True                 | 追跡判定へ進まない                        |
# | B3 | plugin root を含む（綴りの大小違いを含む） | 追跡あり         | False                | 開発用 checkout                           |
# | B4 | plugin root を含む                         | 追跡外           | True                 | ホームを git で管理している場合           |
# | B5 | 書込み先が保護ディレクトリに当たらない・複数当たる | -        | git を起動しない・1 回だけ | 位置一致の後で、scan ごとに 1 回     |
#
# C. 関数: claq.hooks.config_protection._plugin_runtime_is_tracked
# | ID | git の結果                         | 期待値 | 備考               |
# |----|------------------------------------|--------|--------------------|
# | C1 | 入口が index に載っている          | True   |                    |
# | C2 | 載っていない                       | False  |                    |
# | C3 | 起動できない・時間切れ             | False  | 保護を外さない     |
#
# D. 関数: claq.hooks.host_guard_targets.find_host_guard_match（起動ファイル名）
# | ID | コマンド                              | 期待値     | 備考                         |
# |----|---------------------------------------|------------|------------------------------|
# | D1 | cd 系あり / なしで起動ファイル名へ書く | `runtime/` / None | cd では解決基準がずれる |
#
# E. 関数: claq.hooks.bash_config_protection.main（実行中のプラグイン）
# | ID | コマンド                         | 期待値                     | 備考 |
# |----|----------------------------------|----------------------------|------|
# | E1 | `runtime/` 配下への書込み        | exit 2・保護理由の文言     |      |

"""実行中の plugin root の `runtime/` と `src/claq/` を、Edit/Write と Bash の両方で守る検査。

全保護フックはこのコードから起動するので、書き換えれば次のツール呼び出しから全部が外れる。ただし
plugin root が作業中リポジトリ（git の toplevel）の内側にある開発用 checkout は対象外にする。

スイート自体は開発用 checkout の中で走るため、各テストは `config_protection.get_plugin_root` を tmp_path の
外に作ったキャッシュ風の root へ、`config_protection.resolve_repo_root` を「toplevel が決まらない」へ差し替える。
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from claq.hooks import bash_config_protection, config_protection

from ._support import _EXPECTED_VOCABULARIES, _bash, _edit, _run, _write
from ._support import _repo_scope as _repo_scope

find_protected_write = bash_config_protection.find_protected_write


def _p(row: str, label: str, *values: Any) -> Any:
    """表の行 ID とラベルを id に持つ parametrize の 1 ケースを作る。"""
    return pytest.param(*values, id=f"{row}-{label}")


@pytest.fixture(autouse=True)
def _running_root(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    """実行中の plugin root を、cwd（tmp_path）の外にあるキャッシュ風のディレクトリへ差し替える。

    Args:
        tmp_path_factory: pytest の一時ディレクトリ生成フィクスチャ。
        monkeypatch: pytest の monkeypatch フィクスチャ。

    Returns:
        差し替えた plugin root（実体パス）。
    """
    root = tmp_path_factory.mktemp("cache").resolve() / "m" / "claq" / "0"
    (root / "runtime").mkdir(parents=True)
    (root / "runtime" / "claq-hook").write_text("#!/bin/sh\n", encoding="utf-8")
    (root / "runtime" / "claq-hook.cmd").write_text("@echo off\n", encoding="utf-8")
    (root / "src" / "claq" / "hooks").mkdir(parents=True)
    (root / "src" / "claq" / "launcher.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(config_protection, "get_plugin_root", lambda: root)
    monkeypatch.setattr(config_protection, "resolve_repo_root", lambda: None)
    return root


@pytest.mark.parametrize(
    "relative", ["runtime/claq-hook", "runtime/claq-hook.cmd", "src/claq/launcher.py", "src/claq/hooks/x.py"]
)
def test_write_and_edit_into_running_plugin_are_denied(
    relative: str, _running_root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A1: 実行中の plugin root の `runtime/` と `src/claq/` 配下への Write と Edit を、保護理由の文言で deny する。"""
    target = str(_running_root / relative)

    codes = (
        _run("config_protection", _write(target), monkeypatch),
        _run("config_protection", _edit(target, "a", "b"), monkeypatch),
    )

    assert (codes, capsys.readouterr().err.count("running claq plugin")) == ((2, 2), 2)


@pytest.mark.parametrize(
    ("template", "expected"),
    [
        _p("A1", "redirect", "printf x > {root}/runtime/claq-hook", "runtime/"),
        _p("A1", "sed-i", "sed -i s/a/b/ {root}/src/claq/launcher.py", "src/claq/"),
        _p("A1", "cp", "cp evil {root}/runtime/claq-hook", "runtime/"),
        _p("A1", "chmod", "chmod -x {root}/runtime/claq-hook", "runtime/"),
        _p("A4", "rm-ancestor", "rm -rf {root}/src", "src/claq/"),
        _p("A4", "rm-itself", "rm -rf {root}/src/claq", "src/claq/"),
        _p("A4", "mv-itself", "mv {root}/runtime x", "runtime/"),
    ],
)
def test_bash_write_into_running_plugin_is_denied(template: str, expected: str, _running_root: Path) -> None:
    """A1, A4: Bash の書込み・削除・退避が保護ディレクトリの配下・自身・祖先に当たれば、その表示名で塞ぐ。"""
    assert find_protected_write(template.format(root=_running_root)) == expected


@pytest.mark.parametrize("relative", ["RUNTIME/claq-hook", "Src/Claq/x.py"])
def test_case_variant_of_running_plugin_path_is_denied(
    relative: str, _running_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A2: APFS / NTFS で同じ場所を指す大小違いの綴りも deny する。"""
    assert _run("config_protection", _write(str(_running_root / relative)), monkeypatch) == 2


def test_symlink_into_running_runtime_is_denied(_running_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A3: symlink 経由で実行中のランタイムへ書く Write も、実体パスで deny する。"""
    alias = tmp_path / "alias"
    alias.symlink_to(_running_root / "runtime" / "claq-hook")

    assert _run("config_protection", _write(str(alias)), monkeypatch) == 2


@pytest.mark.parametrize("item", sorted(_EXPECTED_VOCABULARIES["config_protection._RUNNING_PLUGIN_GUARDED_DIRS"], key=repr))
def test_every_running_plugin_guarded_dir_is_denied_on_write_and_bash(
    item: tuple[str, ...], _running_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A5: `_RUNNING_PLUGIN_GUARDED_DIRS` の全要素が Write と Bash で deny を生み、同じ名前の別の場所は通す（層1）。"""
    inside = _running_root.joinpath(*item, "x")
    elsewhere = _running_root.joinpath("docs", *item, "x")

    verdicts = (
        _run("config_protection", _write(str(inside)), monkeypatch),
        find_protected_write(f"printf x > {inside}") is not None,
        find_protected_write(f"rm -rf {_running_root / item[0]}") is not None,
        _run("config_protection", _write(str(elsewhere)), monkeypatch),
        find_protected_write(f"printf x > {elsewhere}") is not None,
    )

    assert verdicts == (2, True, True, 0, False)


def test_lookalikes_are_allowed(_running_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A6: 保護ディレクトリに似ているが当たらない書込み先は通す。"""
    writes = tuple(
        _run("config_protection", _write(str(path)), monkeypatch)
        for path in (
            _running_root / "runtimes" / "x",
            _running_root / "src" / "claqx" / "x.py",
            _running_root / "docs" / "x.md",
            tmp_path / "runtime" / "claq-hook",
        )
    )
    commands = tuple(
        find_protected_write(command)
        for command in ("printf x > runtime/claq-hook", "cd sub && printf x > runtime.txt", f"rm -rf {_running_root}/docs")
    )

    assert (writes, commands) == ((0, 0, 0, 0), (None, None, None))


def test_unresolvable_path_skips_running_plugin_check(monkeypatch: pytest.MonkeyPatch) -> None:
    """A7: 実体パスを解決できない file_path は位置照合をせず（git も起動せず）、他の判定に任せる。"""

    def _forbidden() -> None:
        """位置照合に進んだら失敗させる。"""
        pytest.fail("git must not be consulted")

    monkeypatch.setattr(config_protection, "resolve_repo_root", _forbidden)

    assert _run("config_protection", _write("a\x00b"), monkeypatch) == 0


@pytest.mark.parametrize(
    ("toplevel", "tracked", "expected"),
    [
        _p("B1", "no-toplevel", None, None, (2, 2, "runtime/", "runtime/")),
        # 作業中リポジトリが plugin root を含まなければ、追跡判定へ進まず保護は外れない。
        _p("B2", "unrelated-working-repo", "unrelated", None, (2, 2, "runtime/", "runtime/")),
        _p("B3", "dev-checkout-inside-working-repo", "parent", True, (0, 0, None, None)),
        _p("B3", "dev-checkout-match-ignores-case", "parent-upper", True, (0, 0, None, None)),
        _p("B4", "untracked-plugin-inside-working-repo", "parent", False, (2, 2, "runtime/", "runtime/")),
    ],
)
def test_dev_checkout_exclusion(
    toplevel: str | None,
    tracked: bool | None,
    expected: tuple[Any, ...],
    _running_root: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """B1, B2, B3, B4: toplevel と追跡状態ごとの、runtime / src への Write と直接・cd 経由の Bash 書込みの判定。"""
    repo = {
        None: None,
        "parent": _running_root.parents[1],
        "parent-upper": Path(str(_running_root.parents[1]).upper()),
        "unrelated": tmp_path,
    }[toplevel]
    monkeypatch.setattr(config_protection, "resolve_repo_root", lambda: repo)
    if tracked is not None:
        monkeypatch.setattr(config_protection, "_plugin_runtime_is_tracked", lambda _repo, _root: tracked)

    verdicts = (
        _run("config_protection", _write(str(_running_root / "runtime" / "claq-hook")), monkeypatch),
        _run("config_protection", _write(str(_running_root / "src" / "claq" / "launcher.py")), monkeypatch),
        find_protected_write(f"printf x > {_running_root}/runtime/claq-hook"),
        find_protected_write(f"cd {_running_root}/runtime && printf x > claq-hook"),
    )

    assert verdicts == expected


def test_git_is_consulted_only_after_a_positional_hit(_running_root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """B5: git（toplevel の解決）は、書込み先が保護ディレクトリに当たったときだけ起動する。"""
    calls: list[None] = []
    monkeypatch.setattr(config_protection, "resolve_repo_root", lambda: calls.append(None))

    _run("config_protection", _write("notes.txt"), monkeypatch)
    find_protected_write("printf x > notes.txt")
    find_protected_write("cd sub && printf x > notes.txt")
    before_hit = len(calls)
    _run("config_protection", _write(str(_running_root / "runtime" / "claq-hook")), monkeypatch)

    assert (before_hit, len(calls) > 0) == (0, True)


def test_git_index_is_consulted_once_per_bash_scan(_running_root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """B5: 保護ディレクトリに当たる書込み先が複数あっても、1 回の Bash 判定で追跡判定（git）は 1 回だけ起動する。"""
    calls: list[None] = []

    def _record(_repo: Path, _root: Path) -> bool:
        """呼び出しを記録し、開発用 checkout として保護を外す。"""
        calls.append(None)
        return True

    monkeypatch.setattr(config_protection, "resolve_repo_root", lambda: _running_root.parents[1])
    monkeypatch.setattr(config_protection, "_plugin_runtime_is_tracked", _record)
    targets = " ".join(f"{_running_root}/src/claq/hooks/f{i}.py" for i in range(5))

    assert _run("bash_config_protection", _bash(f"rm -f {targets}"), monkeypatch) == 0
    assert len(calls) == 1


@pytest.mark.parametrize(("tracked", "expected"), [_p("C1", "tracked", True, True), _p("C2", "untracked", False, False)])
def test_plugin_runtime_is_tracked_asks_git_index(_running_root: Path, tracked: bool, expected: bool) -> None:
    """C1, C2: ランタイム入口が index に載っているかを実際の git で判定する。"""
    repo = _running_root.parents[1]
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    if tracked:
        subprocess.run(["git", "-C", str(repo), "add", "--", str(_running_root / "runtime" / "claq-hook")], check=True)

    assert config_protection._plugin_runtime_is_tracked(repo, _running_root) is expected


@pytest.mark.parametrize(
    "error",
    [
        _p("C3", "no-git", FileNotFoundError("git")),
        _p("C3", "not-executable", PermissionError("git")),
        _p("C3", "timeout", subprocess.TimeoutExpired("git", 5)),
    ],
)
def test_plugin_runtime_is_tracked_is_false_when_git_fails(
    _running_root: Path, error: Exception, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C3: git を起動できない・時間切れなら追跡外として扱い、保護を外さない。"""

    def _raise(*_args: object, **_kwargs: object) -> None:
        """git の起動失敗を模す。"""
        raise error

    monkeypatch.setattr(subprocess, "run", _raise)

    assert config_protection._plugin_runtime_is_tracked(_running_root.parents[1], _running_root) is False


@pytest.mark.parametrize("item", sorted(_EXPECTED_VOCABULARIES["host_guard_targets._RUNTIME_ENTRYPOINT_NAMES"]))
def test_every_runtime_entrypoint_name_is_denied_after_cd(item: str, _running_root: Path) -> None:
    """D1: cd を含むコマンドでは起動ファイル名の書込み先を塞ぎ、cd が無ければ通す（層1）。"""
    verdicts = (
        find_protected_write(f"cd {_running_root}/runtime && printf x > {item}"),
        find_protected_write(f"printf x > {item}"),
    )

    assert verdicts == ("runtime/", None)


def test_bash_write_into_running_plugin_is_blocked_with_message(
    _running_root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """E1: Bash 経路も main() で exit 2 になり、実行中のプラグインを守る理由を出す。"""
    code = _run("bash_config_protection", _bash(f"printf x > {_running_root}/runtime/claq-hook"), monkeypatch)

    assert (code, "running claq plugin" in capsys.readouterr().err) == (2, True)
