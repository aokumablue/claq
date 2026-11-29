# デシジョンテーブル
#
# A. 関数: claq.hooks.git_config_text._parse_header / _parse_extended_header（parse_git_config 経由）
# | ID  | 見出し                                                    | 期待値                          | 備考                              |
# |-----|-----------------------------------------------------------|---------------------------------|-----------------------------------|
# | A1  | `[sec]`                                                   | 前置 `sec.`（小文字）           |                                   |
# | A2  | 旧記法 `[sec.sub]`                                        | 全体を小文字                    |                                   |
# | A3  | `[sec "Sub"]`（名前と引用符の間の空白を含む）             | 前置 `sec.Sub.`（大小を保つ）   |                                   |
# | A4  | subsection 中の `\"` `\\`                                 | 次の 1 文字をそのまま取る       |                                   |
# | A5  | `]` が来ないまま改行・末尾                                | GitConfigParseError             |                                   |
# | A6  | 名前に使えない文字                                        | GitConfigParseError             |                                   |
# | A7  | 名前が空（`[]`・`[ "x"]`）                                | GitConfigParseError             |                                   |
# | A8  | 名前の後の空白が改行まで続く・subsection に引用符が無い   | GitConfigParseError             |                                   |
# | A9  | subsection が閉じない（改行・`\` の後の改行）             | GitConfigParseError             |                                   |
# | A10 | subsection の閉じ引用符の直後が `]` でない                | GitConfigParseError             |                                   |
#
# B. 関数: claq.hooks.git_config_text.parse_git_config / _parse_entry（key 行）
# | ID | 行                                                      | 期待値                          | 備考                         |
# |----|---------------------------------------------------------|---------------------------------|------------------------------|
# | B1 | 見出しと同じ行の key                                    | その key                        |                              |
# | B2 | コメント（`#` `;`）・空行・見出し後のコメント           | 読み飛ばす                      |                              |
# | B3 | 複数の見出し                                            | key は直前の見出しに属する      |                              |
# | B4 | `=` の無い key（改行・末尾で終わる）                    | 値 None                         |                              |
# | B5 | 英数字と `-` の key 名                                  | 小文字の key・ConfigEntry       |                              |
# | B6 | CRLF・先頭の BOM                                        | 通常の本文と同じ                |                              |
# | B7 | 見出しより前の key                                      | GitConfigParseError             | git 本体も受け付けない       |
# | B8 | 英字以外で始まる行（数字・`=`）                         | GitConfigParseError             |                              |
# | B9 | key の後ろに `=` でも行末でもない文字                   | GitConfigParseError             | コメント・語・使えない文字   |
#
# C. 関数: claq.hooks.git_config_text._parse_value
# | ID | 値                                                         | 期待値                          | 備考                              |
# |----|------------------------------------------------------------|---------------------------------|-----------------------------------|
# | C1 | 引用符外の行内コメント（`;` `#`）                          | コメントの前まで                | コメント中の引用符・`\` は解釈しない |
# | C2 | 引用符の中のコメント文字・空白                             | そのまま残す                    |                                   |
# | C3 | 引用符外の空白                                             | 内側は残し前後は除く            | `""` の後ろの空白は区切りに数えない |
# | C4 | エスケープ（`\n` `\t` `\b` `\\` `\"`）                     | 対応する文字                    |                                   |
# | C5 | `\` + 改行（引用符の外・中）                               | 継続行                          | 継続行の行頭の空白も区切りに数える |
# | C6 | 空の値・改行の無い末尾の値                                 | "" ・その値                     |                                   |
# | C7 | 引用符が閉じない（改行・末尾）                             | GitConfigParseError             |                                   |
# | C8 | 末尾の `\`・未知のエスケープ                               | GitConfigParseError             |                                   |
#
# D. 関数: claq.hooks.git_config_text.is_sensitive_config_key
# | ID | key                                                    | 期待値 | 備考                    |
# |----|--------------------------------------------------------|--------|-------------------------|
# | D1 | 危険な前置（hookspath・include・includeif・alias）     | True   | 大小・前後の空白を問わない |
# | D2 | それ以外                                               | False  |                         |
#
# E. 関数: claq.hooks.git_config_text.adds_sensitive_entries
# | ID  | 置換前 → 置換後                                          | 期待値              | 備考                                  |
# |-----|----------------------------------------------------------|---------------------|---------------------------------------|
# | E1  | 危険エントリが新しく現れる                               | True                | 既存セクションへの追加を含む          |
# | E2  | 危険エントリは同じで他の key だけ変わる                  | False               | 無関係な編集                          |
# | E3  | 危険エントリの値が変わる                                 | True                | git が空白と見ない文字の差も値の差    |
# | E4  | 部分列のまま実効値（key ごとの最後の値）が変わる         | True                | 後ろの上書きだけを消す                |
# | E5  | 危険エントリの順序を入れ替える                           | True                | 部分列でなくなる                      |
# | E6  | 危険エントリを丸ごと消すだけ                             | False               |                                       |
# | E7  | 置換前が解析できない                                     | 置換後の危険の有無  | 置換前の危険エントリは無いものとする  |
# | E8  | 置換後が解析できない                                     | GitConfigParseError |                                       |
# | E9  | コメントの中にだけ危険 key                               | False               |                                       |
#
# F. 関数: claq.hooks.git_config_text.global_git_config_path（_global_git_config_candidates を含む）
# | ID | 状態                                         | 期待値                         | 備考                       |
# |----|----------------------------------------------|--------------------------------|----------------------------|
# | F1 | `~/.gitconfig`・XDG 未設定の既定位置         | それぞれの表示名               |                            |
# | F2 | `XDG_CONFIG_HOME` 設定あり                   | `$XDG_CONFIG_HOME/git/config`  |                            |
# | F3 | 検査するパスを解決できない                   | None                           |                            |
# | F4 | 候補の 1 つを解決できない                    | 残りの候補で判定               |                            |
# | F5 | ホームを決められない                         | None                           | git もホーム側を読めない   |

"""`git_config_text`（git config 本文の最小パーサと、危険 key の変更判定・ホーム側の設定の位置）のテスト。"""

from __future__ import annotations

from pathlib import Path
from unittest import mock

import pytest

from claq.hooks import git_config_text
from claq.hooks.git_config_text import (
    ConfigEntry,
    GitConfigParseError,
    adds_sensitive_entries,
    parse_git_config,
)

_NON_GIT_BLANKS = {"nbsp": "\xa0", "vt": "\v", "ff": "\f", "ideographic-space": "\u3000"}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("[Core]\n\tHooksPath = x\n", [("core.hookspath", "x")], id="A1-plain-section"),
        pytest.param("[Alias.X]\n\tk = v\n", [("alias.x.k", "v")], id="A2-legacy-dotted-section-lowercased"),
        pytest.param('[remote "Origin"]\n\tURL = u\n', [("remote.Origin.url", "u")], id="A3-subsection-keeps-case"),
        pytest.param('[includeIf   "gitdir:~/x/"]\n\tpath = y\n', [("includeif.gitdir:~/x/.path", "y")], id="A3-spaces-before-quote"),
        pytest.param('[s "a\\"b\\\\c"]\n\tk = v\n', [('s.a"b\\c.k', "v")], id="A4-subsection-escapes"),
        pytest.param("[core] hooksPath = x\n", [("core.hookspath", "x")], id="B1-key-on-header-line"),
        pytest.param("[core] # c\n\tk = v\n", [("core.k", "v")], id="B2-comment-after-header"),
        pytest.param("# a\n; b\n\n[a] \n  # hooksPath = x\n", [], id="B2-comment-and-blank-lines-ignored"),
        pytest.param("[a]\nx = 1\n[b]\ny = 2\n", [("a.x", "1"), ("b.y", "2")], id="B3-key-belongs-to-latest-header"),
        pytest.param(
            "[core]\n\tbare\n\tother\t\n[x]\n\tlast",
            [("core.bare", None), ("core.other", None), ("x.last", None)],
            id="B4-value-less-key-is-none",
        ),
        pytest.param("[a]\nK-1 = v\n", [("a.k-1", "v")], id="B5-key-charset-letter-digit-dash"),
        pytest.param("\ufeff[a]\r\nk = v\r\n", [("a.k", "v")], id="B6-crlf-and-bom"),
        pytest.param("[a]\nk = v ; c\nj = w # c\n", [("a.k", "v"), ("a.j", "w")], id="C1-inline-comments"),
        pytest.param('[a]\nk = v # "x', [("a.k", "v")], id="C1-comment-with-quote-at-eof"),
        pytest.param("[a]\nk = v # c \\\nj = w\n", [("a.k", "v"), ("a.j", "w")], id="C1-comment-backslash-is-not-continuation"),
        pytest.param('[a]\nk = " v # ; "\n', [("a.k", " v # ; ")], id="C2-quoted-value-keeps-comment-chars-and-spaces"),
        pytest.param("[a]\nk = a  b \t \n", [("a.k", "a  b")], id="C3-internal-whitespace-kept-trailing-trimmed"),
        pytest.param('[a]\nk = "" a\n', [("a.k", "a")], id="C3-empty-quotes-then-space-is-not-separator"),
        pytest.param('[a]\nk = "a\\n\\t\\b\\\\\\""\n', [("a.k", 'a\n\t\b\\"')], id="C4-escapes"),
        pytest.param("[alias]\n\tci = commit \\\n\t--no-verify\n", [("alias.ci", "commit  --no-verify")], id="C5-continuation-line"),
        pytest.param('[a]\nk = "x\\\ny"\n', [("a.k", "xy")], id="C5-continuation-inside-quotes"),
        pytest.param("[a]\nk =\n", [("a.k", "")], id="C6-empty-value"),
        pytest.param("[a]\nk = v", [("a.k", "v")], id="C6-value-at-eof-without-newline"),
    ],
)
def test_parse_git_config(text: str, expected: list[tuple[str, str | None]]) -> None:
    """A1, A2, A3, A4, B1, B2, B3, B4, B5, B6, C1, C2, C3, C4, C5, C6: 本文を見出し・key 行・値の規則どおり ConfigEntry の列へ解析する。"""
    entries = parse_git_config(text)

    assert entries == [ConfigEntry(key, value) for key, value in expected]
    assert [(entry.key, entry.value) for entry in entries] == expected


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("[core\n", id="A5-header-unterminated-newline"),
        pytest.param("[core", id="A5-header-unterminated-eof"),
        pytest.param("[co!re]\n", id="A6-header-bad-char"),
        pytest.param("[core] ]\n", id="A6-header-stray-bracket"),
        pytest.param("[]\n", id="A7-header-empty"),
        pytest.param('[ "x"]\n', id="A7-header-empty-name-with-subsection"),
        pytest.param("[core \n", id="A8-header-space-then-newline"),
        pytest.param("[core x]\n", id="A8-header-unquoted-subsection"),
        pytest.param('[core "x\n"]\n', id="A9-header-newline-in-subsection"),
        pytest.param('[core "x\\\n"]\n', id="A9-header-escaped-newline-in-subsection"),
        pytest.param('[core "x"', id="A10-header-missing-close"),
        pytest.param('[core "x" ]\n', id="A10-header-space-before-close"),
        pytest.param("hooksPath = x\n", id="B7-key-before-any-section"),
        pytest.param("[a]\n1k = v\n", id="B8-key-digit-start"),
        pytest.param("[a]\n= v\n", id="B8-key-no-name"),
        pytest.param("[a]\nk ; c\n", id="B9-key-comment-after-bare"),
        pytest.param("[a]\nk v\n", id="B9-key-junk-after-name"),
        pytest.param("[a]\nk!x = v\n", id="B9-key-bad-char"),
        pytest.param('[a]\nk = "v\n', id="C7-value-open-quote-newline"),
        pytest.param('[a]\nk = "v', id="C7-value-open-quote-eof"),
        pytest.param("[a]\nk = v\\", id="C8-value-trailing-backslash-eof"),
        pytest.param("[a]\nk = \\q\n", id="C8-value-unknown-escape"),
    ],
)
def test_malformed_text_is_rejected(text: str) -> None:
    """A5, A6, A7, A8, A9, A10, B7, B8, B9, C7, C8: 読めない見出し・key 行・値は解析エラーにする（本体と読み方が食い違う本文を通さない）。"""
    with pytest.raises(GitConfigParseError):
        parse_git_config(text)


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        pytest.param("core.hooksPath", True, id="D1-hooks-path"),
        pytest.param(" Include.Path ", True, id="D1-include-with-spaces"),
        pytest.param("includeIf.gitdir:/x.path", True, id="D1-includeif"),
        pytest.param("ALIAS.ci", True, id="D1-alias-uppercase"),
        pytest.param("remote.origin.url", False, id="D2-remote"),
        pytest.param("aliases.ci", False, id="D2-aliases-section"),
    ],
)
def test_is_sensitive_config_key(key: str, expected: bool) -> None:
    """D1, D2: 危険な前置に前方一致する key だけを、大小と前後の空白を問わず危険と判定する。"""
    assert git_config_text.is_sensitive_config_key(key) is expected


@pytest.mark.parametrize(
    ("before", "after", "expected"),
    [
        pytest.param("[user]\nname = x\n", "[user]\nname = x\n[core]\nhooksPath = y\n", True, id="E1-new-sensitive-entry"),
        pytest.param("[alias]\nst = status\n", "[alias]\nst = status\nci = commit --no-verify\n", True, id="E1-added-alias-in-existing-section"),
        pytest.param(
            "[alias]\nci = commit\n[remote]\nurl = a\n", "[alias]\nci = commit\n[remote]\nurl = b\n", False, id="E2-sensitive-unchanged-other-key-changed"
        ),
        pytest.param(
            "[include]\n path=a\n path=b\n", '[include]\n path=a\n path=b\n[remote "o"]\n url=x\n', False, id="E2-multi-valued-key-unrelated-edit"
        ),
        pytest.param("[alias]\nci = commit\n", "[alias]\nci = commit --no-verify\n", True, id="E3-changed-value"),
        pytest.param("[include]\n path=a\n path=b\n", "[include]\n path=evil\n path=b\n", True, id="E3-multi-valued-key-non-final-value-changed"),
        *(
            pytest.param(f"[alias]\n ci = commit{blank}--no-verify\n", "[alias]\n ci = commit --no-verify\n", True, id=f"E3-non-git-blank-{name}-inside-value")
            for name, blank in _NON_GIT_BLANKS.items()
        ),
        *(
            pytest.param("[core]\n hooksPath=/a\n", f"[core]\n hooksPath=/a{blank}\n", True, id=f"E3-non-git-blank-{name}-trailing")
            for name, blank in _NON_GIT_BLANKS.items()
        ),
        pytest.param("[alias]\nci = commit --no-verify\nci = commit\n", "[alias]\nci = commit --no-verify\n", True, id="E4-removing-shadowing-entry"),
        pytest.param("[core]\nhooksPath = a\nhooksPath = b\n", "[core]\nhooksPath = a\n", True, id="E4-removing-trailing-entry"),
        pytest.param("[alias]\na = 1\n[core]\nhooksPath = x\n", "[core]\nhooksPath = x\n[alias]\na = 1\n", True, id="E5-reordering"),
        pytest.param("[alias]\nci = commit\nst = status\n", "[alias]\nst = status\n", False, id="E6-pure-removal"),
        pytest.param("garbage\n", "[alias]\nci = x\n", True, id="E7-unparsable-before-sensitive-after"),
        pytest.param("garbage\n", "[user]\nname = x\n", False, id="E7-unparsable-before-ordinary-after"),
        pytest.param("", "# hooksPath = x\n[user]\n# [core]\n", False, id="E9-sensitive-key-in-comment-ignored"),
    ],
)
def test_adds_sensitive_entries(before: str, after: str, expected: bool) -> None:
    """E1, E2, E3, E4, E5, E6, E7, E9: 危険エントリが置換前の部分列で、かつ実効値が変わらないときだけ False を返す。"""
    assert adds_sensitive_entries(before, after) is expected


def test_unparsable_after_raises() -> None:
    """E8: 置換後が解析できなければ例外を呼び出し側へ伝える（deny に倒す）。"""
    with pytest.raises(GitConfigParseError):
        adds_sensitive_entries("", "garbage\n")


@pytest.fixture
def home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """ホームを tmp_path 配下に固定し、XDG を未設定にしてホームのパスを返す。"""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("CLAQ_HOME", str(home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    return home


@pytest.mark.parametrize(
    ("file_path", "expected"),
    [
        pytest.param("~/.gitconfig", "~/.gitconfig", id="F1-tilde-gitconfig"),
        pytest.param("{home}/.GITCONFIG", "~/.gitconfig", id="F1-absolute-gitconfig-case-folded"),
        pytest.param("{home}/.config/git/config", "~/.config/git/config", id="F1-xdg-default-location"),
        pytest.param("{home}/.gitconfig.bak", None, id="F1-other-name"),
    ],
)
def test_global_git_config_path(home: Path, file_path: str, expected: str | None) -> None:
    """F1: ホーム側の `~/.gitconfig` と XDG 未設定時の `~/.config/git/config` を大小無視で判定し、表示名を返す。"""
    assert git_config_text.global_git_config_path(file_path.format(home=home)) == expected


def test_xdg_config_home_replaces_default_location(home: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """F2: `XDG_CONFIG_HOME` が設定されていれば、その下の `git/config` が対象になり既定位置は外れる。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))

    assert git_config_text.global_git_config_path(str(tmp_path / "xdg" / "git" / "config")) == "$XDG_CONFIG_HOME/git/config"
    assert git_config_text.global_git_config_path(str(home / ".config" / "git" / "config")) is None


def test_unresolvable_path_is_not_global(home: Path) -> None:
    """F3: 解決できないパスはホーム側の設定ではない。"""
    assert git_config_text.global_git_config_path("bad\x00path") is None


def test_unresolvable_candidate_is_skipped(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """F4: 解決できない候補（NUL を含むパス）は読み飛ばし、残りの候補で判定する。"""
    candidates = ((Path("bad\x00xdg"), "xdg"), (home / ".gitconfig", "~/.gitconfig"))
    monkeypatch.setattr(git_config_text, "_global_git_config_candidates", lambda: candidates)

    assert git_config_text.global_git_config_path("~/.gitconfig") == "~/.gitconfig"


def test_unknown_home_means_no_global_config(monkeypatch: pytest.MonkeyPatch) -> None:
    """F5: ホームを決められなければ、ホーム側の設定は候補なし。"""
    for name in ("CLAQ_HOME", "HOME", "USERPROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(Path, "home", mock.Mock(side_effect=RuntimeError("no home")))

    assert git_config_text.global_git_config_path("~/.gitconfig") is None
    assert git_config_text.global_git_config_path(".gitconfig") is None
