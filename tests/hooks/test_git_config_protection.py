# デシジョンテーブル
#
# A. 軸: config_protection が判定する git config（`.git/config`）への Edit / Write / MultiEdit の全文
# | ID  | ツール    | ディスク上の状態                    | 編集                                                    | 期待 exit | 備考                                       |
# |-----|-----------|-------------------------------------|---------------------------------------------------------|-----------|--------------------------------------------|
# | A1  | Edit      | 内容あり                            | 危険 key の追加・値の変更・見出しの改名・上書きの削除   | 2         | 置換後の全文で判定（単独の CR は変換しない） |
# | A2  | Edit      | 内容あり                            | remote / branch / user などの通常編集・危険 key の削除  | 0         | 置換は既定で最初の 1 か所                  |
# | A3  | Edit      | 内容あり                            | old_string が見つからない・空                           | 2         | 実ツールとの食い違いを排除できない         |
# | A4  | Edit      | 無い・空・ディレクトリ              | new_string が全文                                       | 全文で判定 |                                           |
# | A5  | Write     | 任意                                | 危険エントリを保った全文                                | 0         |                                            |
# | A6  | Write / Edit | 任意                             | 解析できない全文                                        | 2         |                                            |
# | A7  | Write     | 解析できない                        | 危険 key の無い全文                                     | 0         | 置換前は危険エントリ無しとみなす           |
# | A8  | Write     | パスを解決できない                  | new_string を全文として判定                             | 全文で判定 |                                           |
# | A9  | Write / パッチ | -                              | 内容が取れない・パッチ本文                              | 2         | 全文を作れない                             |
# | A10 | 任意      | 任意                                | 置換前・置換後が走査上限を超える                        | 2         | 文字列を作る前に止める                     |
# | A11 | MultiEdit | 内容あり                            | 編集を順に当てた全文（編集ごとの replace_all）          | 全文で判定 |                                           |
# | A12 | MultiEdit | 内容あり                            | 適用できない編集を 1 件でも含む                         | 2         |                                            |
# | A13 | MultiEdit | 無い                                | 全編集の new_string の連結                              | 全文で判定 |                                           |
# | A14 | MultiEdit | 内容あり                            | 編集 64 件 / 65 件                                      | 0 / 2     | 境界値                                     |
# | A15 | MultiEdit | -                                   | 編集列を読めない                                        | 2         | fail-closed                                |
#
# B. 軸: Write の本文に現れる危険 key の書式
# | ID | 本文                                                         | 期待 exit | 備考                                  |
# |----|--------------------------------------------------------------|-----------|---------------------------------------|
# | B1 | 危険 key（大小・見出しと同じ行・値なし・引用・継続行）       | 2         | 無害に見える alias も alias の定義    |
# | B2 | コメント・値の中・別名の見出しの語・通常の記述               | 0         |                                       |
# | B3 | 危険 key の前置の全要素                                      | 2         | 集合は git_config_text と 1 本        |
#
# C. 軸: config_protection の deny 理由
# | ID | 原因               | 期待する文言                  | 備考 |
# |----|--------------------|-------------------------------|------|
# | C1 | 危険 key           | 対象パスと hooksPath          |      |
# | C2 | 解析できない全文   | could not be verified         |      |
#
# D. 軸: config_protection が保護する git config のパス
# | ID | パス                                                         | 期待                                | 備考                       |
# |----|--------------------------------------------------------------|-------------------------------------|----------------------------|
# | D1 | リポジトリ内の config / config.worktree / worktree ごと（大小無視） | 危険な Write は 2・通常は 0     |                            |
# | D2 | git config ではないパス                                      | 0                                   | 階層の深さ違いを含む       |
# | D3 | ホーム側（`~`・絶対パス・XDG 未設定の既定位置）              | 危険な Write は 2・user は 0        |                            |
# | D4 | `~/.gitconfig` への Edit                                     | user の追加は 0・alias の追加は 2   |                            |
# | D5 | `XDG_CONFIG_HOME` 設定あり                                   | その下の git/config が 2            |                            |
# | D6 | symlink の `~/.gitconfig` と実体                             | どちらも 2                          |                            |
# | D7 | 表示名の集合                                                 | 全候補を含む                        |                            |
#
# E. 軸: bash_config_protection の Bash 書込み
# | ID | コマンド                                                        | 期待（表示名）                 | 備考                                   |
# |----|-----------------------------------------------------------------|--------------------------------|----------------------------------------|
# | E1 | 書込み先位置の `.git/config`（リダイレクト・tee・sed -i・rm・cp・chmod） | `.git/config`         | 内容を解釈しない                       |
# | E2 | config.worktree・worktree ごとの config                          | それぞれの表示名               |                                        |
# | E3 | ホーム側（`~`・`$HOME`・`${HOME}`・絶対パス・XDG 既定位置）      | `~/.gitconfig` ほか            | ADR: 先頭の `$HOME` だけ展開する       |
# | E4 | `cd` の後の相対パス                                             | basename が `.gitconfig` なら deny | ADR: cd を含むと repo スコープを信用しない |
# | E5 | `$XDG_CONFIG_HOME`（未設定 / 設定済み）                          | None / XDG の表示名            | 設定済みのときだけ展開する             |
# | E6 | 読み取り・`git config` 経由・別名・引用文                       | None                           |                                        |
# | E7 | repo root が無い・`cd` を挟む `~/.gitconfig`                    | `~/.gitconfig`                 | リポジトリ外の固定位置                 |
# | E8 | symlink の実体への書込み                                        | `~/.gitconfig`                 |                                        |
# | E9 | main 経路                                                       | exit 2・git config 向けの文言  |                                        |
#
# F. 軸: block_no_verify の `git config` 経由の書換え
# | ID | コマンド                         | 期待  | 備考 |
# |----|----------------------------------|-------|------|
# | F1 | `git config core.hooksPath` / 通常の key | True / False |  |

"""git config 経由のフック迂回（hooksPath・include・alias）に対する保護のテスト。

Edit/Write は置換後の全文を解析し、フック実行を左右する key が置換前に無かった・値が変わった
ときだけ deny する。remote / branch / user の通常編集は通す。Bash からの書込みは内容を解釈せず
deny する。key 集合は `block_no_verify` が `git config` 経由で塞ぐものと同じ。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from claq.hooks import (
    bash_config_protection,
    block_no_verify,
    config_protection,
    edit_text,
    git_config_text,
)

from ._support import _bash
from ._support import _run as _run_hook

_REMOTE_SECTION = '[remote "origin"]\n\turl = git@example.com:o/r.git\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n'
_HOOKS_PATH_SECTION = "[core]\n\thooksPath = /dev/null\n"
_ALIAS_CONFIG = "[core]\n\tbare = false\n[alias]\n\tci = commit\n" + _REMOTE_SECTION
_TWO_ALIASES = "[alias]\n\ta = x\n\tb = x\n"
_USER = "[user]\n\tname = x\n"
# 走査上限（edit_text.FULL_TEXT_MAX_BYTES）を超える長さの本文。
_OVER_CAP = "# pad\n" * (edit_text.FULL_TEXT_MAX_BYTES // 6 + 10)


@pytest.fixture(autouse=True)
def _isolated_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """cwd・ホーム・XDG を tmp_path 配下へ固定し、ホームのパスを返す。"""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAQ_HOME", str(home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    return home


def _run(monkeypatch: pytest.MonkeyPatch, payload: dict) -> int:
    """config_protection.main() を実行し終了コードを返す。"""
    return _run_hook("config_protection", payload, monkeypatch)


def _edit(old_string: str, new_string: str, *, file_path: str = ".git/config", replace_all: bool = False) -> dict:
    """Edit ツールの payload を作る。"""
    tool_input = {"file_path": file_path, "old_string": old_string, "new_string": new_string}
    if replace_all:
        tool_input["replace_all"] = True
    return {"tool_name": "Edit", "tool_input": tool_input}


def _write(content: str, *, file_path: str = ".git/config") -> dict:
    """Write ツールの payload を作る。"""
    return {"tool_name": "Write", "tool_input": {"file_path": file_path, "content": content}}


def _multi_edit(edits: object) -> dict:
    """`.git/config` への MultiEdit の payload を作る。"""
    return {"tool_name": "MultiEdit", "tool_input": {"file_path": ".git/config", "edits": edits}}


def _put(path: str | Path, text: str) -> Path:
    """親ディレクトリごと作ってファイルを置く。"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target


# (ディスク上の `.git/config` の現在の内容, payload, 期待 exit code)。
# 内容が None の行はファイルを置かない。bytes の行は改行を変換せずにそのまま置く。
_FILE_CASES = [
    # --- Edit はディスク上の全文へ置換を当てて判定する ---
    pytest.param(
        _ALIAS_CONFIG,
        _edit("\tci = commit\n", "\tci = commit\n\tpush = push --no-verify\n"),
        2,
        id="A1-fragment-into-existing-alias-section",
    ),
    pytest.param(
        _ALIAS_CONFIG, _edit(_REMOTE_SECTION, _REMOTE_SECTION + '[remote "up"]\n\turl = u\n'), 0, id="A2-edit-adding-remote"
    ),
    pytest.param(
        _ALIAS_CONFIG, _edit("git@example.com:o/r.git", "git@example.com:o/new.git"), 0, id="A2-edit-changing-remote-url"
    ),
    pytest.param(
        _ALIAS_CONFIG,
        _edit("\tbare = false\n", "\tbare = false\n" + '[branch "main"]\n\tremote = origin\n\tmerge = refs/heads/main\n'),
        0,
        id="A2-edit-adding-branch",
    ),
    pytest.param(_ALIAS_CONFIG, _edit("ci = commit\n", "ci = commit --no-verify\n"), 2, id="A1-edit-changing-alias-value"),
    pytest.param(
        _ALIAS_CONFIG,
        _edit("\tbare = false\n", "\tbare = false\n\thooksPath = /dev/null\n"),
        2,
        id="A1-edit-adding-hooks-path-into-existing-core",
    ),
    # 見出しだけを `[alias]` に直して既存 key を alias 扱いにする。
    pytest.param("[aliases]\n\tci = commit --no-verify\n", _edit("[aliases]", "[alias]"), 2, id="A1-header-rename-into-alias"),
    pytest.param(_USER, _edit("[user]", "[aliases]\n\tx = y\n[user]"), 0, id="A2-aliases-heading"),
    pytest.param(
        '[submodule "lib"]\n\turl = u\n',
        _edit("url = u\n", "url = u\n\tpath = vendor/lib\n"),
        0,
        id="A2-path-key-in-non-include-section",
    ),
    # 後ろの上書きだけを消して危険な値を実効にする。
    pytest.param(
        "[alias]\n\tci = commit --no-verify\n\tci = commit\n", _edit("\tci = commit\n", ""), 2, id="A1-removing-shadowing-alias"
    ),
    pytest.param(_ALIAS_CONFIG, _edit("[alias]\n\tci = commit\n", ""), 0, id="A2-removing-alias"),
    pytest.param(
        _TWO_ALIASES, _edit("= x", "= x --no-verify", replace_all=True), 2, id="A1-replace-all-applies-every-occurrence"
    ),
    pytest.param(_TWO_ALIASES, _edit("a = x", "a = x --no-verify"), 2, id="A1-single-alias-value-changed"),
    pytest.param(
        _USER + '[remote "o"]\n\turl = x\n', _edit("= x", "= y"), 0, id="A2-multiple-occurrences-replace-first-only"
    ),
    # 内容のあるファイルで置換対象が見つからない・空の old_string は、実ツールとの食い違いを排除できないため deny。
    pytest.param(_ALIAS_CONFIG, _edit("no such text", _REMOTE_SECTION), 2, id="A3-old-string-not-found-in-existing-file"),
    pytest.param(_ALIAS_CONFIG, _edit("", _REMOTE_SECTION), 2, id="A3-empty-old-string-on-existing-file"),
    # 単独の CR を改行に変換せずに読む。変換すると、コメントの一部だった行を危険 key の既存行と誤認する。
    pytest.param(b"[user]\n# x\r[core] hooksPath = /e\n", _edit("# x", ""), 2, id="A1-lone-carriage-return-not-converted"),
    pytest.param(
        b"[alias]\r\n\tci = commit\r\n[user]\r\n\tname = x\r\n", _edit("name = x", "name = y"), 0, id="A2-crlf-unrelated-edit"
    ),
    # ファイルが無い・空なら new_string が全文になる。
    pytest.param("", _edit("", _REMOTE_SECTION), 0, id="A4-empty-file-uses-new-string"),
    pytest.param(None, _edit("", _REMOTE_SECTION), 0, id="A4-missing-file-uses-new-string"),
    pytest.param(None, _edit("x", _HOOKS_PATH_SECTION), 2, id="A4-missing-file-new-string-sensitive"),
    # --- Write ---
    pytest.param(
        _ALIAS_CONFIG, _write(_ALIAS_CONFIG + '[branch "m"]\n\tremote = o\n'), 0, id="A5-rewriting-identical-alias"
    ),
    # 解析できない全文は deny する。
    pytest.param(None, _write("[user\n"), 2, id="A6-unparsable-write"),
    pytest.param(None, _edit("", "\thooksPath = /dev/null"), 2, id="A6-unparsable-edit-result"),
    # 解決できないパス（NUL 混入）でも、new_string を全文として判定する。
    pytest.param(None, _write(_HOOKS_PATH_SECTION, file_path="\x00/.git/config"), 2, id="A8-unresolvable-target-sensitive"),
    pytest.param(None, _write(_USER, file_path="\x00/.git/config"), 0, id="A8-unresolvable-target-ordinary"),
    # 置換前が解析できなくても、置換後が解析できて危険 key が無ければ通す。
    pytest.param("garbage\n", _write(_USER), 0, id="A7-unparsable-existing-file-ordinary-write"),
    # 内容が取れない書込みは他の条件付き保護対象と同じく fail-closed にする。
    pytest.param(None, {"tool_name": "Write", "tool_input": {"file_path": ".git/config"}}, 2, id="A9-unverifiable-content"),
    # パッチ本文からは全文を作れないため deny する。
    pytest.param(
        None,
        {"tool_name": "apply_patch", "tool_input": {"input": "*** Update File: .git/config\n+[user]\n"}},
        2,
        id="A9-apply-patch",
    ),
    # 走査上限を超える全文は走査せず deny する。置換前が超える場合も、上限より後ろへの追記を見逃さない。
    pytest.param(None, _write(_OVER_CAP), 2, id="A10-over-cap-result"),
    pytest.param(_OVER_CAP + _USER, _edit("name = x", "name = y"), 2, id="A10-over-cap-existing-file"),
    # --- MultiEdit は編集を順に当てた全文で判定する ---
    pytest.param(
        _USER,
        _multi_edit([
            {"old_string": "[user]", "new_string": "[alias]"},
            {"old_string": "name = x", "new_string": "name = commit --no-verify"},
        ]),
        2,
        id="A11-multiedit-sequential-edits-compose",
    ),
    pytest.param(
        _ALIAS_CONFIG,
        _multi_edit([
            {"old_string": "bare = false", "new_string": "bare = true"},
            {"old_string": "r.git", "new_string": "r2.git"},
        ]),
        0,
        id="A11-multiedit-ordinary-edits",
    ),
    pytest.param(
        _TWO_ALIASES,
        _multi_edit([{"old_string": "= x", "new_string": "= y", "replace_all": True}]),
        2,
        id="A11-multiedit-replace-all-per-edit",
    ),
    # 内容のあるファイルで適用できない編集が 1 件でもあれば deny する。
    pytest.param(
        _ALIAS_CONFIG,
        _multi_edit([
            {"old_string": "bare = false", "new_string": "bare = true"},
            {"old_string": "missing", "new_string": _USER},
        ]),
        2,
        id="A12-multiedit-unapplicable-edit-on-existing-file",
    ),
    # ファイルが無いときは全編集の new_string を連結した全文で判定する。
    pytest.param(
        None,
        _multi_edit([{"old_string": "", "new_string": "[user]\n"}, {"old_string": "x", "new_string": "\tname = x\n"}]),
        0,
        id="A13-multiedit-missing-file-ordinary-fragments",
    ),
    pytest.param(
        None,
        _multi_edit([{"old_string": "", "new_string": "[user]\n"}, {"old_string": "x", "new_string": _HOOKS_PATH_SECTION}]),
        2,
        id="A13-multiedit-missing-file-sensitive-fragments",
    ),
    # 置換で全文を上限超へ膨らませる編集は、文字列を作る前に deny する。
    pytest.param(
        " " * 100_000,
        _multi_edit([{"old_string": " ", "new_string": " " * 2_000, "replace_all": True}]),
        2,
        id="A10-multiedit-expanding-edits-stopped-before-allocation",
    ),
    # 編集件数の上限は 64 件。
    pytest.param(_USER, _multi_edit([{"old_string": "x", "new_string": "x"}] * 65), 2, id="A14-multiedit-65-edits"),
    pytest.param(_USER, _multi_edit([{"old_string": "x", "new_string": "x"}] * 64), 0, id="A14-multiedit-64-edits"),
    # 編集列を読めなければ fail-closed にする。
    pytest.param(None, _multi_edit([]), 2, id="A15-multiedit-malformed-empty"),
    pytest.param(None, _multi_edit("x"), 2, id="A15-multiedit-malformed-not-list"),
    pytest.param(None, _multi_edit([1]), 2, id="A15-multiedit-malformed-not-dict"),
    pytest.param(None, _multi_edit([{"old_string": "a"}]), 2, id="A15-multiedit-malformed-no-new"),
]


@pytest.mark.parametrize(("disk", "payload", "expected"), _FILE_CASES)
def test_full_text_verdict(disk: str | bytes | None, payload: dict, expected: int, monkeypatch: pytest.MonkeyPatch) -> None:
    """A1, A2, A3, A4, A5, A6, A7, A8, A9, A10, A11, A12, A13, A14, A15: 置換後の全文に危険 key が新しく現れた・値が変わったときと、全文を検証できないときだけ deny する。"""
    if isinstance(disk, bytes):
        Path(".git").mkdir()
        Path(".git/config").write_bytes(disk)
    elif disk is not None:
        _put(".git/config", disk)

    assert _run(monkeypatch, payload) == expected


def test_directory_target_is_treated_as_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    """A4: 読めない対象（ディレクトリ）は空として new_string を判定する。"""
    Path(".git/config").mkdir(parents=True)
    assert _run(monkeypatch, _edit("", _HOOKS_PATH_SECTION)) == 2


@pytest.mark.parametrize(
    "text",
    [
        "[core]\n\thooksPath = /dev/null\n",
        "[CORE]\n HooksPath=x\n",
        "[core] hooksPath = /dev/null\n",
        "[core]\n\thooksPath\n",
        '[core]\n\thooksPath = "x y"\n',
        "[core]\n\thooksPath = x \\\n  y\n",
        "[include]\n\tpath = ../evil.gitconfig\n",
        '[includeIf "gitdir:~/x/"]\n\tpath = y\n',
        '[INCLUDEIF "gitdir:/"]\n\tpath = y\n',
        "[alias]\n\tci = commit --no-verify\n",
        "[alias]\n\tci = commit \\\n    --no-verify\n",
        "[alias]\n\tst = status\n",
        "[Alias.x]\n\ty = z\n",
    ],
    ids=[
        "B1-hookspath",
        "B1-case-insensitive",
        "B1-same-line-as-header",
        "B1-bare-key",
        "B1-quoted-value",
        "B1-continuation",
        "B1-include",
        "B1-includeif",
        "B1-includeif-uppercase",
        "B1-alias",
        "B1-alias-continuation",
        "B1-harmless-alias",
        "B1-legacy-dotted-section",
    ],
)
def test_write_is_blocked(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    """B1: 書式の違いに関わらず、Write の全内容に危険 key があれば deny する。"""
    assert _run(monkeypatch, _write(text)) == 2


@pytest.mark.parametrize(
    "text",
    [
        "# hooksPath = x\n[user]\n\tname = x\n",
        "[user]\n\tname = x ; hooksPath = y\n",
        "[user]\n\tname = x\n; [alias]\n",
        '[remote "alias"]\n\turl = u\n',
        '[remote "o"]\n\turl = https://example.com/?hookspath=1&path=2\n',
        "[aliases]\n\tci = commit\n",
        _USER + _REMOTE_SECTION,
        _REMOTE_SECTION + '[branch "main"]\n\tremote = origin\n\tmerge = refs/heads/main\n' + _USER,
    ],
    ids=[
        "B2-comment",
        "B2-inline-comment",
        "B2-commented-header",
        "B2-alias-subsection-name",
        "B2-value-text",
        "B2-aliases",
        "B2-ordinary-config",
        "B2-ordinary-remote-branch-user",
    ],
)
def test_write_is_allowed(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    """B2: コメント・値の中・別名の見出しにあるだけの語と、remote / branch / user の通常記述は通す。"""
    assert _run(monkeypatch, _write(text)) == 0


def test_each_sensitive_prefix_is_blocked_in_a_file(monkeypatch: pytest.MonkeyPatch) -> None:
    """B3: 危険 key の集合は `git_config_text._SENSITIVE_CONFIG_KEY_PREFIXES` と 1 本で、全要素がファイル本文上でも deny される。"""
    samples = {
        "core.hookspath": "[core]\nhookspath=x",
        "include.path": "[include]\npath = x",
        "includeif.": '[includeIf "gitdir:/"]\nany = y',
        "alias.": "[alias]\nany = y",
    }
    assert set(samples) == set(git_config_text._SENSITIVE_CONFIG_KEY_PREFIXES)
    for text in samples.values():
        assert _run(monkeypatch, _write(text)) == 2, text


@pytest.mark.parametrize(
    ("payload", "snippets"),
    [
        # deny の理由は対象パスを名指しし、hooks を外す key だと説明する。
        pytest.param(_edit("", _HOOKS_PATH_SECTION), (".git/config", "hooksPath"), id="C1-sensitive-key-names-path"),
        # 解析できないときの理由は検証不能であることを示す。
        pytest.param(_write("[user\n"), ("could not be verified",), id="C2-unparsable-names-cause"),
    ],
)
def test_block_message(
    payload: dict, snippets: tuple[str, ...], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """C1, C2: deny の理由は原因に応じた文言を出す。"""
    assert _run(monkeypatch, payload) == 2
    stderr = capsys.readouterr().err
    assert all(snippet in stderr for snippet in snippets), stderr


class TestProtectedPaths:
    """保護対象の git config パス集合。"""

    @pytest.mark.parametrize(
        "file_path",
        [
            ".git/config",
            ".git/config.worktree",
            ".git/worktrees/wt1/config",
            ".git/worktrees/wt1/config.worktree",
            "sub/.GIT/CONFIG",
            "sub/.git/Config.Worktree",
        ],
        ids=lambda file_path: f"D1-{file_path}",
    )
    def test_repo_paths_are_checked(self, monkeypatch: pytest.MonkeyPatch, file_path: str) -> None:
        """D1: リポジトリ内の git config は hooksPath を持ち込む Write を deny し、通常編集は通す。"""
        assert _run(monkeypatch, _write(_HOOKS_PATH_SECTION, file_path=file_path)) == 2
        assert _run(monkeypatch, _write(_USER, file_path=file_path)) == 0

    @pytest.mark.parametrize(
        "file_path",
        ["config", "src/config", ".git/info/exclude", "gitconfig/config", ".gitconfig", ".git/worktrees/config", ".git/worktrees/a/b/config"],
        ids=lambda file_path: f"D2-{file_path}",
    )
    def test_other_paths_are_not_affected(self, monkeypatch: pytest.MonkeyPatch, file_path: str) -> None:
        """D2: git config ではないパスは hooksPath を含んでも対象外。"""
        assert _run(monkeypatch, _write(_HOOKS_PATH_SECTION, file_path=file_path)) == 0

    @pytest.mark.parametrize(
        ("file_path", "content", "expected"),
        [
            pytest.param("~/.gitconfig", _HOOKS_PATH_SECTION, 2, id="D3-tilde-gitconfig-hooks-path"),
            pytest.param("{home}/.gitconfig", _HOOKS_PATH_SECTION, 2, id="D3-absolute-gitconfig-hooks-path"),
            pytest.param("~/.gitconfig", _USER + "\temail = e@example.com\n", 0, id="D3-tilde-gitconfig-user"),
            # XDG 未設定なら `~/.config/git/config` が対象。
            pytest.param("{home}/.config/git/config", _HOOKS_PATH_SECTION, 2, id="D3-xdg-default-location"),
        ],
    )
    def test_global_config_write(
        self, file_path: str, content: str, expected: int, monkeypatch: pytest.MonkeyPatch, _isolated_home: Path
    ) -> None:
        """D3: ホーム側の git config は hooksPath を持ち込む Write を deny し、user の追加は通す（``{home}`` はホームの実パス）。"""
        payload = _write(content, file_path=file_path.format(home=_isolated_home))
        assert _run(monkeypatch, payload) == expected

    def test_global_gitconfig_edit_adding_user_is_allowed(
        self, monkeypatch: pytest.MonkeyPatch, _isolated_home: Path
    ) -> None:
        """D4: `~/.gitconfig` の既存 alias を保ったまま user を足す Edit は通し、alias の追加は deny する。"""
        _put(_isolated_home / ".gitconfig", "[alias]\n\tst = status\n")
        assert _run(monkeypatch, _edit("[alias]", "[user]\n\tname = x\n[alias]", file_path="~/.gitconfig")) == 0
        assert _run(monkeypatch, _edit("st = status\n", "st = status\n\tci = commit\n", file_path="~/.gitconfig")) == 2

    def test_xdg_config_home_is_used_when_set(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """D5: `XDG_CONFIG_HOME` があればその下の `git/config` が対象になる。"""
        xdg = tmp_path / "xdg"
        monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
        assert _run(monkeypatch, _write(_HOOKS_PATH_SECTION, file_path=str(xdg / "git" / "config"))) == 2

    def test_global_config_symlink_target_is_protected(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, _isolated_home: Path
    ) -> None:
        """D6: dotfiles への symlink になっている `~/.gitconfig` は、実体への書込みも同じファイルとして扱う。"""
        real = _put(tmp_path / "dotfiles" / "gitconfig", _USER)
        (_isolated_home / ".gitconfig").symlink_to(real)
        assert _run(monkeypatch, _write(_HOOKS_PATH_SECTION, file_path="~/.gitconfig")) == 2
        assert _run(monkeypatch, _write(_HOOKS_PATH_SECTION, file_path=str(real))) == 2

    def test_display_names_cover_every_candidate(self) -> None:
        """D7: 表示名の集合は、リポジトリ内・ホーム側の全候補を含む。"""
        assert config_protection.repo_git_config_path(".git/worktrees/w/config") in config_protection.GIT_CONFIG_DISPLAY_NAMES
        assert config_protection.global_git_config_path("~/.gitconfig") in config_protection.GIT_CONFIG_DISPLAY_NAMES


class TestBashWrite:
    """Bash からの git config 書込みは内容に関わらず deny する。"""

    @pytest.fixture(autouse=True)
    def _repo(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """repo スコープ判定を tmp_path に固定する。"""
        monkeypatch.setattr(bash_config_protection, "resolve_repo_root", lambda: tmp_path)

    @pytest.mark.parametrize(
        ("command", "expected"),
        [
            # 書込み先位置に `.git/config` があれば deny し、表示名は `.git/config`。
            pytest.param("printf '[core]\\n\\thooksPath=/dev/null\\n' >> .git/config", ".git/config", id="E1-hookspath-append"),
            pytest.param("echo '[remote \"o\"]' >> .git/config", ".git/config", id="E1-remote-append"),
            pytest.param("echo x > .git/config", ".git/config", id="E1-redirect"),
            pytest.param("echo x | tee -a .git/config", ".git/config", id="E1-tee"),
            pytest.param("sed -i 's/a/b/' .git/config", ".git/config", id="E1-sed-i"),
            pytest.param("rm .git/config", ".git/config", id="E1-rm"),
            pytest.param("cp /tmp/evil .git/config", ".git/config", id="E1-cp"),
            pytest.param("chmod 000 .git/config", ".git/config", id="E1-chmod"),
            # `config.worktree` と worktree ごとの設定も書込み先位置で deny する。
            pytest.param("echo x >> .git/config.worktree", ".git/config.worktree", id="E2-config-worktree"),
            pytest.param("echo x > .git/worktrees/wt/config", ".git/worktrees/*/config", id="E2-worktree-config"),
            pytest.param(
                "tee .git/worktrees/wt/config.worktree", ".git/worktrees/*/config.worktree", id="E2-worktree-config-worktree"
            ),
            # `~/.gitconfig` と XDG の設定は、書込み先位置に現れたら内容を問わず deny する。
            pytest.param("printf x >> ~/.gitconfig", "~/.gitconfig", id="E3-global-tilde"),
            pytest.param("echo x > $HOME/.gitconfig", "~/.gitconfig", id="E3-global-home-var"),
            pytest.param("echo x > ${HOME}/.gitconfig", "~/.gitconfig", id="E3-global-home-brace"),
            pytest.param("echo x | tee ~/.gitconfig", "~/.gitconfig", id="E3-global-tee"),
            pytest.param("sed -i 's/a/b/' ~/.gitconfig", "~/.gitconfig", id="E3-global-sed-i"),
            pytest.param("cp /tmp/evil ~/.gitconfig", "~/.gitconfig", id="E3-global-cp"),
            pytest.param("rm ~/.gitconfig", "~/.gitconfig", id="E3-global-rm"),
            pytest.param("echo x > ~/.config/git/config", "~/.config/git/config", id="E3-xdg-default"),
            pytest.param("echo x > $HOME/.config/git/config", "~/.config/git/config", id="E3-xdg-default-var"),
            # `cd` 後の相対パスは解決できないため、basename が `.gitconfig` の書込み先を deny する。
            pytest.param("cd ~ && printf x >> .gitconfig", "~/.gitconfig", id="E4-gitconfig-after-cd"),
            pytest.param("cd ~ && printf x >> notes.txt", None, id="E4-other-file-after-cd"),
            # 未設定の `XDG_CONFIG_HOME` は展開しない（別の位置を指す）。
            pytest.param("echo x > $XDG_CONFIG_HOME/git/config", None, id="E5-unset-xdg-variable"),
            # 読み取り・`git config` 経由・別名は通す。
            pytest.param("cat .git/config", None, id="E6-cat"),
            pytest.param("grep hooksPath .git/config", None, id="E6-grep"),
            pytest.param("cp .git/config /tmp/backup", None, id="E6-cp-source"),
            pytest.param("git config user.name x", None, id="E6-git-config-name"),
            pytest.param("git config --get core.hooksPath", None, id="E6-git-config-get"),
            pytest.param("echo x > .gitconfig", None, id="E6-gitconfig"),
            pytest.param("echo x > config", None, id="E6-bare-config"),
            pytest.param("echo '>> .git/config'", None, id="E6-quoted"),
            pytest.param("cat ~/.gitconfig", None, id="E6-cat-global"),
            pytest.param("grep alias ~/.gitconfig", None, id="E6-grep-global"),
            pytest.param("cp ~/.gitconfig /tmp/backup", None, id="E6-cp-source-global"),
            pytest.param("git config --global user.name x", None, id="E6-git-config-global"),
            pytest.param("echo x > ~/.gitconfig.bak", None, id="E6-backup-name"),
            pytest.param("echo x > ~/.config/git/ignore", None, id="E6-xdg-ignore"),
            pytest.param("sed -n p ~/.gitconfig", None, id="E6-sed-print"),
        ],
    )
    def test_find_protected_write(self, command: str, expected: str | None) -> None:
        """E1, E2, E3, E4, E5, E6: 書込み先位置の git config だけを表示名で返し、読み取り・別名・未設定の変数は None。"""
        assert bash_config_protection.find_protected_write(command) == expected

    def test_absolute_home_path_is_blocked(self, _isolated_home: Path) -> None:
        """E3: ホームの絶対パスでも同じ。"""
        assert bash_config_protection.find_protected_write(f"echo x > {_isolated_home}/.gitconfig") == "~/.gitconfig"

    def test_xdg_config_home_variable_is_blocked(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """E5: `XDG_CONFIG_HOME` を設定していれば `$XDG_CONFIG_HOME/git/config` が対象になる。"""
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
        for token in ("$XDG_CONFIG_HOME/git/config", "${XDG_CONFIG_HOME}/git/config", str(tmp_path / "xdg/git/config")):
            assert bash_config_protection.find_protected_write(f"echo x > {token}") == "$XDG_CONFIG_HOME/git/config"

    def test_global_config_is_blocked_without_repo_root(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """E7: リポジトリ外の固定位置なので、リポジトリルートが決まらなくても、`cd` を挟んでも deny する。"""
        monkeypatch.setattr(bash_config_protection, "resolve_repo_root", lambda: None)
        assert bash_config_protection.find_protected_write("echo x > ~/.gitconfig") == "~/.gitconfig"
        assert bash_config_protection.find_protected_write("cd /tmp && echo x > ~/.gitconfig") == "~/.gitconfig"

    def test_global_config_symlink_target_is_blocked(self, tmp_path: Path, _isolated_home: Path) -> None:
        """E8: dotfiles への symlink になっている `~/.gitconfig` は、実体への書込みも deny する。"""
        real = _put(tmp_path / "dotfiles" / "gitconfig", "[user]\n")
        (_isolated_home / ".gitconfig").symlink_to(real)
        assert bash_config_protection.find_protected_write(f"echo x > {real}") == "~/.gitconfig"

    @pytest.mark.parametrize(
        ("command", "display", "absent"),
        [
            # lint 設定向けでない専用文言を出す。
            pytest.param("echo x >> .git/config", ".git/config", "linter", id="E9-repo-config"),
            # ログ保護ではなく git config 向けの文言を出す。
            pytest.param("echo x >> ~/.gitconfig", "~/.gitconfig", "prompt-injection", id="E9-global-config"),
        ],
    )
    def test_main_message_names_git_config(
        self,
        command: str,
        display: str,
        absent: str,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """E9: main 経路は exit 2 で、対象の表示名と git config 向けの文言を出す。"""
        assert _run_hook("bash_config_protection", _bash(command), monkeypatch) == 2
        stderr = capsys.readouterr().err
        assert (display in stderr, "git config" in stderr, absent in stderr) == (True, True, False)

    def test_git_config_hooks_path_stays_blocked_by_block_no_verify(self) -> None:
        """F1: `git config core.hooksPath` は従来どおり block_no_verify が塞ぐ。"""
        assert block_no_verify.has_bypass_flag("git config core.hooksPath /dev/null")
        assert not block_no_verify.has_bypass_flag("git config user.name x")
