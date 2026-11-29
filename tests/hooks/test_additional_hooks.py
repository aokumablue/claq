# デシジョンテーブル
#
# A. 関数: claq.hooks.block_no_verify.has_bypass_flag
# | ID  | git 起動とその引数・前置の形                                                        | 期待値 | 備考                                                  |
# |-----|-------------------------------------------------------------------------------------|--------|-------------------------------------------------------|
# | A1  | サブコマンドの後ろに --no-verify（commit / push。値・クォートの外）                 | True   | --no-verify はサブコマンド不問                        |
# | A2  | commit の -n（単独・短オプションのクラスタ・値を取るオプションの後）                | True   |                                                       |
# | A3  | commit 以外の -n、--no- で始まる別の長形式、-- 以降の -n                           | False  | -n が --dry-run / 件数のサブコマンドを巻き込まない    |
# | A4  | -n / --no-verify が値（-m の値・結合形）やクォートの中、git の引数でない          | False  | オプションの値はフラグに数えない                      |
# | A5  | グローバルオプション（値を取るもの・boolean）を読み飛ばした先が commit             | True   |                                                       |
# | A6  | グローバルオプションを読み飛ばした先が commit 以外の -n、-C の値の commit          | False  | 値はサブコマンドと読まない                            |
# | A7  | サブコマンドより前に未知のオプション（値を取るか不明）があり -n / --no-verify      | True   | サブコマンドを確定できないので止める                  |
# | A8  | 未知のオプションがサブコマンドの後・= で値を結合                                   | False  | 次トークンを食わないので確定                          |
# | A9  | git 起動がセグメント先頭でない（代入前置・ラッパー・パス付き・複合・改行・複数の git トークン） | True | セグメント内の全 git 起動を見る              |
# | A10 | -n が git 起動トークンより前にある                                                 | False  |                                                       |
# | A11 | 実行ファイル表記ゆれ（GIT・git.exe・GIT.EXE）                                      | True   | APFS / NTFS は大小を区別しない                        |
# | A12 | -c / --config-env で機微な key（core.hooksPath・include.path・includeIf・alias.*。大小無視・結合形） | True | --no-verify を使わずにフックを外せる   |
# | A13 | -c で機微でない key                                                                | False  |                                                       |
# | A14 | git config で機微な key へ書込み・削除（値付きの旧構文・--unset 系・set/unset/add・--global） | True |                                          |
# | A15 | git config の読み取り（--get 系・--list・値なしの旧構文・get/list）・機微でない key | False | 読み取り専用と確定できる形だけ通す                    |
# | A16 | git 起動より前の代入（GIT_CONFIG_* の注入名・機微な GIT_CONFIG_KEY_n・HOME・XDG_CONFIG_HOME。+= と env 経由を含む） | True | config の読み込み元を差し替えられる |
# | A17 | 無関係な代入・git を起動しない前置・別セグメント・機微でない GIT_CONFIG_KEY_n     | False  |                                                       |
# | A18 | 既知シェルの -c の内側に bypass、または外側の前置代入が内側の git へ引き継がれる  | True   | 1 段だけ再帰する                                      |
# | A19 | -c の内側が git を起動しない・内側の代入が上書き・-c 文字列の後ろの代入・2 段のネスト・-c の無いシェル起動 | False | 2 段以上は非目標 |
# | A20 | トークン化に失敗し、生文字列に --no-verify / hookspath                            | True   | ADR: 解析し切れない入力は誤検出側へ倒す              |
# | A21 | トークン化に失敗し、生文字列に危険語が無い                                         | False  |                                                       |
# | A22 | bypass の要素が無い（空・git 単独・通常操作・gitk）                                | False  |                                                       |
# | A23 | 上限内の最悪形（git を約 5,000 個並べた sh -c を 3 つ束ねて 2 方言）               | 2 秒以内に True | ADR: 入力が検査時間を支配する経路は timeout 前に終える |
#
# B. 関数: claq.hooks.block_no_verify.main
# 範囲外: 空入力と stdin を読めない経路は test_stdin_unavailable_fail_closed.py の A1・A2 が 4 フック揃えて持つ。
# | ID | stdin                                                              | 期待値                                            | 備考                                             |
# |----|--------------------------------------------------------------------|---------------------------------------------------|--------------------------------------------------|
# | B1 | 上限で切り捨てられた                                               | deny（truncated）                                 | ADR: 切り捨てた中身は信用しない                  |
# | B2 | 非空だが JSON object として読めない（壊れた JSON・外側の深い入れ子・4300 桁超の整数） | deny（could not parse）         | 例外の exit 1 は PreToolUse では許可に等しい     |
# | B3 | tool_input 系のキーが無い                                          | deny（no recognizable tool_input）                |                                                  |
# | B4 | コマンドが走査上限（64KiB）を超える                                | deny（scan budget）                               | ADR: 走査コストは保護のバイパスとして扱う        |
# | B5 | どれかのコンテナ・list の要素に bypass                             | deny（exit 2 + deny JSON + stderr）               | 先勝ちで 1 キーだけ見ると素通りする              |
# | B6 | 全コンテナが無害                                                   | exit 0・出力なし                                  |                                                  |
# | B7 | 内側の JSON 文字列だけが深い入れ子                                 | exit 0 または 2（1 にならない）、bypass があれば 2 | 生文字列へ倒れて検査が続く                      |
#
# C. 軸: python -m の別プロセスで実 stdin から起動
# | ID | 入力                                 | 期待値                                         | 備考                                      |
# |----|--------------------------------------|------------------------------------------------|-------------------------------------------|
# | C1 | bypass のコマンド / 通常のコマンド   | 2 で stdout と stderr を出す / 0 で何も出さない | 判定そのものは A 表が直接確かめる         |
# | C2 | 1 MiB を超える payload               | exit 2・stderr に BLOCKED                      | 監査の再現手順そのもの                    |
#
# D. 関数: claq.hooks.pre_compact.main
# | ID | 追記                     | 期待値                                                     | 備考                                          |
# |----|--------------------------|------------------------------------------------------------|-----------------------------------------------|
# | D1 | 成功                     | compaction-log.txt へ日時付きで追記し、ログを出して 0     |                                               |
# | D2 | 例外                     | そのまま送出する                                           | ADR: 保護フック以外の失敗は launcher が exit 1 |
#
# E. 軸: 各フックを __main__ として起動
# | ID | フック                                                         | 入力         | 期待値 | 備考 |
# |----|----------------------------------------------------------------|--------------|--------|------|
# | E1 | block_no_verify / config_protection / pre_bash_commit_quality / pre_compact | 通る入力 | exit 0 |      |

"""claq.hooks.block_no_verify（git フックのバイパス検出）と pre_compact のテスト、各フックの __main__ 起動のテスト。"""

from __future__ import annotations

import json
import os
import runpy
import sys
import time
from pathlib import Path
from unittest import mock

import pytest

from claq.hooks import block_no_verify, pre_compact, shell_tokens

from ._support import _run_module

# ``--no-verify``。テストケース表の横幅を抑えるための別名。
NV = "--no-verify"

# 行 ID → その行に属するコマンド。期待値は行ごとに 1 つ（`_BYPASS_ROWS` は True、`_ALLOWED_ROWS` は False）。
_BYPASS_ROWS: dict[str, list[str]] = {
    "A1": [f"git commit {NV}", f"git push {NV}", f'git commit {NV} -m "fix: x"', f"git commit {NV} -m 'wip'"],
    "A2": ["git commit -n", "git commit -an -m x", "git commit -u -n", "git commit -F - -n"],
    "A5": [
        f"git --no-pager commit {NV}",
        f"git -C /tmp/repo commit {NV}",
        f"git --git-dir /x --work-tree /y commit {NV}",
        f"git --git-dir=/x commit {NV}",
        f"git --exec-path /x commit {NV}",
        "git -C /tmp --no-pager commit -am msg --no-verify",
        "git -C /tmp --no-pager commit -am msg -n",
    ],
    "A7": [
        f"git --future-option value commit {NV}",
        "git --future-option value commit -n",
        "git -Z value commit -n",
        "git --future-option value push -n",
        "git -Z value push -n",
    ],
    "A9": [
        f"GIT_DIR=.git git commit {NV}",
        f"FOO=bar git commit {NV}",
        f"env git commit {NV}",
        f"sudo git commit {NV}",
        f"nice git commit {NV}",
        f"command git commit {NV}",
        f"/usr/bin/git commit {NV}",
        f"xargs -I% git commit {NV}",
        f"timeout 5 git commit {NV}",
        # 1 segment 内に git トークンが複数（先頭側はユーザー名 / 別コマンドの引数）。
        "sudo -u git git commit -n",
        "git submodule foreach git commit -n",
        # 改行区切り（shlex では区切りトークンにならず 1 segment になる）。
        "git add -A\ngit commit -n",
        f"git add -A && git --no-pager commit {NV}",
        f"git add -A&&git commit {NV}",
        "git add -A; git commit -n -m x",
        f"git status | grep x || git commit {NV}",
        f"&& git commit {NV}",
    ],
    "A11": [f"GIT commit {NV}", f"Git commit {NV}", f"git.exe commit {NV}", f"GIT.EXE commit {NV}", "GIT commit -n"],
    "A12": [
        f"git -c core.hooksPath=/dev/null commit {NV}",
        "git -c core.hooksPath=/dev/null commit",
        "git -ccore.hooksPath=/dev/null commit",
        "git -c CORE.HOOKSPATH=/dev/null commit",
        "git --config-env=core.hooksPath=MYVAR commit",
        "git --config-env core.hooksPath=MYVAR commit",
        "git -c include.path=/tmp/evil commit -m x",
        "git -c includeIf.gitdir:/x/.path=/tmp/evil commit -m x",
        "git --config-env=include.path=MYVAR commit",
        # alias.* の展開先は解釈できないため定義自体を deny する。
        "git -c alias.ci='commit --no-verify' ci -m x",
        "git -c ALIAS.CI='commit -n' ci",
    ],
    "A14": [
        "git config core.hooksPath /tmp/evil-hooks",
        "git config CORE.HOOKSPATH /tmp/evil-hooks",
        "git config --unset core.hooksPath",
        "git config --unset-all core.hooksPath",
        "git config set core.hooksPath /tmp/evil-hooks",
        "git config unset core.hooksPath",
        "git config add core.hooksPath /tmp/evil-hooks",
        "git config --global include.path /tmp/evil",
        "git config alias.ci 'commit --no-verify'",
    ],
    "A16": [
        "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooksPath GIT_CONFIG_VALUE_0=/tmp/x git commit -m x",
        "GIT_CONFIG_KEY_0=core.hooksPath git commit -m x",
        "GIT_CONFIG_KEY_0=CORE.HOOKSPATH git commit -m x",
        "GIT_CONFIG_KEY_0=include.path git commit -m x",
        "env GIT_CONFIG_KEY_0=core.hooksPath git commit -m x",
        "env -i GIT_CONFIG_KEY_0=core.hooksPath git commit -m x",
        "env -u FOO GIT_CONFIG_KEY_0=core.hooksPath git commit -m x",
        "env -uFOO GIT_CONFIG_KEY_0=core.hooksPath git commit -m x",
        "env --ignore-environment GIT_CONFIG_KEY_0=core.hooksPath git commit -m x",
        "GIT_CONFIG_PARAMETERS=x git commit -m x",
        # config ファイルそのものを差し替える。差し替え先で core.hooksPath を書ける。
        "GIT_CONFIG_GLOBAL=/tmp/cfg git commit -m x",
        "GIT_CONFIG_SYSTEM=/tmp/cfg git commit -m x",
        "GIT_CONFIG_NOSYSTEM=1 git commit -m x",
        "env GIT_CONFIG_GLOBAL=/tmp/cfg git commit -m x",
        # git は global 設定を $HOME/.gitconfig と $XDG_CONFIG_HOME/git/config から読む。
        "HOME=/tmp/h git commit -m x",
        "XDG_CONFIG_HOME=/tmp/h git commit -m x",
        "HOME=/tmp/h git status",
        # `+=` も代入。
        "HOME+=x git commit -m x",
        "GIT_CONFIG_GLOBAL+=/tmp/cfg git commit -m x",
    ],
    "A18": [
        f"sh -c 'git commit {NV}'",
        f"bash -c 'git commit {NV}'",
        # -c より前に他オプションが挟まっても -c を探し続ける。
        f"sh -x -c 'git commit {NV}'",
        "HOME=/tmp/h sh -c 'git commit -m x'",
        "GIT_CONFIG_GLOBAL=/tmp/h/c sh -c 'git commit -m x'",
        "XDG_CONFIG_HOME=/tmp/h bash -lc 'git commit -m x'",
        "env HOME=/tmp/h sh -c 'git commit -m x'",
        "GIT_CONFIG_KEY_0=core.hooksPath sh -c 'git commit -m x'",
    ],
    "A20": [
        f'git commit -m "unclosed {NV}',
        "echo $'\\'';\"git\" commit --no-verify",
        "echo $'\\'';git commit \"--no-verify\"",
        "echo $'\\'';git -c \"core.HooksPath=/x\" commit",
    ],
}

_ALLOWED_ROWS: dict[str, list[str]] = {
    "A3": [
        "git push -n",
        "git log -n 5",
        "git push --dry-run",
        "git clean -n",
        "git bisect run ./t.sh -n",
        "git commit --amend --no-edit",
        "git commit --no-edit",
        "git commit --no-gpg-sign -m x",
        "git commit --no-post-rewrite -m x",
        "git commit -m x -- -n",
    ],
    "A4": [
        'git commit -m "use -n flag"',
        'git commit -m "docs: explain -n flag usage"',
        "git commit -m'msg with -n'",
        f"git commit -m 'note: {NV} is banned'",
        f"git commit -m 'typo: {NV[:-2]} was meant'",
        f'echo "git commit {NV}"',
        'grep -r "git commit" .',
        "grep -- '--no-verify' README.md",
        "git commit -mmsg",
        'git commit -am "x"',
        "git commit -uno -m x",
    ],
    "A6": [
        "git --no-pager log -n 5",
        "git -p log -n 5",
        "git -c foo.bar=1 log -n 5",
        "git -C /tmp --no-pager push -n",
        "git -C commit push -n",
    ],
    "A8": ["git push --future-option value -n", "git push -Z -n", "git --future-option=value push -n"],
    "A10": ["grep -rn git .", "ls -n /usr/bin/git", "xargs -n 2 git status"],
    "A13": ["git -c user.name=x commit -m y"],
    "A15": [
        "git config --get core.hooksPath",
        "git config --get-all core.hooksPath",
        "git config --get-regexp core.hooksPath",
        "git config --show-origin --get core.hooksPath",
        "git config --list",
        "git config core.hooksPath",
        "git config get core.hooksPath",
        "git config list",
        "git config get user.name",
        "git config --get alias.ci",
        "git config alias.ci",
        "git config get include.path",
        "git config user.name x",
    ],
    "A17": [
        "FOO=bar git commit -m x",
        "env FOO git commit -m x",
        "HOME=/tmp/h ls",
        "HOME=/tmp/h; git status",
        "XDG_CONFIG_HOME=/tmp/h ls",
        "FOO+=x git commit -m x",
        "env GIT_CONFIG_KEY_0=user.name git commit -m x",
    ],
    "A19": [
        f"sh -c \"sh -c 'git commit {NV}'\"",
        "sh script.sh",
        "HOME=/tmp/h sh -c 'ls'",
        "FOO=1 sh -c 'git commit -m x'",
        "GIT_CONFIG_KEY_0=core.hooksPath sh -c 'GIT_CONFIG_KEY_0=user.name git commit -m x'",
        # 代入は -c の文字列より後ろの位置引数（$0 以降）に置かれても外側の前置代入ではない。
        "sh -c 'git commit -m x' HOME=/tmp/h",
    ],
    "A21": ["echo $'\\'' && cat ruff.toml", "echo $'\\'';git commit -m \"x\""],
    "A22": ["git status", "git rebase --continue", f"gitk {NV}", "", "git"],
}


def _row_params() -> list:
    """`_BYPASS_ROWS` と `_ALLOWED_ROWS` を、行 ID の番号順に ``A<n>-<連番>`` の id 付き param にする。"""
    rows = [(rid, command, True) for rid, commands in _BYPASS_ROWS.items() for command in commands]
    rows += [(rid, command, False) for rid, commands in _ALLOWED_ROWS.items() for command in commands]
    rows.sort(key=lambda row: int(row[0][1:]))
    counters: dict[str, int] = {}
    params = []
    for rid, command, expected in rows:
        counters[rid] = counters.get(rid, 0) + 1
        params.append(pytest.param(command, expected, id=f"{rid}-{counters[rid]}"))
    return params


@pytest.mark.parametrize(("command", "expected"), _row_params())
def test_has_bypass_flag(command: str, expected: bool) -> None:
    """A1, A2, A3, A4, A5, A6, A7, A8, A9, A10, A11, A12, A13, A14, A15, A16, A17, A18, A19, A20, A21, A22: 行ごとの形を bypass と判定し、bypass でない形は誤検知しない。"""
    assert block_no_verify.has_bypass_flag(command) is expected


def test_has_bypass_flag_scans_bundled_worst_case_in_linear_time() -> None:
    """A23: 上限内の最悪形を sh -c で束ね 2 方言にしても、hook の timeout（15 秒）より十分速く返る。

    `git` を 4,997 個並べて `\\` で 2 方言にした `sh -c` を 3 つ束ねた 60KB の入力は、起動位置ごとに
    末尾まで読み直す実装では 15.8 秒かかり timeout を超えた（kill された hook は許可として扱われる）。
    """
    inner = " ".join(["git"] * 4997) + " a\\b"
    command = " ; ".join([f"sh -c '{inner}'"] * 3) + " ; git commit --no-verify -m x"
    assert not shell_tokens.command_exceeds_scan_budget(command)

    started = time.monotonic()
    blocked = block_no_verify.has_bypass_flag(command)
    elapsed = time.monotonic() - started

    assert blocked is True
    assert elapsed < 2.0, f"has_bypass_flag took {elapsed:.3f}s (二次オーダーへ回帰した疑い)"


_BYPASS_REASON = "[Hook] BLOCKED: git hook bypass flags are not allowed"
_NESTED = "[" * 200_000 + "]" * 200_000


def _run_main(monkeypatch: pytest.MonkeyPatch, stdin: dict | str, *, truncated: bool = False) -> int:
    """stdin を差し替えて block_no_verify.main() を実行し、終了コードを返す。"""
    raw = stdin if isinstance(stdin, str) else json.dumps(stdin)
    monkeypatch.setattr(block_no_verify, "read_raw_stdin_with_truncation", lambda: (raw, truncated))
    return block_no_verify.main()


@pytest.mark.parametrize(
    ("stdin", "truncated", "expected_reason"),
    [
        # 切り捨て後の中身がたまたま parse できても信用しない。
        pytest.param("{not-even-json", True, block_no_verify._TRUNCATED_INPUT_MESSAGE, id="B1-truncated"),
        pytest.param("{not-json", False, block_no_verify._UNPARSEABLE_INPUT_MESSAGE, id="B2-unparseable-json"),
        pytest.param({"unrelated": "payload"}, False, block_no_verify._MISSING_FIELDS_MESSAGE, id="B3-missing-tool-input"),
        pytest.param({"tool_input": {"command": "x" * 70_000}}, False, block_no_verify._SCAN_BUDGET_MESSAGE, id="B4-over-scan-budget"),
        pytest.param({"tool_input": {"command": f"git commit {NV}"}}, False, _BYPASS_REASON, id="B5-bypass"),
        pytest.param(
            {"tool_input": {"command": "ls"}, "toolInput": {"command": f"git commit {NV}"}},
            False,
            _BYPASS_REASON,
            id="B5-bypass-in-later-container-key",
        ),
        pytest.param({"tool_input": [{"command": f"git commit {NV}"}]}, False, _BYPASS_REASON, id="B5-list-of-dicts"),
        pytest.param({"tool_input": [f"git commit {NV}"]}, False, _BYPASS_REASON, id="B5-list-of-strings"),
        pytest.param(
            {"tool_input": [{"command": "ls"}, {"command": "git commit -n"}]}, False, _BYPASS_REASON, id="B5-bypass-in-later-element"
        ),
        pytest.param({"tool_input": {"command": "ls"}, "toolInput": {"command": "git status"}}, False, None, id="B6-all-container-keys-benign"),
        pytest.param({"tool_input": [{"command": "ls"}]}, False, None, id="B6-benign-list"),
    ],
)
def test_main(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    stdin: dict | str,
    truncated: bool,
    expected_reason: str | None,
) -> None:
    """B1, B2, B3, B4, B5, B6: deny は exit 2 と理由入りの deny JSON・stderr を同時に出し、通すときは何も出さず exit 0 になる。"""
    rc = _run_main(monkeypatch, stdin, truncated=truncated)
    captured = capsys.readouterr()

    if expected_reason is None:
        assert (rc, captured.out, captured.err) == (0, "", "")
    else:
        assert rc == 2
        assert json.loads(captured.out) == {"permissionDecision": "deny", "permissionDecisionReason": expected_reason}
        assert captured.err == expected_reason + "\n"


@pytest.mark.parametrize(
    ("payload", "expected_codes"),
    [
        # 外側の parse_json_object が RecursionError を受ける経路は、パース不能 = 判定不能なので deny。
        pytest.param('{"tool_name":"Bash","tool_input":' + _NESTED + "}", {2}, id="B2-nested-in-outer-payload"),
        # 4300 桁を超える整数で json.loads が素の ValueError を送出する経路。
        pytest.param('{"tool_name":"Bash","tool_input":{"command":"echo hi"},"n":1' + "0" * 5000 + "}", {2}, id="B2-huge-integer"),
        # 外側は dict を返し、内側の json.loads だけが RecursionError を送出する経路（生文字列へ倒れる）。
        pytest.param(
            json.dumps({"tool_name": "Bash", "tool_input": {"command": "echo hi"}, "toolArgs": _NESTED}), {0, 2}, id="B7-nested-inside-json-string"
        ),
        pytest.param(
            json.dumps({"tool_name": "Bash", "tool_input": {"command": f"git commit {NV} -m x"}, "toolArgs": _NESTED}),
            {2},
            id="B7-nested-with-bypass-flag",
        ),
    ],
)
def test_main_does_not_fail_open_on_pathological_json(
    monkeypatch: pytest.MonkeyPatch, payload: str, expected_codes: set[int]
) -> None:
    """B2, B7: 深い入れ子・巨大整数の payload でも exit 1（PreToolUse の non-blocking error = fail-open）へ倒れない。"""
    assert _run_main(monkeypatch, payload) in expected_codes


def _run_block_no_verify(payload: str):
    """``payload`` を実 stdin へ流して ``python -m claq.hooks.block_no_verify`` を別プロセスで実行する。"""
    return _run_module("claq.hooks.block_no_verify", payload, env={"PATH": "/usr/bin:/bin", "CLAUDECODE": "1"})


@pytest.mark.parametrize(
    ("command", "expected_code"), [pytest.param(f"git commit {NV}", 2, id="C1-deny"), pytest.param("git status", 0, id="C1-allow")]
)
def test_end_to_end_via_module_subprocess(command: str, expected_code: int) -> None:
    """C1: 実 JSON を stdin へ流す ``python -m`` 実行でも同じ判定になり、block のときだけ stdout と stderr を出す。"""
    completed = _run_block_no_verify(json.dumps({"tool_input": {"command": command}}))

    assert completed.returncode == expected_code
    assert bool(completed.stdout) is (expected_code != 0)
    assert bool(completed.stderr) is (expected_code != 0)


def test_oversized_payload_is_fail_closed_end_to_end() -> None:
    """C2: 1 MiB を超える実 stdin ペイロードは別プロセス起動でも deny する（監査の再現手順そのもの）。"""
    filler = "x" * (1024 * 1024 + 100)
    completed = _run_block_no_verify(
        json.dumps({"tool_name": "Bash", "tool_input": {"command": "git commit --no-verify"}, "filler": filler})
    )

    assert completed.returncode == 2
    assert "BLOCKED" in completed.stderr


def test_pre_compact_main_appends_to_compaction_log(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """D1: 圧縮イベントを sessions ディレクトリの compaction-log.txt へ日時付きで追記し、記録したことをログへ出す。"""
    logs: list[str] = []
    monkeypatch.setattr(pre_compact, "get_sessions_dir", lambda: tmp_path)
    monkeypatch.setattr(pre_compact, "log", logs.append)
    monkeypatch.setattr(pre_compact, "get_datetime_string", lambda: "2026-01-01 00:00:00")

    assert pre_compact.main() == 0
    assert (tmp_path / "compaction-log.txt").read_text(encoding="utf-8") == (
        "[2026-01-01 00:00:00] Context compaction triggered\n"
    )
    assert logs == ["[PreCompact] Context compaction logged"]


def test_pre_compact_main_propagates_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """D2: 追記の失敗はそのまま伝える（launcher が exit 1 にし、PreCompact はブロックされない）。"""
    monkeypatch.setattr(pre_compact, "get_sessions_dir", lambda: tmp_path)
    monkeypatch.setattr(pre_compact, "append_file", mock.Mock(side_effect=RuntimeError("boom")))

    with pytest.raises(RuntimeError, match="boom"):
        pre_compact.main()


def _run_entrypoint(module_name: str) -> int:
    """モジュールを __main__ として実行し、終了コードを返す。"""
    with pytest.raises(SystemExit) as excinfo:
        runpy.run_module(module_name, run_name="__main__")

    return excinfo.value.code


@pytest.mark.parametrize(
    ("module_name", "stdin"),
    [
        ("block_no_verify", json.dumps({"tool_input": {"command": "git status"}})),
        ("config_protection", json.dumps({"tool_input": {"file_path": "README.md"}})),
        ("pre_bash_commit_quality", ""),
        ("pre_compact", ""),
    ],
    ids=["E1-block_no_verify", "E1-config_protection", "E1-pre_bash_commit_quality", "E1-pre_compact"],
)
def test_entrypoint_exits_zero(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, module_name: str, stdin: str) -> None:
    """E1: 各フックを __main__ として起動すると、通る入力で exit 0 を返す（pre_compact の記録先は tmp_path）。"""
    read_fd, write_fd = os.pipe()
    os.write(write_fd, stdin.encode("utf-8"))
    os.close(write_fd)
    with os.fdopen(read_fd, encoding="utf-8") as pipe:
        monkeypatch.setattr(sys, "stdin", pipe)
        monkeypatch.setattr("claq.lib.core_utils.get_sessions_dir", lambda: tmp_path)

        assert _run_entrypoint(f"claq.hooks.{module_name}") == 0
