# デシジョンテーブル
#
# A. 関数: claq.hooks.bash_config_protection._command_index
# | ID | セグメントの先頭側                                   | 期待値                     | 備考                                        |
# |----|------------------------------------------------------|----------------------------|---------------------------------------------|
# | A1 | 空、または代入・wrapper・オプションだけ              | None                       | `env` / `FOO=bar` / `sudo -u`               |
# | A2 | シェル予約語・グループ化・`builtin`                  | 読み飛ばした次の語         | `_LEADING_SHELL_KEYWORDS`                   |
# | A3 | `NAME=value` / `NAME+=value`                         | 読み飛ばした次の語         | block_no_verify と同じ代入の規則            |
# | A4 | wrapper（大小・パス・`.exe` を畳む）                 | 読み飛ばした次の語         | `_COMMAND_POSITION_WRAPPERS`                |
# | A5 | wrapper の値付きオプション（`-u` `-C` `-D`）         | 値ごと読み飛ばした次の語   |                                             |
# | A6 | 未知の wrapper オプション                            | 1 トークンだけ読み飛ばす   |                                             |
# | A7 | wrapper 通過後の数字で始まる語                       | positional として読み飛ばす | ADR: allowlist の唯一の一般化（`timeout 5`）|
# | A8 | wrapper を通過していない数字で始まる語               | その語                     | `5foo ruff.toml` の実行位置はずらさない     |
#
# B. 関数: claq.hooks.bash_config_protection._write_target_tokens_in_segment（find_protected_write で判定）
# | ID  | 実行位置のコマンド・演算子                                   | 保護対象の位置           | 期待値 | 備考                                          |
# |-----|--------------------------------------------------------------|--------------------------|--------|-----------------------------------------------|
# | B1  | `WRITE_REDIRECT_OPERATORS`（`>` `>>` `&>` `>&` `<>` 等）     | 演算子の直後             | deny   |                                               |
# | B2  | fd 複製・fd を閉じる・here-string・入力リダイレクト         | 後続が fd か読み取り     | allow  | `>&2` `2>&1` `<<<`                            |
# | B3  | in-place 編集（sed / perl / ruby の `-i` 系）                | 引数                     | deny   | フラグ語彙は `is_inplace_edit_flag`           |
# | B4  | in-place フラグ無しの sed / perl                             | 引数                     | allow  | `--` `--expression` は in-place でない        |
# | B5  | `cp` / `mv` / `install` / `ln`（`-f` の有無を問わない）      | 最終の非オプション引数   | deny   | 新規 symlink も実質的な書込み                 |
# | B6  | `cp`                                                         | 複製元                   | allow  | 元ファイルが残る                              |
# | B7  | tee・ed 系・touch・削除系（`mv` の移動元を含む）・権限変更系 | 非オプション引数         | deny   | 消す・空で作る・権限を落とすのも弱体化        |
# | B8  | 書込みコマンドだが書込み先の引数が無い                       | -                        | allow  | `tee` `rm` `cp -v` `ln -f`                    |
# | B9  | `dd`                                                         | `of=` の値               | deny   |                                               |
# | B10 | 書込み先を持たない読み取り・非実行位置での言及               | 引数                     | allow  | `echo tee pyproject.toml`                     |
# | B11 | wrapper・予約語・代入の後ろの書込みコマンド                  | 書込み先                 | deny   | 表 A の実行位置                               |
# | B12 | 実行位置を特定できない                                       | -                        | allow  | 表 A の A1                                    |
# | B13 | 1 セグメントに書込み先が複数（repo 外の囮が先頭など）        | 2 番目以降               | deny   | 先勝ちで 1 件にしない                         |
#
# C. 関数: claq.hooks.bash_config_protection._changes_working_directory
# | ID | セグメント                                         | 期待値 | 備考                                        |
# |----|----------------------------------------------------|--------|---------------------------------------------|
# | C1 | 実行位置が `DIRECTORY_CHANGE_COMMANDS`（大小無視） | True   | `CD ..` を repo スコープ判定へ回さない      |
# | C2 | 予約語・グループ化・`builtin` の後ろの `cd`        | True   | ADR: cd を含むコマンドは repo 判定を信用しない |
# | C3 | wrapper の作業ディレクトリ指定（`env -C` 等）      | True   | 実行位置が無くても前置全体を見る            |
# | C4 | それ以外                                           | False  |                                             |
#
# D. 関数: claq.hooks.bash_config_protection._protected_write_hit（分岐順）
# | ID  | 書込み先トークン                                          | cd 系あり | 期待値                     | 備考                                             |
# |-----|-----------------------------------------------------------|-----------|----------------------------|--------------------------------------------------|
# | D1  | 空文字                                                    | -         | None                       | BSD sed の `-i ''`。cwd が保護位置の祖先でも数えない |
# | D2  | `~/.claq/logs/` 配下・自身（`~`・絶対・cd 後の相対）      | 問わない  | `~/.claq/logs`             | repo スコープ判定より前                          |
# | D3  | `~/.claq` の他の場所・別の `logs`                         | -         | None                       |                                                  |
# | D4  | ホーム側 git 設定（先頭の `$HOME` / `$XDG_CONFIG_HOME` を展開） | 問わない | その表示名               | ADR: 変数展開の唯一の例外                        |
# | D5  | 表 K に一致                                               | 問わない  | 表 K の表示名              |                                                  |
# | D6  | basename `.gitconfig`                                     | あり      | `~/.gitconfig`             | `cd ~ && printf x >> .gitconfig`                 |
# | D7  | 保護対象でない（解決不能を含む）                          | -         | None                       |                                                  |
# | D8  | 保護対象                                                  | あり      | deny（repo 外でも）        | ADR: cd を含むコマンドでは repo 判定を信用しない |
# | D9  | 保護対象で解決不能（単独サロゲート・symlink ループ）      | なし      | deny                       | ADR hook-failure-direction: 確定後の失敗は deny  |
# | D10 | 保護対象・repo ルート決定不能                             | なし      | None                       | D9 の deny は変えない                            |
# | D11 | 保護対象・repo 内（綴りの大小違いを含む）                 | なし      | deny                       |                                                  |
# | D12 | 保護対象・repo 外                                         | なし      | None                       | 別リポジトリの同名ファイル                       |
# | D13 | 保護名に当たる書込み先が無い                              | -         | repo ルートを解決しない    | 大多数の呼び出しで git を起動しない              |
#
# E. 関数: claq.hooks.bash_config_protection._protected_target
# | ID | トークン                                         | 期待値                  | 備考                              |
# |----|--------------------------------------------------|-------------------------|-----------------------------------|
# | E1 | basename が保護名（symlink の実体を含む）        | 観測した綴りの名前      |                                   |
# | E2 | 保護 path の配下・自身（`.git/hooks/`）          | `.git/hooks/`           | Write と Bash の判定を揃える      |
# | E3 | `.git/config` 系                                 | `.git/config`           | Bash の書込み本文は解釈できない   |
# | E4 | どれでもない（似た名前・別の場所）               | None                    |                                   |
#
# F. 関数: claq.hooks.bash_config_protection.find_protected_write（コマンド全体の経路）
# | ID | コマンドの形                                    | 期待値  | 備考                                            |
# |----|-------------------------------------------------|---------|-------------------------------------------------|
# | F1 | データ heredoc の出力先が保護対象               | deny    | 本文は落とすが演算子行は残る                    |
# | F2 | shlex が記号の連なりを 1 語にまとめる           | 読み分けて判定 | `;(` `)>` `|&`                           |
# | F3 | 既知シェルの `-c` の 1 段内側                   | 内側で判定 | ADR: `sh -c` は 1 段だけ読む                 |
# | F4 | 外側に cd 系があり `-c` の内側に保護対象        | deny    | 内側も cwd 基準の解決を信用しない               |
# | F5 | `-c` の 2 段目                                  | None    | ADR 非目標                                      |
# | F6 | 書込み先を大量に並べた予算内の入力              | 3 秒未満で返る | 書込み先ごとの再計算をしない             |
#
# G. 関数: claq.hooks.bash_config_protection._within_repo_root
# | ID | repo ルートの解決 | 期待値 | 備考 |
# |----|-------------------|--------|------|
# | G1 | 失敗する          | False  |      |
#
# H. 関数: claq.hooks.bash_config_protection._raw_text_write_risk
# | ID | 生テキスト                                       | 期待値 | 備考                                 |
# |----|--------------------------------------------------|--------|--------------------------------------|
# | H1 | 書込み・削除・リンク系の指標 + 保護名            | True   | トークン化経路と同じ verb 集合       |
# | H2 | 読み取りだけ + 保護名                            | False  |                                      |
#
# I. 関数: claq.hooks.bash_config_protection._blocked_message
# | ID | 表示名                          | 期待値の文言                         | 備考 |
# |----|---------------------------------|--------------------------------------|------|
# | I1 | git config の表示名             | `git config <key> <value>` を案内    |      |
# | I2 | `~/` で始まる                   | プロンプト注入の永続化経路           |      |
# | I3 | ホスト設定                      | Edit / Write を案内                  | Write は permissions 等を通すので、利用者に頼めとだけ書かない |
# | I4 | 内容次第で保護するファイル      | Edit / Write を案内                  |      |
# | I5 | それ以外（linter 設定・実行中のプラグイン） | `blocked_message_for_file`  |      |
# | I6 | 内容次第で保護するファイル      | Edit / Write が止める範囲を Write 側の BLOCK 文面と同じ語で書く | 弱める変更だけを止めると約束しない |
# | I7 | ホスト設定                      | Edit / Write が止める範囲を Write 側の BLOCK 文面と同じ語で書く | フック制御の文言にしない。語は `hook_common.HOST_SETTINGS_GUARDED_SCOPE` の 1 か所 |
#
# J. 関数: claq.hooks.bash_config_protection.main
# | ID  | stdin                                         | 期待 exit | 備考                                       |
# |-----|-----------------------------------------------|-----------|--------------------------------------------|
# | J1  | 読めない（StdinUnavailableError）             | 2         | ADR hook-failure-direction                 |
# | J2  | 上限で切り捨てられた                          | 2         |                                            |
# | J3  | 空                                            | 0         | payload が無い                             |
# | J4  | JSON でない・保護名と書込み指示の両方が見える | 2         |                                            |
# | J5  | JSON でない・どちらかが欠ける                 | 0         |                                            |
# | J6  | 既知のシェル以外のツール                      | 0         |                                            |
# | J7  | 予算超過のコマンド（`sh -c` の中身を含む）    | 2         | 走査せず止める                             |
# | J8  | 予算内（トークン数が多くても）                | 中身で判定 | トークン数では止めない                    |
# | J9  | 保護対象への書込み（どのコンテナキーでも）    | 2         | 表示名ごとの文言で名指しする               |
# | J10 | 保護対象への書込みでない                      | 0         |                                            |
# | J11 | `python -m` 起動                              | main の exit | SystemExit                              |
#
# K. 関数: claq.hooks.host_guard_targets.find_host_guard_match
# | ID | 書込み先                                                     | cd 系あり | 期待値                  | 備考                                         |
# |----|--------------------------------------------------------------|-----------|-------------------------|----------------------------------------------|
# | K1 | `hooks/hooks.json` の連続要素                                | 問わない  | `hooks/hooks.json`      | repo の外でも塞ぐ                            |
# | K2 | basename `hooks.json`                                        | あり      | `hooks/hooks.json`      | 解決基準がずれる                             |
# | K3 | `.claude/settings*.json`（書いた名前か symlink の実体）      | 問わない  | その表示名              | 別リポジトリの同名も塞ぐ（誤検出側）         |
# | K4 | 保護実体の置き場そのもの・祖先（大小違いの綴りを含む）       | 問わない  | 置き場の表示名          | ディレクトリごと消す・退避する形             |
# | K5 | 解決できず構造一致もしない                                   | -         | None                    |                                              |
# | K6 | 祖先でない・名前の前方一致・配下の別ファイル・別の json      | -         | None                    | `.claude/hooks.json` は consumer 側の書込み先 |
#
# L. 関数: claq.hooks.host_guard_targets._guarded_locations
# | ID | 環境                                  | 期待値                                         | 備考                         |
# |----|---------------------------------------|------------------------------------------------|------------------------------|
# | L1 | `CLAUDE_CONFIG_DIR` が設定済み        | その置き場の設定も守る                         |                              |
# | L2 | ホームを決められない                  | プラグインの hooks.json だけ                   | 例外で判定ごと落とさない     |
# | L3 | 置き場を解決できない（未知の `~user`）| その置き場を省く                               |                              |
#
# M. 関数: claq.hooks.bash_config_protection._find_home_log_directory_match
# | ID | トークン                         | 期待値          | 備考 |
# |----|----------------------------------|-----------------|------|
# | M1 | 構造が一致しない                 | None            |      |
# | M2 | ホーム配下の絶対パス             | `~/.claq/logs`  |      |
# | M3 | 解決できない                     | 生トークンの構造で一致 |  |

"""`bash_config_protection` フックと `host_guard_targets` のテスト（Bash 経由の設定ファイル直接書き換え保護）。

home は repo ルートと兄弟のディレクトリに固定する（`_home_outside_repo`）。そうしないと `~/...` が
repo スコープ判定だけで deny され、repo 外を塞ぐ判定を検証したことにならない。
"""

from __future__ import annotations

import json
import runpy
import time
from pathlib import Path
from typing import Any

import pytest

from claq.hooks import bash_config_protection, hook_common, host_guard_targets
from claq.hooks.shell_tokens import MAX_COMMAND_BYTES
from claq.lib.core_utils import get_plugin_root
from claq.lib.stdin_io import StdinUnavailableError

from ._support import _EXPECTED_LEADING_SHELL_KEYWORDS, _bash, _run, _write
from ._support import _home_outside_repo as _home_outside_repo
from ._support import _repo_scope as _repo_scope

find_protected_write = bash_config_protection.find_protected_write


def _cmds(row: str, *commands: str) -> list[Any]:
    """表の行 ID を id の先頭に付けた、コマンド 1 つずつの parametrize ケースを作る。"""
    return [pytest.param(command, id=f"{row}:{command!r}") for command in commands]


def _p(row: str, label: str, *values: Any) -> Any:
    """表の行 ID とラベルを id に持つ parametrize の 1 ケースを作る。"""
    return pytest.param(*values, id=f"{row}-{label}")


@pytest.mark.parametrize(
    ("segment", "expected"),
    [
        _p("A1", "empty", [], None),
        _p("A1", "wrapper-only", ["env"], None),
        _p("A1", "assignment-only", ["FOO=bar"], None),
        _p("A1", "value-option-only", ["sudo", "-u"], None),
        _p("A2", "keywords", ["if", "!", "rm", "x"], 2),
        _p("A3", "assignment", ["X=1", "tee", "x"], 1),
        _p("A3", "append-assignment", ["X+=1", "tee", "x"], 1),
        _p("A4", "upper-wrapper", ["SUDO", "rm", "x"], 1),
        _p("A4", "nested-wrappers", ["nohup", "nice", "rm", "x"], 2),
        _p("A5", "value-option", ["sudo", "-u", "root", "tee", "x"], 3),
        _p("A6", "unknown-option", ["sudo", "-n", "tee", "x"], 2),
        _p("A7", "seconds", ["timeout", "5", "rm", "x"], 2),
        _p("A7", "seconds-with-unit", ["timeout", "1.5s", "rm", "x"], 2),
        _p("A8", "digit-without-wrapper", ["5foo", "ruff.toml"], 0),
    ],
)
def test_command_index(segment: list[str], expected: int | None) -> None:
    """A1, A2, A3, A4, A5, A6, A7, A8: 予約語・代入・wrapper とその値を読み飛ばした実行位置を返し、無ければ None。"""
    assert bash_config_protection._command_index(segment) == expected


@pytest.mark.parametrize(
    "command",
    _cmds(
        "B1",
        "printf x > pyproject.toml",
        "printf x >> pyproject.toml",
        "echo '[testenv]' > tox.ini",
        "cat file.txt > .eslintrc.json",
        "true && printf x > pyproject.toml",
        "echo x &> pyproject.toml",
        "echo x >| pyproject.toml",
        "echo x 1> pyproject.toml",
        "echo x 2>> pyproject.toml",
        "echo x &>> pyproject.toml",
        "echo x >& pyproject.toml",
        "echo x 2>&ruff.toml",
        "printf x <>ruff.toml",
        "printf x 1<> ruff.toml",
    )
    + _cmds(
        "B3",
        "sed -i 's/a/b/' pyproject.toml",
        "sed -i '' pyproject.toml",
        "sed -i.bak 's/a/b/' setup.cfg",
        "sed --in-place s/x/y/ ruff.toml",
        "sed --in-place=.bak s/x/y/ ruff.toml",
        "sed -ni s/x/y/ ruff.toml",
        "perl -i -pe s/a/b/ pyproject.toml",
        "perl -0pi -e 1 pyproject.toml",
        "ruby -pi -e 1 ruff.toml",
    )
    + _cmds(
        "B5",
        "cp src.py pyproject.toml",
        "mv src.py pyproject.toml",
        "install -m 644 src.py pyproject.toml",
        "ln -f /dev/null pyproject.toml",
        "ln -s weak.toml pyproject.toml",
        "ln --force /dev/null pyproject.toml",
    )
    + _cmds(
        "B7",
        "tee pyproject.toml <<< 'x'",
        "tee -a pyproject.toml <<< 'x'",
        "echo x | tee package.json",
        "tee notes.txt pyproject.toml <<< 'x'",
        "ed ruff.toml",
        "ex .eslintrc",
        "echo x | sponge ruff.toml",
        "touch ruff.toml",
        "touch .Eslintrc",
        "touch -t 202601010000 ruff.toml",
        "rm pyproject.toml",
        "rm -f pyproject.toml",
        "rm -rf pyproject.toml",
        "unlink pyproject.toml",
        "shred pyproject.toml",
        "truncate -s 0 pyproject.toml",
        "mv pyproject.toml /tmp/backup",
        "chmod 000 .eslintrc.json",
        "chmod a-r pyproject.toml",
        "chgrp nogroup .eslintrc.json",
        "chflags uchg pyproject.toml",
    )
    + _cmds("B9", "dd if=/dev/zero of=pyproject.toml")
    + _cmds(
        "B11",
        "sudo rm pyproject.toml",
        "env rm pyproject.toml",
        "sudo cp /tmp/x pyproject.toml",
        "sudo install /tmp/x pyproject.toml",
        "sudo ln -f /dev/null pyproject.toml",
        "env cp /tmp/x pyproject.toml",
        "env X=1 tee pyproject.toml",
        "X+=1 tee pyproject.toml",
        "if [ -f pyproject.toml ]; then rm pyproject.toml; fi",
        "{ rm pyproject.toml; }",
        "for f in a; do rm pyproject.toml; done",
        "! rm pyproject.toml",
        "if true; then tee pyproject.toml < /dev/null; fi",
        "sudo tee pyproject.toml",
        "command tee pyproject.toml",
        "sudo -u root tee pyproject.toml",
        "env -u FOO tee pyproject.toml",
        "env sed -i 's/a/b/' pyproject.toml",
        "sudo dd if=/dev/zero of=pyproject.toml",
        "sudo -n tee pyproject.toml",
        "timeout 5 rm ruff.toml",
        "nice -n 10 rm ruff.toml",
        "stdbuf -o0 rm ruff.toml",
        "nohup nice timeout 5 rm ruff.toml",
        "timeout 5 ed ruff.toml",
        "timeout 5 touch ruff.toml",
    )
    + _cmds("B13", "rm -f /tmp/ruff.toml ruff.toml", "printf x > notes.txt > ruff.toml"),
)
def test_write_target_of_executed_command_is_denied(command: str) -> None:
    """B1, B3, B5, B7, B9, B11, B13: 実行位置のコマンドの書込み先に保護対象があれば、候補のどれでも deny する。"""
    assert find_protected_write(command) is not None


@pytest.mark.parametrize(
    "command",
    _cmds("B2", "echo x >&2", "ls 2>&1", "echo x >&-", "cmd 2>&1;(echo ruff.toml)", "cat <<<ruff.toml", "cat < ruff.toml")
    + _cmds(
        "B4",
        "sed -n '1,5p' pyproject.toml",
        "perl -pe s/a/b/ pyproject.toml",
        "sed --expression s/x/y/ ruff.toml",
        "sed -- s/x/y/ ruff.toml",
    )
    + _cmds("B6", "cp pyproject.toml /tmp/backup")
    + _cmds("B8", "", "tee", "sed -i", "rm", "truncate -s 0", "cp -v", "mv --", "ln -f")
    + _cmds(
        "B10",
        "cat pyproject.toml",
        "echo pyproject.toml",
        "grep -n commands tox.ini",
        "timeout 5 cat ruff.toml",
        "echo tee pyproject.toml",
        "echo of=pyproject.toml",
        "echo sed -i pyproject.toml",
        "echo perl -i pyproject.toml",
        "echo timeout 5 rm ruff.toml",
        "echo touch ruff.toml",
        "echo chmod -x .git/hooks/pre-commit",
        "printf 'tee pyproject.toml\\n'",
        "grep -l 'dd of=pyproject.toml' notes.txt",
    )
    + _cmds("B12", "env", "FOO=bar", "sudo -u"),
)
def test_command_without_protected_write_target_is_allowed(command: str) -> None:
    """B2, B4, B6, B8, B10, B12: 書込み先の位置に保護対象が現れないコマンドは通す。"""
    assert find_protected_write(command) is None


@pytest.mark.parametrize(
    ("segment", "expected"),
    [
        _p("C1", "cd", ["cd", ".."], True),
        _p("C1", "upper-cd", ["CD", ".."], True),
        _p("C1", "pushd-behind-wrapper", ["sudo", "pushd", "x"], True),
        _p("C3", "env-chdir", ["env", "-C", "sub", "rm", "x"], True),
        _p("C3", "chdir-without-command", ["env", "--chdir=sub"], True),
        _p("C4", "other", ["rm", "x"], False),
        _p("C4", "empty", [], False),
    ],
)
def test_changes_working_directory(segment: list[str], expected: bool) -> None:
    """C1, C3, C4: 実行位置が cd 系か、wrapper が作業ディレクトリを指定するセグメントだけを移動とみなす。"""
    assert bash_config_protection._changes_working_directory(segment) is expected


@pytest.mark.parametrize("keyword", sorted(_EXPECTED_LEADING_SHELL_KEYWORDS))
def test_directory_change_behind_shell_keywords_is_not_trusted(keyword: str) -> None:
    """C2: 予約語・グループ化・`builtin` の後ろの `cd` も移動として扱い、相対の `hooks.json` を塞ぐ。"""
    assert find_protected_write(f"{keyword} cd X/hooks; printf x > hooks.json") == "hooks/hooks.json"


@pytest.mark.parametrize(
    "command",
    [
        _p("D1", "bsd-sed-inplace", "sed -i '' 's/a/b/' notes.txt"),
        _p("D1", "bsd-sed-inplace-script-flag", "sed -i '' -e 's/a/b/' notes.txt"),
        _p("D1", "redirect-to-empty", "printf x > ''"),
        _p("D1", "cp-to-empty", "cp notes.txt ''"),
    ],
)
def test_empty_argument_is_not_the_current_directory(
    command: str, _home_outside_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D1: 空の引数はパスとして開けないので、cwd がホスト設定の祖先（ホーム）でも書込み先に数えない。"""
    monkeypatch.chdir(_home_outside_repo)

    assert find_protected_write(command) is None


@pytest.mark.parametrize(
    "template",
    _cmds(
        "D2",
        "echo x >> ~/.claq/logs/bg-2026-09-12.log",
        "printf x > ~/.claq/logs/bg-2026-09-12.log",
        "tee -a ~/.claq/logs/bg-2026-09-12.log <<< x",
        "sed -i 's/a/b/' ~/.claq/logs/bg-2026-09-12.log",
        "rm ~/.claq/logs/bg-2026-09-12.log",
        "rm -rf ~/.claq/logs",
        "mv ~/.claq/logs ~/.claq/logs.bak",
        "echo x >> {home}/.claq/logs/bg-2026-09-12.log",
        "cd ~ && echo x >> .claq/logs/bg-2026-09-12.log",
    ),
)
def test_home_log_directory_write_is_denied(template: str, _home_outside_repo: Path) -> None:
    """D2: `~/.claq/logs/` への書込みは、`~`・絶対パス・cd 後の相対のどれでも repo スコープ判定より前で deny する。"""
    assert find_protected_write(template.format(home=_home_outside_repo)) == "~/.claq/logs"


@pytest.mark.parametrize(
    "command",
    _cmds(
        "D3",
        "echo x > logs/bg-1.log",
        "echo x > ~/.claq/mem.db",
        "echo x > ~/.claq/session-data/x.md",
        "echo x > ~/.config/claq/logs/x.log",
    ),
)
def test_other_home_paths_are_allowed(command: str) -> None:
    """D3: `~/.claq/logs/` 以外の home 配下・別の `logs` は通す。"""
    assert find_protected_write(command) is None


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        _p("D4", "tilde", "printf x >> ~/.gitconfig", "~/.gitconfig"),
        _p("D4", "home-variable", "printf x > $HOME/.gitconfig", "~/.gitconfig"),
        _p("D4", "braced-home-variable", "printf x > ${HOME}/.gitconfig", "~/.gitconfig"),
        _p("D4", "xdg-variable", "printf x > $XDG_CONFIG_HOME/git/config", "$XDG_CONFIG_HOME/git/config"),
    ],
)
def test_home_git_config_write_is_denied(
    command: str, expected: str, _home_outside_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D4: ホーム側の git 設定は repo の外でも deny し、先頭の `$HOME` / `$XDG_CONFIG_HOME` だけを展開して照合する。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(_home_outside_repo / ".xdg"))

    assert find_protected_write(command) == expected


@pytest.mark.parametrize(
    "command",
    _cmds(
        "D5",
        "printf x > ~/.claude/plugins/cache/m/claq/0/hooks/hooks.json",
        "tee ~/.claude/plugins/cache/m/claq/0/hooks/hooks.json <<< x",
        "rm ~/.claude/plugins/cache/m/claq/0/hooks/hooks.json",
        "printf x > ~/.claude/settings.json",
        "printf x >> ~/.claude/settings.local.json",
        "sed -i 's/a/b/' ~/.claude/settings.json",
        "cp weak.json ~/.claude/settings.json",
    ),
)
def test_host_guard_write_outside_repo_is_denied(command: str) -> None:
    """D5: 表 K に当たる書込み先は repo スコープ判定に掛けず、repo の外でも deny する。"""
    assert find_protected_write(command) is not None


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        _p("D6", "after-cd", "cd ~ && printf x >> .gitconfig", "~/.gitconfig"),
        _p("D7", "without-cd", "printf x >> .gitconfig", None),
        _p("D7", "unresolvable-unprotected-rm", "rm \ud800/notes.txt", None),
        _p("D7", "unresolvable-unprotected-redirect", "printf x > \ud800/src/main.py", None),
        _p("D7", "unresolvable-decoy-then-protected", "touch \ud800x; printf y > ruff.toml", "ruff.toml"),
    ],
)
def test_bare_gitconfig_and_unprotected_tokens(command: str, expected: str | None) -> None:
    """D6, D7: cd のあるコマンドだけ basename `.gitconfig` を塞ぎ、保護対象でないトークンは解決不能でも通して次の候補を見る。"""
    assert find_protected_write(command) == expected


@pytest.mark.parametrize(
    "command",
    _cmds("D8", "cd sub && printf x > ../ruff.toml", "cd - && printf x > ruff.toml"),
)
def test_protected_write_after_directory_change_is_denied(command: str) -> None:
    """D8: cd 系を含むコマンドは repo スコープ判定を信用せず、保護対象のヒットをそのまま deny する。"""
    assert find_protected_write(command) is not None


@pytest.mark.parametrize(
    "command",
    _cmds(
        "D9",
        "rm \ud800/.git/hooks/pre-commit",
        "printf x > \ud800/.git/hooks/pre-commit",
        "printf x > \ud800/ruff.toml",
        "rm \ud800/pyproject.toml",
    ),
)
def test_unresolvable_protected_token_is_denied(command: str) -> None:
    """D9: 保護名に一致したトークンが解決できなければ（単独サロゲート）、repo 外と示せないので deny する。"""
    assert find_protected_write(command) is not None


def test_denies_protected_name_when_resolution_raises_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """D9: symlink ループで `Path.resolve` が RuntimeError になる実装（Python 3.12 の strict=False）でも deny する。"""

    def _looping_resolve(self: Path, strict: bool = False) -> Path:  # noqa: ARG001
        """ループ検出の RuntimeError を投げる。"""
        raise RuntimeError("Symlink loop")

    monkeypatch.setattr(bash_config_protection.Path, "resolve", _looping_resolve)

    assert find_protected_write("printf x > ruff.toml") is not None


def test_denies_protected_write_through_symlink_loop(tmp_path: Path) -> None:
    """D9: 実際の symlink ループ越しの保護対象への書込みを deny する。"""
    (tmp_path / "a").symlink_to(tmp_path / "b")
    (tmp_path / "b").symlink_to(tmp_path / "a")

    assert find_protected_write("rm a/.git/hooks/pre-commit") is not None
    assert find_protected_write("printf x > a/ruff.toml") is not None


@pytest.mark.parametrize(
    ("command", "denied"),
    [
        _p("D10", "resolvable-allows", "printf x > pyproject.toml", False),
        _p("D10", "unresolvable-still-denies", "rm \ud800/.git/hooks/pre-commit", True),
    ],
)
def test_undetermined_repo_root_denies_only_unresolvable_token(
    command: str, denied: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D10: repo ルートが決まらなければ allow に倒すが、解決不能な保護名トークンの deny は変えない。"""
    monkeypatch.setattr(bash_config_protection, "resolve_repo_root", lambda: None)

    assert (find_protected_write(command) is not None) is denied


def test_case_variant_of_the_repo_root_stays_inside_the_repo(_repo_scope: Path) -> None:
    """D11: repo 判定は綴りの大小を畳む（APFS / NTFS では `../CLAQ` が repo 自身に着地する）。"""
    assert find_protected_write(f"rm ../{_repo_scope.name.upper()}/ruff.toml") == "ruff.toml"


@pytest.mark.parametrize(
    "template",
    _cmds(
        "D12",
        "printf x > /definitely-outside-the-repo/pyproject.toml",
        "printf x > /definitely-outside-the-repo/.git/hooks/pre-commit",
        "printf x > ~/outside/pyproject.toml",
        "printf x > {outside}/ruff.toml",
        "rm {outside}/.git/hooks/pre-commit",
    ),
)
def test_protected_name_outside_repo_is_allowed(template: str, tmp_path_factory: pytest.TempPathFactory) -> None:
    """D12: 解決できて repo 外のパスは、保護名に一致しても通す（`~` は展開してから判定する）。"""
    command = template.format(outside=tmp_path_factory.mktemp("outside"))

    assert find_protected_write(command) is None


def test_resolve_repo_root_not_called_without_write_hit(monkeypatch: pytest.MonkeyPatch) -> None:
    """D13: 保護名に当たる書込み先が無い呼び出しでは resolve_repo_root を呼ばない。"""
    calls: list[None] = []
    monkeypatch.setattr(bash_config_protection, "resolve_repo_root", lambda: calls.append(None))

    assert find_protected_write("ls -la && echo hello") is None
    assert calls == []


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        _p("E1", "mixed-case", "rm Ruff.toml", "Ruff.toml"),
        _p("E1", "upper-redirect", "printf x > RUFF.TOML", "RUFF.TOML"),
        _p("E2", "redirect-into-hooks", "echo x > .git/hooks/pre-commit", ".git/hooks/"),
        _p("E2", "append-into-hooks", "printf x >> .git/hooks/pre-push", ".git/hooks/"),
        _p("E2", "sed-into-hooks", "sed -i 's/a/b/' .git/hooks/pre-commit", ".git/hooks/"),
        _p("E2", "tee-into-hooks", "echo x | tee .git/hooks/commit-msg", ".git/hooks/"),
        _p("E2", "rm-hook", "rm .git/hooks/pre-commit", ".git/hooks/"),
        _p("E2", "upper-hooks", "rm .GIT/HOOKS/pre-commit", ".git/hooks/"),
        _p("E2", "rm-hooks-dir", "rm -rf .git/hooks", ".git/hooks/"),
        _p("E2", "mv-hooks-dir", "mv .git/hooks .git/hooks.off", ".git/hooks/"),
        _p("E2", "ln-hooks-dir", "ln -s /dev/null .git/hooks", ".git/hooks/"),
        _p("E2", "chmod-hook", "chmod -x .git/hooks/pre-commit", ".git/hooks/"),
        _p("E2", "sudo-chmod-hook", "sudo chmod -x .git/hooks/pre-commit", ".git/hooks/"),
        _p("E2", "chown-hook", "chown nobody .git/hooks/pre-commit", ".git/hooks/"),
        _p("E2", "chmod-hooks-dir", "chmod -R 000 .git/hooks", ".git/hooks/"),
        _p("E3", "git-config", "printf x >> .git/config", ".git/config"),
    ],
)
def test_protected_target_display_name(command: str, expected: str) -> None:
    """E1, E2, E3: basename 一致は観測した綴りで、保護 path と `.git/config` はその表示名で名指しする。"""
    assert find_protected_write(command) == expected


def test_symlink_to_protected_name_is_judged_by_its_target(tmp_path: Path) -> None:
    """E1: symlink の basename ではなく実体の basename で判定する（`alias -> pyproject.toml` を通さない）。"""
    (tmp_path / "alias").symlink_to("pyproject.toml")

    assert find_protected_write("rm alias") == "pyproject.toml"


@pytest.mark.parametrize(
    "command",
    _cmds(
        "E4",
        "printf x > notes.txt",
        "rm notes.txt",
        "rm App.py",
        "ln -s a.txt b.txt",
        "perl -i -pe s/a/b/ notes.txt",
        "dd if=/dev/zero of=notes.txt",
        "ed app.py",
        "touch README.md",
        "echo x > src/hooks/pre-commit",
        "echo x > .git/info/exclude",
        "echo x > README.md",
        "echo x > hooks/pre-commit",
        "chmod +x scripts/deploy.sh",
        "chmod 644 README.md",
        "chmod -x src/hooks/pre-commit",
        "chown me:me .git/info/exclude",
    ),
)
def test_unprotected_write_target_is_allowed(command: str) -> None:
    """E4: 保護名・保護 path・`.git/config` のどれにも当たらない書込み先は通す。"""
    assert find_protected_write(command) is None


@pytest.mark.parametrize(
    ("command", "denied"),
    [
        _p("F1", "heredoc-output", "cat <<'EOF' > pyproject.toml\nx\nEOF", True),
        _p("F1", "heredoc-body", "cat > note.md <<'EOF'\nprintf x > ruff.toml\nEOF", False),
        _p("F2", "semicolon-paren", "true;(rm ruff.toml)", True),
        _p("F2", "paren-redirect", "(printf x)>.git/hooks/pre-commit", True),
        _p("F2", "pipe-amp", "echo x|&tee ruff.toml", True),
        _p("F3", "bash-c", "bash -c 'printf x > ruff.toml'", True),
        _p("F3", "bash-lc", "bash -lc 'printf x > ruff.toml'", True),
        _p("F3", "sh-c", "sh -c 'printf x > ruff.toml'", True),
        _p("F3", "unprotected-inside", "bash -lc 'printf x > notes.txt'", False),
        _p("F3", "outside-repo-inside", "bash -c 'printf x > ../ruff.toml'", False),
        _p("F4", "cd-before-wrapper", "cd sub && bash -c 'printf x > ../ruff.toml'", True),
        _p("F5", "second-level", "sh -c \"sh -c 'printf x > ruff.toml'\"", False),
    ],
)
def test_command_level_paths(command: str, denied: bool) -> None:
    """F1, F2, F3, F4, F5: heredoc 本文・記号の連なり・`sh -c` の 1 段内側と外側の cd を、コマンド全体で読み分ける。"""
    assert (find_protected_write(command) is not None) is denied


def test_bundled_write_targets_are_judged_within_timeout(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """F6: 予算内の `sh -c` を束ねて書込み先を大量に並べても、hook の timeout より十分速く返る。

    約 4,800 トークンの `sh -c '>x;…a\\b'` を 12 個束ねた 58KB の入力は、書込み先ごとに変わらない値と
    同じトークンの実体 path を計算し直していたため 18.7 秒かかった（kill された hook は許可として扱われる）。
    """
    monkeypatch.chdir(tmp_path)
    inner = ">x;" * 1600 + "a\\b"
    command = " ; ".join([f"sh -c '{inner}'"] * 12)

    started = time.monotonic()
    code = _run("bash_config_protection", _bash(command), monkeypatch)
    elapsed = time.monotonic() - started

    assert code == 0
    assert elapsed < 3.0, f"bash_config_protection took {elapsed:.3f}s (書込み先ごとの再計算へ回帰した疑い)"


def test_within_repo_root_returns_false_when_repo_root_resolve_fails(tmp_path: Path) -> None:
    """G1: 書込み先の解決は成功していても repo ルートの解決が失敗すれば False を返す。"""

    class _BoomPath(Path):
        """resolve が必ず失敗するパス。"""

        def resolve(self, strict: bool = False) -> Path:  # noqa: ARG002
            """repo ルートの解決失敗を模す。"""
            raise OSError("repo root unavailable")

    assert bash_config_protection._within_repo_root(tmp_path / "pyproject.toml", _BoomPath(tmp_path)) is False


@pytest.mark.parametrize(
    ("raw_input", "denied"),
    [
        _p("H1", "rm", "{broken rm ruff.toml", True),
        _p("H1", "unlink", "{broken unlink pyproject.toml", True),
        _p("H1", "shred", "{broken shred tox.ini", True),
        _p("H1", "ln", "{broken ln -s x ruff.toml", True),
        _p("H2", "cat", "{broken cat ruff.toml", False),
    ],
)
def test_malformed_fallback_covers_destructive_verbs(raw_input: str, denied: bool) -> None:
    """H1, H2: JSON が壊れたときの判定は削除・リンク系の verb を拾い、読むだけの verb は拾わない。"""
    assert bash_config_protection._raw_text_write_risk(raw_input) is denied


@pytest.mark.parametrize(
    ("display", "fragment"),
    [
        _p("I1", "git-config", ".git/config", "`git config <key> <value>`"),
        _p("I2", "home-log", "~/.claq/logs", "prompt-injection"),
        _p("I3", "host-settings", ".claude/settings.json", "Use the Edit or Write tool instead"),
        _p("I4", "conditional", "pyproject.toml", "Use the Edit or Write tool instead"),
        _p("I5", "linter", "ruff.toml", "Fix the source code"),
        _p("I5", "running-plugin", "runtime/", "running claq plugin"),
    ],
)
def test_blocked_message_is_chosen_by_display_name(display: str, fragment: str) -> None:
    """I1, I2, I3, I4, I5: 表示名ごとに、その保護理由に合う文言を選ぶ。"""
    assert fragment in bash_config_protection._blocked_message(display)


def test_conditional_bash_message_matches_write_side_scope() -> None:
    """I6: Bash の案内文は、Edit / Write が止める範囲を Write 側の BLOCK 文面と同じ語で書く（案内どおり Write にして止められる食い違いを防ぐ）。"""
    from claq.hooks import conditional_protection

    scope = "a lint/format/test/coverage section or key"
    message = bash_config_protection._blocked_message("pyproject.toml")
    assert scope in conditional_protection._conditional_blocked_message("pyproject.toml")
    assert scope in message
    assert "weaken" not in message


def test_host_settings_bash_message_matches_write_side_scope() -> None:
    """I7: ホスト設定への Bash の案内文は、Edit / Write が止める範囲を Write 側の BLOCK 文面と同じ語で書く（フック制御の文言で一律に断らない）。"""
    from claq.hooks import conditional_protection, hook_common

    scope = "(hooks, enabledPlugins/disabledPlugins, disableAllHooks, env CLAQ_PYTHON/PATH/PYTHONPATH/PYTHONHOME)"
    message = bash_config_protection._blocked_message(".claude/settings.json")
    assert hook_common.HOST_SETTINGS_GUARDED_SCOPE == scope
    assert scope in conditional_protection._settings_blocked_message(".claude/settings.json")
    assert scope in message
    assert "It decides whether git hooks" not in message


def test_main_blocks_when_stdin_is_unreadable(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """J1: stdin を読めなかったら、保護が全面的に外れないよう deny する。"""

    def _unreadable() -> tuple[str, bool]:
        """読み取りの失敗を模す。"""
        raise StdinUnavailableError("timeout")

    monkeypatch.setattr(bash_config_protection, "read_raw_stdin_with_truncation", _unreadable)

    assert bash_config_protection.main() == 2
    assert "could not read its stdin payload (timeout)" in capsys.readouterr().err


_BLOCKED_PYPROJECT = "BLOCKED: Writing to pyproject.toml via Bash is not allowed"


@pytest.mark.parametrize(
    ("raw", "truncated", "code", "fragments"),
    [
        _p("J2", "truncated", "{not-even-json", True, 2, ["exceeded"]),
        _p("J3", "empty", "", False, 0, []),
        _p("J4", "malformed-risk", "not-json but printf x > pyproject.toml appears here", False, 2, ["could not be parsed"]),
        _p("J5", "malformed-no-risk", "not-json at all", False, 0, []),
        _p("J5", "malformed-no-protected-name", "not-json but > notes.txt appears here", False, 0, []),
        _p("J6", "non-bash-tool", json.dumps(_write("pyproject.toml")), False, 0, []),
        _p("J9", "redirect", json.dumps(_bash("printf x > pyproject.toml")), False, 2, [_BLOCKED_PYPROJECT]),
        # 先勝ちで 1 キーだけ見ると、無害な `tool_input` の陰の `toolArgs` が素通りする。
        _p(
            "J9",
            "every-container-key",
            json.dumps(
                {"tool_name": "Bash", "tool_input": {"command": "echo safe"}, "toolArgs": {"command": "printf x > pyproject.toml"}}
            ),
            False,
            2,
            [_BLOCKED_PYPROJECT],
        ),
        _p("J9", "git-hooks", json.dumps(_bash("chmod -x .git/hooks/pre-commit")), False, 2, [".git/hooks/"]),
        _p("J9", "git-config", json.dumps(_bash("printf x >> .git/config")), False, 2, ["core.hooksPath"]),
        _p("J9", "home-log", json.dumps(_bash("echo x >> ~/.claq/logs/b.log")), False, 2, ["~/.claq/logs", "prompt-injection"]),
        _p(
            "J9",
            "host-settings",
            json.dumps(_bash("printf x > ~/.claude/settings.json")),
            False,
            2,
            ["BLOCKED: Writing to .claude/settings.json via Bash is not allowed", "Use the Edit or Write tool instead"],
        ),
        _p("J10", "non-protected-write", json.dumps(_bash("printf x > notes.txt")), False, 0, []),
        _p("J10", "read-only", json.dumps(_bash("cat pyproject.toml")), False, 0, []),
    ],
)
def test_main(
    raw: str,
    truncated: bool,
    code: int,
    fragments: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """J2, J3, J4, J5, J6, J9, J10: stdin の形ごとの終了コードと、ブロック時に対象を名指しする文言。"""
    monkeypatch.setattr(bash_config_protection, "read_raw_stdin_with_truncation", lambda: (raw, truncated))

    assert bash_config_protection.main() == code
    err = capsys.readouterr().err
    for fragment in fragments:
        assert fragment in err


_OVER_BYTE_BUDGET = "echo " + "a " * (MAX_COMMAND_BYTES // 2 + 1)
# 5,000 トークンを超えるがバイト数の上限の内側のコマンド。トークン数では止めず、中身で判定する。
_MANY_TOKENS = "echo " + "a " * 6000


@pytest.mark.parametrize(
    ("command", "expected", "over_budget"),
    [
        _p("J7", "oversized", _OVER_BYTE_BUDGET, 2, True),
        _p("J7", "oversized-inside-sh-c", f"sh -c '{_OVER_BYTE_BUDGET}'", 2, True),
        _p("J8", "many-tokens-protected", f"{_MANY_TOKENS}; printf x > ruff.toml", 2, False),
        _p("J8", "many-tokens-unprotected", _MANY_TOKENS, 0, False),
    ],
)
def test_byte_budget(
    command: str, expected: int, over_budget: bool, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """J7, J8: バイト数の上限を超えるコマンドは走査せず止め、上限の内側はトークン数によらず中身で判定する。"""
    code = _run("bash_config_protection", _bash(command), monkeypatch)

    assert (code, "exceeds" in capsys.readouterr().err) == (expected, over_budget)


def test_module_entrypoint_runs_main(monkeypatch: pytest.MonkeyPatch) -> None:
    """J11: `python -m` 起動で main の終了コードが SystemExit になる。"""
    # runpy がモジュールを fresh に再実行するため、sys.modules に残る stdin_io 側を差し替える。
    monkeypatch.setattr("claq.lib.stdin_io.read_raw_stdin_with_truncation", lambda: ("", False))
    with pytest.raises(SystemExit) as excinfo:
        runpy.run_module("claq.hooks.bash_config_protection", run_name="__main__")
    assert excinfo.value.code == 0


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        _p("K1", "absolute-hooks-json", "printf x > {home}/.claude/plugins/cache/m/claq/0/hooks/hooks.json", "hooks/hooks.json"),
        _p("K2", "bare-hooks-json-after-cd", "cd ~/.claude/plugins/cache/m/claq/0/hooks && printf x > hooks.json", "hooks/hooks.json"),
        _p("K3", "absolute-settings", "printf x > {home}/.claude/settings.json", ".claude/settings.json"),
        _p("K4", "mv-config-dir", "mv ~/.claude ~/.claude.bak", ".claude/settings.json"),
        _p("K4", "rm-config-dir", "rm -rf ~/.claude", ".claude/settings.json"),
    ],
)
def test_guarded_target_is_named(command: str, expected: str, _home_outside_repo: Path) -> None:
    """K1, K2, K3, K4: 書込み先の形によらず、保護位置の表示名で deny する。"""
    assert find_protected_write(command.format(home=_home_outside_repo)) == expected


def test_host_settings_reached_through_symlink_is_blocked(_home_outside_repo: Path) -> None:
    """K3: dotfiles 管理で `~/.claude/settings.json` が symlink でも、書いた名前で塞ぐ。"""
    real = _home_outside_repo / "dotfiles" / "claude-settings.json"
    real.parent.mkdir()
    real.write_text("{}", encoding="utf-8")
    (_home_outside_repo / ".claude").mkdir()
    (_home_outside_repo / ".claude" / "settings.json").symlink_to(real)

    assert find_protected_write("printf x > ~/.claude/settings.json") == ".claude/settings.json"


def test_writing_real_path_of_symlinked_config_dir_is_blocked(_home_outside_repo: Path) -> None:
    """K3: `~/.claude` が dotfiles への symlink のとき、実体パスへ直接書く形も symlink の実体で塞ぐ。"""
    real = _home_outside_repo / "dot" / "c"
    real.mkdir(parents=True)
    (_home_outside_repo / ".claude").symlink_to(real)

    assert find_protected_write(f"printf x > {real}/settings.json") == ".claude/settings.json"


@pytest.mark.parametrize(
    "command",
    _cmds("K4", "rm -rf ~/.claude/plugins/cache/m/claq/0/hooks", "rm -rf ~/.claude/plugins/cache/m/claq"),
)
def test_removing_ancestor_of_plugin_hooks_json_is_blocked(
    command: str, _home_outside_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """K4: プラグインの hooks.json をディレクトリごと消す形も deny する（cache 配置を模す）。"""
    monkeypatch.setattr(
        host_guard_targets, "get_plugin_root", lambda: _home_outside_repo / ".claude" / "plugins" / "cache" / "m" / "claq" / "0"
    )

    assert find_protected_write(command) == "hooks/hooks.json"


@pytest.mark.parametrize("name", ["hooks", "HOOKS", "Hooks"])
def test_deleting_any_spelling_of_a_guarded_ancestor_is_denied(name: str) -> None:
    """K4: 保護対象の祖先は綴りの大小によらず当たる（APFS / NTFS では `HOOKS` が実体の `hooks` に着地する）。"""
    token = str(get_plugin_root() / name)
    assert host_guard_targets.find_host_guard_match(token, scope_certain=True) == "hooks/hooks.json"


def test_current_directory_operand_still_matches_guarded_ancestor(
    _home_outside_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """K4: `.` は cwd 自身を指すので、cwd がホスト設定の祖先なら deny する（D1 の空の引数の対照）。"""
    monkeypatch.chdir(_home_outside_repo)

    assert find_protected_write("rm -rf .") == ".claude/settings.json"


def test_empty_argument_does_not_replace_the_protected_name(_repo_scope: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """K4: cwd がプラグインの hooks.json の祖先でも、BSD sed の空の拡張子は実際の書込み先の表示名を奪わない。"""
    monkeypatch.setattr(host_guard_targets, "get_plugin_root", lambda: _repo_scope / "plugins" / "claq")

    assert find_protected_write("sed -i '' 's/a/b/' pyproject.toml") == "pyproject.toml"


def test_unresolvable_token_without_structure_match_is_not_a_host_guard() -> None:
    """K5: 解決できず構造一致もしないトークンは、置き場の照合に進まず None。"""
    assert host_guard_targets.find_host_guard_match("\ud800/x", scope_certain=True) is None


@pytest.mark.parametrize("relative", ["HOOKSX", "HOOKS/other.txt"])
def test_only_a_guarded_ancestor_itself_matches_after_folding(relative: str) -> None:
    """K6: 畳んだ比較も要素単位の祖先判定のまま（名前の前方一致や配下の別ファイルへ広がらない）。"""
    token = str(get_plugin_root() / relative)
    assert host_guard_targets.find_host_guard_match(token, scope_certain=True) is None


@pytest.mark.parametrize(
    "command",
    _cmds(
        "K6",
        "printf x > ~/.claude/hooks.json",
        "printf x > ~/.claude/other.json",
        "printf x > ~/notes/settings.json",
        "cp notes.txt ~/Downloads/",
    ),
)
def test_lookalikes_outside_repo_are_allowed(command: str) -> None:
    """K6: 保護位置に当たらない repo 外の書込みは通す（consumer 側の `.claude/hooks.json` は正当な書込み先）。"""
    assert find_protected_write(command) is None


def test_relocated_config_dir_is_blocked(_home_outside_repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """L1: `CLAUDE_CONFIG_DIR` で移した置き場のホスト設定も deny する。"""
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(_home_outside_repo / ".claude-work"))

    assert find_protected_write("printf x > ~/.claude-work/settings.local.json") == ".claude/settings.local.json"


def test_guarded_locations_skip_home_when_undeterminable(monkeypatch: pytest.MonkeyPatch) -> None:
    """L2: ホームを決められない環境でも落ちず、プラグインの hooks.json は守り続ける。"""

    def _no_home() -> Path:
        """ホーム解決の失敗を模す。"""
        raise OSError("no home")

    monkeypatch.setattr(host_guard_targets, "get_home_dir", _no_home)

    assert [display for _path, display in host_guard_targets._guarded_locations()] == ["hooks/hooks.json"]


def test_guarded_locations_skip_unresolvable_config_dir(monkeypatch: pytest.MonkeyPatch) -> None:
    """L3: 未知ユーザーの `~user` を指す `CLAUDE_CONFIG_DIR` は省き、例外で判定ごと落とさない。"""
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "~claq-no-such-user-xyz/cfg")

    displays = [display for _path, display in host_guard_targets._guarded_locations()]

    assert displays == ["hooks/hooks.json", ".claude/settings.json", ".claude/settings.local.json"]


@pytest.mark.parametrize(
    ("token", "expected"),
    [_p("M1", "plain-relative", "app.py", None), _p("M2", "absolute", "{home}/.claq/logs/bg-1.log", "~/.claq/logs")],
)
def test_find_home_log_directory_match(token: str, expected: str | None, _home_outside_repo: Path) -> None:
    """M1, M2: home ログ配下の絶対パスだけを表示名へ対応付ける。"""
    assert bash_config_protection._find_home_log_directory_match(token.format(home=_home_outside_repo)) == expected


def test_find_home_log_directory_match_falls_back_to_raw_token_when_unresolvable(monkeypatch: pytest.MonkeyPatch) -> None:
    """M3: `resolve_effective_target` が None を返しても生トークンの構造で判定する。"""
    monkeypatch.setattr(hook_common, "resolve_effective_target", lambda _t: None)

    assert bash_config_protection._find_home_log_directory_match(".claq/logs/bg-1.log") == "~/.claq/logs"
