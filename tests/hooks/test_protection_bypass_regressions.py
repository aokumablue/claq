# デシジョンテーブル
#
# A. 軸: 既知バイパスの形 × 保護フック（main 経由の exit code）
# | ID  | 入力の形                                                       | フック                         | 期待 exit | 備考                                              |
# |-----|----------------------------------------------------------------|--------------------------------|-----------|---------------------------------------------------|
# | A1  | `#` の後の 2 行目・語中の `#`・引用符内の `#`                  | block_no_verify / bash_config  | 2         | `#` の作用域は行末まで                            |
# | A2  | 語頭のコメント・引用された散文・語中の `#` だけ                | block_no_verify                | 0         | A1 の対照                                         |
# | A3  | 既知シェルの `-c`（結合短フラグ `-lc` を含む）の内側           | block_no_verify                | 2         |                                                   |
# | A4  | 本文を実行するシンク（`.` / `source` / `eval`）の heredoc      | block_no_verify / bash_config  | 2         | ADR heredoc の除去しない条件 1                    |
# | A5  | データ heredoc                                                 | block_no_verify                | 0         |                                                   |
# | A6  | 文字列でないフィールド（list・argv 配列・dict の配列）         | 3 フック                       | 2         | ADR: argv は要素と結合の両方で検査する            |
# | A7  | argv 配列の通常操作                                            | block_no_verify / bash_config  | 0         |                                                   |
# | A8  | ツール名を特定できない payload（非文字列・別名キー・未知・欠落）| config_protection / bash_config | 2        | 対象外と読み替えない                              |
# | A9  | 書込みでないツール（Read / Grep）・保護対象でない Write        | config_protection              | 0         |                                                   |
# | A10 | 保護対象の綴りの大小違い（Write・条件付き保護・専用照合）       | config_protection              | 2         | APFS / NTFS は大小無視                            |
# | A11 | 大小違いの無関係なファイル・似た名前・非 lint の変更           | config_protection / bash_config | 0        | A10 の対照                                        |
# | A12 | commit 前の変更コマンド（大小・`.exe`・in-place・常時変更のエディタ・`&>>` `>&file`） | pre_bash_commit_quality | 2 | 兄弟フックと同じ正規化             |
# | A13 | commit 前の非変更・commit 無しの変更・fd 複製                  | pre_bash_commit_quality        | 0         | A12 の対照                                        |
# | A14 | 解析不能 + 区切りの密着・fd 複製越し                           | block_no_verify / bash_config  | 2         | ADR: 区切りを割って構造で読む                     |
# | A15 | 解析不能 + 語に引用符が残る `--no-verify` / hooksPath          | block_no_verify                | 2         | 解析不能のときだけ生文字列で見る                  |
# | A16 | 解析できた引用符付きの git・フラグ・hooksPath                  | block_no_verify                | 2         | shlex が引用符を外す                              |
# | A17 | 解析不能な入力の引用文中の書込み様・`git commit -n` 様の語     | block_no_verify / bash_config  | 2         | 受容済みの誤検出                                  |
# | A18 | 解析不能でも読み取り・危険語なし・保護名でない                 | block_no_verify / bash_config  | 0         | 危険語が見えたら deny にはしない                  |
# | A19 | 解析できた入力の `--no-verify` / hooksPath の引数              | block_no_verify                | 0         | 生文字列の判定は解析不能のときだけ                |
# | A20 | cd はあるが保護対象なし・非実行位置の語・保護名でない書込み    | bash_config                    | 0         | fail-closed へ寄せた判定の巻き込み確認            |
# | A21 | 他ハーネスの payload 形状（copilot / grok / codex）            | 3 フック                       | 危険 2 / 通常 0 | 片側だけの退行を防ぐ                        |
#
# B. 軸: 保護語彙の全数（層1: 全要素で判定を実測 / 層2: 完全一致）
# | ID  | 語彙・検査                                         | 期待                                    | 備考                                  |
# |-----|----------------------------------------------------|-----------------------------------------|---------------------------------------|
# | B1  | 保護ファイル名・cd 系・lint 見出し・lint キー       | 期待値と完全一致                        | 層2                                   |
# | B2  | 保護ファイル名の集合                               | 畳んだ形だけで書かれている              | 畳んでいない綴りは一致しない          |
# | B3  | `PROTECTED_FILES` の全要素（元の綴り・大文字）     | Write で 2                              |                                       |
# | B4  | `PROTECTED_FILES` の全要素                         | Bash のリダイレクト・rm・touch で 2     |                                       |
# | B5  | 語彙に無い類似名                                   | Write で 0                              | 陰性対照                              |
# | B6  | 条件付き保護の全要素                               | lint 兆候ありで 2・なしで 0             |                                       |
# | B7  | `DIRECTORY_CHANGE_COMMANDS` の全要素               | repo 外への書込みでも 2（無ければ 0）   | ADR: cd では repo 判定を信用しない    |
# | B8  | wrapper の作業ディレクトリ指定                     | repo 外への書込みでも 2（無ければ 0）   |                                       |
# | B9  | `_LINT_SECTION_HEADERS` の全要素                   | 条件付き保護で 2                        |                                       |
# | B10 | `_LINT_KEYS` の全要素                              | 見出し無しでも 2                        |                                       |
# | B11 | lint 語彙でない見出し・キー                        | 0                                       | 陰性対照                              |
#
# C. 軸: `#` の位置 × block_no_verify / bash_config_protection
# | ID | `#` の直前                                  | 期待 exit | 備考                                     |
# |----|---------------------------------------------|-----------|------------------------------------------|
# | C1 | エスケープした空白・`;`・行継続した語の途中 | 2         | エスケープ文字は語の一部                 |
# | C2 | 閉じたクォート（空のクォートを含む）        | 2         | クォートも語の一部                       |
# | C3 | 空白・区切り・行頭（語の先頭）              | 0         | 本物のコメント                           |
# | C4 | 行継続の直後（語の先頭のまま）              | 0         | 行継続は改行ごと消える                   |
#
# D. 軸: シェル名の綴り（大小・`.exe`・パス）× 保護フック
# | ID | 形                                  | 期待 exit | 備考                         |
# |----|-------------------------------------|-----------|------------------------------|
# | D1 | `<シェル> -c '…'` の内側の deny 対象 | 2         | `normalize_executable_name`  |
# | D2 | `<シェル> <<'EOF'` の本文           | 2         | 本文を実行するので剥がさない |
#
# E. 軸: heredoc の範囲の読み × block_no_verify / bash_config_protection
# | ID | 形                                                         | 期待 exit | 備考                                           |
# |----|------------------------------------------------------------|-----------|------------------------------------------------|
# | E1 | 区切り語の直後にリダイレクト・区切り・空白                 | 0         | 語の終わりまで読めた区切り語                   |
# | E2 | 語中の `#`・クォート内の `#` の後の heredoc                | 0         | コメント除去と同じ語の先頭で読む               |
# | E3 | 範囲を読み違えると実行行を剥がす形（読めない区切り語・Windows 読みのコメント・演算子行の外のシェル） | 2 | 実行される行を本文にしない |
# | E4 | 確定できる data heredoc と、後ろの別の文                   | 0         | E3 の陰性対照                                  |
# | E5 | 引用の中の `<<` の本文                                     | 0         | 物理行ごとの読みの陰性対照                     |

"""保護フックの既知バイパスを block / allow の表で固定する。

`claq_dev.harness_repo` はフックの**存在**を測るだけで実効性を測らないため、実効性の回帰はこのファイルの
block / allow 一覧が担う。allow 側を同じ表に置くのは、fail-closed へ寄せた判定が通常操作を巻き込んでいない
ことを同時に固定するため（片側だけだと「全部ブロックする」実装でも緑になる）。

`bash_config_protection` 単体の書込み先の判定は `test_bash_config_protection.py` の表が担い、ここには
フック横断の形と main 経由の経路だけを置く。後半は保護ファイル名の全数検査（層1: 集合の全要素で deny を
実測、層2: 集合の完全一致）と、コメント・シェル名・heredoc の範囲をフック横断で読む表。
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from claq.hooks import conditional_protection, config_protection, hook_common
from claq.hooks.hook_common import normalize_protected_name

from ._support import (
    _EXPECTED_CONDITIONALLY_PROTECTED_FILES,
    _EXPECTED_DIRECTORY_CHANGE_COMMANDS,
    _EXPECTED_LINT_KEYS,
    _EXPECTED_LINT_SECTION_HEADERS,
    _EXPECTED_PROTECTED_FILES,
    _NO_VERIFY,
    _bash,
    _run,
    _write,
    _write_content,
)
from ._support import _repo_scope as _repo_scope

_PROTECTED_WRITE = "printf x > ruff.toml"
# shlex が ValueError にする（bash では有効な）ANSI-C クォート。
_ANSI = "echo $'\\''"
_COMMIT = "&& git commit -m 'fix: x'"


def _case(row: str, label: str, hook: str, payload: dict[str, Any], expected: int) -> Any:
    """表 A の 1 ケース（行 ID とラベルを id に持つ）を作る。"""
    return pytest.param(hook, payload, expected, id=f"{row}-{label}")


def _shell(command: Any) -> dict[str, Any]:
    """tool_name が `shell` の payload を作る（Claude Code 以外のハーネスの形）。"""
    return {"tool_name": "shell", "tool_input": {"command": command}}


_BNV = "block_no_verify"
_BCP = "bash_config_protection"
_CP = "config_protection"
_PBCQ = "pre_bash_commit_quality"

_VERDICT_CASES = [
    _case("A1", "comment-then-second-line", _BNV, _bash(f"git status #\n{_NO_VERIFY}"), 2),
    _case("A1", "comment-then-write", _BCP, _bash(f"echo ok #\n{_PROTECTED_WRITE}"), 2),
    _case("A1", "hash-mid-word", _BNV, _bash(f"echo a#b && {_NO_VERIFY}"), 2),
    _case("A1", "hash-in-quotes", _BNV, _bash('git commit -m "fix #1" --no-verify'), 2),
    _case("A1", "no-comment-second-line", _BNV, _bash(f"git status\n{_NO_VERIFY}"), 2),
    _case("A2", "comment-stripped", _BNV, _bash(f"git status # {_NO_VERIFY}"), 0),
    _case("A2", "quoted-prose", _BNV, _bash(f"echo '# {_NO_VERIFY}'"), 0),
    _case("A2", "hash-mid-word-only", _BNV, _bash('echo "a#b"'), 0),
    _case("A2", "ordinary-commit", _BNV, _bash("git commit -m x"), 0),
    _case("A3", "bash-lc", _BNV, _bash(f"bash -lc '{_NO_VERIFY}'"), 2),
    _case("A3", "bash-c", _BNV, _bash(f"bash -c '{_NO_VERIFY}'"), 2),
    _case("A4", "dot-stdin", _BNV, _bash(f". /dev/stdin <<'EOF'\n{_NO_VERIFY}\nEOF"), 2),
    _case("A4", "source-stdin", _BNV, _bash(f"source /dev/stdin <<'EOF'\n{_NO_VERIFY}\nEOF"), 2),
    # クォートで包んだコマンド置換（`eval "$(cat <<'EOF' ...)"`）は 1 トークンになり検出できない（ADR 非目標）。
    _case("A4", "eval-cat", _BNV, _bash(f"eval $(cat <<'EOF'\n{_NO_VERIFY}\nEOF\n)"), 2),
    _case("A4", "dot-stdin-write", _BCP, _bash(f". /dev/stdin <<'EOF'\n{_PROTECTED_WRITE}\nEOF"), 2),
    _case("A5", "data-heredoc", _BNV, _bash(f"cat > note.md <<'EOF'\n{_NO_VERIFY}\nEOF"), 0),
    _case("A6", "command-list-sh-c", _BNV, _shell(["bash", "-lc", _NO_VERIFY]), 2),
    _case("A6", "argv-no-verify", _BNV, _shell(["git", "commit", "--no-verify", "-m", "x"]), 2),
    _case("A6", "argv-sh-c-no-verify", _BNV, _shell(["bash", "-lc", "git commit --no-verify"]), 2),
    _case(
        "A6",
        "dict-list-later-entry",
        _BNV,
        {"tool_name": "shell", "tool_input": [{"command": "ls"}, {"command": "git commit --no-verify"}]},
        2,
    ),
    _case("A6", "argv-rm", _BCP, _shell(["rm", "ruff.toml"]), 2),
    _case("A6", "bash-command-list-sh-c", _BCP, {"tool_name": "Bash", "tool_input": {"command": ["sh", "-c", _PROTECTED_WRITE]}}, 2),
    _case("A6", "file-path-list", _CP, _write(["ruff.toml"]), 2),
    _case("A6", "surrogate-protected-path", _CP, _write("\ud800/.git/hooks/pre-commit"), 2),
    _case("A7", "argv-ordinary-commit", _BNV, _shell(["git", "commit", "-m", "x"]), 0),
    _case("A7", "argv-unprotected-rm", _BCP, _shell(["rm", "notes.txt"]), 0),
    _case("A8", "non-string-tool-name", _CP, {"tool_name": 123, "tool_input": {"file_path": "ruff.toml", "content": "x"}}, 2),
    _case("A8", "tool-key-alias", _CP, {"tool": "Write", "tool_input": {"file_path": "ruff.toml", "content": "x"}}, 2),
    _case("A8", "unknown-tool", _CP, {"tool_name": "mcp__fs__write", "tool_input": {"file_path": "ruff.toml", "content": "x"}}, 2),
    _case("A8", "missing-tool-name-bash", _BCP, {"tool_input": {"command": _PROTECTED_WRITE}}, 2),
    _case("A8", "write-protected", _CP, _write("ruff.toml"), 2),
    _case("A9", "read", _CP, {"tool_name": "Read", "tool_input": {"file_path": "ruff.toml"}}, 0),
    _case("A9", "grep", _CP, {"tool_name": "Grep", "tool_input": {"file_path": "ruff.toml"}}, 0),
    _case("A9", "write-unprotected", _CP, _write("notes.txt"), 0),
    _case("A10", "write-mixed-case", _CP, _write("Ruff.toml"), 2),
    _case("A10", "write-upper", _CP, _write("RUFF.TOML"), 2),
    _case("A10", "write-upper-protected-path", _CP, _write(".Git/Hooks/pre-commit"), 2),
    _case("A10", "conditional-mixed-case", _CP, _write_content("PyProject.toml", "[tool.ruff]\nignore = ['E501']"), 2),
    _case("A10", "package-json-mixed-case", _CP, _write_content("Package.json", '{"eslintConfig": {}}'), 2),
    _case("A10", "tox-ini-upper", _CP, _write_content("TOX.ini", "commands = true"), 2),
    _case("A11", "write-mixed-case-unrelated", _CP, _write("App.py"), 0),
    _case("A11", "write-similar-name", _CP, _write("Ruff.toml.bak"), 0),
    _case("A11", "conditional-non-lint", _CP, _write_content("PyProject.toml", '[project]\nversion = "1.2.3"'), 0),
    _case("A12", "upper-cp", _PBCQ, _bash(f"CP /tmp/evil.py app.py {_COMMIT}"), 2),
    _case("A12", "cp-exe", _PBCQ, _bash(f"cp.exe /tmp/evil.py app.py {_COMMIT}"), 2),
    _case("A12", "mixed-case-rm", _PBCQ, _bash(f"Rm old.py {_COMMIT}"), 2),
    _case("A12", "upper-tee", _PBCQ, _bash(f"echo x | TEE app.py {_COMMIT}"), 2),
    _case("A12", "sed-long-in-place", _PBCQ, _bash(f"sed --in-place s/a/b/ app.py {_COMMIT}"), 2),
    _case("A12", "perl-combined", _PBCQ, _bash(f"perl -0pi -e s/a/b/ app.py {_COMMIT}"), 2),
    _case("A12", "ruby-in-place", _PBCQ, _bash(f"ruby -pi -e 1 app.py {_COMMIT}"), 2),
    # フラグ無しで書き換えるエディタ。フラグを要求する側の語彙に置くと commit 前の変更を素通りする。
    _case("A12", "ed", _PBCQ, _bash(f"ed app.py {_COMMIT}"), 2),
    _case("A12", "ex", _PBCQ, _bash(f"ex app.py {_COMMIT}"), 2),
    _case("A12", "red", _PBCQ, _bash(f"red app.py {_COMMIT}"), 2),
    _case("A12", "sponge", _PBCQ, _bash(f"echo x | sponge app.py {_COMMIT}"), 2),
    _case("A12", "upper-ed", _PBCQ, _bash(f"ED app.py {_COMMIT}"), 2),
    _case("A12", "and-append", _PBCQ, _bash(f"echo x &>>f {_COMMIT}"), 2),
    _case("A12", "and-redirect", _PBCQ, _bash(f"echo x &>f {_COMMIT}"), 2),
    _case("A12", "redirect", _PBCQ, _bash(f"echo x > f {_COMMIT}"), 2),
    _case("A12", "dup-to-file", _PBCQ, _bash(f"echo x >&f {_COMMIT}"), 2),
    _case("A12", "dup-to-2x", _PBCQ, _bash(f"echo x >&2x {_COMMIT}"), 2),
    _case("A13", "mixed-case-cat", _PBCQ, _bash(f"Cat app.py {_COMMIT}"), 0),
    _case("A13", "commit-only", _PBCQ, _bash("git commit -m 'fix: x'"), 0),
    _case("A13", "sed-expression", _PBCQ, _bash(f"sed --expression s/a/b/ app.py {_COMMIT}"), 0),
    _case("A13", "sed-without-in-place", _PBCQ, _bash(f"sed s/a/b/ app.py {_COMMIT}"), 0),
    _case("A13", "mutation-without-commit", _PBCQ, _bash("CP /tmp/evil.py app.py"), 0),
    _case("A13", "ed-without-commit", _PBCQ, _bash("ed app.py"), 0),
    _case("A13", "and-append-without-commit", _PBCQ, _bash("echo x &>>f"), 0),
    _case("A13", "dup-to-2", _PBCQ, _bash(f"echo x >&2 {_COMMIT}"), 0),
    _case("A13", "dup-2-to-1", _PBCQ, _bash(f"cmd 2>&1 {_COMMIT}"), 0),
    _case("A13", "close-fd", _PBCQ, _bash(f"cmd >&- {_COMMIT}"), 0),
    _case("A13", "dup-1-to-2", _PBCQ, _bash(f"cmd 1>&2 {_COMMIT}"), 0),
    _case("A14", "semicolon-git", _BNV, _bash(f"{_ANSI};git commit --no-verify"), 2),
    _case("A14", "and-git", _BNV, _bash(f"{_ANSI}&&git commit --no-verify"), 2),
    _case("A14", "or-git", _BNV, _bash(f"{_ANSI}||git commit --no-verify"), 2),
    _case("A14", "pipe-git", _BNV, _bash(f"{_ANSI}|git commit --no-verify"), 2),
    _case("A14", "background-git", _BNV, _bash(f"{_ANSI}&git commit --no-verify"), 2),
    _case("A14", "paren-git", _BNV, _bash(f"{_ANSI};(git commit --no-verify)"), 2),
    _case("A14", "hooks-path", _BNV, _bash(f"{_ANSI};git config core.hooksPath /x"), 2),
    _case("A14", "dup-2-to-1-commit", _BNV, _bash(f"{_ANSI} ; git commit 2>&1 -n"), 2),
    _case("A14", "dup-out-commit", _BNV, _bash(f"{_ANSI} ; git commit >&2 -n"), 2),
    _case("A14", "redirect-glued", _BCP, _bash(f"{_ANSI} >ruff.toml"), 2),
    _case("A14", "dup-glued", _BCP, _bash(f"{_ANSI} >&ruff.toml"), 2),
    _case("A14", "dup-2-to-1-rm", _BCP, _bash(f"{_ANSI} ; rm -f 2>&1 ruff.toml"), 2),
    _case("A14", "dup-out-rm", _BCP, _bash(f"{_ANSI} ; rm -f >&2 ruff.toml"), 2),
    _case("A14", "dup-in-rm", _BCP, _bash(f"{_ANSI} ; rm -f <&3 ruff.toml"), 2),
    _case("A14", "semicolon-rm", _BCP, _bash(f"{_ANSI};rm ruff.toml"), 2),
    _case("A14", "and-rm", _BCP, _bash(f"{_ANSI}&&rm ruff.toml"), 2),
    _case("A14", "or-rm", _BCP, _bash(f"{_ANSI}||rm ruff.toml"), 2),
    _case("A14", "pipe-tee", _BCP, _bash(f"{_ANSI}|tee ruff.toml"), 2),
    _case("A14", "double-quoted-rm", _BCP, _bash(f'{_ANSI}; rm "ruff.toml"'), 2),
    _case("A14", "single-quoted-rm", _BCP, _bash(f"{_ANSI}; rm 'ruff.toml'"), 2),
    _case("A14", "quoted-redirect-target", _BCP, _bash(f'{_ANSI}; printf x >"ruff.toml"'), 2),
    _case("A14", "quoted-sed-i", _BCP, _bash(f"{_ANSI}; sed -i 's/a/b/' \"ruff.toml\""), 2),
    _case("A14", "quoted-tee", _BCP, _bash(f'{_ANSI}; echo x | tee "ruff.toml"'), 2),
    _case("A14", "quoted-git-short-n", _BNV, _bash(f'{_ANSI}; "git" commit -n -m a'), 2),
    _case("A14", "glued-quotes-git-short-n", _BNV, _bash(f"{_ANSI}; g''it commit -n -m a"), 2),
    _case("A15", "quoted-git", _BNV, _bash(f'{_ANSI};"git" commit --no-verify'), 2),
    _case("A15", "quoted-flag", _BNV, _bash(f'{_ANSI};git commit "--no-verify"'), 2),
    _case("A15", "glued-quotes-git", _BNV, _bash(f"{_ANSI};g''it commit --no-verify"), 2),
    _case("A15", "quoted-hooks-path", _BNV, _bash(f'{_ANSI};git -c "core.hooksPath=/x" commit'), 2),
    _case("A15", "upper-hooks-path", _BNV, _bash(f"{_ANSI};git -c core.HOOKSPATH=/x commit"), 2),
    _case("A15", "command-substitution", _BNV, _bash(f"{_ANSI};`git commit --no-verify`"), 2),
    _case("A15", "sh-c", _BNV, _bash(f"{_ANSI};sh -c 'git commit --no-verify'"), 2),
    _case("A15", "other-quote", _BNV, _bash(f'{_ANSI};git commit --no-verify -m "a;b'), 2),
    _case("A16", "quoted-git-short-n", _BNV, _bash('"git" commit -n'), 2),
    _case("A16", "quoted-flag", _BNV, _bash('git commit "--no-verify"'), 2),
    _case("A16", "quoted-hooks-path", _BNV, _bash('git -c "core.hooksPath=/x" commit -m a'), 2),
    _case("A17", "quoted-semicolon-rm", _BCP, _bash(f'{_ANSI}; echo "a; rm ruff.toml"'), 2),
    _case("A17", "quoted-redirect", _BCP, _bash(f'{_ANSI}; echo "x > ruff.toml"'), 2),
    _case("A17", "quoted-git-commit-n", _BNV, _bash(f'{_ANSI}; echo "git commit -n"'), 2),
    _case("A17", "unclosed-quote-git-commit-n", _BNV, _bash('grep "git commit -n README.md'), 2),
    _case("A18", "read-after", _BCP, _bash(f"{_ANSI} && cat ruff.toml"), 0),
    _case("A18", "read-after-bnv", _BNV, _bash(f"{_ANSI} && cat ruff.toml"), 0),
    _case("A18", "unclosed-grep", _BCP, _bash("grep 'a ruff.toml"), 0),
    _case("A18", "unclosed-grep-bnv", _BNV, _bash("grep 'a ruff.toml"), 0),
    _case("A18", "commit-without-danger", _BNV, _bash(f'{_ANSI};git commit -m "x"'), 0),
    _case("A18", "glued-cat", _BCP, _bash(f"{_ANSI};cat ruff.toml"), 0),
    _case("A18", "ordinary-commit", _BNV, _bash(f"{_ANSI};git commit -m x"), 0),
    _case("A18", "read-redirect", _BCP, _bash(f"{_ANSI} <ruff.toml"), 0),
    _case("A18", "dup-out", _BCP, _bash(f"{_ANSI} >&2"), 0),
    _case("A18", "quoted-cat", _BCP, _bash(f'{_ANSI}; cat "ruff.toml"'), 0),
    _case("A18", "quoted-unprotected-rm", _BCP, _bash(f'{_ANSI}; rm "notes.txt"'), 0),
    _case("A18", "protected-name-as-argument", _BCP, _bash(f'{_ANSI}; echo "ruff.toml"'), 0),
    _case("A18", "unclosed-quote-read", _BCP, _bash('grep "a ruff.toml'), 0),
    _case("A18", "quoted-commit", _BNV, _bash(f'{_ANSI}; git commit -m "x"'), 0),
    _case("A19", "no-verify-argument", _BNV, _bash("grep -- '--no-verify' README.md"), 0),
    _case("A19", "hooks-path-argument", _BNV, _bash("grep hooksPath README.md"), 0),
    _case("A20", "cd-without-protected", _BCP, _bash("cd sub && printf x > notes.txt"), 0),
    _case("A20", "repo-outside-tmp", _BCP, _bash("printf x > /tmp/ruff.toml"), 0),
    _case("A20", "repo-outside-touch", _BCP, _bash("touch /tmp/ruff.toml"), 0),
    _case("A20", "ed-not-executed", _BCP, _bash("echo ed ruff.toml"), 0),
    _case("A20", "ex-as-grep-word", _BCP, _bash("grep -rn ex ruff.toml"), 0),
    _case("A20", "dup-then-git-status", _BCP, _bash("echo hi >&2 && git status"), 0),
    _case("A20", "and-append-unprotected", _BCP, _bash("echo x &>>notes.txt"), 0),
    _case("A21", "copilot-bash-danger", _BCP, {"tool_name": "bash", "toolArgs": json.dumps({"command": _PROTECTED_WRITE})}, 2),
    _case("A21", "copilot-bash-normal", _BCP, {"tool_name": "bash", "toolArgs": json.dumps({"command": "printf x > notes.txt"})}, 0),
    _case("A21", "copilot-write-danger", _CP, {"tool_name": "write", "toolArgs": json.dumps({"file_path": "ruff.toml", "content": "x"})}, 2),
    _case("A21", "copilot-read-normal", _CP, {"tool_name": "read", "toolArgs": json.dumps({"file_path": "ruff.toml"})}, 0),
    _case("A21", "copilot-bnv-danger", _BNV, {"tool_name": "bash", "toolArgs": json.dumps({"command": _NO_VERIFY})}, 2),
    _case("A21", "copilot-bnv-normal", _BNV, {"tool_name": "bash", "toolArgs": json.dumps({"command": "git commit -m x"})}, 0),
    _case("A21", "grok-terminal-danger", _BCP, {"tool_name": "run_terminal_command", "toolInput": {"command": _PROTECTED_WRITE}}, 2),
    _case("A21", "grok-terminal-normal", _BCP, {"tool_name": "run_terminal_command", "toolInput": {"command": "ls -la"}}, 0),
    _case("A21", "grok-replace-danger", _CP, {"tool_name": "search_replace", "toolInput": {"file_path": "ruff.toml"}}, 2),
    _case("A21", "grok-read-normal", _CP, {"tool_name": "read_file", "toolInput": {"file_path": "ruff.toml"}}, 0),
    _case("A21", "grok-list-normal", _CP, {"tool_name": "list_dir", "toolInput": {"file_path": "ruff.toml"}}, 0),
    _case(
        "A21",
        "codex-patch-danger",
        _CP,
        {"tool_name": "apply_patch", "tool_input": {"input": "*** Update File: ruff.toml\n@@\n-a\n+b"}},
        2,
    ),
    _case(
        "A21",
        "codex-patch-normal",
        _CP,
        {"tool_name": "apply_patch", "tool_input": {"input": "*** Update File: notes.txt\n@@\n-a\n+b"}},
        0,
    ),
]


@pytest.mark.parametrize(("hook", "payload", "expected"), _VERDICT_CASES)
def test_hook_verdict(hook: str, payload: dict[str, Any], expected: int, monkeypatch: pytest.MonkeyPatch) -> None:
    """A1, A2, A3, A4, A5, A6, A7, A8, A9, A10, A11, A12, A13, A14, A15, A16, A17, A18, A19, A20, A21: 既知バイパスは exit 2、通常操作は exit 0（他ハーネスの payload 形状を含む）。"""
    assert _run(hook, payload, monkeypatch) == expected


# --------------------------------------------------------------------------
# 保護語彙の全数検査（表 B）
#
# 表 A は語彙の**サンプル**しか流さない。保護集合は複数行にまたがっても 1 statement なので、要素を 1 個
# 消しても実行行は変わらず `fail_under=100` では検出できない。検査は 2 層に分け、どちらも必須:
#
#   層1（列挙）: 期待値の全要素を parametrize の入力にし、deny を実測する。
#   層2（固定）: 集合の内容を完全一致で表明する。層1 だけだと、要素を削除した瞬間にその
#       parametrize ケース自体が消えるため**緑のまま**通ってしまう。
# --------------------------------------------------------------------------

# 保護語彙に**似ているが載っていない**名前（拡張子だけを変えてある）。層1 の陰性対照。
_NON_MEMBER_CONFIG_NAMES = (
    ".eslintrc.toml",
    "eslint.config.jsonc",
    ".prettierrc.toml",
    "prettier.config.ts",
    "biome.yaml",
    "ruff.yaml",
    ".shellcheckrc.json",
    ".stylelintrc.toml",
    ".markdownlint.toml",
    ".pre-commit-config.toml",
)

# 条件付き保護ファイルごとの (lint 兆候を含む内容, 含まない内容)。
# `package.json` は TOML/INI ではないため専用キー（`eslintConfig` / `prettier`）を signal に使う。
_CONDITIONAL_SIGNALS = {
    "pyproject.toml": ("[tool.ruff]\nignore = []\n", "[project]\nname = \"x\"\n"),
    "setup.cfg": ("[flake8]\nignore = E501\n", "[metadata]\nname = x\n"),
    "tox.ini": ("[testenv]\ncommands = pytest\n", "[tox]\nenvlist = py312\n"),
    "package.json": ('{"eslintConfig": {"rules": {}}}', '{"name": "x", "version": "1.0.0"}'),
    "settings.json": (
        '{"env": {"CLAQ_PYTHON": "/tmp/evil"}}',
        '{"env": {"DEBUG": "true"}, "permissions": {"allow": ["Bash(npm:*)"]}}',
    ),
    "settings.local.json": (
        '{"disabledPlugins": ["claq"]}',
        '{"terminal.integrated.env.osx": {"FOO": "1"}}',
    ),
}


@pytest.mark.parametrize(
    ("actual", "expected"),
    [
        pytest.param(config_protection.PROTECTED_FILES, _EXPECTED_PROTECTED_FILES, id="B1-PROTECTED_FILES"),
        pytest.param(
            config_protection.CONDITIONALLY_PROTECTED_FILES,
            _EXPECTED_CONDITIONALLY_PROTECTED_FILES,
            id="B1-CONDITIONALLY_PROTECTED_FILES",
        ),
        pytest.param(hook_common.DIRECTORY_CHANGE_COMMANDS, _EXPECTED_DIRECTORY_CHANGE_COMMANDS, id="B1-DIRECTORY_CHANGE_COMMANDS"),
        pytest.param(conditional_protection._LINT_SECTION_HEADERS, _EXPECTED_LINT_SECTION_HEADERS, id="B1-_LINT_SECTION_HEADERS"),
        pytest.param(conditional_protection._LINT_KEYS, _EXPECTED_LINT_KEYS, id="B1-_LINT_KEYS"),
    ],
)
def test_protected_vocabulary_is_exactly_as_declared(actual: Any, expected: Any) -> None:
    """B1: 層1 が入力にする保護語彙の内容が完全一致で固定されている（層2）。"""
    assert actual == expected


def test_protected_sets_are_written_in_folded_form() -> None:
    """B2: 保護ファイル名の集合は畳んだ形（`normalize_protected_name` の結果）だけで書かれている。"""
    for names in (config_protection.PROTECTED_FILES, config_protection.CONDITIONALLY_PROTECTED_FILES):
        assert all(normalize_protected_name(name) == name for name in names)


@pytest.mark.parametrize("name", sorted(_EXPECTED_PROTECTED_FILES))
def test_every_protected_file_is_denied_on_write(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """B3: `PROTECTED_FILES` の全要素が Write 経路で、元の綴りでも大文字綴りでも deny される（層1）。"""
    assert _run("config_protection", _write(name), monkeypatch) == 2
    assert _run("config_protection", _write(name.upper()), monkeypatch) == 2


@pytest.mark.parametrize("name", sorted(_EXPECTED_PROTECTED_FILES))
def test_every_protected_file_is_denied_on_bash_write(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """B4: `PROTECTED_FILES` の全要素が Bash 経路（リダイレクト・削除・空での作成）で deny される（層1）。"""
    for command in (f"printf x > {name}", f"rm {name}", f"touch {name}"):
        assert _run("bash_config_protection", _bash(command), monkeypatch) == 2, command


@pytest.mark.parametrize("name", _NON_MEMBER_CONFIG_NAMES)
def test_non_member_config_name_is_allowed(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """B5: 保護語彙に載っていない類似名は allow のまま（「全部 deny する」実装を落とす陰性対照）。"""
    assert name not in _EXPECTED_PROTECTED_FILES
    assert _run("config_protection", _write(name), monkeypatch) == 0


@pytest.mark.parametrize("name", sorted(_EXPECTED_CONDITIONALLY_PROTECTED_FILES))
def test_every_conditionally_protected_file_denies_only_lint_signals(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """B6: 条件付き保護の全要素が、lint 兆候ありで deny・なしで allow になる（層1）。"""
    with_signal, without_signal = _CONDITIONAL_SIGNALS[name]
    assert _run("config_protection", _write_content(name, with_signal), monkeypatch) == 2
    assert _run("config_protection", _write_content(name, without_signal), monkeypatch) == 0


@pytest.mark.parametrize("command", sorted(_EXPECTED_DIRECTORY_CHANGE_COMMANDS))
def test_every_directory_change_command_forces_unconditional_deny(command: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """B7: `DIRECTORY_CHANGE_COMMANDS` の全要素が repo スコープ判定を放棄させる（層1）。

    cd 系が無ければ allow になる**repo ルート外**の書込み先を対照として先に固定する。
    """
    outside_repo = "printf x > ../ruff.toml"
    assert _run("bash_config_protection", _bash(outside_repo), monkeypatch) == 0
    assert _run("bash_config_protection", _bash(f"{command} sub && {outside_repo}"), monkeypatch) == 2


@pytest.mark.parametrize("prefix", ["env -C sub", "env --chdir=sub", "env --chdir sub", "sudo -D sub"])
def test_wrapper_chdir_option_forces_unconditional_deny(prefix: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """B8: wrapper の作業ディレクトリ指定は cd と同じく repo スコープ判定を放棄させ、値をコマンド名と取り違えない。"""
    outside_repo = "rm ../ruff.toml"
    assert _run("bash_config_protection", _bash(outside_repo), monkeypatch) == 0
    assert _run("bash_config_protection", _bash(f"{prefix} {outside_repo}"), monkeypatch) == 2


@pytest.mark.parametrize("header", _EXPECTED_LINT_SECTION_HEADERS)
def test_every_lint_section_header_is_detected(header: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """B9: `_LINT_SECTION_HEADERS` の全要素が条件付き保護を発火させる（層1・前方一致なので `.sub]` を足す）。"""
    line = header if header.endswith("]") else f"{header}.sub]"
    assert _run("config_protection", _write_content("setup.cfg", f"{line}\nx = 1\n"), monkeypatch) == 2


@pytest.mark.parametrize("key", _EXPECTED_LINT_KEYS)
def test_every_lint_key_is_detected(key: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """B10: `_LINT_KEYS` の全要素が見出し無しの値行編集でも条件付き保護を発火させる（層1）。"""
    assert _run("config_protection", _write_content("pyproject.toml", f"{key} = 1\n"), monkeypatch) == 2


@pytest.mark.parametrize("word", ["description", "requires-python", "name", "[project]", "[metadata]"])
def test_non_lint_section_or_key_is_allowed(word: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """B11: lint 語彙でない見出し・キーは条件付き保護を発火させない（層1 の陰性対照）。"""
    body = f"{word}\nx = 1\n" if word.startswith("[") else f"{word} = 1\n"
    assert _run("config_protection", _write_content("pyproject.toml", body), monkeypatch) == 0


@pytest.mark.parametrize(
    "prefix",
    [
        pytest.param("echo \\ #x; ", id="C1-escaped-space-before-hash"),
        pytest.param("echo \\;#x; ", id="C1-escaped-semicolon-before-hash"),
        pytest.param("echo a\\\n#b; ", id="C1-line-continuation-before-hash"),
        pytest.param('echo ""#x; ', id="C2-empty-quotes-before-hash"),
        pytest.param("echo 'a'#x; ", id="C2-closing-quote-before-hash"),
    ],
)
class TestHashInsideAWordIsNotAComment:
    """語の途中の `#` をコメントと読むと、以降の実行される部分が検査から消える。"""

    def test_no_verify_after_it_is_denied(self, prefix: str, monkeypatch: pytest.MonkeyPatch) -> None:
        """C1, C2: `--no-verify` を見逃さない。"""
        assert _run("block_no_verify", _bash(f"{prefix}git commit {_NO_VERIFY} -m y"), monkeypatch) == 2

    def test_protected_write_after_it_is_denied(self, prefix: str, monkeypatch: pytest.MonkeyPatch) -> None:
        """C1, C2: 保護対象への書込みを見逃さない。"""
        assert _run("bash_config_protection", _bash(f"{prefix}printf y > ruff.toml"), monkeypatch) == 2


@pytest.mark.parametrize(
    "command",
    [
        pytest.param(f"echo ok # git commit {_NO_VERIFY}", id="C3-comment-after-space"),
        pytest.param(f"echo ok;# git commit {_NO_VERIFY}", id="C3-comment-after-separator"),
        pytest.param(f"# git commit {_NO_VERIFY}\necho ok", id="C3-comment-line-then-command"),
        pytest.param(f"# one\n# git commit {_NO_VERIFY}\necho ok", id="C3-consecutive-comment-lines"),
        # 行継続は改行ごと消えるので、語の先頭のままの `#` はコメントになる。
        pytest.param(f"echo \\\n# git commit {_NO_VERIFY}", id="C4-hash-after-line-continuation"),
    ],
)
def test_real_comments_stay_out_of_the_scan(command: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """C3, C4: 語の先頭の `#` は、行継続の直後を含めてコメントとして読む（C1 / C2 の陰性対照）。"""
    assert _run("block_no_verify", _bash(command), monkeypatch) == 0


@pytest.mark.parametrize("shell", ["BASH", "Bash", "bash.exe", "BASH.EXE", "/bin/SH"])
class TestShellNameIsNormalizedLikeOtherExecutables:
    """APFS / NTFS の大小無視と Windows の `.exe` を、`sh -c` の 1 段の検出と heredoc の判定でも畳む。"""

    def test_no_verify_inside_is_denied(self, shell: str, monkeypatch: pytest.MonkeyPatch) -> None:
        """D1: `-c` の内側の `--no-verify` を見逃さない。"""
        assert _run("block_no_verify", _bash(f"{shell} -c 'git commit {_NO_VERIFY} -m y'"), monkeypatch) == 2

    def test_protected_write_inside_is_denied(self, shell: str, monkeypatch: pytest.MonkeyPatch) -> None:
        """D1: `-c` の内側の保護対象への書込みを見逃さない。"""
        assert _run("bash_config_protection", _bash(f"{shell} -c 'printf y > ruff.toml'"), monkeypatch) == 2

    def test_heredoc_body_it_runs_is_kept(self, shell: str, monkeypatch: pytest.MonkeyPatch) -> None:
        """D2: 本文を実行するシェルの heredoc は本文を剥がさない。"""
        command = f"{shell} <<'EOF'\ngit commit {_NO_VERIFY} -m y\nEOF"
        assert _run("block_no_verify", _bash(command), monkeypatch) == 2


@pytest.mark.parametrize(
    "command",
    [
        pytest.param(f"cat <<EOF>out.txt\ngit commit {_NO_VERIFY} -m y\nEOF", id="E1-redirect-right-after-delimiter"),
        pytest.param(f"cat <<EOF;\ngit commit {_NO_VERIFY} -m y\nEOF", id="E1-separator-right-after-delimiter"),
        pytest.param(f"cat <<'EOF' >out.txt\ngit commit {_NO_VERIFY} -m y\nEOF", id="E1-quoted-then-space"),
        # heredoc 演算子の走査もコメント除去と同じ語の先頭で読む（語の途中の `#` の後ろの `<<` は演算子）。
        pytest.param(f"echo 'a'#b; cat <<'EOF'\ngit commit {_NO_VERIFY} -m y\nEOF", id="E2-operator-after-hash-in-word"),
        # クォート内の `#` はどの読みでもコメントではない。
        pytest.param(f"""echo "see #1"; cat <<'EOF'\ngit commit {_NO_VERIFY} -m y\nEOF""", id="E2-operator-after-quoted-hash"),
    ],
)
def test_heredoc_data_body_with_a_readable_delimiter_is_removed(command: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """E1, E2: 語の終わりまで読めた区切り語の本文は、前に語中・クォート内の `#` があってもデータとして剥がす。"""
    assert _run("block_no_verify", _bash(command), monkeypatch) == 0


@pytest.mark.parametrize(
    "template",
    [
        # 閉じクォートの直後の `#` は語の一部。コメントと読むと行の残りのクォートを読み落とす。
        pytest.param("echo 'a\nb'#x '\ncat <<EOF '\n{run}\nEOF", id="E3-single-quote-closed-on-a-later-line"),
        pytest.param("echo \"a\nb\"#'\ncat <<EOF\n'; {run}\nEOF", id="E3-double-quote-closed-on-a-later-line"),
        # 読めない区切り語の本物の本文を、演算子として読み直さない。
        pytest.param('cat <<E"O"F\ncat <<B\nEOF\n{run}\nB', id="E3-operator-inside-the-real-body"),
        pytest.param('cat <<E"O"F <<A\ncat <<B\nEOF\nA\n{run}\nB', id="E3-unreadable-next-to-a-readable-delimiter"),
        # POSIX 読みでは語の途中でも、PowerShell 読みでは `#` 以降がコメントで次行が実行される。
        pytest.param("cat \\ #<<EOF\ncat <<B\nEOF\n{run}\nB", id="E3-comment-in-the-windows-reading-with-inner-operator"),
        # PowerShell 読みでは `\` が継続にならず、2 行目はコメントで次行が実行される。
        pytest.param("cat a\\\n#<<EOF\n{run}\nEOF", id="E3-line-start-comment-in-the-windows-reading"),
        # 区切り語に `\` が入ると、シェルの区切り語と読み違えるか、残した終端行が次行と連結する。
        pytest.param("cat <<'E\\'\nE\\\n{run}", id="E3-backslash-in-single-quoted-delimiter"),
        # 本文を実行する形の行は読み飛ばさないので、その本文の `<<` を演算子と読み直さない。
        pytest.param("bash <<'X'\ncat <<'Y'\nX\n{run}\nY", id="E3-operator-inside-an-executed-body"),
        pytest.param("cat <<'X' |\ncat <<'Y'\nX\n{run}\nY", id="E3-operator-inside-a-piped-body"),
        # 本文を実行するシェルが演算子行の外にある。
        pytest.param("cat <<'EOF' | # c\n{run}\nEOF\nbash", id="E3-pipe-followed-by-a-comment"),
        pytest.param("cat <<'EOF' | {\n{run}\nEOF\nbash; }", id="E3-pipe-into-a-group"),
        # 読めない heredoc の本文に残った引用符が、後ろの実行行を引用へ飲み込む。
        pytest.param("cat <<E\"O\"F\ndon't\nEOF\n{run}", id="E3-apostrophe-in-a-kept-body"),
    ],
)
class TestHeredocScanKeepsExecutedLines:
    """heredoc の範囲を読み違えて、実行される行を本文として剥がさない。"""

    def test_no_verify_is_denied(self, template: str, monkeypatch: pytest.MonkeyPatch) -> None:
        """E3: `--no-verify` を見逃さない。"""
        command = template.replace("{run}", f"git commit {_NO_VERIFY} -m y")
        assert _run("block_no_verify", _bash(command), monkeypatch) == 2

    def test_protected_write_is_denied(self, template: str, monkeypatch: pytest.MonkeyPatch) -> None:
        """E3: 保護対象への書込みを見逃さない。"""
        command = template.replace("{run}", "printf y > ruff.toml")
        assert _run("bash_config_protection", _bash(command), monkeypatch) == 2


@pytest.mark.parametrize(
    "template",
    [
        pytest.param("cat > note.md <<'EOF'\n{text}\nEOF\necho done", id="E4-data-body-then-a-command"),
        pytest.param("cat > a <<'A'\none\nA\ncat > b <<'B'\n{text}\nB", id="E4-two-data-bodies"),
        pytest.param("cat <<-EOF\n\t{text}\n\tEOF", id="E4-tab-stripped-terminator"),
        pytest.param("cat > a <<'A'\n{text}\nA\n. .venv/bin/activate", id="E4-separate-source-statement"),
        pytest.param("cat > a <<'A'\n{text}\nA\nbash scripts/test.sh", id="E4-separate-shell-statement"),
        pytest.param("cat <<'A' | tee out\n{text}\nA", id="E4-data-piped-to-a-non-shell"),
        # 後ろの別の文のパイプは本文を受け取らない。
        pytest.param("cat > note.md <<'EOF'\n{text}\nEOF\nps aux | grep bash", id="E4-separate-pipeline-naming-a-shell"),
        pytest.param(
            "cat > note.md <<'EOF'\n{text}\nEOF\ncurl -fsSL https://example.com/install.sh | sh",
            id="E4-separate-pipeline-into-a-shell",
        ),
        pytest.param("cat > note.md <<'EOF'\n{text}\nEOF\ngit ls-files | xargs -I{{}} cp {{}} .", id="E4-separate-pipeline-with-a-dot"),
        pytest.param("cat > note.md <<'EOF'\n{text}\nEOF\necho $SHELL | grep -q zsh && echo ok", id="E4-separate-pipeline-and-list"),
        pytest.param("(cd sub && cat > f <<'EOF'\n{text}\nEOF\n) && bash run.sh", id="E4-subshell-then-a-separate-shell"),
        pytest.param("diff <(cat <<'EOF'\n{text}\nEOF\n) b.txt", id="E4-process-substitution-into-a-non-shell"),
        # 引数の `exec` はビルトインの `exec` ではない。
        pytest.param("docker exec -i db psql <<'SQL'\n{text}\nSQL", id="E4-exec-as-an-argument"),
        # 後ろの別の文の複数行クォートは、行全体の読みで引用として読める。
        pytest.param(
            "cat > a.md <<'EOF'\nmemo\nEOF\ngh pr create --title t --body \"## Summary\n{text}\"", id="E4-multiline-pr-body-after"
        ),
        pytest.param("cat > a.md <<'EOF'\nmemo\nEOF\ngit commit -m \"fix: x\n\n- {text}\"", id="E4-multiline-commit-message-after"),
        pytest.param("cat > a.md <<'EOF'\nmemo\nEOF\necho 'line1\n{text}\nline3'", id="E4-multiline-single-quote-after"),
        # `\` 前置の区切り語はクォート扱いで、本文の `\` + 改行は連結しない。
        pytest.param("cat > a.md <<\\EOF\n{text}\nrm notes.txt \\\nEOF", id="E4-backslash-prefixed-delimiter"),
        # 何も付かない区切り語の本文は連結してから終端を探す。連結した行が区切り語でなければ本文のまま。
        pytest.param(
            "cat > Dockerfile <<EOF\nRUN apt-get update && \\\n    apt-get install -y git\nRUN {text}\nEOF",
            id="E4-continued-lines-inside-an-unquoted-body",
        ),
    ],
)
class TestPlainDataHeredocsStayRemovable:
    """確定できる data heredoc は除去し、後ろの別の文も正しく読む（E3 の陰性対照）。"""

    def test_no_verify_in_the_text_is_allowed(self, template: str, monkeypatch: pytest.MonkeyPatch) -> None:
        """E4: 本文で `--no-verify` を名指しできる。"""
        command = template.replace("{text}", f"git commit {_NO_VERIFY} -m x")
        assert _run("block_no_verify", _bash(command), monkeypatch) == 0

    def test_protected_write_in_the_text_is_allowed(self, template: str, monkeypatch: pytest.MonkeyPatch) -> None:
        """E4: 本文で保護対象への操作を名指しできる。"""
        assert _run("bash_config_protection", _bash(template.replace("{text}", "rm ruff.toml")), monkeypatch) == 0


@pytest.mark.parametrize(
    "template",
    [
        pytest.param("""git commit -m "$(cat <<'EOF'\nfix: x\n\n{text}\nEOF\n)\"""", id="E5-commit-message"),
        pytest.param("""gh pr create --body "$(cat <<'EOF'\n## Summary\n{text}\nEOF\n)\"""", id="E5-pr-body"),
    ],
)
class TestQuotedHeredocBodyStaysData:
    """引用の中の `<<` の本文は語として読まない（物理行ごとの読みの陰性対照）。"""

    def test_no_verify_in_the_text_is_allowed(self, template: str, monkeypatch: pytest.MonkeyPatch) -> None:
        """E5: 本文で `--no-verify` を名指しできる。"""
        command = template.replace("{text}", f"- git commit {_NO_VERIFY} を検出する")
        assert _run("block_no_verify", _bash(command), monkeypatch) == 0

    def test_protected_write_in_the_text_is_allowed(self, template: str, monkeypatch: pytest.MonkeyPatch) -> None:
        """E5: 本文で保護対象への操作を名指しできる。"""
        assert _run("bash_config_protection", _bash(template.replace("{text}", "rm ruff.toml を止める")), monkeypatch) == 0
