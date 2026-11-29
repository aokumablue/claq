# デシジョンテーブル
#
# A. 関数: claq.hooks.commit_risk.parse_git_commit_command（analysis_segments・find_git_commit_args_in_segment を含む）
# | ID  | 解析 | セグメントの形                                          | 期待値                        | 備考                                             |
# |-----|------|---------------------------------------------------------|-------------------------------|--------------------------------------------------|
# | A1  | 可   | git 実行トークンが無い（引用文中の語・区切りだけ）      | (False, [])                   | 引用文の commit は実行命令ではない               |
# | A2  | 可   | git はあるが後ろに `commit` トークンが無い              | (False, [])                   | 区切りで commit が別セグメントへ孤立する形を含む |
# | A3  | 可   | git → 任意のグローバルオプション → commit               | (True, commit より後ろ)       | 既知/未知・値の有無を区別せず読み飛ばす          |
# | A4  | 可   | git の綴りが `.exe`・絶対パス・大文字・Windows パス     | (True, 引数)                  | basename 化で捕まえる                            |
# | A5  | 可   | commit の引数の後ろに区切り（&& ; 改行）                | (True, 区切りまでの引数)      | 改行もコマンド区切り                             |
# | A6  | 可   | 区切り（密着を含む）の後ろのセグメントに commit         | (True, 引数)                  |                                                  |
# | A7  | 可   | 既知シェルの `-c` 文字列（1 段）の中に commit           | (True, 内側の引数)            | ADR: sh -c は 1 段だけ読む                       |
# | A8  | 可   | 2 段以上の `sh -c` の中に commit                        | (False, [])                   | ADR: 2 段以上は非目標                            |
# | A9  | 不可 | 空白分割＋引用符除去のトークン列に commit               | (True, 引数)                  | 区切りを割って走査する                           |
# | A10 | 不可 | トークン列には無いが生文字列が `git\s+commit` に一致    | (True, [])                    | 解析不能のときだけのフェイルセーフ               |
# | A11 | 不可 | トークン列にも生文字列にも commit が無い                | (False, [])                   |                                                  |
#
# B. 関数: claq.hooks.commit_risk._is_fd_duplication（compound_commit_risk 経由で判定）
# | ID | commit 前のリダイレクト                                            | 期待値   | 備考                               |
# |----|--------------------------------------------------------------------|----------|------------------------------------|
# | B1 | 書込み演算子（> >> &> &>> >| 2> <> と `>&file`）＋ファイル        | MUTATION | 密着・括弧に隣接する記号の連なり含む |
# | B2 | `>&` の直後が ASCII 数字のみか `-`（fd 複製・クローズ）            | None     | 解析不能な入力でも同じ             |
# | B3 | `>&` の直後が数字混じり・全角数字・後続なし                        | MUTATION | fd 番号ではない                    |
# | B4 | `>&` 以外の演算子の直後が数字・`-`                                 | MUTATION | 免除は `>&` だけ                   |
# | B5 | fd 複製と別位置の数字・後ろに別の書込み                            | MUTATION | 直後のトークンだけを見る           |
#
# C. 関数: claq.hooks.commit_risk._segment_mutates_worktree_or_index
# | ID | セグメント                                                  | 期待値 | 備考                                    |
# |----|-------------------------------------------------------------|--------|-----------------------------------------|
# | C1 | 最初の git より後ろのどこかに index 変更サブコマンド         | True   | `git -C . add`・`git git add` も        |
# | C2 | git だけ・オプションだけ・変更しないサブコマンド             | False  | 2 つ目以降の git は読み直さない         |
# | C3 | 書込みコマンド（大小・`.exe`・PowerShell 名を正規化）        | True   | write_command_name                      |
# | C4 | 常に書き換える編集コマンド（ed 等）                          | True   | ALWAYS_MUTATING_EDIT_EXECUTABLES        |
# | C5 | in-place 編集コマンド＋in-place フラグ                       | True   |                                         |
# | C6 | in-place 編集コマンドでフラグ無し・別の長オプション          | False  |                                         |
# | C7 | git トークンを大量に並べる                                   | False  | 線形時間（二次オーダーへ戻さない）      |
#
# D. 関数: claq.hooks.commit_risk.compound_commit_risk
# | ID | コマンドの構造                                                    | 期待値   | 備考                                   |
# |----|-------------------------------------------------------------------|----------|----------------------------------------|
# | D1 | commit を含まない                                                 | None     | 変更操作があっても対象外               |
# | D2 | commit が 2 つ以上（`-c` の内側・外側の組み合わせを含む）          | MULTIPLE | 2 つ目以降は実行前状態に現れない       |
# | D3 | commit より前に変更（`-c` の内側・外側・外側のリダイレクト）       | MUTATION | 外側のリダイレクトは内側より先に開く   |
# | D4 | 単独 commit・commit 前が読み取り・commit 後の変更・引用文中の語    | None     |                                        |
# | D5 | 解析不能な入力で引用文中に index 変更                              | MUTATION | ADR: 受容済みの誤検出                  |
# | D6 | `-c` の内側の heredoc データ本文に commit                          | None     | 本文は落としてから読む                 |
#
# E. 関数: claq.hooks.commit_risk.is_commit_all_flag
# | ID | commit 引数                                          | 期待値 | 備考                                  |
# |----|------------------------------------------------------|--------|---------------------------------------|
# | E1 | `-a` / `--all` / `a` を含む結合短形式                | True   |                                       |
# | E2 | `-a` 相当が無い（`--amend` を含む）                  | False  |                                       |
# | E3 | 値を取る短形式に結合した値の中の `a`                 | False  | 未ステージを検査して commit を止めない |

"""claq.hooks.commit_risk のコミットコマンド判定のテスト（commit 検出・commit 前の変更・複数 commit・-a フラグ）。"""

from __future__ import annotations

import time

import pytest

from claq.hooks import block_no_verify, commit_risk

_MX = ["-m", "x"]
_FEAT = ["-m", "feat: x"]
_MUTATION = commit_risk._MUTATION_BEFORE_COMMIT_MESSAGE
_MULTIPLE = commit_risk.MULTIPLE_COMMITS_MESSAGE


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        pytest.param("&& echo hi", (False, []), id="A1-leading-separator-without-git"),
        pytest.param('echo "git commit"', (False, []), id="A1-quoted-text"),
        pytest.param("git status", (False, []), id="A2-non-commit"),
        pytest.param("git git status", (False, []), id="A2-repeated-git-token-without-commit"),
        pytest.param("git --version", (False, []), id="A2-only-options-after-git"),
        pytest.param("git status -m 'please run git commit later'", (False, []), id="A2-quoted-text-parsed-cleanly"),
        pytest.param("git && echo hi", (False, []), id="A2-separator-before-commit"),
        pytest.param("git\ncommit -m x", (False, []), id="A2-newline-between-git-and-commit"),
        pytest.param("git status;echo commit", (False, []), id="A2-glued-semicolon"),
        pytest.param("git status&&echo commit", (False, []), id="A2-glued-and"),
        pytest.param("git status||echo commit", (False, []), id="A2-glued-or"),
        pytest.param("git status|echo commit", (False, []), id="A2-glued-pipe"),
        pytest.param("git  commit -m x", (True, _MX), id="A3-double-space"),
        pytest.param("git -C /tmp/repo commit -m x", (True, _MX), id="A3-global-dash-c"),
        pytest.param("git --exec-path /foo commit -m x", (True, _MX), id="A3-unknown-global-option-with-value"),
        pytest.param("git --super-prefix /x commit -am y", (True, ["-am", "y"]), id="A3-unknown-global-option-dash-am"),
        pytest.param("git git commit -m x", (True, _MX), id="A3-repeated-git-token"),
        pytest.param("git.exe commit -m 'feat: x'", (True, _FEAT), id="A4-git-exe"),
        pytest.param("/usr/bin/git commit -m 'feat: x'", (True, _FEAT), id="A4-absolute-path"),
        pytest.param("GIT commit -m 'feat: x'", (True, _FEAT), id="A4-uppercase"),
        pytest.param("Git.EXE commit -m 'feat: x'", (True, _FEAT), id="A4-mixed-case-exe"),
        pytest.param("'C:\\Program Files\\Git\\bin\\git.exe' commit -m 'feat: x'", (True, _FEAT), id="A4-windows-path"),
        pytest.param("git commit -m x && echo hi", (True, _MX), id="A5-args-stop-at-and"),
        pytest.param("git commit -m x ; true", (True, _MX), id="A5-args-stop-at-semicolon"),
        pytest.param("echo hi\ngit commit -m x", (True, _MX), id="A5-commit-on-its-own-line"),
        pytest.param("echo hi && git commit -m x", (True, _MX), id="A6-composite-command"),
        pytest.param("git status; git commit", (True, []), id="A6-after-semicolon"),
        pytest.param("git add -A&&git commit -m x", (True, _MX), id="A6-after-glued-and"),
        pytest.param("bash -lc 'git commit -m x'", (True, _MX), id="A7-string-shell-wrapper"),
        pytest.param("env FOO=1 sh -c 'echo hi && git commit -m x'", (True, _MX), id="A7-string-shell-wrapper-with-prefix"),
        pytest.param("bash -c \"sh -c 'git commit -m x'\"", (False, []), id="A8-nested-shell-wrapper-is-not-read"),
        pytest.param("echo $'\\''; \"git\" commit -m x", (True, _MX), id="A9-quoted-git-after-unparsable"),
        pytest.param("git commit -m 'unterminated quote", (True, ["-m", "unterminated", "quote"]), id="A9-shlex-failure"),
        pytest.param("echo $'\\''; echo x-git commit", (True, []), id="A10-raw-regex-when-tokens-miss"),
        pytest.param('echo "git commit', (True, []), id="A10-raw-regex-on-unclosed-quote"),
        pytest.param("echo 'unterminated quote", (False, []), id="A11-shlex-failure-non-commit"),
    ],
)
def test_parse_git_commit_command(command: str, expected: tuple[bool, list[str]]) -> None:
    """A1, A2, A3, A4, A5, A6, A7, A8, A9, A10, A11: セグメントの実行位置にある `git commit` だけを検出し、その引数を返す。

    解析できなかった入力にだけ、トークン走査が見つけない `git commit` を生文字列の正規表現で拾う
    （`x-git` / `"git` は git の起動ではないが、docs/adr/shell-analysis-boundary.md の過剰検出側に倒す）。
    """
    assert commit_risk.parse_git_commit_command(command) == expected


def test_parsed_quoted_text_is_not_a_commit_for_either_hook() -> None:
    """A1: 解析できた引用文の `git commit` は、block_no_verify と同じく commit と読まない（2 つのフックが食い違わない）。

    docs/adr/shell-analysis-boundary.md の「誤検出 > 誤通過」は解析できない構文についての規定であり、
    解析できた構文にまで適用する根拠にはならない。
    """
    quoted = "copilot -p 'Explain why a git commit command may fail'"

    assert commit_risk.parse_git_commit_command(quoted)[0] is False
    assert block_no_verify.has_bypass_flag(quoted) is False


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        pytest.param("echo x > f && git commit -m a", _MUTATION, id="B1-redirect"),
        pytest.param("echo x >> f && git commit -m a", _MUTATION, id="B1-append"),
        pytest.param("echo x &>f && git commit -m a", _MUTATION, id="B1-redirect-both"),
        pytest.param("echo x &>>f && git commit -m a", _MUTATION, id="B1-append-both"),
        pytest.param("echo x >&f && git commit -m a", _MUTATION, id="B1-dup-operator-to-file"),
        pytest.param("echo x >& f && git commit -m a", _MUTATION, id="B1-dup-operator-to-separate-file"),
        pytest.param("echo $'\\'' >&f && git commit -m a", _MUTATION, id="B1-dup-operator-to-file-unparsable"),
        pytest.param("(printf x)>app.py;git commit -m x", _MUTATION, id="B1-paren-redirect"),
        pytest.param("printf x <>app.py && git commit -m x", _MUTATION, id="B1-read-write-open"),
        pytest.param("cmd 2>&1 && git commit -m x", None, id="B2-stderr-to-stdout"),
        pytest.param("echo x >&2 && git commit -m a", None, id="B2-to-fd"),
        pytest.param("echo x >& 2 && git commit -m a", None, id="B2-to-separate-fd"),
        pytest.param("cmd >&- && git commit -m x", None, id="B2-close"),
        pytest.param("cmd 1>&2 && git commit -m x", None, id="B2-stdout-to-stderr"),
        pytest.param("cmd 2>&1 | cat && git commit -m x", None, id="B2-before-pipe"),
        pytest.param("echo 1 >&2 && git commit -m x", None, id="B2-digit-argument-elsewhere"),
        pytest.param("echo $'\\'' >&2 && git commit -m a", None, id="B2-unparsable"),
        pytest.param("echo x >&2x && git commit -m a", _MUTATION, id="B3-digits-and-letters"),
        pytest.param("echo x >&\uff12 && git commit -m a", _MUTATION, id="B3-fullwidth-digit"),
        pytest.param("echo x >& ; git commit -m a", _MUTATION, id="B3-no-target"),
        pytest.param("echo x > 2 && git commit -m a", _MUTATION, id="B4-redirect-digit"),
        pytest.param("echo x &> 2 && git commit -m a", _MUTATION, id="B4-redirect-both-digit"),
        pytest.param("echo x >> 1 && git commit -m a", _MUTATION, id="B4-append-digit"),
        pytest.param("echo x &>> 1 && git commit -m a", _MUTATION, id="B4-append-both-digit"),
        pytest.param("echo x 2> 1 && git commit -m a", _MUTATION, id="B4-stderr-digit"),
        pytest.param("echo x >| 3 && git commit -m a", _MUTATION, id="B4-clobber-digit"),
        pytest.param("echo x > - && git commit -m a", _MUTATION, id="B4-redirect-dash"),
        pytest.param("echo 1 >&f 2 && git commit -m a", _MUTATION, id="B5-digit-after-file"),
        pytest.param("cmd 2>&1 > f && git commit -m a", _MUTATION, id="B5-write-after-dup"),
    ],
)
def test_redirect_before_commit(command: str, expected: str | None) -> None:
    """B1, B2, B3, B4, B5: commit より前の書込みリダイレクトは変更、`>&` の直後が fd 番号か `-` の複製・クローズだけは変更ではない。"""
    assert commit_risk.compound_commit_risk(command) == expected


@pytest.mark.parametrize(
    ("segment", "expected"),
    [
        pytest.param(["git", "git", "add", "x"], True, id="C1-repeated-git-before-subcommand"),
        pytest.param(["git", "-C", ".", "add", "x"], True, id="C1-global-option-before-subcommand"),
        pytest.param(["git", "status", "git", "add"], True, id="C1-subcommand-after-second-git"),
        pytest.param(["git"], False, id="C2-bare-git"),
        pytest.param(["git", "-C", "/tmp"], False, id="C2-git-options-only"),
        pytest.param(["git", "git", "status"], False, id="C2-repeated-git-without-mutation"),
        pytest.param(["CP", "evil.py", "app.py"], True, id="C3-uppercase"),
        pytest.param(["cp.exe", "evil.py", "app.py"], True, id="C3-exe-suffix"),
        pytest.param(["Copy-Item", "evil.py", "app.py"], True, id="C3-powershell-name"),
        pytest.param(["ed", "app.py"], True, id="C4-ed"),
        pytest.param(["sed", "-i", "s/a/b/", "f.py"], True, id="C5-sed-in-place"),
        pytest.param(["sed", "s/a/b/", "f.py"], False, id="C6-sed-without-in-place"),
        pytest.param(["sed", "--expression", "s/a/b/", "f.py"], False, id="C6-sed-long-option"),
    ],
)
def test_segment_mutates_worktree_or_index(segment: list[str], expected: bool) -> None:
    """C1, C2, C3, C4, C5, C6: index を変える git サブコマンド・書込みコマンド・in-place 編集があるセグメントだけを変更と判定する。"""
    assert commit_risk._segment_mutates_worktree_or_index(segment) is expected


def test_segment_scan_stays_linear_in_git_tokens() -> None:
    """C7: git トークンごとに後ろ全体を読み直さない（16,000 語で 1.5 秒かかる二次オーダーへ戻さない）。"""
    started = time.perf_counter()
    assert commit_risk._segment_mutates_worktree_or_index(["git"] * 32_000) is False
    assert time.perf_counter() - started < 1.0


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        pytest.param("git add . && git status", None, id="D1-mutation-without-commit"),
        pytest.param("git commit --allow-empty -m first && git commit -am second", _MULTIPLE, id="D2-two-commits"),
        pytest.param("git commit -m a; git commit -m b", _MULTIPLE, id="D2-two-commits-semicolon"),
        pytest.param("bash -c 'git commit -m a; git commit -m b'", _MULTIPLE, id="D2-two-inside"),
        pytest.param("git commit -m a && bash -c 'git commit -m b'", _MULTIPLE, id="D2-one-each-side"),
        pytest.param("git add . && git commit -m x", _MUTATION, id="D3-git-add"),
        pytest.param(
            "printf '" + "password" + "=supersecret123\\n' > secret.py && git add secret.py && git commit -m x",
            _MUTATION,
            id="D3-write-and-add",
        ),
        pytest.param("rm old.py && git commit -am x", _MUTATION, id="D3-rm"),
        pytest.param("cp a.py b.py && git commit -am x", _MUTATION, id="D3-cp"),
        pytest.param("true;(rm app.py);git commit -am x", _MUTATION, id="D3-semicolon-paren"),
        pytest.param("sed -i 's/a/b/' f.py && git commit -m x", _MUTATION, id="D3-sed-in-place"),
        pytest.param("git reset --soft HEAD~1 && git commit -m x", _MUTATION, id="D3-git-reset"),
        pytest.param("bash -lc 'git add . && git commit -m x'", _MUTATION, id="D3-mutation-inside"),
        pytest.param("cp evil.py app.py; bash -c 'git commit -am x'", _MUTATION, id="D3-mutation-outside"),
        pytest.param("bash -c 'git commit -am x' > app.py", _MUTATION, id="D3-outer-redirect"),
        pytest.param("git commit -m x", None, id="D4-single-commit"),
        pytest.param("git commit -am x", None, id="D4-single-commit-all"),
        pytest.param("bash -lc 'git commit -m x'", None, id="D4-single-commit-inside"),
        pytest.param("git status && git commit -m x", None, id="D4-read-only-git-before"),
        pytest.param("git diff --cached && git commit -m x", None, id="D4-read-only-diff-before"),
        pytest.param("sed 's/a/b/' f.py && git commit -m x", None, id="D4-sed-to-stdout-before"),
        pytest.param("git commit -m x && rm tmp.py", None, id="D4-mutation-after-commit"),
        pytest.param("git commit -m 'add . && commit'", None, id="D4-quoted-words"),
        pytest.param("echo $'\\''; echo \"git add -A\"; git commit -m x", _MUTATION, id="D5-quoted-add-when-unparsable"),
        pytest.param('bash -c "cat > notes.md <<EOF\ngit commit -m x\nEOF"', None, id="D6-heredoc-body-inside"),
    ],
)
def test_compound_commit_risk(command: str, expected: str | None) -> None:
    """D1, D2, D3, D4, D5, D6: 複数 commit と commit 前の変更を、既知シェルの `-c` の内側も同じセグメント列として判定する。"""
    assert commit_risk.compound_commit_risk(command) == expected


@pytest.mark.parametrize(
    ("commit_args", "expected"),
    [
        pytest.param(["-a", "-m", "x"], True, id="E1-short"),
        pytest.param(["--all", "-m", "x"], True, id="E1-long"),
        pytest.param(["-am", "x"], True, id="E1-combined"),
        pytest.param(["-qam", "x"], True, id="E1-combined-before-message"),
        pytest.param(_MX, False, id="E2-without-all"),
        pytest.param(["--amend", *_MX], False, id="E2-amend"),
        pytest.param(["-mfix: add x"], False, id="E3-attached-message"),
        pytest.param(["-Cmain"], False, id="E3-attached-commit"),
        pytest.param(["-uall", *_MX], False, id="E3-attached-mode"),
    ],
)
def test_is_commit_all_flag(commit_args: list[str], expected: bool) -> None:
    """E1, E2, E3: -a / --all / -am のような結合短形式だけを -a 相当と判定する。

    値を取る短形式に結合した値（`-m"add x"`・`-Cmain`・`-uall`）の `a` は `-a` と読まない。読むと
    コミットされない未ステージのファイルまで検査し、その問題で commit を止める。
    """
    assert commit_risk.is_commit_all_flag(commit_args) is expected
