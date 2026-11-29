# デシジョンテーブル
#
# A. 関数: claq.lib.slim_text.compact_line（_strip_markdown_prefix を含む）
# | ID  | 空白を畳んだ後の行             | 長さ（上限比） | 期待値                     | 備考                                 |
# |-----|--------------------------------|----------------|----------------------------|--------------------------------------|
# | A1  | 空（空文字・空白だけ）         | 以下           | ""                         | `not line`                           |
# | A2  | ``` で始まる                   | 以下           | ""                         | コードフェンス行（言語名付きも）     |
# | A3  | `|` で始まる                   | 以下           | ""                         | 表の行                               |
# | A4  | `#` で始まる                   | 以下           | `#` 連続と直後の空白を除く |                                      |
# | A5  | `- ` / `* ` / `+ ` / `> `      | 以下           | 先頭 2 文字を除く          |                                      |
# | A6  | 数字 + `. ` / `) `             | 以下           | 先頭 3 文字を除く          |                                      |
# | A7  | 数字で始まるが `. `/`) ` 無し  | 以下           | そのまま                   | `line[1:3]` 不一致                   |
# | A8  | 記号なし（語間の空白が複数）   | 以下           | 空白を 1 つに畳む          | 言い回し・句読点は変えない           |
# | A9  | 記号なし                       | 超える         | 上限で切り末尾空白を除き `...` | rstrip してから付ける             |

"""slim_text モジュールのテスト。"""

from __future__ import annotations

import pytest

from claq.lib import slim_text


@pytest.mark.parametrize(
    ("text", "max_length", "expected"),
    [
        ("", 200, ""),
        ("   \t \n ", 200, ""),
        ("```", 200, ""),
        ("```py", 200, ""),
        ("| table |", 200, ""),
        ("# heading", 200, "heading"),
        ("#   heading", 200, "heading"),
        ("- item", 200, "item"),
        ("  -   item  ", 200, "item"),
        ("* item", 200, "item"),
        ("+ item", 200, "item"),
        ("> quote", 200, "quote"),
        ("1. numbered", 200, "numbered"),
        ("2)  x", 200, "x"),
        ("2024年 の話", 200, "2024年 の話"),
        ("まあ  設定を   変える？", 80, "まあ 設定を 変える？"),
        ("x" * 20, 10, "xxxxxxxxxx..."),
        ("abcd efgh", 5, "abcd..."),
    ],
    ids=["A1-empty", "A1-whitespace-only", "A2-fence", "A2-fence-lang", "A3-table",
         "A4-heading", "A4-heading-padded", "A5-dash", "A5-dash-padded", "A5-star", "A5-plus", "A5-quote",
         "A6-dot", "A6-paren-padded", "A7-digit-plain", "A8-wording-kept", "A9-trimmed", "A9-trailing-space-stripped"],
)
def test_compact_line(text: str, max_length: int, expected: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """A1, A2, A3, A4, A5, A6, A7, A8, A9: 空白を畳み行頭記号を落とし、上限を超えれば切って ``...`` を付ける。フェンスと表の行は空になる。"""
    monkeypatch.setattr(slim_text, "COMPACT_LINE_MAX_CHARS", max_length)
    assert slim_text.compact_line(text) == expected
