# デシジョンテーブル
#
# A. 関数: claq.hooks.edit_text.read_current_text
# | ID | 対象                              | 期待値                              | 備考                              |
# |----|-----------------------------------|-------------------------------------|-----------------------------------|
# | A1 | 解決できないパス（NUL を含む）    | ""                                  | resolve_effective_target が None  |
# | A2 | 存在しない                        | ""                                  | 新規ファイルと同じ扱い（OSError） |
# | A3 | ディレクトリ                      | ""                                  | OSError                           |
# | A4 | CRLF・単独 CR・不正な UTF-8       | 改行を変換せず、不正バイトは置換文字 | git config の改行規則に合わせる  |
# | A5 | 上限を超える長さ                  | 先頭 FULL_TEXT_MAX_BYTES + 1 文字   | 呼び出し側が長さで上限超えを検出  |
#
# B. 関数: claq.hooks.edit_text._apply_edit
# | ID | old_string                 | replace_all | 置換後の長さ | 期待値          | 備考           |
# |----|----------------------------|-------------|--------------|-----------------|----------------|
# | B1 | 文字列でない               | -           | -            | None            |                |
# | B2 | 空文字                     | -           | -            | None            |                |
# | B3 | 全文に無い                 | -           | -            | None            |                |
# | B4 | 複数回出現                 | False       | 上限以内     | 最初の 1 件だけ |                |
# | B5 | 複数回出現                 | True        | 上限以内     | 全件            |                |
# | B6 | あり                       | True        | ちょうど上限 | 置換後の全文    | 境界値         |
# | B7 | あり                       | True        | 上限 + 1     | None            | 文字列を作る前に打ち切る |
#
# C. 関数: claq.hooks.edit_text.is_write_tool
# | ID | ツール名                        | 期待値 | 備考                         |
# |----|---------------------------------|--------|------------------------------|
# | C1 | Write・write・WRITE             | True   | 正規化後を小文字で比べる     |
# | C2 | Edit・MultiEdit・apply_patch    | False  | apply_patch は Edit へ正規化 |
#
# D. 関数: claq.hooks.edit_text.edit_entries
# | ID | ツール名                   | edits                      | 期待値          | 備考     |
# |----|----------------------------|----------------------------|-----------------|----------|
# | D1 | MultiEdit・multiedit       | list（MAX_EDITS 件ちょうど）| edits           | 境界値   |
# | D2 | MultiEdit                  | list（MAX_EDITS + 1 件）   | None            | 境界値   |
# | D3 | MultiEdit                  | 無い・list でない          | None            |          |
# | D4 | Edit・search_replace       | -                          | [container]     | 1 件の Edit |
#
# E. 関数: claq.hooks.edit_text.text_after_edit
# | ID  | ツール名     | 入力                                         | before | 期待値                    | 備考                       |
# |-----|--------------|----------------------------------------------|--------|---------------------------|----------------------------|
# | E1  | apply_patch  | -                                            | -      | None                      | 全文を作れない             |
# | E2  | Edit         | dict でない                                  | -      | None                      |                            |
# | E3  | Write        | content が文字列                             | -      | content                   |                            |
# | E4  | Write        | content が文字列でない・無い                 | -      | None                      |                            |
# | E5  | MultiEdit    | edits が組み立てられない（D2・D3）・空リスト | -      | None                      |                            |
# | E6  | Edit 系      | 要素が dict でない・new_string が文字列でない | -     | None                      |                            |
# | E7  | MultiEdit    | 正しい edits                                 | 空     | new_string を改行で連結   | 新規ファイルは断片で検査   |
# | E8  | MultiEdit    | 正しい edits                                 | あり   | 順に置換した全文          |                            |
# | E9  | MultiEdit    | 途中の edit が一致しない                     | あり   | None                      | ツール側の一致を排除できない |
# | E10 | Edit         | replace_all が True 以外（"yes"）            | あり   | 最初の 1 件だけ置換       | `is True` で判定           |

"""edit_text のテスト。

Edit/Write 系の入力を適用した後の全文を組み立て、組み立てられないときは None を返して
呼び出し側（conditional_protection）に fail-closed させることを確かめる。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from claq.hooks import edit_text

_CAP = edit_text.FULL_TEXT_MAX_BYTES


@pytest.mark.parametrize(
    "make_path",
    [
        pytest.param(lambda tmp: "bad\x00name", id="A1-unresolvable"),
        pytest.param(lambda tmp: str(tmp / "missing.cfg"), id="A2-missing"),
        pytest.param(lambda tmp: str(tmp), id="A3-directory"),
    ],
)
def test_read_current_text_returns_empty_when_unreadable(tmp_path: Path, make_path) -> None:
    """A1, A2, A3: 解決できない・存在しない・ディレクトリのパスは新規ファイルと同じく空文字列を返す。"""
    assert edit_text.read_current_text(make_path(tmp_path)) == ""


def test_read_current_text_keeps_newlines_and_replaces_invalid_bytes(tmp_path: Path) -> None:
    """A4: CRLF と単独 CR を変換せずに読み、UTF-8 として不正なバイトは置換文字にする。"""
    target = tmp_path / "config"
    target.write_bytes(b"[a]\r\nk = v\rw\n\xff")

    assert edit_text.read_current_text(str(target)) == "[a]\r\nk = v\rw\n�"


def test_read_current_text_reads_one_char_past_the_cap(tmp_path: Path) -> None:
    """A5: 上限を超える内容は上限より 1 文字多く読み、呼び出し側が長さで上限超えを検出できる。"""
    target = tmp_path / "big"
    target.write_text("x" * (_CAP + 10), encoding="utf-8")

    assert len(edit_text.read_current_text(str(target))) == _CAP + 1


@pytest.mark.parametrize(
    "old",
    [
        pytest.param(None, id="B1-not-str"),
        pytest.param("", id="B2-empty"),
        pytest.param("zzz", id="B3-absent"),
    ],
)
def test_apply_edit_rejects_unusable_old_string(old: object) -> None:
    """B1, B2, B3: 置換対象が文字列でない・空・全文に無いなら None を返す。"""
    assert edit_text._apply_edit("abc", old, "x", replace_all=False) is None


@pytest.mark.parametrize(
    ("replace_all", "expected"),
    [
        pytest.param(False, "Xaa", id="B4-first-only"),
        pytest.param(True, "XXX", id="B5-all"),
    ],
)
def test_apply_edit_replaces_first_or_all(replace_all: bool, expected: str) -> None:
    """B4, B5: replace_all が False なら最初の 1 件、True なら全件を置換する。"""
    assert edit_text._apply_edit("aaa", "a", "X", replace_all=replace_all) == expected


@pytest.mark.parametrize(
    ("grow_to", "expected_len"),
    [
        pytest.param(_CAP, _CAP, id="B6-exactly-cap"),
        pytest.param(_CAP + 1, None, id="B7-over-cap"),
    ],
)
def test_apply_edit_caps_the_result_length(grow_to: int, expected_len: int | None) -> None:
    """B6, B7: 置換後の長さがちょうど上限なら全文を返し、1 文字でも超えれば None を返す。"""
    result = edit_text._apply_edit("ab", "a", "a" * (grow_to - 1), replace_all=True)

    assert (None if result is None else len(result)) == expected_len


@pytest.mark.parametrize(
    ("tool_name", "expected"),
    [
        pytest.param("Write", True, id="C1-Write"),
        pytest.param("write", True, id="C1-lower"),
        pytest.param("WRITE", True, id="C1-upper"),
        pytest.param("Edit", False, id="C2-Edit"),
        pytest.param("MultiEdit", False, id="C2-MultiEdit"),
        pytest.param("apply_patch", False, id="C2-apply_patch"),
    ],
)
def test_is_write_tool(tool_name: str, expected: bool) -> None:
    """C1, C2: 正規化後の名前が Write のツールだけを Write 系と判定する。"""
    assert edit_text.is_write_tool(tool_name) is expected


@pytest.mark.parametrize("tool_name", [pytest.param("MultiEdit", id="D1-MultiEdit"), pytest.param("multiedit", id="D1-lower")])
def test_edit_entries_returns_multiedit_edits_up_to_the_limit(tool_name: str) -> None:
    """D1: MultiEdit の edits は MAX_EDITS 件ちょうどまでそのまま返す。"""
    edits = [{"old_string": "a", "new_string": "b"}] * edit_text.MAX_EDITS

    assert edit_text.edit_entries(tool_name, {"edits": edits}) == edits


@pytest.mark.parametrize(
    "container",
    [
        pytest.param({"edits": [{}] * (edit_text.MAX_EDITS + 1)}, id="D2-over-limit"),
        pytest.param({}, id="D3-missing"),
        pytest.param({"edits": {"old_string": "a"}}, id="D3-not-list"),
    ],
)
def test_edit_entries_rejects_unbuildable_multiedit(container: dict) -> None:
    """D2, D3: 件数が MAX_EDITS を超える、または edits が無い・list でない MultiEdit は None を返す。"""
    assert edit_text.edit_entries("MultiEdit", container) is None


@pytest.mark.parametrize("tool_name", [pytest.param("Edit", id="D4-Edit"), pytest.param("search_replace", id="D4-search_replace")])
def test_edit_entries_wraps_single_edit_container(tool_name: str) -> None:
    """D4: Edit 系はコンテナ自身を 1 件の Edit として返す。"""
    container = {"old_string": "a", "new_string": "b"}

    assert edit_text.edit_entries(tool_name, container) == [container]


@pytest.mark.parametrize(
    ("tool_name", "container"),
    [
        pytest.param("apply_patch", {"input": "*** Begin Patch"}, id="E1-apply_patch"),
        pytest.param("Edit", "old -> new", id="E2-not-dict"),
        pytest.param("Write", {"content": 1}, id="E4-content-not-str"),
        pytest.param("Write", {}, id="E4-content-missing"),
        pytest.param("MultiEdit", {"edits": [{}] * (edit_text.MAX_EDITS + 1)}, id="E5-over-limit"),
        pytest.param("MultiEdit", {"edits": "x"}, id="E5-not-list"),
        pytest.param("MultiEdit", {"edits": []}, id="E5-empty"),
        pytest.param("MultiEdit", {"edits": ["a"]}, id="E6-item-not-dict"),
        pytest.param("Edit", {"old_string": "a", "new_string": None}, id="E6-new-not-str"),
    ],
)
def test_text_after_edit_returns_none_when_full_text_cannot_be_built(tool_name: str, container: object) -> None:
    """E1, E2, E4, E5, E6: 全文を組み立てられない入力は None を返し、呼び出し側に fail-closed させる。"""
    assert edit_text.text_after_edit(tool_name, container, "a = 1\n") is None


def test_text_after_edit_returns_write_content() -> None:
    """E3: Write は content をそのまま置換後の全文にする。"""
    assert edit_text.text_after_edit("Write", {"content": "new\n"}, "old\n") == "new\n"


_EDITS = {"edits": [{"old_string": "a", "new_string": "b"}, {"old_string": "b = 1", "new_string": "c = 2"}]}


@pytest.mark.parametrize(
    ("before", "expected"),
    [
        pytest.param("", "b\nc = 2", id="E7-empty-before"),
        pytest.param("a = 1\n", "c = 2\n", id="E8-applied-in-order"),
        pytest.param("x = 1\n", None, id="E9-no-match"),
    ],
)
def test_text_after_edit_applies_multiedit(before: str, expected: str | None) -> None:
    """E7, E8, E9: 空のファイルでは new_string を改行で連結し、内容があれば順に置換し、一致しない edit があれば None を返す。"""
    assert edit_text.text_after_edit("MultiEdit", _EDITS, before) == expected


def test_text_after_edit_replaces_all_only_when_flag_is_true() -> None:
    """E10: replace_all が True でない値（"yes"）なら最初の 1 件だけを置換する。"""
    container = {"old_string": "a", "new_string": "b", "replace_all": "yes"}

    assert edit_text.text_after_edit("Edit", container, "a a") == "b a"
