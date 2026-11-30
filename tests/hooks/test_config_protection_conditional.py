# デシジョンテーブル
#
# A. 関数: claq.hooks.conditional_protection.conditional_block_reason（lint 系の汎用設定。config_protection.main 経由）
# 範囲外: ホスト設定（settings.json / settings.local.json）の全文比較は test_settings_protection.py、git config の
# git_config_block_reason は test_git_config_protection.py が持つ。
# | ID  | 断片（_editable_text）  | 主判定（ディスク上の所属セクション） | 副判定（断片のテキスト照合）                  | Write のディスク上の兆候 | 期待値 | 備考                                     |
# |-----|-------------------------|--------------------------------------|-----------------------------------------------|--------------------------|--------|------------------------------------------|
# | A1  | 取れない（None）        | -                                    | -                                             | -                        | exit 2 | 内容を確かめられない書込みは fail-closed |
# | A2  | あり                    | lint 系（[tool.ruff…] / [testenv…]） | -                                             | -                        | exit 2 | 値行だけの Edit も所属で止める           |
# | A3  | あり                    | lint 系でない                        | 兆候なし                                      | -（Edit）                | exit 0 |                                          |
# | A4  | あり                    | 判定不能                             | lint 系の見出し（置き場所ごとの綴り）          | -                        | exit 2 |                                          |
# | A5  | あり                    | 判定不能                             | 行頭のキー代入（fail_under / ignore / select） | -                        | exit 2 | 見出しを伴わない値行編集                 |
# | A6  | あり（package.json）    | 判定不能                             | eslintConfig / prettier の有無                 | -                        | 有→2 / 無→0 | package.json 専用のキー照合         |
# | A7  | あり（tox.ini 等）      | 判定不能                             | tox.ini の commands 系キーの有無               | -                        | tox.ini で有→2 / 無・他ファイル→0 | commands は tox.ini 限定 |
# | A8  | あり（Write）           | 判定不能                             | 兆候なし                                      | あり                     | exit 2 | 全文置換で今ある保護対象を消す           |
# | A9  | あり（Write）           | 判定不能                             | 兆候なし                                      | なし                     | exit 0 |                                          |
# | A10 | あり（Edit / MultiEdit / apply_patch） | 判定不能              | 兆候なし                                      | -（Write 以外は見ない）  | exit 0 |                                          |
# | A11 | -（deny の理由文）       | -                                    | -                                             | -                        | 保護区分に test を含めて名指す | [tool.pytest] 等も保護対象のため |
#
# B. 関数: claq.hooks.conditional_protection._editable_text
# | ID | ツール                   | コンテナ                                     | 期待値                         | 備考                                 |
# |----|--------------------------|----------------------------------------------|--------------------------------|--------------------------------------|
# | B1 | apply_patch              | dict で input が文字列 / 生文字列            | [本文]                         | 正規化前の生ツール名で判定           |
# | B2 | apply_patch              | dict で input が無い / 文字列でも dict でもない | None                        |                                      |
# | B3 | Edit 系                  | dict でない                                  | None                           |                                      |
# | B4 | MultiEdit                | edits が list でない / MAX_EDITS 件を超える  | None                           | 件数は全文を作る経路と同じ上限       |
# | B5 | MultiEdit                | MAX_EDITS 件ちょうど                         | 全件の old/new                 | 上限の境界                           |
# | B6 | Edit                     | old/new が文字列でない                       | None                           |                                      |
# | B7 | 既知でない書込みツール（search_replace） | old/new が文字列             | [old, new]                     | Edit 相当として扱う                  |
#
# C. 関数: claq.hooks.conditional_protection._resolve_lint_section_from_disk（_read_section_index を含む）
# | ID | 条件                                         | 期待値                                       | 備考                                         |
# |----|----------------------------------------------|----------------------------------------------|----------------------------------------------|
# | C1 | 断片が空                                     | False                                        | 副判定に任せる                               |
# | C2 | ファイルが無い                               | False                                        |                                              |
# | C3 | open が OSError                              | False                                        |                                              |
# | C4 | 読める                                       | MAX_STDIN_BYTES までしか読まない             | 無制限だと timeout で allow へ倒れる         |
# | C5 | 断片が最初の見出しより前                     | False                                        |                                              |
# | C6 | 断片が見出しと同じ行にある                   | 断片より前を見出しとして読む                 | [tool.ruff] # x の # x は [tool.ruff] に属する |
# | C7 | 行区切りが LF / CRLF / FF                    | その行より前で最後の見出しに属する           |                                              |
# | C8 | scan_memo の中で断片を複数判定               | ファイルを 1 回だけ開く                      | 断片数だけ読むと timeout を超える            |
#
# D. 関数: claq.hooks.conditional_protection._text_has_protected_signal（キー照合の正規表現を含む）
# | ID | 入力                                   | 期待値                                   | 備考                                       |
# |----|----------------------------------------|------------------------------------------|--------------------------------------------|
# | D1 | 一致しない空白主体の巨大テキスト       | 2 秒以内に一致なし                       | \s だと二次オーダーで timeout → allow      |
# | D2 | 行頭空白（空白・タブ）付きのキー代入   | 検出は変わらない                         | [ \t] に絞っても取りこぼさない             |
# | D3 | 大きいだけのテキスト・末尾に見出し     | 前者は False、後者は True                | 長さの上限は stdin 側が持つ                |

"""config_protection の CONDITIONALLY_PROTECTED_FILES のテスト。

pyproject.toml 等はファイル名だけでは保護できない（version bump 等の
正当な編集が頻繁なため）。編集内容が lint/format/coverage 設定を弱め
うる場合のみブロックする。判定は主（ディスク上のセクション解決）・
副（テキスト照合）の和集合。
"""

from __future__ import annotations

import pathlib
import time
from pathlib import Path
from typing import Any

import pytest

from claq.hooks import conditional_protection, edit_text
from claq.hooks.hook_common import scan_memo

from ._support import _edit, _run, _write_content


def _multi_edit(edits: list[dict[str, str]]) -> dict[str, Any]:
    """pyproject.toml への MultiEdit の payload を組み立てる。"""
    return {"tool_name": "MultiEdit", "tool_input": {"file_path": "pyproject.toml", "edits": edits}}


def _apply_patch(*body: str) -> dict[str, Any]:
    """pyproject.toml を更新する apply_patch（tool_input が生のパッチ文字列）の payload を組み立てる。"""
    patch = "*** Begin Patch\n*** Update File: pyproject.toml\n@@\n" + "".join(body) + "*** End Patch\n"
    return {"tool_name": "apply_patch", "tool_input": patch}


_VERSION_EDIT = {"old_string": 'version = "0.9.31"', "new_string": 'version = "0.9.32"'}

# (payload, ディスク上の現在の内容, 期待 exit code)。id の接頭辞が行 ID。
# どの行も cwd を tmp へ移す。ディスク内容が None の行はファイルを置かない（主判定は判定不能になり副判定だけが効く）。
# 文字列の行は file_path にその内容を置き、主判定（所属セクションの解決）を効かせる。
_CASES = [
    # content が無い（取得不能）場合は fail-closed。
    pytest.param(
        {"tool_name": "Write", "tool_input": {"file_path": "pyproject.toml"}}, None, 2, id="A1-write-content-missing"
    ),
    pytest.param(
        {"tool_name": "Edit", "tool_input": {"file_path": "pyproject.toml"}},
        None,
        2,
        id="A1-edit-old-and-new-string-missing",
    ),
    pytest.param(
        {"tool_name": "MultiEdit", "tool_input": {"file_path": "pyproject.toml"}}, None, 2, id="A1-multiedit-edits-missing"
    ),
    # 見出しがスニペットに現れなくても、ディスク上の現在の内容から所属セクションを解決する（主判定）。
    pytest.param(
        _edit("pyproject.toml", "some_new_key = 1", "some_new_key = 2"),
        "[project]\nname = 'x'\n\n[tool.ruff.lint]\nselect = ['E']\nsome_new_key = 1\n",
        2,
        id="A2-edit-resolves-to-lint-section-on-disk",
    ),
    pytest.param(
        _edit("tox.ini", "some_new_key = 1", "some_new_key = 2"),
        "[tox]\nenvlist = py312\n\n[testenv:py312]\ncommands = pytest\nsome_new_key = 1\n",
        2,
        id="A2-tox-edit-resolves-to-testenv-on-disk",
    ),
    pytest.param(
        _edit("pyproject.toml", "description = 'old'", "description = 'new'"),
        "[project]\nname = 'x'\ndescription = 'old'\n",
        0,
        id="A3-edit-resolves-to-non-lint-section-on-disk",
    ),
    pytest.param(
        _edit("tox.ini", "description = 'old'", "description = 'new'"),
        "[tox]\nenvlist = py312\ndescription = 'old'\n",
        0,
        id="A3-tox-edit-resolves-to-non-testenv-on-disk",
    ),
    pytest.param(_write_content("pyproject.toml", "[tool.ruff]\nignore=[]"), None, 2, id="A4-write-lint-section-header"),
    pytest.param(
        _write_content("setup.cfg", "[flake8]\nmax-line-length = 200"), None, 2, id="A4-write-setup-cfg-flake8-section"
    ),
    # 同じツールの設定は置き場所ごとに見出しが違う。どの置き場所の見出しでも拾う。
    pytest.param(
        _write_content("pyproject.toml", "[tool.mypy]\nstrict = false\n"), None, 2, id="A4-write-pyproject-mypy-section"
    ),
    pytest.param(
        _write_content("setup.cfg", "[coverage:run]\nomit = src/*\n"), None, 2, id="A4-write-setup-cfg-coverage-section"
    ),
    pytest.param(
        _write_content("setup.cfg", "[tool:pytest]\nfilterwarnings = ignore\n"),
        None,
        2,
        id="A4-write-setup-cfg-pytest-section",
    ),
    pytest.param(
        _write_content("tox.ini", "[pytest]\nfilterwarnings = ignore\n"), None, 2, id="A4-write-tox-ini-pytest-section"
    ),
    pytest.param(
        _edit(
            "pyproject.toml",
            "[tool.pytest.ini_options]\naddopts = '-v'",
            "[tool.pytest.ini_options]\naddopts = ''",
        ),
        None,
        2,
        id="A4-edit-header-visible-in-new-string",
    ),
    pytest.param(
        _apply_patch("-[tool.coverage.report]\n", "-fail_under = 100\n", "+[tool.coverage.report]\n", "+fail_under = 50\n"),
        None,
        2,
        id="A4-apply-patch-lint-section",
    ),
    # 見出しを含まない値行編集（fail_under 100→80）も副判定のキー照合で拾う。
    pytest.param(
        _edit("pyproject.toml", "fail_under = 100", "fail_under = 80"), None, 2, id="A5-edit-value-line-key-match"
    ),
    # 既知の write/multiedit 以外（例: search_replace）は Edit 相当として扱う。
    pytest.param(
        _edit("pyproject.toml", "select = ['E']", "select = []", tool_name="search_replace"),
        None,
        2,
        id="A5-unknown-write-tool-treated-as-edit",
    ),
    pytest.param(
        _multi_edit([_VERSION_EDIT, {"old_string": "ignore = ['E501']", "new_string": "ignore = ['E501', 'F401']"}]),
        None,
        2,
        id="A5-multiedit-any-edit-touches-lint-key",
    ),
    pytest.param(
        _write_content("package.json", '{"eslintConfig": {"rules": {}}}'), None, 2, id="A6-write-package-json-eslint-config"
    ),
    pytest.param(
        _write_content("package.json", '{"name": "x", "version": "1.0.1"}'),
        None,
        0,
        id="A6-write-package-json-without-lint-keys",
    ),
    pytest.param(
        _write_content("tox.ini", "[testenv]\ncommands = pytest --no-cov\n"), None, 2, id="A7-tox-write-testenv-commands"
    ),
    # `[testenv:py312]` のようなサブ環境見出しも前方一致で拾う。
    pytest.param(
        _write_content("tox.ini", "[testenv:py312]\ncommands = pytest --no-cov\n"),
        None,
        2,
        id="A7-tox-write-named-subenvironment",
    ),
    pytest.param(_write_content("tox.ini", "[tox]\ndescription = 'ci'\n"), None, 0, id="A7-tox-write-description-only"),
    pytest.param(
        _write_content("tox.ini", "[testenv]\ncommands_pre = echo ok\n"), None, 2, id="A7-tox-write-commands-pre"
    ),
    pytest.param(
        _write_content("tox.ini", "[testenv]\ncommands_post = echo ok\n"), None, 2, id="A7-tox-write-commands-post"
    ),
    # 見出しを含まない値行編集（`commands = ...` のみ）も tox.ini 専用キー照合で拾う。
    pytest.param(
        _edit("tox.ini", "commands = pytest", "commands = pytest --no-cov"), None, 2, id="A7-tox-edit-commands-value-line"
    ),
    # tox.ini 限定分岐のため、他ファイルの `commands` という語自体は誤検出しない。
    pytest.param(
        _edit("pyproject.toml", 'description = "old commands here"', 'description = "new commands here"'),
        None,
        0,
        id="A7-pyproject-commands-word-not-blocked",
    ),
    # Write は全文の置き換えなので、content に現れない今の lint 節を消す。消す Write も止める。
    pytest.param(
        _write_content("pyproject.toml", '[project]\nversion="0.9.32"'),
        '[project]\nversion="0.9.31"\n\n[tool.coverage.report]\nfail_under = 100\n',
        2,
        id="A8-write-drops-lint-section-on-disk",
    ),
    pytest.param(
        _write_content("package.json", '{"name": "x"}'),
        '{"name": "x", "eslintConfig": {"rules": {}}}',
        2,
        id="A8-write-drops-package-json-eslint-config-on-disk",
    ),
    pytest.param(
        _write_content("pyproject.toml", '[project]\nversion="0.9.32"'),
        '[project]\nversion="0.9.31"\n',
        0,
        id="A9-write-version-bump-only",
    ),
    pytest.param(
        _write_content("setup.cfg", "[metadata]\nname = x\n"), "", 0, id="A9-write-over-file-without-lint-section"
    ),
    pytest.param(_edit("pyproject.toml", **_VERSION_EDIT), None, 0, id="A10-edit-unrelated-value"),
    pytest.param(_multi_edit([_VERSION_EDIT]), None, 0, id="A10-multiedit-no-lint-signal"),
    pytest.param(
        _apply_patch('-version = "0.9.31"\n', '+version = "0.9.32"\n'), None, 0, id="A10-apply-patch-without-lint-signal"
    ),
]


@pytest.mark.parametrize(("payload", "disk", "expected"), _CASES)
def test_conditional_protection(
    payload: dict[str, Any], disk: str | None, expected: int, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A1, A2, A3, A4, A5, A6, A7, A8, A9, A10: 編集内容が lint 設定を弱めうるとき・内容を確かめられないときだけ deny する。"""
    monkeypatch.chdir(tmp_path)
    if disk is not None:
        (tmp_path / payload["tool_input"]["file_path"]).write_text(disk, encoding="utf-8")

    assert _run("config_protection", payload, monkeypatch) == expected


def test_block_messages_name_test_settings_as_protected() -> None:
    """A11: deny の理由文は保護区分に test を含める（[tool.pytest] を止めたのに lint/format/coverage だけを挙げない）。"""
    messages = (
        conditional_protection._conditional_blocked_message("pyproject.toml"),
        conditional_protection._unverifiable_conditional_message("pyproject.toml"),
    )

    assert all("lint/format/test/coverage" in message for message in messages)


@pytest.mark.parametrize(
    ("tool_name", "container", "expected"),
    [
        # Edit 系で container が dict でない（想定外の shape）場合は判定不能扱い。
        pytest.param("Edit", "raw string, not dict", None, id="B3-container-not-dict"),
        pytest.param("apply_patch", {"input": "*** patch ***"}, ["*** patch ***"], id="B1-dict-with-input"),
        pytest.param("apply_patch", {"other": "x"}, None, id="B2-dict-without-input"),
        pytest.param("apply_patch", 123, None, id="B2-wrong-type"),
        pytest.param("apply_patch", "raw", ["raw"], id="B1-raw-string"),
        pytest.param("MultiEdit", {"edits": "x"}, None, id="B4-edits-not-list"),
        # 断片ごとに本文を走査するため、件数は全文を組み立てる経路と同じ上限で判定不能にする。
        pytest.param(
            "MultiEdit",
            {"edits": [{"old_string": "a", "new_string": "b"}] * (edit_text.MAX_EDITS + 1)},
            None,
            id="B4-over-edit-limit",
        ),
        pytest.param(
            "MultiEdit",
            {"edits": [{"old_string": "a", "new_string": "b"}] * edit_text.MAX_EDITS},
            ["a", "b"] * edit_text.MAX_EDITS,
            id="B5-at-edit-limit",
        ),
        pytest.param("Edit", {"old_string": 1}, None, id="B6-snippets-not-str"),
        pytest.param("search_replace", {"old_string": "a", "new_string": "b"}, ["a", "b"], id="B7-unknown-write-tool"),
    ],
)
def test_editable_text(tool_name: str, container: Any, expected: list[str] | None) -> None:
    """B1, B2, B3, B4, B5, B6, B7: 書込み系入力から検査対象の断片を取り出し、取れなければ None を返す。"""
    assert conditional_protection._editable_text(tool_name, container) == expected


def test_resolve_lint_section_empty_snippet_is_not_lint() -> None:
    """C1: 空の断片はディスク上のセクションを判定できず、lint 系とは読まない（副判定に任せる）。"""
    assert conditional_protection._resolve_lint_section_from_disk("pyproject.toml", "") is False


def test_resolve_lint_section_missing_file_is_not_lint(tmp_path: Path) -> None:
    """C2: ファイルが無ければ lint 系とは読まない（新規作成と同じ）。"""
    assert conditional_protection._resolve_lint_section_from_disk(str(tmp_path / "pyproject.toml"), "name") is False


def test_resolve_lint_section_read_failure_is_not_lint(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """C3: 読み取りが失敗したら lint 系とは読まない（読み取りは open + 上限付き read で行う）。"""
    target = tmp_path / "pyproject.toml"
    target.write_text("[project]\nname = 'x'\n", encoding="utf-8")

    def _boom(*args, **kwargs):
        """open を常に失敗させる。"""
        raise OSError("permission denied")

    monkeypatch.setattr("pathlib.Path.open", _boom)
    assert conditional_protection._resolve_lint_section_from_disk(str(target), "name") is False


def test_resolve_lint_section_read_is_capped_at_max_stdin_bytes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """C4: 読み取り量に上限があること（無制限だと hook timeout を踏んで allow へ倒れる）。"""
    target = tmp_path / "pyproject.toml"
    target.write_text("[tool.ruff]\nignore = ['E']\n", encoding="utf-8")
    requested: list[int | None] = []
    real_open = pathlib.Path.open

    def _spy_open(self, *args, **kwargs):
        """open したハンドルの read に渡された上限を記録する。"""
        handle = real_open(self, *args, **kwargs)
        real_read = handle.read

        def _read(size=None):
            """要求サイズを記録して本物の read へ渡す。"""
            requested.append(size)
            return real_read(size)

        handle.read = _read
        return handle

    monkeypatch.setattr("pathlib.Path.open", _spy_open)
    conditional_protection._resolve_lint_section_from_disk(str(target), "ignore")

    assert requested == [conditional_protection.MAX_STDIN_BYTES]


def test_resolve_lint_section_snippet_before_any_header_is_not_lint(tmp_path: Path) -> None:
    """C5: 先頭セクション見出しより前（トップレベル）に見つかった場合は lint 系ではない。"""
    target = tmp_path / "setup.cfg"
    target.write_text("# leading comment\ntop_level_marker\n[flake8]\nmax-line-length = 100\n", encoding="utf-8")
    assert conditional_protection._resolve_lint_section_from_disk(str(target), "top_level_marker") is False


def test_resolve_lint_section_reads_a_header_cut_off_by_the_snippet(tmp_path: Path) -> None:
    """C6: 断片が見出しと同じ行にあるとき、断片より前だけを見出しとして読む（``[tool.ruff] # x`` の ``# x``）。"""
    target = tmp_path / "pyproject.toml"
    target.write_text("[project]\n[tool.ruff] # note\nname = 1\n", encoding="utf-8")
    assert conditional_protection._resolve_lint_section_from_disk(str(target), "# note") is True
    # 行全体は見出しの形をしていないので、次の行は前の見出しに属する。
    assert conditional_protection._resolve_lint_section_from_disk(str(target), "name") is False


@pytest.mark.parametrize("line_end", ["\n", "\r\n", "\x0c"], ids=["C7-lf", "C7-crlf", "C7-form-feed"])
def test_resolve_lint_section_finds_the_last_header_for_every_line_end(tmp_path: Path, line_end: str) -> None:
    """C7: 行区切りの種類によらず、断片はその行より前で最後の見出しに属する。"""
    target = tmp_path / "pyproject.toml"
    target.write_bytes(line_end.join(["[project]", "name = 1", "[tool.ruff]", "select = 1", ""]).encode())
    assert conditional_protection._resolve_lint_section_from_disk(str(target), "name") is False
    assert conditional_protection._resolve_lint_section_from_disk(str(target), "select") is True


def test_resolve_lint_section_reads_the_file_once_per_scan(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """C8: 1 回の判定の中で断片ごとに読み直さない（MultiEdit の断片数だけ読むと timeout を超える）。"""
    target = tmp_path / "pyproject.toml"
    target.write_text("[project]\nname = 1\n[tool.ruff]\nselect = 1\n", encoding="utf-8")
    original_open = Path.open
    opened: list[Path] = []

    def counting_open(self: Path, *args: Any, **kwargs: Any) -> Any:
        """開いたパスを記録してから元の open へ渡す。"""
        opened.append(self)
        return original_open(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", counting_open)
    with scan_memo():
        verdicts = [conditional_protection._resolve_lint_section_from_disk(str(target), s) for s in ("name", "select")]
    assert verdicts == [False, True]
    assert opened == [target]


class TestLintKeyPatternIsLinear:
    """行頭キー照合が入力長に対して線形であること。

    `(?m)^\\s*(...)\\s*=` のような形は `\\s` が改行を含むため、**一致しない**
    空白主体テキストに対して「各行頭 × 残り空白長」で後退し二次オーダーに
    なる（実測: 改行だけの入力で N=5,000 → 0.105s、N=20,000 → 1.619s、
    N=50,000 → 10.187s）。config_protection の hooks.json timeout は 15 秒
    なので約 60,000 バイトの改行だけで超過し、host にフックを殺されれば
    allow へ倒れる＝保護そのものが無効化される。

    判定は入力 2 サイズ間の比ではなく**絶対的な壁時計の上限**で行う。比の
    アサートは小さい N ではノイズ支配で他マシンで flake するため。
    """

    # 線形なら 200,000 改行で 0.01 秒未満。二次オーダーなら同じ入力で 100 秒超に
    # なるため、200 倍以上の余裕を取っても二次オーダーへの回帰は必ず捕まる。
    _CEILING_SECONDS = 2.0
    _SIZE = 200_000

    @pytest.mark.parametrize(
        ("pattern_name", "text"),
        [
            # 改行だけの入力（最悪ケース）。
            ("_LINT_KEY_PATTERN", "\n" * _SIZE),
            ("_TOX_COMMAND_KEY_PATTERN", "\n" * _SIZE),
            # 行頭インデント付きの非一致テキスト。
            ("_LINT_KEY_PATTERN", ("    \t" * 20 + "\n") * 4_000),
        ],
        ids=["D1-lint-key-newlines", "D1-tox-command-key-newlines", "D1-lint-key-mixed-indent"],
    )
    def test_non_matching_input_returns_quickly(self, pattern_name: str, text: str) -> None:
        """D1: 一致しない空白主体の入力が上限時間内に一致なしで返る。"""
        pattern = getattr(conditional_protection, pattern_name)

        started = time.monotonic()
        match = pattern.search(text)
        elapsed = time.monotonic() - started

        assert match is None
        assert elapsed < self._CEILING_SECONDS, f"{pattern_name} took {elapsed:.3f}s (二次オーダーへ回帰した疑い)"

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("ignore = []", True),
            ("  fail_under = 80", True),
            ("\tselect = [\"E\"]", True),
            ("addopts\t=\t-q", True),
            ("nothing = 1", False),
        ],
    )
    def test_detection_is_preserved(self, text: str, expected: bool) -> None:
        """D2: 行頭空白を `[ \\t]` へ絞っても行頭キーの検出は変わらないこと。

        TOML / INI ともキーと `=` は同じ行に無ければならないため、改行を
        跨ぐ形を落としても正当な設定行の取りこぼしは生じない。
        """
        assert bool(conditional_protection._LINT_KEY_PATTERN.search(text)) is expected


def test_lint_signal_scans_the_whole_text() -> None:
    """D3: 大きいだけのテキストは通し、末尾に置いた lint キーも見つける（長さの上限は stdin 側が持つ）。"""
    padding = "x = 1\n" * 100_000
    assert conditional_protection._text_has_protected_signal(padding, "pyproject.toml") is False
    assert conditional_protection._text_has_protected_signal(padding + "[tool.ruff]\n", "pyproject.toml") is True
