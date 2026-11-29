# デシジョンテーブル
#
# A. 関数: claq.hooks.commit_message._message_from_args
# | ID  | 引数トークン                                   | 期待値                   | 備考                                   |
# |-----|------------------------------------------------|--------------------------|----------------------------------------|
# | A1  | メッセージ指定なし（commit 以外の空引数を含む）| None                     | ループを抜けて None                    |
# | A2  | `--` の後ろにだけ `-m`                         | None                     | `--` 以降はパス指定                    |
# | A3  | `--message <値>`                               | 値                       |                                        |
# | A4  | 末尾の `--message`（値なし）                   | None                     | 次トークンが無い                       |
# | A5  | `--message=<値>`                               | 値                       |                                        |
# | A6  | `m` で終わる短形式＋別トークンの値（-m/-am/-qm）| 次トークン               | 結合短形式も `m` で終われば値を取る    |
# | A7  | `m` で終わる短形式に値を結合（-mmsg）          | `m` より後ろ             |                                        |
# | A8  | `m` で終わる短形式が末尾（値なし）             | None                     | 次トークンが無い                       |
# | A9  | 値を取る別の短形式に `m` を結合（-Cmain）      | None                     | short_option_flags が C で止まる       |
# | A10 | `m` で終わらない短形式・その値の後に `-m`      | 後ろの `-m` の値         | 走査を続ける                           |
# | A11 | `-m` を複数                                    | 最初の値                 | git は段落として連結する               |
#
# B. 関数: claq.hooks.commit_message.validate_commit_message
# | ID | メッセージ                         | 期待値                 | 備考                                     |
# |----|------------------------------------|------------------------|------------------------------------------|
# | B1 | 無い・空文字                       | []                     | `if not message`                         |
# | B2 | `$(` か `` ` `` で始まる           | []                     | 本文が実行時にしか決まらない             |
# | B3 | 複数行                             | 1 行目だけの指摘       | 本文の長さ・句点で件名を咎めない         |
#
# C. 関数: claq.hooks.commit_message._commit_message_issues
# | ID  | 件名                                              | 期待する指摘種別           | 備考                                 |
# |-----|---------------------------------------------------|----------------------------|--------------------------------------|
# | C1  | git 生成（Merge branch … / Revert "…"）           | []                         | 末尾句点があっても検査しない         |
# | C2  | 手書きの `Merge …`（git 生成の形でない）          | format                     |                                      |
# | C3  | autosquash の印（単独・重ね）＋正しい件名         | []                         | 印を外して検査                       |
# | C4  | autosquash の印＋誤った件名                       | 印の後ろへの指摘           |                                      |
# | C5  | conventional・小文字始まり・終端記号なし          | []                         | scope・`!` 付きも conventional       |
# | C6  | conventional でない                               | format                     | 大文字始まりの検査はしない           |
# | C7  | ちょうど 72 文字                                  | []                         | 境界値                               |
# | C8  | 73 文字以上                                       | length                     | 境界値                               |
# | C9  | 説明部の先頭が `Add` 形（英語のみ）               | capitalization             |                                      |
# | C10 | 説明部の先頭が略語・内部大文字・数字・日本語混在  | []                         | 小文字にできない語                   |
# | C11 | 末尾が `.` / `。` / `．`                          | punctuation                |                                      |

"""claq.hooks.commit_message のコミットメッセージ検証のテスト。"""

from __future__ import annotations

import pytest

from claq.hooks import commit_message, commit_risk

_LONG_UNCONVENTIONAL = "bad message with no conventional format and a very long subject line that keeps going."


def _commit_args(command: str) -> list[str]:
    """``command`` を commit 判定に通し、commit の引数トークンを返す。"""
    return commit_risk.parse_git_commit_command(command)[1]


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        pytest.param("git status", None, id="A1-not-a-commit"),
        pytest.param("git commit --amend --no-edit", None, id="A1-no-message-option"),
        pytest.param("git commit -- -m x", None, id="A2-after-end-of-options"),
        pytest.param('git commit --message "docs: separate value"', "docs: separate value", id="A3-long-option-separate-value"),
        pytest.param("git commit --message", None, id="A4-long-option-without-value"),
        pytest.param('git commit --message="docs: long form"', "docs: long form", id="A5-long-option-with-equals"),
        pytest.param('git commit -m "fix: don\'t crash"', "fix: don't crash", id="A6-apostrophe-inside-double-quotes"),
        pytest.param('git commit -am "Fix: Bad."', "Fix: Bad.", id="A6-combined-all-and-message"),
        pytest.param('git commit -qm "feat: quiet"', "feat: quiet", id="A6-combined-quiet-and-message"),
        pytest.param('git commit -m"feat: attached"', "feat: attached", id="A7-attached-value"),
        pytest.param("git commit -am", None, id="A8-missing-value"),
        pytest.param("git commit -Cmain", None, id="A9-value-of-another-short-option"),
        pytest.param("git commit -C HEAD -m 'fix: reuse'", "fix: reuse", id="A10-message-after-another-option-value"),
        pytest.param("git commit -v -m 'fix: verbose'", "fix: verbose", id="A10-message-after-flag-without-value"),
        pytest.param('git commit -m "feat!: drop python 3.11" -m "body."', "feat!: drop python 3.11", id="A11-first-message-only"),
    ],
)
def test_message_from_args(command: str, expected: str | None) -> None:
    """A1, A2, A3, A4, A5, A6, A7, A8, A9, A10, A11: commit 引数から最初の `-m` / `--message` の値を取り出し、無ければ None を返す。"""
    assert commit_message._message_from_args(_commit_args(command)) == expected


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        pytest.param("git commit -am", [], id="B1-missing-value"),
        pytest.param('git commit -m ""', [], id="B1-empty-message"),
        pytest.param("git commit -m \"$(cat <<'EOF'\nfix: x\nEOF\n)\"", [], id="B2-heredoc-command-substitution"),
        pytest.param("git commit -m `cat msg.txt`", [], id="B2-backtick-command-substitution"),
        pytest.param(f'git commit -m "fix: short subject\n\n{_LONG_UNCONVENTIONAL}"', [], id="B3-body-is-not-the-subject"),
        pytest.param('git commit -m "Bad subject\n\nfix: body"', ["format"], id="B3-subject-is-the-first-line"),
    ],
)
def test_validate_commit_message(command: str, expected: list[str]) -> None:
    """B1, B2, B3: メッセージが無い・コマンド置換なら指摘なし、それ以外は 1 行目だけを検査した指摘種別を返す。

    コマンド置換は本文が実行時にしか決まらず、字面（`$(cat <<`）を本文として検査すると毎回の commit で
    形式違反の警告が出る。
    """
    issues = commit_message.validate_commit_message(_commit_args(command))

    assert [issue["type"] for issue in issues] == expected


@pytest.mark.parametrize(
    ("subject", "expected"),
    [
        pytest.param("Merge branch 'feature' into main", [], id="C1-git-generated-merge"),
        pytest.param('Revert "feat: add x."', [], id="C1-git-generated-revert"),
        pytest.param("Merge the two parsers", ["format"], id="C2-hand-written-merge-wording"),
        pytest.param("fixup! feat: add app", [], id="C3-autosquash-fixup"),
        pytest.param("squash! fixup! feat: add app", [], id="C3-autosquash-stacked"),
        pytest.param("amend! Feat: Bad.", ["format", "punctuation"], id="C4-autosquash-checks-the-subject-behind-the-marker"),
        pytest.param("feat: add new feature", [], id="C5-lowercase-no-period"),
        pytest.param("feat(api)!: remove v1", [], id="C5-breaking-change-with-scope"),
        pytest.param("feat!: drop python 3.11", [], id="C5-breaking-change"),
        pytest.param("Fix: Bad.", ["format", "punctuation"], id="C6-unconventional-is-not-checked-for-case"),
        pytest.param("fix: " + "x" * 67, [], id="C7-exactly-72-chars"),
        pytest.param("fix: " + "x" * 68, ["length"], id="C8-73-chars"),
        pytest.param(_LONG_UNCONVENTIONAL, ["format", "length", "punctuation"], id="C8-unconventional-long-with-period"),
        pytest.param("feat(core): Add feature.", ["capitalization", "punctuation"], id="C9-capitalized-with-period"),
        pytest.param("fix: API key parsing", [], id="C10-acronym-cannot-be-lowercased"),
        pytest.param("docs: GitHub link", [], id="C10-name-with-inner-capital"),
        pytest.param("fix(mem): Windows の repo root を直す", [], id="C10-leading-name-in-japanese-subject"),
        pytest.param("fix: 3 files", [], id="C10-leading-number"),
        pytest.param("docs: 説明を直す。", ["punctuation"], id="C11-japanese-full-stop"),
        pytest.param("docs: 説明を直す．", ["punctuation"], id="C11-fullwidth-period"),
    ],
)
def test_commit_message_issues(subject: str, expected: list[str]) -> None:
    """C1, C2, C3, C4, C5, C6, C7, C8, C9, C10, C11: 件名ごとに conventional 形式・72 文字超・大文字始まり・末尾の句点の指摘種別を返す。

    git が生成する件名は咎めず、autosquash の印は外して後ろの件名を見る。大文字始まりは英語だけの説明部の
    先頭語が `Add` の形のときだけ咎め、略語・内に大文字を含む名前・日本語の件名の先頭の英単語は咎めない。
    """
    assert [issue["type"] for issue in commit_message._commit_message_issues(subject)] == expected
