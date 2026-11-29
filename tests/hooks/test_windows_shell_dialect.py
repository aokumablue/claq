# デシジョンテーブル
#
# A. 軸: Windows 読み × bash_config_protection.find_protected_write
# | ID | コマンドの形                                          | 期待値     | 備考                                          |
# |----|-------------------------------------------------------|------------|-----------------------------------------------|
# | A1 | `\` 区切りのパス（POSIX 読みでは潰れる）              | 保護名     | ADR: 2 方言で読み、どちらかが当たれば deny    |
# | A2 | `\` + 空白（エスケープを持たないシェルでは 2 引数）   | 保護名     | POSIX では誤検出だが検出側へ倒す              |
# | A3 | `\` + パス構成文字の POSIX エスケープ                 | 保護名     | 受容済みの誤検出（characterization）          |
# | A4 | PowerShell の長形式の書込み cmdlet（大小無視）        | 保護名     |                                               |
# | A5 | PowerShell の読み取り cmdlet                          | None       | 過剰検出の歯止め                              |
# | A6 | `.exe` 付き・cmd 組み込み・PowerShell の既定エイリアス | 保護名     |                                               |
#
# B. 軸: Windows 読みで意味が変わらない POSIX エスケープ × 2 フック
# | ID | コマンドの形                               | 期待値                    | 備考                                     |
# |----|--------------------------------------------|---------------------------|------------------------------------------|
# | B1 | sed スクリプト内の `\.` `\/`               | 両フックとも検出しない    | `\/` は変換しない                        |
# | B2 | クォート内のエスケープ空白                 | 両フックとも検出しない    | 1 トークンのまま                         |
# | B3 | 引用内の `\"` `\|`                         | 両フックとも検出しない    | 引用が早く閉じて `>` がリダイレクトに化けない |
#
# C. 軸: Windows 読み × block_no_verify.has_bypass_flag
# | ID | コマンドの形                                  | 期待値 | 備考                                  |
# |----|-----------------------------------------------|--------|---------------------------------------|
# | C1 | `\` 区切りの絶対パスの `git.exe`              | True   | POSIX 読みでは `C:Gitbingit.exe`      |
# | C2 | `\` + 空白の後の `--no-verify`                | True   | 独立引数として git に渡る             |
# | C3 | クォート内の `--no-verify`                    | False  | どちらの方言でも 1 引数               |
#
# D. 関数: claq.hooks.bash_config_protection._raw_text_write_risk（大小無視）
# | ID | 生テキスト                         | 期待値 | 備考                                     |
# |----|------------------------------------|--------|------------------------------------------|
# | D1 | 長形式の書込み cmdlet + 保護名     | True   | JSON が壊れたときだけ通る非対称を作らない |
# | D2 | 読み取り cmdlet + 保護名           | False  |                                          |
# | D3 | 書込み verb + 大文字の保護名       | True   | macOS / Windows は大小同一視             |
# | D4 | 読み取り verb + 大文字の保護名     | False  |                                          |
#
# E. 軸: 実行位置のコマンド名比較の大小無視（bash_config_protection）
# | ID | 比較                                   | 期待値           | 備考                                      |
# |----|----------------------------------------|------------------|-------------------------------------------|
# | E1 | `cd` 判定と wrapper 読み飛ばしの大文字 | 小文字と同じ結果 | `CD ..; rm ruff.toml` を誤通過させない    |
#
# F. 関数: claq.hooks.pre_bash_commit_quality._detect_git_commit（2 方言）
# | ID | コマンド                        | 期待値           | 備考                                         |
# |----|---------------------------------|------------------|----------------------------------------------|
# | F1 | `\` 区切りの絶対パスの git commit | commit の引数  | block_no_verify だけ検出する非対称を作らない |
# | F2 | POSIX の git commit             | commit の引数    |                                              |
# | F3 | commit でない                   | None             |                                              |

"""Windows のシェル方言（PowerShell / cmd）で書かれたコマンドの検出テスト。

Windows ホストのシェルツールは PowerShell であり、次の 2 点で POSIX 前提の
解析からずれる:

1. `\\` はエスケープ記号ではなくパス区切り。`shlex(posix=True)` は
   `rm .\\.eslintrc` を `['rm', '..eslintrc']` に潰し、保護対象 basename も
   git 起動トークンも見失う。
2. `rm`/`cp`/`mv` は PowerShell の別名として同じ cmdlet に解決されるので既に
   効くが、長形式（`Remove-Item` / `Set-Content` / `Out-File` 等）は語彙に
   無かった。

いずれも「Windows では保護 hook が素通りする」という同じ帰結になるため、
1 ファイルで並べて固定する。`docs/adr/shell-analysis-boundary.md` を参照。
"""

from __future__ import annotations

from typing import Any

import pytest

from claq.hooks import bash_config_protection, pre_bash_commit_quality
from claq.hooks.bash_config_protection import _raw_text_write_risk, find_protected_write
from claq.hooks.block_no_verify import has_bypass_flag

from ._support import _repo_scope as _repo_scope


def _p(row: str, label: str, *values: Any) -> Any:
    """表の行 ID とラベルを id に持つ parametrize の 1 ケースを作る。"""
    return pytest.param(*values, id=f"{row}-{label}")


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        _p("A1", "dot-backslash", r"rm .\.eslintrc", ".eslintrc"),
        _p("A1", "drive-path", r"rm C:\repo\.eslintrc", ".eslintrc"),
        _p("A1", "cmdlet-dot-backslash", r"Remove-Item .\.eslintrc", ".eslintrc"),
        _p("A2", "rm-escaped-space", r"rm my\ ruff.toml", "ruff.toml"),
        _p("A2", "cp-escaped-space", r"cp src.toml my\ ruff.toml", "ruff.toml"),
        # 赤くなったら変換規則の変更が誤検出の範囲に及んでいる。
        _p("A3", "posix-escaped-dot", r"rm a\.eslintrc", ".eslintrc"),
        _p("A4", "Remove-Item", "Remove-Item ruff.toml", "ruff.toml"),
        _p("A4", "Clear-Content", "Clear-Content ruff.toml", "ruff.toml"),
        _p("A4", "Set-Content", "Set-Content ruff.toml -Value x", "ruff.toml"),
        _p("A4", "Add-Content", "Add-Content ruff.toml -Value x", "ruff.toml"),
        _p("A4", "Out-File", "Out-File -FilePath ruff.toml", "ruff.toml"),
        _p("A4", "New-Item", "New-Item ruff.toml", "ruff.toml"),
        _p("A4", "Copy-Item", "Copy-Item other.toml ruff.toml", "ruff.toml"),
        _p("A4", "Move-Item", "Move-Item ruff.toml other.toml", "ruff.toml"),
        _p("A4", "upper-cmdlet", "REMOVE-ITEM ruff.toml", "ruff.toml"),
        _p("A5", "Get-Content", "Get-Content ruff.toml", None),
        _p("A6", "rm.exe", "rm.exe ruff.toml", "ruff.toml"),
        _p("A6", "del", "del ruff.toml", "ruff.toml"),
        _p("A6", "erase", "erase ruff.toml", "ruff.toml"),
        _p("A6", "ri", "ri ruff.toml", "ruff.toml"),
        _p("A6", "clc", "clc ruff.toml", "ruff.toml"),
        _p("A6", "copy", "copy other.toml ruff.toml", "ruff.toml"),
        _p("A6", "move", "move other.toml ruff.toml", "ruff.toml"),
        _p("A6", "sc", "sc ruff.toml -Value x", "ruff.toml"),
        _p("A6", "ni", "ni ruff.toml", "ruff.toml"),
    ],
)
def test_windows_write_is_detected(command: str, expected: str | None) -> None:
    """A1, A2, A3, A4, A5, A6: Windows のパス区切り・cmdlet・実行名でも保護対象への書込みを名指しし、読み取りは通す。"""
    assert find_protected_write(command) == expected


@pytest.mark.parametrize(
    "command",
    [
        _p("B1", "sed-script", r"sed -i 's/\.git\/hooks\/pre-commit//' notes.md"),
        _p("B2", "quoted-escaped-space", 'rm "my\\\\ ruff.toml"'),
        _p("B3", "grep-alternation", r'grep -n "<title>\|<h1\|role=\"img\"\|class=\"card" index.html | head -80'),
        _p("B3", "grep-quoted-redirect", r'grep "t>\|c=\"d" index.html'),
    ],
)
def test_posix_escapes_do_not_become_false_positives(command: str) -> None:
    """B1, B2, B3: Windows 読みで意味が変わらない POSIX エスケープは、どちらのフックでも deny を生まない。

    verb は書込み語彙に入っているものを使う（語彙外の verb だと方言ロジックによらず None になり空回りする）。
    """
    assert find_protected_write(command) is None
    assert has_bypass_flag(command) is False


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        _p("C1", "windows-absolute-git", r"C:\Git\bin\git.exe commit --no-verify -m x", True),
        _p("C2", "escaped-space-flag", r"git commit -m fix\ --no-verify", True),
        _p("C3", "quoted-flag", "git commit -m 'fix --no-verify'", False),
    ],
)
def test_bypass_flag_in_windows_reading(command: str, expected: bool) -> None:
    """C1, C2, C3: Windows 読みで git 起動・独立引数になるバイパスフラグを検出し、クォート内は通す。"""
    assert has_bypass_flag(command) is expected


@pytest.mark.parametrize(
    ("raw_input", "expected"),
    [
        _p("D1", "Remove-Item", "{broken Remove-Item ruff.toml", True),
        _p("D2", "Get-Content", "{broken Get-Content ruff.toml", False),
        _p("D3", "rm-upper-name", "{broken rm RUFF.TOML", True),
        _p("D4", "cat-upper-name", "{broken cat RUFF.TOML", False),
    ],
)
def test_malformed_input_fallback_matches_case_insensitively(raw_input: str, expected: bool) -> None:
    """D1, D2, D3, D4: JSON が壊れている縮退経路でも長形式 cmdlet と大文字の保護名を大小無視で拾う。"""
    assert _raw_text_write_risk(raw_input) is expected


def test_command_name_comparisons_are_case_insensitive() -> None:
    """E1: 実行位置のコマンド名比較（`cd` 判定・wrapper 読み飛ばし）は大小を見ない。"""
    assert bash_config_protection._changes_working_directory(["CD", ".."]) is True
    assert bash_config_protection._command_index(["SUDO", "rm", "x"]) == 1


@pytest.mark.parametrize(
    ("command", "expected_args"),
    [
        _p("F1", "windows-absolute-git", r"C:\Git\bin\git.exe commit -m x", ["-m", "x"]),
        _p("F2", "posix-git", "git commit -m x", ["-m", "x"]),
        _p("F3", "non-commit", "ls -la", None),
    ],
)
def test_commit_quality_detects_commit_in_both_dialects(command: str, expected_args: list[str] | None) -> None:
    """F1, F2, F3: `pre_bash_commit_quality` も 2 方言で commit を探す。"""
    detected = pre_bash_commit_quality._detect_git_commit(command)

    assert (None if detected is None else detected[1]) == expected_args
