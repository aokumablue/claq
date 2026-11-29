# デシジョンテーブル
#
# A. 関数: claq.hooks.heredoc._heredoc_delimiters
# | ID  | 行の形                                           | 持ち越しクォート | 期待値（区切り語, 行末クォート）    | 備考                                  |
# |-----|--------------------------------------------------|------------------|-------------------------------------|---------------------------------------|
# | A1  | `<<` なし                                        | なし             | ([], None)                          |                                       |
# | A2  | 裸・空白付き・単一/二重クォート・`\` 前置の区切り語 | なし          | ([(語, False)], None)               |                                       |
# | A3  | `<<-`                                            | なし             | ([(語, True)], None)                | タブ剥がし可                          |
# | A4  | 空文字の区切り語 `<<''`                          | なし             | ([("", False)], None)               | or 連結で落とさない                   |
# | A5  | `<<<`（herestring）                              | なし             | ([], None)                          |                                       |
# | A6  | 1 行に複数の演算子                               | なし             | 出現順のリスト                      |                                       |
# | A7  | 語頭の `#` より後ろ                              | なし             | ([], None)                          | ADR 除去しない条件 4（コメント内）    |
# | A8  | クォート内・`\` エスケープ後                      | なし             | ([], None)                          | ADR 除去しない条件 4                  |
# | A9  | 語中の `#`・演算子の後のコメントやリダイレクト・クォート内の `#` | なし | 演算子を採る                 | A7 / A8 の陰性対照                    |
# | A10 | 開いた `"` の内側                                | `"`              | ([], `"`)                           | クォートは行をまたぐ                  |
# | A11 | 行内でクォートが閉じた後                         | `"`              | 演算子を採り None                   |                                       |
# | A12 | 単一クォート内の `\`                             | `'`              | `\` は literal で閉じる             |                                       |
# | A13 | 二重クォート内の `\`                             | `"`              | 次の 1 文字を消費して閉じない       |                                       |
# | A14 | 閉じないクォート                                 | なし             | ([], 開いたクォート)                | 次行へ持ち越す                        |
#
# B. 関数: claq.hooks.heredoc._line_keeps_heredoc_bodies
# | ID | 演算子行の形                                       | 期待値 | 備考                                    |
# |----|----------------------------------------------------|--------|-----------------------------------------|
# | B1 | 継続演算子・開いたグループで終わる（行末コメント除く） | True | ADR 除去しない条件 2                    |
# | B2 | シェル名のトークンがある（位置は問わない）         | True   | ADR 除去しない条件 1（`sudo bash` 等）  |
# | B3 | 本文実行ビルトイン `.` / `source` / `eval`         | True   | ADR 除去しない条件 1                    |
# | B4 | どれにも当たらない                                 | False  |                                         |
#
# C. 関数: claq.hooks.heredoc.strip_data_heredoc_bodies（_consume_heredoc_bodies を含む）
# | ID  | 入力                                      | 期待値                                 | 備考                                       |
# |-----|-------------------------------------------|----------------------------------------|--------------------------------------------|
# | C1  | `<<` を含まない・herestring だけ          | そのまま                               |                                            |
# | C2  | データ heredoc                            | 本文を除き終端行を残す                 | 冪等                                       |
# | C3  | 演算子行が本文を残す形（表 B が True）    | その行以降をそのまま                   | ADR 除去しない条件 1・2                    |
# | C4  | 終端行が見つからない                      | その行以降をそのまま                   | ADR 除去しない条件 3（CRLF・`EOF ` だけ）  |
# | C5  | 終端後に後続のコマンド                    | 後続は残る                             |                                            |
# | C6  | 同一行に複数の heredoc                    | 宣言順に消費する                       |                                            |
# | C7  | 本文中の `<<`                             | 演算子として再検出しない               | 同期ずれを防ぐ                             |
# | C8  | `<<-`                                     | タブを剥がして終端照合                 |                                            |
# | C9  | 後続に空白のある終端行の後に厳密な終端行  | 空白付きは本文、厳密な行で終端         | POSIX どおり                               |
# | C10 | heredoc を開始しない `<<`                 | 剥がさない                             | ADR 除去しない条件 4                       |
# | C11 | 本文・終端行に `#` や引用符               | クォート状態を持ち越さない             | 非本文行だけを鎖にする                     |
# | C12 | 1 行に検査予算いっぱいの演算子            | 線形時間で返る                         | 2.4 秒かかった回帰                         |
#
# D. 軸: 保護フック 3 種 × heredoc の形（launcher 経由の実プロセス）
# | ID | heredoc の形                         | 本文                   | 期待 exit | 備考                                       |
# |----|--------------------------------------|------------------------|-----------|--------------------------------------------|
# | D1 | データ heredoc                       | 各フックの deny 対象   | 0         | 説明文書を書ける                           |
# | D2 | 本文を実行する形                     | 各フックの deny 対象   | 2         |                                            |
# | D3 | データ heredoc（commit 品質）        | `git commit` を含む散文 | 0         | 品質スキャン自体が走らない                 |
# | D4 | heredoc を開始しない `<<`            | 各フックの deny 対象   | 2         | 後続行は実行される                         |
# | D5 | 本物の heredoc（D4 の対照）          | 各フックの deny 対象   | 0         | 片側だけだと常に剥がす/剥がさない実装が通る |

"""heredoc のデータ本文の除去と、3 つの保護フックが heredoc 本文へ与える分類。

前半は `heredoc` モジュールの関数単体。後半は正規化の適用点がフックごとに異なる
（`has_bypass_flag` / `find_protected_write` / `evaluate` のループ）ため、片側だけ変更されたときの
ドリフトを実プロセスで 1 つの表にして検出する。
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

from claq.hooks import heredoc, shell_tokens

from ._support import LAUNCHER, PLUGIN_ROOT, _bash, _git


def _p(row: str, label: str, *values: Any) -> Any:
    """表の行 ID とラベルを id に持つ parametrize の 1 ケースを作る。"""
    return pytest.param(*values, id=f"{row}-{label}")


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        _p("A1", "no-operator", "echo hi", []),
        _p("A2", "bare", "cat <<EOF", [("EOF", False)]),
        _p("A2", "spaced", "cat << EOF", [("EOF", False)]),
        _p("A2", "single-quoted", "cat <<'E O F'", [("E O F", False)]),
        _p("A2", "double-quoted", 'cat <<"EOF"', [("EOF", False)]),
        _p("A2", "backslash-prefixed", "cat <<\\EOF", [("EOF", False)]),
        _p("A3", "tab-strip", "cat <<-EOF", [("EOF", True)]),
        _p("A4", "empty-word", "cat <<''", [("", False)]),
        _p("A5", "herestring-spaced", "grep x <<< 'y'", []),
        _p("A5", "herestring-glued", "grep x <<<EOF", []),
        _p("A6", "two-operators", "cat <<A <<B", [("A", False), ("B", False)]),
        _p("A7", "line-start-comment", "# <<EOF", []),
        _p("A7", "indented-comment", "  # <<EOF", []),
        _p("A7", "trailing-comment", "cat x # <<EOF", []),
        _p("A8", "double-quoted", 'echo "<<EOF"', []),
        _p("A8", "single-quoted", "echo '<<EOF'", []),
        _p("A8", "escaped", r"echo \<<EOF", []),
        _p("A9", "hash-mid-word", "echo a#b <<EOF", [("EOF", False)]),
        _p("A9", "comment-after-operator", "cat <<EOF # note", [("EOF", False)]),
        _p("A9", "redirect-after-operator", "cat <<EOF > out.md", [("EOF", False)]),
        _p("A9", "quoted-hash-before", "echo '#' && cat <<EOF", [("EOF", False)]),
    ],
)
def test_heredoc_delimiters(line: str, expected: list[tuple[str, bool]]) -> None:
    """A1, A2, A3, A4, A5, A6, A7, A8, A9: 区切り語を出現順に返し、herestring・コメント内・クォート内・エスケープ後は拾わない。"""
    assert heredoc._heredoc_delimiters(line, None) == (expected, None)


@pytest.mark.parametrize(
    ("line", "quote", "expected"),
    [
        _p("A10", "inside-open-double", "still quoted <<EOF", '"', ([], '"')),
        _p("A10", "hash-inside-open-double", 'a # b" && cat <<EOF', '"', ([("EOF", False)], None)),
        _p("A11", "closed-then-operator", 'end" && cat <<EOF', '"', ([("EOF", False)], None)),
        _p("A12", "single-quote-backslash-literal", r"a\' <<EOF", "'", ([("EOF", False)], None)),
        _p("A13", "double-quote-backslash-escapes", r'a\" <<EOF', '"', ([], '"')),
        _p("A14", "unclosed-carries", 'echo "open', None, ([], '"')),
    ],
)
def test_heredoc_delimiters_carries_quote_state(line: str, quote: str | None, expected: tuple[Any, ...]) -> None:
    """A10, A11, A12, A13, A14: クォート状態を行をまたいで持ち越し、行末の状態を返す。"""
    assert heredoc._heredoc_delimiters(line, quote) == expected


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        _p("B1", "pipe", "cat <<'EOF' |", True),
        _p("B1", "background", "cat <<'EOF' &", True),
        _p("B1", "backslash", "cat <<'EOF' \\", True),
        _p("B1", "pipe-then-comment", "cat <<'EOF' | # c", True),
        _p("B1", "open-group", "cat <<'EOF' | {", True),
        _p("B2", "bash", "bash <<'EOF'", True),
        _p("B2", "sudo-bash", "sudo bash <<'EOF'", True),
        _p("B2", "pipe-to-bash", "cat <<'EOF' | bash", True),
        _p("B2", "bash-as-argument", "echo bash <<'EOF'", True),
        _p("B3", "dot", ". /dev/stdin <<'EOF'", True),
        _p("B3", "source", "source /dev/stdin <<'EOF'", True),
        _p("B3", "eval", "eval $(cat <<'EOF'", True),
        _p("B4", "cat-redirect", "cat > note.md <<'EOF'", False),
        _p("B4", "tee", "tee note.md <<'EOF'", False),
    ],
)
def test_line_keeps_heredoc_bodies(line: str, expected: bool) -> None:
    """B1, B2, B3, B4: 本文が実行されうる形・次行へ繋がる形だけを残す側へ倒す。"""
    assert heredoc._line_keeps_heredoc_bodies(line) is expected


_NV = "git commit --no-verify"


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        _p("C1", "no-heredoc", "echo 'git commit --no-verify'", "echo 'git commit --no-verify'"),
        _p("C1", "herestring", "grep x <<< 'git commit'", "grep x <<< 'git commit'"),
        _p("C2", "quoted-delimiter", f"cat > note.md <<'EOF'\n{_NV}\nEOF", "cat > note.md <<'EOF'\nEOF"),
        _p("C2", "bare-delimiter", "cat <<EOF > note.md\nprintf x > pyproject.toml\nEOF", "cat <<EOF > note.md\nEOF"),
        _p("C3", "shell", f"bash <<'EOF'\n{_NV}\nEOF", f"bash <<'EOF'\n{_NV}\nEOF"),
        _p("C3", "pipe-to-shell", f"cat <<'EOF' | bash\n{_NV}\nEOF", f"cat <<'EOF' | bash\n{_NV}\nEOF"),
        _p("C3", "continuation", f"cat <<'EOF' |\n{_NV}\nEOF", f"cat <<'EOF' |\n{_NV}\nEOF"),
        _p("C3", "continuation-then-bash", f"cat <<'EOF' |\nbash\n{_NV}\nEOF", f"cat <<'EOF' |\nbash\n{_NV}\nEOF"),
        _p("C4", "unterminated", f"cat > note.md <<'EOF'\n{_NV}", f"cat > note.md <<'EOF'\n{_NV}"),
        _p(
            "C4",
            "crlf",
            f"cat > note.md <<'EOF'\r\n{_NV}\r\nEOF\r\n",
            f"cat > note.md <<'EOF'\r\n{_NV}\r\nEOF\r\n",
        ),
        _p("C4", "only-spaced-terminator", f"cat > n.md <<'EOF'\n{_NV}\nEOF ", f"cat > n.md <<'EOF'\n{_NV}\nEOF "),
        _p("C5", "command-after", "cat > n.md <<'EOF'\nprose\nEOF\ngit commit -m x", "cat > n.md <<'EOF'\nEOF\ngit commit -m x"),
        _p("C6", "two-on-one-line", "cat <<A <<B\nb1\nA\nb2\nB", "cat <<A <<B\nA\nB"),
        _p("C7", "operator-in-body", "cat > n.md <<'OUTER'\ncat <<'INNER'\nx\nINNER\nOUTER", "cat > n.md <<'OUTER'\nOUTER"),
        _p("C8", "tab-strip", f"cat > n.md <<-\tEOF\n\t{_NV}\n\tEOF", "cat > n.md <<-\tEOF\n\tEOF"),
        _p("C9", "spaced-then-exact", "cat > n.md <<'EOF'\nprose\nEOF \nEOF", "cat > n.md <<'EOF'\nEOF"),
        _p("C10", "comment", f"# <<EOF\n{_NV} -m x\nEOF", f"# <<EOF\n{_NV} -m x\nEOF"),
        _p("C10", "double-quoted", f'echo "<<EOF"\n{_NV} -m x\nEOF', f'echo "<<EOF"\n{_NV} -m x\nEOF'),
        _p("C10", "single-quoted", f"echo '<<EOF'\n{_NV} -m x\nEOF", f"echo '<<EOF'\n{_NV} -m x\nEOF"),
        _p("C10", "escaped", f"echo \\<<EOF\n{_NV} -m x\nEOF", f"echo \\<<EOF\n{_NV} -m x\nEOF"),
        _p("C10", "quote-open-across-lines", f'echo "open\n<<EOF\n{_NV}\nEOF', f'echo "open\n<<EOF\n{_NV}\nEOF'),
        _p("C11", "trailing-comment-on-operator", f"cat > n.md <<'EOF' # note\n{_NV}\nEOF", "cat > n.md <<'EOF' # note\nEOF"),
        _p("C11", "hash-and-apostrophe-in-body", f"cat > n.md <<'EOF'\ndon't # note\nEOF\n{_NV}", f"cat > n.md <<'EOF'\nEOF\n{_NV}"),
        _p("C11", "quote-in-terminator", f"cat > n.md <<\"E'F\"\nprose\nE'F\n{_NV}", f"cat > n.md <<\"E'F\"\nE'F\n{_NV}"),
    ],
)
def test_strip_data_heredoc_bodies(command: str, expected: str) -> None:
    """C1, C2, C3, C4, C5, C6, C7, C8, C9, C10, C11: データ本文だけを落とし、終端行を残すので再適用しても変わらない。"""
    assert heredoc.strip_data_heredoc_bodies(command) == expected
    assert heredoc.strip_data_heredoc_bodies(expected) == expected


def test_many_heredoc_operators_on_one_line_stay_linear() -> None:
    """C12: 検査予算いっぱいの 1 行に演算子が並んでも、演算子ごとに行頭から探さない。"""
    line = ("<<a " * (shell_tokens.MAX_COMMAND_BYTES // 4))[: shell_tokens.MAX_COMMAND_BYTES]
    started = time.perf_counter()
    heredoc.strip_data_heredoc_bodies(line)
    assert time.perf_counter() - started < 1.0


# 表 D を流す 3 フックと、それぞれが deny すべき本文。
_HOOK_BODIES = {
    "claq.hooks.block_no_verify": "git commit --no-verify -m x",
    "claq.hooks.bash_config_protection": "printf x > ruff.toml",
    "claq.hooks.pre_bash_commit_quality": "git add . && git commit -m x",
}

# 本文がデータとして扱われる演算子行（D1 / D3）。
_DATA_HEREDOC_LINES = ("cat > note.md <<'EOF'", "tee note.md <<'EOF'", "python3 - <<'EOF'", "jq -f - <<'EOF'")


def _run(hook: str, command: str, tmp_home: Path, cwd: Path) -> subprocess.CompletedProcess[str]:
    """リポジトリ内 launcher で hook を実行する（HOME は一時ディレクトリ、cwd はリポジトリスコープ判定の基準）。"""
    env = {
        "HOME": str(tmp_home),
        "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
        "CLAUDE_PLUGIN_ROOT": str(PLUGIN_ROOT),
    }
    return subprocess.run(
        [sys.executable, str(LAUNCHER), hook],
        input=json.dumps(_bash(command)),
        capture_output=True,
        text=True,
        env=env,
        cwd=str(cwd),
        timeout=30,
        check=False,
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """保護対象ファイル判定の基準になる使い捨て git リポジトリ。"""
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", ".")
    return root


@pytest.mark.parametrize("hook", sorted(_HOOK_BODIES))
@pytest.mark.parametrize(
    ("template", "expected"),
    [
        *(_p("D1", line.split()[0], f"{line}\n{{body}}\nEOF", 0) for line in _DATA_HEREDOC_LINES),
        _p("D2", "bash", "bash <<'EOF'\n{body}\nEOF", 2),
        _p("D2", "pipe-to-bash", "cat <<'EOF' | bash\n{body}\nEOF", 2),
        _p("D2", "sh", "sh <<'EOF'\n{body}\nEOF", 2),
        _p("D4", "comment", "# <<EOF\n{body}\nEOF", 2),
        # `ls .` だと `.` が本文実行ビルトインに当たり、演算子の誤認があっても deny になって何も固定しない。
        _p("D4", "trailing-comment", "ls -a # <<EOF\n{body}\nEOF", 2),
        _p("D4", "double-quoted", 'echo "<<EOF"\n{body}\nEOF', 2),
        _p("D4", "single-quoted", "echo '<<EOF'\n{body}\nEOF", 2),
        _p("D4", "escaped", "echo \\<<EOF\n{body}\nEOF", 2),
        _p("D4", "quote-open-across-lines", 'echo "open\n<<EOF\n{body}\nEOF', 2),
        _p("D4", "body-hash-and-apostrophe", "cat > note.md <<'EOF'\ndon't # note\nEOF\n{body}", 2),
        _p("D5", "real-heredoc", "cat > note.md <<'EOF'\n{body}\nEOF", 0),
        _p("D5", "operator-in-body", "cat > note.md <<'OUTER'\n{body}\n<<INNER\nOUTER", 0),
        _p("D5", "trailing-comment", "cat > note.md <<'EOF' # note\n{body}\nEOF", 0),
    ],
)
def test_heredoc_body_verdict(hook: str, template: str, expected: int, tmp_path: Path, repo: Path) -> None:
    """D1, D2, D4, D5: データ本文は通し、本文が実行される形と heredoc を開始しない `<<` の後続行はブロックする。"""
    result = _run(hook, template.format(body=_HOOK_BODIES[hook]), tmp_path, repo)

    assert result.returncode == expected, f"{hook}: exit {result.returncode} err={result.stderr[:200]}"


@pytest.mark.parametrize("operator_line", _DATA_HEREDOC_LINES)
def test_commit_quality_does_not_scan_for_data_heredoc_body(operator_line: str, tmp_path: Path, repo: Path) -> None:
    """D3: データ本文の `git commit` で staged 検査へ入らない（exit code ではなく品質スキャンのログで判定する）。"""
    command = f"{operator_line}\ngit commit の品質ゲートについて書く\nEOF"

    result = _run("claq.hooks.pre_bash_commit_quality", command, tmp_path, repo)

    assert result.returncode == 0
    assert "Checking" not in result.stderr, f"データ本文で品質スキャンが走った: {result.stderr[:200]}"
