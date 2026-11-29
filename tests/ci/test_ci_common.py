# デシジョンテーブル
#
# A. 関数: claq_dev.ci_common.read_json
# | ID | ファイルの中身             | 期待値                              | 備考                     |
# |----|----------------------------|-------------------------------------|--------------------------|
# | A1 | 正しい JSON                | 値                                  |                          |
# | A2 | 壊れた JSON                | ファイル名付きの ValueError         |                          |
# | A3 | 解析が RecursionError      | ファイル名付きの ValueError         | 深すぎる入れ子           |
#
# B. 関数: claq_dev.ci_common.is_non_empty_string / is_non_empty_string_array
# | ID | 値                               | is_non_empty_string | is_non_empty_string_array | 備考 |
# |----|----------------------------------|---------------------|---------------------------|------|
# | B1 | 空白以外を含む文字列             | True                | False                     |      |
# | B2 | 空白だけの文字列                 | False               | False                     |      |
# | B3 | 文字列でない                     | False               | False                     |      |
# | B4 | 空白以外を含む文字列だけの配列   | False               | True                      |      |
# | B5 | 空配列                           | False               | False                     |      |
# | B6 | 空白だけの要素を含む配列         | False               | False                     |      |
#
# C. 関数: claq_dev.ci_common.report_errors / report_missing / read_or_report
# | ID | 入力                     | 期待値                                           | 備考 |
# |----|--------------------------|--------------------------------------------------|------|
# | C1 | report_errors に 0 件    | 何も出さず False                                 |      |
# | C2 | report_errors に複数件   | 各行を「エラー: 」付きで stderr に出し True      |      |
# | C3 | report_missing           | 見つからない旨を出して 1                         |      |
# | C4 | read_or_report 読める    | 本文                                             |      |
# | C5 | read_or_report 読めない  | label 付きのエラーを出して None                  |      |
#
# D. 関数: claq_dev.ci_common.list_markdown_files / list_subdirectories
# | ID | ディレクトリ                    | list_markdown_files   | list_subdirectories | 備考 |
# |----|---------------------------------|-----------------------|---------------------|------|
# | D1 | 無い                            | []                    | []                  |      |
# | D2 | .md・他拡張子・.md 名のディレクトリ | 直下の .md ファイルだけ | ディレクトリだけ  |      |
#
# E. 関数: claq_dev.ci_common.parse_validator_args
# | ID | argv                  | 期待値                         | 備考 |
# |----|-----------------------|--------------------------------|------|
# | E1 | 空                    | 各フラグが既定値（文字列）     |      |
# | E2 | --skills-dir X        | 指定値（_ はフラグで - になる） |      |
#
# F. 関数: claq_dev.ci_common.extract_frontmatter / frontmatter_or_report
# | ID | content                     | extract_frontmatter | frontmatter_or_report         | 備考 |
# |----|-----------------------------|---------------------|-------------------------------|------|
# | F1 | mapping の frontmatter      | 辞書                | 辞書（何も出さない）          |      |
# | F2 | frontmatter が無い          | None                | label 付きのエラーを出して None |    |
# | F3 | 重複キーで解析できない      | None                | label 付きのエラーを出して None |    |
# | F4 | mapping でない（リスト）    | None                | label 付きのエラーを出して None |    |
#
# G. 関数: claq_dev.ci_common.frontmatter_spelling_errors
# | ID | キー                                       | 期待値                 | 備考 |
# |----|--------------------------------------------|------------------------|------|
# | G1 | 既知フィールドの - を _ にした綴り         | 綴り違いとして 1 件    |      |
# | G2 | 既知フィールドそのもの・_ を含む未知キー   | 何も出さない           |      |

"""ci_common のテスト。"""

from __future__ import annotations

from pathlib import Path

import pytest

from claq_dev import ci_common


def test_read_json_parses_and_wraps_decode_errors(tmp_path: Path) -> None:
    """A1, A2: 正しい JSON は値を返し、壊れた JSON はファイル名付きの ValueError にする。"""
    path = tmp_path / "data.json"
    path.write_text('{"ok": true}', encoding="utf-8")
    assert ci_common.read_json(path) == {"ok": True}

    path.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="data.json の JSON 形式が不正です"):
        ci_common.read_json(path)


def test_read_json_wraps_too_deep_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A3: 深すぎる入れ子で JSON 解析が RecursionError を送出しても、ファイル名付きの ValueError にする。"""
    path = tmp_path / "hooks.json"
    path.write_text("[[[]]]", encoding="utf-8")

    def _raise_recursion(_text: str) -> object:
        """深い入れ子の JSON 解析と同じく RecursionError を送出する。"""
        raise RecursionError("maximum recursion depth exceeded")

    monkeypatch.setattr(ci_common.json, "loads", _raise_recursion)
    with pytest.raises(ValueError, match="hooks.json の JSON 形式が不正です"):
        ci_common.read_json(path)


@pytest.mark.parametrize(
    ("value", "is_string", "is_array"),
    [("x", True, False), (" ", False, False), (1, False, False), (["x", "y"], False, True), ([], False, False), (["x", " "], False, False)],
    ids=["B1-string", "B2-blank", "B3-not-string", "B4-array", "B5-empty-array", "B6-array-with-blank"],
)
def test_non_empty_predicates(value: object, is_string: bool, is_array: bool) -> None:
    """B1, B2, B3, B4, B5, B6: 空白だけの文字列・文字列以外・空配列・空白要素を含む配列を「空」と判定する。"""
    assert ci_common.is_non_empty_string(value) is is_string
    assert ci_common.is_non_empty_string_array(value) is is_array


def test_report_errors_writes_each_message(capsys: pytest.CaptureFixture[str]) -> None:
    """C1, C2: 0 件なら何も出さず False、1 件以上なら各行を「エラー: 」付きで stderr に出して True を返す。"""
    assert ci_common.report_errors([]) is False
    assert capsys.readouterr().err == ""

    assert ci_common.report_errors(["a", "b"]) is True
    assert capsys.readouterr().err.splitlines() == ["エラー: a", "エラー: b"]


def test_report_missing_returns_one(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    """C3: 検証対象が無いことを label 付きで出し、終了コード 1 を返す。"""
    assert ci_common.report_missing("skills ディレクトリ", tmp_path) == 1
    assert f"skills ディレクトリが見つかりません: {tmp_path}" in capsys.readouterr().err


def test_read_or_report_returns_text_or_none(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    """C4, C5: 読めれば本文を返し、読めなければ label 付きのエラーを出して None を返す。"""
    path = tmp_path / "a.md"
    path.write_text("本文", encoding="utf-8")
    assert ci_common.read_or_report(path, "a.md") == "本文"

    assert ci_common.read_or_report(tmp_path / "missing.md", "missing.md") is None
    assert "missing.md - ファイルの読み取りに失敗しました" in capsys.readouterr().err


def test_list_helpers_return_empty_for_missing_directory(tmp_path: Path) -> None:
    """D1: ディレクトリが無ければどちらも空リストを返す。"""
    assert ci_common.list_markdown_files(tmp_path / "missing") == []
    assert ci_common.list_subdirectories(tmp_path / "missing") == []


def test_list_helpers_filter_entries(tmp_path: Path) -> None:
    """D2: 直下の .md ファイルだけ・直下のディレクトリだけを返す。"""
    (tmp_path / "a.md").write_text("x", encoding="utf-8")
    (tmp_path / "b.txt").write_text("x", encoding="utf-8")
    (tmp_path / "dir.md").mkdir()

    assert ci_common.list_markdown_files(tmp_path) == [tmp_path / "a.md"]
    assert ci_common.list_subdirectories(tmp_path) == [tmp_path / "dir.md"]


@pytest.mark.parametrize(
    ("argv", "expected"),
    [([], "/default"), (["--skills-dir", "/given"], "/given")],
    ids=["E1-default", "E2-given"],
)
def test_parse_validator_args(argv: list[str], expected: str) -> None:
    """E1, E2: `skills_dir` は `--skills-dir` フラグになり、未指定なら既定値を文字列で返す。"""
    assert ci_common.parse_validator_args("d", argv, skills_dir=Path("/default")).skills_dir == expected


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("---\nname: a\n---\n", {"name": "a"}),
        ("本文だけ\n", None),
        ("---\nname: a\nname: b\n---\n", None),
        ("---\n- a\n---\n", None),
    ],
    ids=["F1-mapping", "F2-missing", "F3-duplicate-key", "F4-not-mapping"],
)
def test_extract_frontmatter_and_report(
    capsys: pytest.CaptureFixture[str], content: str, expected: dict[str, object] | None
) -> None:
    """F1, F2, F3, F4: mapping の frontmatter だけを辞書で返し、得られなければ label 付きのエラーを出して None を返す。"""
    assert ci_common.extract_frontmatter(content) == expected
    assert ci_common.frontmatter_or_report(content, "x.md") == expected
    assert ("x.md - フロントマターが無いか、解析できません" in capsys.readouterr().err) is (expected is None)


def test_frontmatter_spelling_errors_names_swapped_separator() -> None:
    """G1, G2: 既知フィールドの - を _ にした綴りだけを名指しし、既知フィールドそのものや未知キーは出さない。"""
    frontmatter = {"allowed_tools": "x", "allowed-tools": "x", "custom_key": "x"}

    assert list(ci_common.frontmatter_spelling_errors("a.md", frontmatter, frozenset({"allowed-tools"}))) == [
        "a.md - frontmatter の allowed_tools は allowed-tools の綴り違い（黙って無視される）"
    ]
