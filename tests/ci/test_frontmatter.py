# デシジョンテーブル
#
# A. 関数: claq_dev.frontmatter.split_frontmatter
# | ID | content                                         | 期待値                                 | 備考                         |
# |----|-------------------------------------------------|----------------------------------------|------------------------------|
# | A1 | 列 0 の `---` 2 行に挟まれた行                  | 挟まれた部分                           |                              |
# | A2 | フェンスが隣り合う                              | ""                                     |                              |
# | A3 | BOM・CRLF・単独 CR                              | 除去・正規化してから切り出す           |                              |
# | A4 | フェンス行の行末に空白                          | フェンスとみなす                       | 誤認の原因は行頭側にしか無い |
# | A5 | 先頭行が `---` だけの行でない（`---extra` 含む） | MissingFrontmatterError（開始）        |                              |
# | A6 | 終了フェンスが無い（インデント付き `---` だけ）  | FrontmatterError（終了）               | 列 0 を要求する              |
# | A7 | ブロックスカラー内のインデント付き `---`        | 中身として残し、後続キーも frontmatter | 必須キーを本文へ落とさない   |
# | A8 | 例外の型                                        | Missing ⊂ FrontmatterError ⊂ ValueError |                             |
#
# B. 関数: claq_dev.frontmatter._resolve_plain（プレーンスカラーの型解決）
# | ID | プレーンスカラー                                       | 期待値          | 備考                       |
# |----|--------------------------------------------------------|-----------------|----------------------------|
# | B1 | 符号付きを含む 10 進整数                               | int             | 1 / 0 は bool にしない     |
# | B2 | 小数・指数                                             | float           |                            |
# | B3 | true / True / TRUE、false / False / FALSE              | bool            | 完全一致のみ               |
# | B4 | ~ / null / Null / NULL                                 | None            |                            |
# | B5 | yes / no / on / off / y / n                            | str             | YAML 1.2 core に合わせる   |
# | B6 | 規則外の数値風・時刻・日付・全角数字・URL・- 始まり    | str             |                            |
# | B7 | `: ` を含む / `:` で終わる                             | FrontmatterError |                           |
# | B8 | & * ! ` @ % で始まる値・キー                           | FrontmatterError | アンカー・タグ・予約記号  |
#
# C. 関数: claq_dev.frontmatter._strip_comment / _is_comment_start
# | ID | 値                                           | 期待値                    | 備考 |
# |----|----------------------------------------------|---------------------------|------|
# | C1 | 空白・タブ直後の `#`                         | `#` 以降を落とす          |      |
# | C2 | 空白の無い `#`                               | 値に残す                  |      |
# | C3 | 引用符・フロー・ブロックヘッダの後ろの `#`  | コメントとして落とす      |      |
# | C4 | コメントより後ろの `:`                       | キー区切りにしない        |      |
#
# D. 関数: claq_dev.frontmatter._read_quoted（_read_single_quoted / _read_double_quoted / _read_escape）
# | ID | 引用符付きスカラー                                 | 期待値               | 備考                   |
# |----|----------------------------------------------------|----------------------|------------------------|
# | D1 | 単一引用符（空・`''`・バックスラッシュ・前後空白）  | 文字どおりの str     |                        |
# | D2 | 数値・bool に見える引用符付き                      | str（型解決しない）  |                        |
# | D3 | 二重引用符の単純エスケープ                          | 対応する文字         | \n \t \r \b \f \0 \" \/ \\ |
# | D4 | \xHH / \uHHHH                                      | 対応する文字         |                        |
# | D5 | 閉じていない（値・キー）                           | FrontmatterError     |                        |
# | D6 | 未サポート・16 進不正・桁不足・途中で終わるエスケープ | FrontmatterError   |                        |
# | D7 | 閉じた後に余分なトークン（値・キー）               | FrontmatterError     | _ensure_no_trailing    |
#
# E. 関数: claq_dev.frontmatter._Parser._read_flow（シーケンス / マッピング / 要素 / キー）
# | ID  | フローコレクション                              | 期待値           | 備考                   |
# |-----|-------------------------------------------------|------------------|------------------------|
# | E1  | シーケンス（空・空白だけ・末尾カンマ・詰めた区切り・型混在） | list   | 末尾カンマは pyyaml 互換 |
# | E2  | マッピング（空・末尾カンマ・引用キー・値にフロー） | dict          |                        |
# | E3  | 相互ネスト・20 段ネスト                         | 入れ子の値       |                        |
# | E4  | 閉じ括弧が無い                                  | FrontmatterError |                        |
# | E5  | 区切りが不正（別の閉じ括弧・カンマ無し）        | FrontmatterError |                        |
# | E6  | 空の要素                                        | FrontmatterError |                        |
# | E7  | フロー内の暗黙マップ                            | FrontmatterError |                        |
# | E8  | マッピングのキーが空・`:` が続かない・予約記号  | FrontmatterError |                        |
# | E9  | マッピングのキー重複                            | FrontmatterError |                        |
#
# F. 関数: claq_dev.frontmatter._render_block_scalar / _fold_lines / _collect_block_lines
# | ID | ブロックスカラー                                | 期待値                                   | 備考                     |
# |----|-------------------------------------------------|------------------------------------------|--------------------------|
# | F1 | `|` と chomping（clip / - / +）                 | 改行を保ち、末尾改行を 1 / 0 / 全部     |                          |
# | F2 | `>` と chomping                                 | 通常行は空白 1 個で畳む                  |                          |
# | F3 | `>` で空行 k 個を挟む                           | 改行 k 個                                |                          |
# | F4 | `>` で深いインデントの行を挟む                  | 畳まず改行を残す                         |                          |
# | F5 | 本文の最初の行が深い                            | その桁を本文のインデントにする           |                          |
# | F6 | 本文が無い（次行が浅い）                        | ""                                       |                          |
# | F7 | 明示インデント指示子                            | FrontmatterError                         | 未サポート               |
# | F8 | 本文の途中で最初の行より浅い行                  | FrontmatterError                         |                          |
#
# G. クラス: claq_dev.frontmatter._Parser（文書全体の構造）
# | ID  | 文書                                               | 期待値                          | 備考                          |
# |-----|----------------------------------------------------|---------------------------------|-------------------------------|
# | G1  | 空・空行とコメントだけ                             | None                            |                               |
# | G2  | 最上位がスカラー・フロー・ブロックスカラー          | その値                          |                               |
# | G3  | 数値・bool に見えるキー・引用キー・空キー          | キーは常に str                  |                               |
# | G4  | 空行と行全体コメントを挟む                         | 読み飛ばす                      |                               |
# | G5  | ネストしたマッピング（戻り・3 段・子の幅・32 段）  | 入れ子の dict                   |                               |
# | G6  | 値が空・コメントだけ                               | None                            |                               |
# | G7  | ブロックシーケンス（最上位・キー配下・コンパクトマップ・ネスト・裸の -・広い空白） | list |                     |
# | G8  | 複数行プレーンスカラー                             | 空白 1 個で連結し、空行・コメント行・浅い行で終わる |           |
# | G9  | インデントにタブ                                   | FrontmatterError                |                               |
# | G10 | インデントが階層と合わない・最上位より浅い行       | FrontmatterError                |                               |
# | G11 | マッピングの行に `:` が無い                        | FrontmatterError                | 後続行を黙って捨てない        |
# | G12 | ブロックマッピングのキー重複                       | FrontmatterError                | パーサ差分を作らない          |
# | G13 | 複合キー（`? `）                                   | FrontmatterError                |                               |
# | G14 | シーケンスの後に `- ` で始まらない行・桁違いの要素・親キーと同じ桁のシーケンス | FrontmatterError |              |
# | G15 | 複数ドキュメント（`---`）                          | FrontmatterError                |                               |
#
# H. 軸: split_frontmatter → parse_yaml の実データ相当
# | ID | frontmatter                     | 期待値                                | 備考                 |
# |----|---------------------------------|---------------------------------------|----------------------|
# | H1 | SKILL.md の代表的なキー一式     | 各キーの値と型                        |                      |
# | H2 | 折り畳みの description          | 末尾改行を残す                        | 呼び出し元で strip   |

"""claq_dev.frontmatter の単体テスト。"""

from __future__ import annotations

import pytest

from claq_dev.frontmatter import (
    FrontmatterError,
    MissingFrontmatterError,
    parse_yaml,
    split_frontmatter,
)


def _value_of_a(text: str) -> object:
    """``text`` を解析し、キー ``a`` だけを持つ mapping であることを確かめて値を返す。"""
    result = parse_yaml(text)
    assert isinstance(result, dict)
    assert list(result) == ["a"]
    return result["a"]


def _nested_list(levels: int) -> list[object]:
    """``levels`` 段だけ入れ子にした空リストを返す（``levels=2`` なら ``[[]]``）。"""
    value: list[object] = []
    for _ in range(levels - 1):
        value = [value]
    return value


def _assert_rejected(text: str) -> None:
    """``text`` の解析が FrontmatterError になる（部分結果を返さない）ことを確かめる。"""
    with pytest.raises(FrontmatterError):
        parse_yaml(text)


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        pytest.param("---\nname: x\n---\nbody\n", "name: x", id="A1-block-between-fences"),
        pytest.param("---\na: 1\nb: 2\n---\n", "a: 1\nb: 2", id="A1-multiline"),
        pytest.param("---\n---\n", "", id="A2-empty-block"),
        pytest.param("\ufeff---\r\nname: x\r\n---\r\nbody", "name: x", id="A3-bom-and-crlf"),
        pytest.param("---\ra: 1\r---\rbody", "a: 1", id="A3-lone-cr"),
        pytest.param("---  \nname: x\n---  \n", "name: x", id="A4-trailing-spaces-on-fence"),
    ],
)
def test_split_frontmatter_returns_block(content: str, expected: str) -> None:
    """A1, A2, A3, A4: BOM 除去と改行正規化のあと、列 0 のフェンスに挟まれた部分だけを返す。"""
    assert split_frontmatter(content) == expected


@pytest.mark.parametrize(
    ("content", "error", "message"),
    [
        pytest.param("name: x\n---\n", MissingFrontmatterError, "開始", id="A5-missing-start-fence"),
        pytest.param("---extra\nname: x\n---\n", MissingFrontmatterError, "開始", id="A5-fence-with-trailing-text"),
        pytest.param("---\nname: x\nbody\n", FrontmatterError, "終了", id="A6-missing-end-fence"),
        pytest.param("---\nname: x\n  ---\n", FrontmatterError, "終了", id="A6-indented-dashes-are-not-fence"),
    ],
)
def test_split_frontmatter_rejects(content: str, error: type[FrontmatterError], message: str) -> None:
    """A5, A6: フェンスが欠ける・列 0 の ``---`` だけの行でない入力は、欠けた側のフェンスを示す例外にする。"""
    with pytest.raises(error, match=message):
        split_frontmatter(content)


def test_split_frontmatter_keeps_indented_dashes_inside_block_scalar() -> None:
    """A7: ブロックスカラー内の ``---`` で frontmatter が途中終了しない。

    列 0 を要求しない照合では ``  ---`` で切られ、``name`` と ``tools`` が本文へ落ちて
    frontmatter を読む側（validate_agents 等）から必須キーが黙って消える。
    """
    content = "---\ndescription: |\n  ---\nname: x\ntools: Read\n---\nbody\n"

    assert split_frontmatter(content) == "description: |\n  ---\nname: x\ntools: Read"
    assert parse_yaml(split_frontmatter(content)) == {"description": "---\n", "name": "x", "tools": "Read"}


def test_split_frontmatter_errors_derive_from_frontmatter_error() -> None:
    """A8: MissingFrontmatterError は FrontmatterError（ひいては ValueError）派生である。"""
    assert issubclass(MissingFrontmatterError, FrontmatterError)
    assert issubclass(FrontmatterError, ValueError)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        *(pytest.param(f"a: {raw}", value, id=f"B1-{raw}") for raw, value in [("1", 1), ("0", 0), ("123", 123), ("-7", -7), ("+7", 7)]),
        *(
            pytest.param(f"a: {raw}", value, id=f"B2-{raw}")
            for raw, value in [("1.5", 1.5), ("1.", 1.0), (".5", 0.5), ("-0.25", -0.25), ("1.5e3", 1500.0), ("2e3", 2000.0)]
        ),
        *(pytest.param(f"a: {raw}", raw.lower() == "true", id=f"B3-{raw}") for raw in ["true", "True", "TRUE", "false", "False", "FALSE"]),
        *(pytest.param(f"a: {raw}", None, id=f"B4-{raw}") for raw in ["~", "null", "Null", "NULL"]),
        *(pytest.param(f"a: {raw}", raw, id=f"B5-{raw}") for raw in ["yes", "no", "on", "off", "Yes", "No", "On", "Off", "y", "n"]),
        *(
            pytest.param(f"a: {raw}", raw, id=f"B6-{raw}")
            for raw in ["maybe", "-bad", "0x1f", "1_000", ".inf", "12:30", "2026-08-09", "2つの出力を比較する", "２", "https://example.com/x"]
        ),
    ],
)
def test_plain_scalar_type_resolution(text: str, expected: object) -> None:
    """B1, B2, B3, B4, B5, B6: プレーンスカラーを想定どおりの値と型へ解決する（1 / 0 や yes / no は bool にならない）。"""
    value = _value_of_a(text)

    assert value == expected
    assert type(value) is type(expected)


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("a: foo: bar", id="B7-colon-in-plain"),
        pytest.param("a: foo:", id="B7-trailing-colon-in-plain"),
        pytest.param("a: &anchor", id="B8-anchor"),
        pytest.param("a: *alias", id="B8-alias"),
        pytest.param("a: !!str x", id="B8-tag"),
        pytest.param("&anchor: 1", id="B8-anchor-key"),
        pytest.param("a: `code` x", id="B8-reserved-backtick"),
        pytest.param("a: @x", id="B8-reserved-at"),
        pytest.param("a: %x", id="B8-reserved-percent"),
    ],
)
def test_plain_scalar_rejects_colon_and_reserved_prefix(text: str) -> None:
    """B7, B8: プレーンスカラーの `:`、アンカー・エイリアス・タグ・予約記号で始まる値やキーは FrontmatterError にする。"""
    _assert_rejected(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("a: v # note", "v", id="C1-space"),
        pytest.param("a: v\t# note", "v", id="C1-tab"),
        pytest.param("a: v   # note # more", "v", id="C1-first-comment-wins"),
        pytest.param("a: 1 # note", 1, id="C1-before-type-resolution"),
        pytest.param("a: issue#123", "issue#123", id="C2-no-space"),
        pytest.param('a: "v # x"', "v # x", id="C3-inside-double-quote"),
        pytest.param("a: 'v # x'", "v # x", id="C3-inside-single-quote"),
        pytest.param('a: "x" # note', "x", id="C3-after-quote"),
        pytest.param("a: [1, 2] # note", [1, 2], id="C3-after-flow"),
        pytest.param("a: | # note\n  x", "x\n", id="C3-after-block-header"),
    ],
)
def test_comment_stripping(text: str, expected: object) -> None:
    """C1, C2, C3: 空白・タブ直後の # 以降を落とし、引用符内や空白の無い # は値として残す。"""
    assert _value_of_a(text) == expected


def test_colon_after_comment_is_not_a_key_separator() -> None:
    """C4: コメントより後ろの `:` はキー区切りにしない（最上位ならスカラー、マッピング内なら `:` 欠落）。"""
    assert parse_yaml("plain # note: x") == "plain"
    _assert_rejected("a: 1\nb # note: c")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("a: ''", "", id="D1-empty-single"),
        pytest.param("a: 'plain'", "plain", id="D1-single"),
        pytest.param("a: 'it''s'", "it's", id="D1-doubled-quote"),
        pytest.param(r"a: 'back\slash'", r"back\slash", id="D1-backslash-is-literal"),
        pytest.param("a: '  padded  '", "  padded  ", id="D1-padding-kept"),
        pytest.param('a: ""', "", id="D2-empty-double"),
        pytest.param('a: "plain"', "plain", id="D2-double"),
        pytest.param("a: '123'", "123", id="D2-single-number"),
        pytest.param('a: "123"', "123", id="D2-double-number"),
        pytest.param('a: "true"', "true", id="D2-double-bool"),
        *(
            pytest.param(f'a: "x\\{escape}y"', f"x{char}y", id=f"D3-{escape}")
            for escape, char in [("t", "\t"), ("n", "\n"), ("r", "\r"), ("b", "\b"), ("f", "\f"), ("0", "\0"), ('"', '"'), ("/", "/"), ("\\", "\\")]
        ),
        pytest.param(r'a: "hex\x41here"', "hexAhere", id="D4-hex"),
        pytest.param(r'a: "uni\u00e9here"', "unié" + "here", id="D4-unicode"),
    ],
)
def test_quoted_scalars(text: str, expected: str) -> None:
    """D1, D2, D3, D4: 引用符付きスカラーは型解決せず、二重引用符だけがエスケープを解釈する。"""
    assert _value_of_a(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("a: 'unterminated", id="D5-single"),
        pytest.param('a: "unterminated', id="D5-double"),
        pytest.param("'unterminated: 1", id="D5-single-key"),
        pytest.param('"abc', id="D5-double-in-key-scan"),
        pytest.param(r'a: "bad\qescape"', id="D6-unknown-escape"),
        pytest.param(r'a: "bad\xZZhex"', id="D6-bad-hex"),
        pytest.param(r'a: "short\x4"', id="D6-short-hex"),
        pytest.param(r'a: "short\u12"', id="D6-short-unicode"),
        pytest.param('a: "trailing\\', id="D6-ends-in-escape"),
        pytest.param('a: "x" junk', id="D7-after-value"),
        pytest.param("'a' b: 1", id="D7-after-key"),
    ],
)
def test_quoted_scalars_reject_malformed(text: str) -> None:
    """D5, D6, D7: 閉じていない引用符・解釈できないエスケープ・閉じた後の余分なトークンは FrontmatterError にする。"""
    _assert_rejected(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("a: [Read, Write]", ["Read", "Write"], id="E1-items"),
        pytest.param("a: []", [], id="E1-empty"),
        pytest.param("a: [ ]", [], id="E1-blank"),
        pytest.param("a: [1, 2,]", [1, 2], id="E1-trailing-comma"),
        pytest.param("a: [1,2]", [1, 2], id="E1-no-space"),
        pytest.param("a: ['x', \"y\"]", ["x", "y"], id="E1-quoted"),
        pytest.param("a: [true, null, 1.5]", [True, None, 1.5], id="E1-typed"),
        pytest.param("a: {}", {}, id="E2-empty"),
        pytest.param("a: {k: v}", {"k": "v"}, id="E2-pair"),
        pytest.param("a: {k: 1,}", {"k": 1}, id="E2-trailing-comma"),
        pytest.param("a: {'k k': 1}", {"k k": 1}, id="E2-quoted-key"),
        pytest.param("a: {k: v, j: [1, 2]}", {"k": "v", "j": [1, 2]}, id="E2-flow-value"),
        pytest.param("a: [[1], {k: 2}]", [[1], {"k": 2}], id="E3-mixed"),
        pytest.param("a: " + "[" * 20 + "]" * 20, _nested_list(20), id="E3-twenty-levels"),
    ],
)
def test_flow_collections(text: str, expected: object) -> None:
    """E1, E2, E3: フローシーケンスとフローマッピングを相互ネスト込みで解析する。"""
    assert _value_of_a(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("a: [", id="E4-open"),
        pytest.param("a: [1", id="E4-after-item"),
        pytest.param("a: [1,", id="E4-after-comma"),
        pytest.param("a: {", id="E4-mapping-open"),
        pytest.param("a: {k:", id="E4-mapping-after-colon"),
        pytest.param("name: x\nbroken: [\nkind: y", id="E4-no-multiline-flow"),
        pytest.param("a: [1}", id="E5-wrong-close"),
        pytest.param('a: ["x" "y"]', id="E5-missing-comma"),
        pytest.param("a: [1] junk", id="E5-trailing-token"),
        pytest.param("a: [,]", id="E6-leading-empty"),
        pytest.param("a: [a,,b]", id="E6-double-comma"),
        pytest.param("a: [a: 1]", id="E7-implicit-map"),
        pytest.param("a: [a:]", id="E7-implicit-map-trailing-colon"),
        pytest.param("a: {: 1}", id="E8-empty-key"),
        pytest.param("a: {k", id="E8-key-without-colon"),
        pytest.param("a: {k}", id="E8-key-then-close"),
        pytest.param("a: {&x: 1}", id="E8-reserved-key"),
        pytest.param("a: {k: 1, k: 2}", id="E9-duplicate-key"),
    ],
)
def test_flow_collections_reject_malformed(text: str) -> None:
    """E4, E5, E6, E7, E8, E9: 閉じない・区切り不正・空要素・暗黙マップ・不正なキー・キー重複のフローは FrontmatterError にする。"""
    _assert_rejected(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("a: |\n  x\n  y", "x\ny\n", id="F1-literal-clip"),
        pytest.param("a: |-\n  x\n  y", "x\ny", id="F1-literal-strip"),
        pytest.param("a: |+\n  x\n\nb: 1", "x\n\n", id="F1-literal-keep"),
        pytest.param("a: |\n  x\n\n\nb: 1", "x\n", id="F1-literal-clip-trailing-blanks"),
        pytest.param("a: |\n  x\n\n  y", "x\n\ny\n", id="F1-literal-inner-blank"),
        pytest.param("a: >\n  x\n  y", "x y\n", id="F2-folded-clip"),
        pytest.param("a: >-\n  x\n  y", "x y", id="F2-folded-strip"),
        pytest.param("a: >+\n  x\n\nb: 1", "x\n\n", id="F2-folded-keep"),
        pytest.param("a: >\n  x\n\n  y", "x\ny\n", id="F3-one-blank"),
        pytest.param("a: >\n  x\n\n\n  y", "x\n\ny\n", id="F3-two-blanks"),
        pytest.param("a: >\n  x\n   y\n  z", "x\n y\nz\n", id="F4-deeper-line"),
        pytest.param("a: >\n  x\n\n   y", "x\n\n y\n", id="F4-blank-then-deeper"),
        pytest.param("a: >\n  x\n   y\n\n  z", "x\n y\n\nz\n", id="F4-deeper-blank-normal"),
        pytest.param("a: |\n    deep", "deep\n", id="F5-first-line-indent"),
        pytest.param("a: >\nb: 1", "", id="F6-folded-empty"),
        pytest.param("a: |\nb: 1", "", id="F6-literal-empty"),
    ],
)
def test_block_scalars(text: str, expected: str) -> None:
    """F1, F2, F3, F4, F5, F6: ブロックスカラーの折り畳みとチョンピングが pyyaml 準拠になり、浅い行で終わる。"""
    assert parse_yaml(text)["a"] == expected


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("a: >2\n  x", id="F7-folded-indent-indicator"),
        pytest.param("a: |2-\n  x", id="F7-literal-indent-and-chomp"),
        pytest.param("a: |\n    x\n  y", id="F8-partial-dedent"),
    ],
)
def test_block_scalars_reject_unsupported(text: str) -> None:
    """F7, F8: 明示インデント指示子と、本文の途中で最初の行より浅い行は FrontmatterError にする。"""
    _assert_rejected(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("", None, id="G1-empty-document"),
        pytest.param("\n\n# only a comment\n\n", None, id="G1-blank-and-comment-only"),
        pytest.param("plain text", "plain text", id="G2-toplevel-scalar"),
        pytest.param("{k: v}", {"k": "v"}, id="G2-toplevel-flow-mapping"),
        pytest.param(">\n  a\n  b", "a b\n", id="G2-toplevel-folded-block-scalar"),
        pytest.param("|\n  a\n  b", "a\nb\n", id="G2-toplevel-literal-block-scalar"),
        pytest.param("1: x\nname: a", {"1": "x", "name": "a"}, id="G3-numeric-key"),
        pytest.param("true: x", {"true": "x"}, id="G3-bool-like-key"),
        pytest.param("'a b': 1", {"a b": 1}, id="G3-single-quoted-key"),
        pytest.param('"a:b": 1', {"a:b": 1}, id="G3-double-quoted-key"),
        pytest.param(": v", {"": "v"}, id="G3-empty-key"),
        pytest.param("# lead\na: 1\n  # inner\nb: 2", {"a": 1, "b": 2}, id="G4-full-line-comments"),
        pytest.param("a: 1\n   # inner comment\nb: 2", {"a": 1, "b": 2}, id="G4-indented-inner-comment"),
        pytest.param("\na: 1\n\n", {"a": 1}, id="G4-surrounding-blank-lines"),
        pytest.param("a: 1\n\n\nb: 2", {"a": 1, "b": 2}, id="G4-blank-lines-between"),
        pytest.param("metadata:\n  owner: team-a", {"metadata": {"owner": "team-a"}}, id="G5-nested-does-not-leak"),
        pytest.param("a:\n  b: 1\nc: 2", {"a": {"b": 1}, "c": 2}, id="G5-resumes-after-nested"),
        pytest.param("a:\n  b:\n    c: 1", {"a": {"b": {"c": 1}}}, id="G5-three-levels"),
        pytest.param("a:\n    b: 1\n    c: 2", {"a": {"b": 1, "c": 2}}, id="G5-indent-width-from-first-child"),
        pytest.param("a:", {"a": None}, id="G6-empty-value-at-end"),
        pytest.param("a:\nb: 1", {"a": None, "b": 1}, id="G6-empty-value-before-sibling"),
        pytest.param("a: # note\nb: 1", {"a": None, "b": 1}, id="G6-comment-only-value"),
        pytest.param("- a\n- b\n- 3", ["a", "b", 3], id="G7-toplevel-sequence"),
        pytest.param("a:\n  - x\n  - y\nb: 1", {"a": ["x", "y"], "b": 1}, id="G7-sequence-under-key"),
        pytest.param("- k: 1\n  j: 2\n- k: 3", [{"k": 1, "j": 2}, {"k": 3}], id="G7-compact-mapping"),
        pytest.param("-\n  - x", [["x"]], id="G7-nested-sequence"),
        pytest.param("-", [None], id="G7-bare-dash"),
        pytest.param("-   item", ["item"], id="G7-wide-dash-spacing"),
        pytest.param("a: foo\n  bar\n  baz", {"a": "foo bar baz"}, id="G8-multiline-plain-joined"),
        pytest.param("a: foo\n\nb: 1", {"a": "foo", "b": 1}, id="G8-stops-at-blank"),
        pytest.param("a: foo\n  # note\nb: 1", {"a": "foo", "b": 1}, id="G8-stops-at-comment"),
        pytest.param("- a\n  b", ["a b"], id="G8-in-sequence"),
    ],
)
def test_document_structure(text: str, expected: object) -> None:
    """G1, G2, G3, G4, G5, G6, G7, G8: 文書全体を想定どおりの最上位値へ解析する（キーは常に str）。"""
    assert parse_yaml(text) == expected


def test_deeply_nested_block_mapping_is_parsed() -> None:
    """G5: 32 段ネストのブロックマッピングを解析する。"""
    result = parse_yaml("\n".join(" " * level + "k:" for level in range(32)))
    for _ in range(32):
        assert isinstance(result, dict)
        result = result["k"]
    assert result is None


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("\ta: 1", id="G9-root"),
        pytest.param("a: 1\n\tb: 2", id="G9-entry"),
        pytest.param("a: b\n\tc", id="G9-continuation"),
        pytest.param("a:\n\tb: 1", id="G9-block-value"),
        pytest.param("a: |\n\tx", id="G9-block-scalar"),
        pytest.param("a: [1]\n  b: 2", id="G10-unexpected-indent"),
        pytest.param("a:\n  b: 1\n c: 2", id="G10-bad-dedent"),
        pytest.param("  a: 1\nb: 2", id="G10-shallower-than-root"),
        pytest.param("a: 1\nnocolon", id="G11-missing-colon"),
        pytest.param("name: x\nbad\n  deeper\n\n  more\nkind: y", id="G11-drops-deeper-lines"),
        pytest.param("a: 1\na: 2", id="G12-duplicate-key"),
        pytest.param("? a\n: b", id="G13-complex-key"),
        pytest.param("a: 1\n? b\n: c", id="G13-complex-key-entry"),
        pytest.param("- a\nb: 1", id="G14-entry-without-dash"),
        pytest.param("- [1]\n   - b", id="G14-bad-indent"),
        pytest.param("tools:\n- Read\n- Write", id="G14-sequence-at-key-column"),
        pytest.param("a: 1\n---\nb: 2", id="G15-multi-document"),
    ],
)
def test_malformed_structure_is_rejected(text: str) -> None:
    """G9, G10, G11, G12, G13, G14, G15: タブ・桁違い・`:` 欠落・キー重複・複合キー・崩れたシーケンス・複数ドキュメントは FrontmatterError にする。"""
    _assert_rejected(text)


def test_realistic_skill_frontmatter() -> None:
    """H1: 実データ相当の SKILL.md frontmatter を解析する。"""
    content = (
        "---\n"
        "name: sample-skill\n"
        "description: sample description\n"
        "license: MIT\n"
        "allowed-tools: [Read, Write]\n"
        "metadata:\n"
        "  owner: team-a\n"
        "compatibility: claude-code\n"
        "user-invocable: true\n"
        "---\n"
        "# Body\n"
    )
    expected = {
        "name": "sample-skill",
        "description": "sample description",
        "license": "MIT",
        "allowed-tools": ["Read", "Write"],
        "metadata": {"owner": "team-a"},
        "compatibility": "claude-code",
        "user-invocable": True,
    }

    assert parse_yaml(split_frontmatter(content)) == expected


def test_realistic_folded_description_needs_caller_strip() -> None:
    """H2: 折り畳み description は YAML 準拠で末尾改行を残す（呼び出し元で strip する前提）。"""
    content = "---\nname: sample-skill\ndescription: >\n  first line\n  second line\n---\n# Body\n"
    assert parse_yaml(split_frontmatter(content))["description"] == "first line second line\n"
