# デシジョンテーブル
#
# A. 関数: claq.hooks.shell_tokens.normalize_executable_name
# | ID | トークンの形                     | 期待値          | 備考                                   |
# |----|----------------------------------|-----------------|----------------------------------------|
# | A1 | POSIX の絶対パス                 | basename        | `/usr/bin/git` → `git`                 |
# | A2 | `\` 区切りの Windows パス・`.exe` | basename − .exe | `basename_any_separator` が `\` も切る |
# | A3 | 大文字                           | 小文字          | APFS / NTFS / PowerShell の大小無視    |
#
# B. 関数: claq.hooks.shell_tokens.is_shell_wrapper_token
# | ID | トークン                         | 期待値 | 備考                    |
# |----|----------------------------------|--------|-------------------------|
# | B1 | sh / bash / zsh / dash（パス可） | True   | 正規化後の完全一致      |
# | B2 | 前方一致・別名・空文字           | False  | `bashrc` `shell` `git` |
#
# C. 関数: claq.hooks.shell_tokens.extract_shell_wrapper_call
# | ID | 既知シェル | シェルより後の `-c` 系フラグ | フラグの次トークン | 期待値                         | 備考                                   |
# |----|------------|------------------------------|--------------------|--------------------------------|----------------------------------------|
# | C1 | 無い       | -                            | -                  | None                           | `git -c x` の `-c` は見ない            |
# | C2 | 先頭       | 単独 `-c`                    | ある               | ((), 中身, 位置)               |                                        |
# | C3 | 前置あり   | 結合短フラグ `-lc`           | ある               | (前置, 中身, 位置)             | 前置は内側の環境になる                 |
# | C4 | 複数       | 2 つ目以降のシェルの後       | ある               | 最初のシェル以降の最初の `-c`  | 最初のシェルだけを起点にする           |
# | C5 | 先頭       | 最後のトークン               | 無い               | None                           |                                        |
# | C6 | 先頭       | 無い                         | -                  | None                           |                                        |
# | C7 | 実入力     | -                            | -                  | 中身のバイト数 ≤ 外側          | 入口の予算検査だけで再帰先も縛れる根拠 |
#
# D. 関数: claq.hooks.shell_tokens.strip_line_comments（QuoteState の遷移を含む）
# | ID | `#` の位置                         | 期待値                         | 備考                                     |
# |----|------------------------------------|--------------------------------|------------------------------------------|
# | D1 | `#` を含まない                     | 入力をそのまま返す             | 早期 return                              |
# | D2 | クォート外の語の先頭               | 行末まで除去し改行は残す       | 2 行目以降は検査に残る                   |
# | D3 | 語の途中（`a#b`）                  | 残す                           | POSIX は語頭の `#` だけがコメント        |
# | D4 | `\` でエスケープした直後           | 残す                           | エスケープ文字は語の一部                 |
# | D5 | 二重クォートの内側                 | 残す                           |                                          |
# | D6 | 単一クォート内の `\` の後の行末    | 単一クォート内の `\` は literal | クォートが閉じた後の `#` はコメント      |
#
# E. 関数: claq.hooks.shell_tokens._strip_line_continuations
# | ID | `\` + 改行の位置   | 期待値                 | 備考                         |
# |----|--------------------|------------------------|------------------------------|
# | E1 | 含まない           | 同一オブジェクトを返す | 早期 return                  |
# | E2 | クォート外         | 両方を除去して連結     | 0 桁目の継続行が化けない     |
# | E3 | 二重クォート内     | 両方を除去して連結     | POSIX の行継続               |
# | E4 | 単一クォート内     | 残す                   | 行継続は成立しない           |
# | E5 | 末尾の孤立した `\` | 残す                   | 改行が続かない               |
# | E6 | 改行以外のエスケープ | 残す                 | `a\ b`                       |
#
# F. 関数: claq.hooks.shell_tokens._replace_unquoted_newlines
# | ID | 改行の位置                       | 期待値     | 備考                           |
# |----|----------------------------------|------------|--------------------------------|
# | F1 | 改行なし                         | そのまま   | 早期 return                    |
# | F2 | クォート外（クォートを閉じた後を含む） | `;` | シェルでは `;` と等価          |
# | F3 | 単一・二重クォート内             | 保つ       |                                |
# | F4 | `\` でエスケープされた改行       | 保つ       | 行継続は区切りにしない         |
# | F5 | 単一クォート内の `\` の直後      | `;`        | 単一クォート内の `\` は literal |
# | F6 | 閉じないクォートの内側           | 保つ       | 後続の語はトークンに残る       |
#
# G. 関数: claq.hooks.shell_tokens.command_dialect_variants
# | ID | `\` の直後の文字                  | 期待値                       | 備考                                         |
# |----|-----------------------------------|------------------------------|----------------------------------------------|
# | G1 | `\` を含まない                    | POSIX 読みだけ               | Windows 読みが元と同じなら追加しない         |
# | G2 | パス構成文字                      | POSIX 読み + `/` へ置換した読み | ADR: 2 方言で読む                          |
# | G3 | Windows のファイル名に使えない文字 | POSIX 読みだけ              | `\"` を変えると引用が早く閉じる              |
# | G4 | 空白                              | POSIX 読み + `\` を除いた読み | エスケープを持たないシェルでは 2 引数        |
# | G5 | `/`                               | POSIX 読みだけ               | `\/` は sed 等の POSIX エスケープ            |
#
# H. 関数: claq.hooks.shell_tokens.command_exceeds_scan_budget / scan_budget_message
# | ID | 入力の UTF-8 バイト数              | 期待値                     | 備考                          |
# |----|------------------------------------|----------------------------|-------------------------------|
# | H1 | 上限ちょうど                       | False                      | トークン数は見ない            |
# | H2 | 上限 + 1                           | True                       |                               |
# | H3 | 文字数は上限未満・バイト数は超過   | True                       | 文字数で数えると 3 倍まで通る |
# | H4 | deny 文言                          | 上限・hook 名・対象を含む  |                               |
#
# I. 関数: claq.hooks.shell_tokens.tokenize_with_status（shlex が解析できた経路）
# | ID | 入力                                     | 期待値                                   | 備考                             |
# |----|------------------------------------------|------------------------------------------|----------------------------------|
# | I1 | 語に密着した区切り・リダイレクト         | 独立トークン, True                       | `punctuation_chars=True`         |
# | I2 | 複数文字の演算子                         | 最長一致の 1 単位, True                  | `>>` `>|` `&>` `&>>` `>&` `<&` `<>` |
# | I3 | shlex がまとめた記号の連なり             | 演算子単位へ割る, True                   | `;(` `)>` `|&`                   |
# | I4 | `2>&1` の後の区切り                      | `&` を区切りにしない, True               | 後続の語が切り離されない         |
# | I5 | 引用符内の記号・語中の引用符文字         | 割らず残す, True                         |                                  |
# | I6 | 行コメント・エスケープ・クォート内の `#` | コメントだけ落とす, True                 | 表 D の結果がトークン化に効く    |
#
# J. 関数: claq.hooks.shell_tokens.tokenize_with_status（ValueError で空白分割へ倒れる経路）
# | ID | 入力                                  | 期待値                                   | 備考                                     |
# |----|---------------------------------------|------------------------------------------|------------------------------------------|
# | J1 | 閉じないクォートの後の改行            | 改行後の語もトークンに残る, False        | 呼び出し側は False で生文字列判定へ倒す  |
# | J2 | 語に密着した区切り                    | 前後で割る, False                        | `$'\'';git` を 1 語にしない              |
# | J3 | 複数文字・fd 指定付きの演算子         | 最長一致の 1 単位, False                 | `>>` を `> >` に割らない                 |
# | J4 | 語中の数字の後の `>`                  | 数字を割らない, False                    | `a2>x`                                   |
# | J5 | fd 複製 `>&` `<&`                     | `&` を区切りにしない, False              | `2>&1` の後の語を切り離さない            |
# | J6 | 区切りが無い                          | 空白分割のまま, False                    |                                          |
# | J7 | 引用符付きの語                        | 引用符文字だけ除く（個数と位置は保つ）, False | 空文字列の引用符対も 1 トークン      |
#
# K. 関数: claq.hooks.shell_tokens.split_segments
# | ID | トークン列                    | 期待値                     | 備考                           |
# |----|-------------------------------|----------------------------|--------------------------------|
# | K1 | 改行を含むコマンド            | 行ごとのセグメント         | 改行は `;` に置き換わる        |
# | K2 | 先頭・連続する区切り          | 空セグメントを作らない     |                                |

"""shell_tokens のシェル文字列解析（コメント・行継続・改行の正規化、方言展開、検査予算、トークン化）のテスト。"""

from __future__ import annotations

from typing import Any

import pytest

from claq.hooks import heredoc, shell_tokens


def _p(row: str, label: str, *values: Any) -> Any:
    """表の行 ID とラベルを id に持つ parametrize の 1 ケースを作る。"""
    return pytest.param(*values, id=f"{row}-{label}")


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        _p("A1", "posix-path", "/usr/bin/git", "git"),
        _p("A2", "windows-path-exe", "C:\\Program Files\\Git\\bin\\git.exe", "git"),
        _p("A3", "upper", "GIT", "git"),
    ],
)
def test_normalize_executable_name(token: str, expected: str) -> None:
    """A1, A2, A3: `/` と `\\` の両方で basename を取り、大小を畳み、末尾の `.exe` を除く。"""
    assert shell_tokens.normalize_executable_name(token) == expected


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        _p("B1", "sh", "sh", True),
        _p("B1", "bash", "bash", True),
        _p("B1", "zsh-path", "/bin/zsh", True),
        _p("B1", "dash", "dash", True),
        _p("B2", "shell", "shell", False),
        _p("B2", "bashrc", "bashrc", False),
        _p("B2", "git", "git", False),
        _p("B2", "empty", "", False),
    ],
)
def test_is_shell_wrapper_token(token: str, expected: bool) -> None:
    """B1, B2: 既知シェル名との完全一致であって前方一致ではない。"""
    assert shell_tokens.is_shell_wrapper_token(token) is expected


@pytest.mark.parametrize(
    ("segment", "expected"),
    [
        _p("C1", "no-shell", ["git", "-c", "x"], None),
        _p("C2", "plain", ["sh", "-c", "git commit"], ((), "git commit", 2)),
        _p("C3", "prefix-and-combined-flag", ["env", "A=1", "bash", "-lc", "x"], (("env", "A=1"), "x", 4)),
        _p("C4", "shell-twice", ["sh", "sh", "-c", "x"], ((), "x", 3)),
        _p("C4", "flag-after-second-shell", ["sh", "x", "bash", "-c", "y"], ((), "y", 4)),
        _p("C5", "flag-is-last", ["sh", "-c"], None),
        _p("C6", "no-flag", ["sh", "x"], None),
    ],
)
def test_extract_shell_wrapper_call(segment: list[str], expected: tuple[Any, ...] | None) -> None:
    """C1, C2, C3, C4, C5, C6: 最初のシェルより前の前置と、以降の最初の `-c` 系フラグの次トークンを返し、無ければ None。"""
    assert shell_tokens.extract_shell_wrapper_call(segment) == expected


@pytest.mark.parametrize(
    "command",
    [
        "sh -c 'git commit --no-verify'",
        "bash -c \"printf x > 'ruff.toml'\"",
        "sh -c git\\ commit\\ -n",
        "sh -c $'git\\ncommit'",
        "HOME=/x sh -c 'a\\b c' ; bash -lc \"x \\\"y\\\" z\"",
        "sh -c 'echo $'\\'';git commit'",
        "cmd \\\n && sh -c 'C:\\x\\y'",
        "sh -c \"$(cat <<EOF\nbody\nEOF\n)\"",
    ],
)
def test_shell_wrapper_command_is_never_longer_than_outer(command: str) -> None:
    """C7: `sh -c` の中身は、どの方言の読みでも外側のバイト数を超えない。"""
    outer = len(command.encode("utf-8", "surrogatepass"))
    for variant in shell_tokens.command_dialect_variants(heredoc.strip_data_heredoc_bodies(command)):
        for segment in shell_tokens.split_segments(shell_tokens.tokenize(variant)):
            wrapped = shell_tokens.extract_shell_wrapper_call(segment)
            if wrapped is not None:
                assert len(wrapped.command.encode("utf-8", "surrogatepass")) <= outer


def test_strip_line_comments_without_hash_returns_input() -> None:
    """D1: `#` を含まない入力は同一オブジェクトを返す。"""
    command = "git commit -m x"
    assert shell_tokens.strip_line_comments(command) is command


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        _p("D2", "word-start", "git status # x\ngit commit", "git status \ngit commit"),
        _p("D3", "mid-word", "echo a#b", "echo a#b"),
        _p("D4", "escaped", r"echo \# x", r"echo \# x"),
        _p("D5", "double-quoted", 'echo "a # b" # c', 'echo "a # b" '),
        _p("D6", "single-quote-backslash", r"echo 'a\' # c", r"echo 'a\' "),
    ],
)
def test_strip_line_comments(command: str, expected: str) -> None:
    """D2, D3, D4, D5, D6: クォート外の語頭の `#` だけを行末まで落とし、改行は残す。"""
    assert shell_tokens.strip_line_comments(command) == expected


def test_strip_line_continuations_without_continuation_returns_input() -> None:
    """E1: 行継続を含まない入力は同一オブジェクトを返す。"""
    command = "git commit -m x"
    assert shell_tokens._strip_line_continuations(command) is command


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        _p("E2", "unquoted", "git commit \\\n--no-verify", "git commit --no-verify"),
        _p("E3", "double-quoted", 'echo "a \\\nb"', 'echo "a b"'),
        _p("E4", "single-quoted", "echo 'a \\\nb'", "echo 'a \\\nb'"),
        _p("E5", "trailing-backslash", "echo a \\\nb \\", "echo a b \\"),
        _p("E6", "other-escape", "echo a\\ b \\\nc", "echo a\\ b c"),
    ],
)
def test_strip_line_continuations(command: str, expected: str) -> None:
    """E2, E3, E4, E5, E6: `\\` + 改行だけを、単一クォートの外で取り除く。"""
    assert shell_tokens._strip_line_continuations(command) == expected


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        _p("F1", "no-newline", "git commit -m x", "git commit -m x"),
        _p("F2", "unquoted", "git add .\ngit commit -m x", "git add .;git commit -m x"),
        _p("F2", "after-closed-quote", "echo 'a'\ngit commit", "echo 'a';git commit"),
        _p("F3", "single-quoted", "echo 'a\nb'", "echo 'a\nb'"),
        _p("F3", "double-quoted", 'echo "a\nb"', 'echo "a\nb"'),
        _p("F4", "line-continuation", "git add \\\n.", "git add \\\n."),
        _p("F5", "single-quote-backslash", "echo 'a\\'\nb", "echo 'a\\';b"),
        _p("F6", "unclosed-single", "echo 'unterminated\nrm -rf /", "echo 'unterminated\nrm -rf /"),
        _p("F6", "unclosed-double", 'echo "unterminated\nrm -rf /', 'echo "unterminated\nrm -rf /'),
    ],
)
def test_replace_unquoted_newlines(command: str, expected: str) -> None:
    """F1, F2, F3, F4, F5, F6: クォート外・エスケープされていない改行だけを `;` へ置き換える。"""
    assert shell_tokens._replace_unquoted_newlines(command) == expected


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        _p("G1", "no-backslash", "rm ruff.toml", ("rm ruff.toml",)),
        _p("G2", "path-separator", r"rm .\ruff.toml", (r"rm .\ruff.toml", "rm ./ruff.toml")),
        _p("G3", "before-forbidden-chars", r'grep "a>\|b=\"c" f', (r'grep "a>\|b=\"c" f',)),
        _p("G4", "escaped-space", r"rm my\ ruff.toml", (r"rm my\ ruff.toml", "rm my ruff.toml")),
        _p("G5", "before-slash", r"sed 's/\/x//' f", (r"sed 's/\/x//' f",)),
    ],
)
def test_command_dialect_variants(command: str, expected: tuple[str, ...]) -> None:
    """G1, G2, G3, G4, G5: `\\` の直後の文字で Windows 読みを作り、元と同じなら 1 通りだけ返す。"""
    assert shell_tokens.command_dialect_variants(command) == expected


def test_scan_budget_boundary_is_in_bytes() -> None:
    """H1, H2: 上限ちょうどは超過でなく、1 バイト超えた時点で超過になる（トークン数は見ない）。"""
    at_budget = "git " * (shell_tokens.MAX_COMMAND_BYTES // 4)
    assert len(at_budget.encode()) == shell_tokens.MAX_COMMAND_BYTES
    assert shell_tokens.command_exceeds_scan_budget(at_budget) is False
    assert shell_tokens.command_exceeds_scan_budget(at_budget + "x") is True


def test_scan_budget_is_measured_in_bytes_not_characters() -> None:
    """H3: マルチバイト文字は文字数が上限未満でもバイト数で超過になる。"""
    multibyte = "あ" * (shell_tokens.MAX_COMMAND_BYTES // 3 + 1)
    assert len(multibyte) < shell_tokens.MAX_COMMAND_BYTES
    assert shell_tokens.command_exceeds_scan_budget(multibyte) is True


def test_scan_budget_message_names_hook_and_subject() -> None:
    """H4: deny 文言は上限のバイト数・hook 名・通さない対象を名指しする。"""
    message = shell_tokens.scan_budget_message("pre:x", "commit")
    assert (str(shell_tokens.MAX_COMMAND_BYTES) in message, "pre:x" in message, "un-inspected commit" in message) == (
        True,
        True,
        True,
    )


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        _p("I1", "and-glued", "git add -A&&git commit -m x", ["git", "add", "-A", "&&", "git", "commit", "-m", "x"]),
        _p("I1", "semicolon-glued", "echo a;rm b", ["echo", "a", ";", "rm", "b"]),
        _p("I1", "fd-digit-separate", "echo a 2>b", ["echo", "a", "2", ">", "b"]),
        _p("I2", "append", "a>>b", ["a", ">>", "b"]),
        _p("I2", "clobber", "a>|b", ["a", ">|", "b"]),
        _p("I2", "and-redirect", "a &>b", ["a", "&>", "b"]),
        _p("I2", "and-append", "a &>>b", ["a", "&>>", "b"]),
        _p("I2", "dup-out", "a >&2", ["a", ">&", "2"]),
        _p("I2", "dup-in", "a <&3", ["a", "<&", "3"]),
        _p("I2", "read-write", "printf x <>ruff.toml", ["printf", "x", "<>", "ruff.toml"]),
        _p("I2", "or", "a||b", ["a", "||", "b"]),
        _p("I3", "semicolon-paren", "true;(rm ruff.toml)", ["true", ";", "(", "rm", "ruff.toml", ")"]),
        _p(
            "I3",
            "paren-redirect",
            "(printf x)>.git/hooks/pre-commit",
            ["(", "printf", "x", ")", ">", ".git/hooks/pre-commit"],
        ),
        _p("I3", "pipe-amp", "echo x|&tee ruff.toml", ["echo", "x", "|", "&", "tee", "ruff.toml"]),
        _p("I4", "dup-then-separator", "a 2>&1;b", ["a", "2", ">&", "1", ";", "b"]),
        _p("I5", "quoted-separators", "echo 'a;b' \"c&&d\"", ["echo", "a;b", "c&&d"]),
        _p("I5", "quoted-redirect", "grep 'a>b' ruff.toml", ["grep", "a>b", "ruff.toml"]),
        _p("I5", "quoted-operator-run", "echo 'a;(b'", ["echo", "a;(b"]),
        _p("I5", "quote-chars-in-word", "echo \"it's\" 'say \"hi\"'", ["echo", "it's", 'say "hi"']),
        _p("I6", "escaped-hash", r"echo \# && git commit -n", ["echo", "#", "&&", "git", "commit", "-n"]),
        _p("I6", "single-quote-backslash", r"echo 'a\b' # 注釈", ["echo", r"a\b"]),
        _p("I6", "double-quoted-hash", 'echo "a # b" && git commit -n', ["echo", "a # b", "&&", "git", "commit", "-n"]),
    ],
)
def test_tokenize_with_status_parsed_path(command: str, expected: list[str]) -> None:
    """I1, I2, I3, I4, I5, I6: 解析できた入力は記号の連なりだけを最長一致単位へ割り、True を返す。"""
    assert shell_tokens.tokenize_with_status(command) == (expected, True)


# shlex が ValueError にする（bash では有効な）ANSI-C クォート。表 J の入力の前置きに使う。
_ANSI = "echo $'\\''"


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        _p("J1", "unclosed-single", "echo 'unterminated\nrm -rf /", ["echo", "unterminated", "rm", "-rf", "/"]),
        _p("J1", "unclosed-double", 'echo "unterminated\nrm -rf /', ["echo", "unterminated", "rm", "-rf", "/"]),
        _p("J2", "semicolon", f"{_ANSI};git commit", ["echo", "$\\", ";", "git", "commit"]),
        _p("J2", "and", f"{_ANSI}&&git commit", ["echo", "$\\", "&&", "git", "commit"]),
        _p("J2", "or", f"{_ANSI}||git commit", ["echo", "$\\", "||", "git", "commit"]),
        _p("J2", "pipe", f"{_ANSI}|tee ruff.toml", ["echo", "$\\", "|", "tee", "ruff.toml"]),
        _p("J2", "background", f"{_ANSI}&git commit", ["echo", "$\\", "&", "git", "commit"]),
        _p("J2", "paren", f"{_ANSI};(git commit)", ["echo", "$\\", ";", "(", "git", "commit", ")"]),
        _p("J3", "redirect", f"{_ANSI} >ruff.toml", ["echo", "$\\", ">", "ruff.toml"]),
        _p("J3", "append", f"{_ANSI} >>ruff.toml", ["echo", "$\\", ">>", "ruff.toml"]),
        _p("J3", "clobber", f"{_ANSI} >|ruff.toml", ["echo", "$\\", ">|", "ruff.toml"]),
        _p("J3", "and-redirect", f"{_ANSI} &>ruff.toml", ["echo", "$\\", "&>", "ruff.toml"]),
        _p("J3", "and-append", f"{_ANSI} &>>ruff.toml", ["echo", "$\\", "&>>", "ruff.toml"]),
        _p("J3", "fd2", f"{_ANSI} 2>ruff.toml", ["echo", "$\\", "2>", "ruff.toml"]),
        _p("J3", "fd2-append", f"{_ANSI} 2>>ruff.toml", ["echo", "$\\", "2>>", "ruff.toml"]),
        _p("J3", "fd1", f"{_ANSI} 1>ruff.toml", ["echo", "$\\", "1>", "ruff.toml"]),
        _p("J3", "fd1-append", f"{_ANSI} 1>>ruff.toml", ["echo", "$\\", "1>>", "ruff.toml"]),
        _p("J3", "read-write", f"{_ANSI} <>ruff.toml", ["echo", "$\\", "<>", "ruff.toml"]),
        _p("J3", "read", f"{_ANSI} <in.txt", ["echo", "$\\", "<", "in.txt"]),
        _p("J4", "digit-mid-word", f"{_ANSI} a2>x", ["echo", "$\\", "a2", ">", "x"]),
        _p("J5", "dup-2-to-1", f"{_ANSI} 2>&1 x", ["echo", "$\\", "2", ">&", "1", "x"]),
        _p("J5", "dup-out", f"{_ANSI} >&2 x", ["echo", "$\\", ">&", "2", "x"]),
        _p("J5", "dup-in", f"{_ANSI} <&3 x", ["echo", "$\\", "<&", "3", "x"]),
        _p("J6", "no-separator", f"{_ANSI} a b", ["echo", "$\\", "a", "b"]),
        _p("J7", "double-quoted", f'{_ANSI}; rm "ruff.toml"', ["echo", "$\\", ";", "rm", "ruff.toml"]),
        _p("J7", "single-quoted", f"{_ANSI}; rm 'ruff.toml'", ["echo", "$\\", ";", "rm", "ruff.toml"]),
        _p("J7", "quoted-command", f'{_ANSI}; "git" commit', ["echo", "$\\", ";", "git", "commit"]),
        _p("J7", "glued-quotes", f"{_ANSI}; g''it commit", ["echo", "$\\", ";", "git", "commit"]),
        _p("J7", "quoted-redirect-target", f'{_ANSI} >"ruff.toml"', ["echo", "$\\", ">", "ruff.toml"]),
        _p("J7", "unclosed", 'grep "a ruff.toml', ["grep", "a", "ruff.toml"]),
        _p("J7", "unclosed-last-word", 'git commit -m "x', ["git", "commit", "-m", "x"]),
        _p("J7", "empty-quotes-keep-position", f'{_ANSI}; rm "" x', ["echo", "$\\", ";", "rm", "", "x"]),
    ],
)
def test_tokenize_with_status_fallback(command: str, expected: list[str]) -> None:
    """J1, J2, J3, J4, J5, J6, J7: 解析できない入力は区切りの前後で割って空白分割し、引用符文字を除いて False を返す。"""
    assert shell_tokens.tokenize_with_status(command) == (expected, False)


def test_multiline_command_splits_into_segments() -> None:
    """K1: 複数行コマンドが行ごとのセグメントへ分かれる。"""
    tokens = shell_tokens.tokenize("printf x > s.py\ngit add s.py\ngit commit -m m")

    assert shell_tokens.split_segments(tokens) == [
        ["printf", "x", ">", "s.py"],
        ["git", "add", "s.py"],
        ["git", "commit", "-m", "m"],
    ]


def test_split_segments_drops_empty_segments() -> None:
    """K2: 先頭と連続する区切りトークンで空セグメントを作らない。"""
    tokens = ["&&", "git", "status", ";", ";", "git", "commit"]

    assert shell_tokens.split_segments(tokens) == [["git", "status"], ["git", "commit"]]
