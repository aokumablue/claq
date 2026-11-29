# デシジョンテーブル
#
# A. 軸: 語彙集合の台帳（層2）
# | ID | 検査                                                       | 期待                                   | 備考                                       |
# |----|------------------------------------------------------------|----------------------------------------|--------------------------------------------|
# | A1 | `claq.hooks` 配下が定義した全語彙集合                      | 期待値表と免除表の見出しに完全一致     | 表の行を消す・足し忘れるのを検出する       |
# | A2 | 完全一致を免除した語彙                                     | 実装に今も存在する                     | 免除は消えた集合を隠す場所ではない         |
# | A3 | 期待値表の各語彙                                           | 内容が完全一致                         | 集合リテラルはカバレッジで守れない         |
# | A4 | `WINDOWS_WRITE_COMMAND_ALIASES`（dict）                    | 内容が完全一致                         | dict は台帳の自動棚卸しに載らない          |
# | A5 | 期待値表の全語彙                                           | 層1 の担い手か不在理由を宣言している   |                                            |
#
# B. 軸: 語彙の全要素の実測（層1。入力は必ず期待値表から取る）
# | ID  | 語彙の種類                                         | 期待                                             | 備考                                        |
# |-----|----------------------------------------------------|--------------------------------------------------|---------------------------------------------|
# | B1  | 判定を変える語彙（書込み verb・wrapper・区切り等） | 要素で deny、判定軸だけを外すと allow            | 「全部 deny」実装を落とす                   |
# | B2  | 解析語彙（値を取る・取らないオプション等）         | 通常操作が allow、対照コマンドは deny            | 要素を消すと未知扱いで deny へ倒れる        |
# | B3  | Write 経路の語彙                                   | 要素で deny、対照は allow                        |                                             |
# | B4  | `WRITE_REDIRECT_OPERATORS` × bash_config_protection | リダイレクト先を返す                            | `2>` 等は exit code では区別できず単体で測る |
# | B5  | `WRITE_REDIRECT_OPERATORS` × commit_risk           | mutation 判定が立つ（演算子なしは立たない）      |                                             |
# | B6  | `_HEREDOC_CONTINUATION_SUFFIXES`                   | 本文を剥がさない（無ければ剥がす）               | ADR heredoc の除去しない条件 2              |
# | B7  | `_SUBJECT_TERMINATORS`                             | 末尾句点として咎める                             |                                             |
# | B8  | `_LINTABLE_SUFFIXES`                               | lint 対象（`.txt` は対象外）                     |                                             |
# | B9  | `_JAVASCRIPT_SUFFIXES`                             | デバッガ文を検出（Python は検出しない）          |                                             |
# | B10 | `_JS_COMMENT_LINE_PREFIXES`                        | コメント行ではデバッガ文を検出しない             |                                             |
# | B11 | `_SECRET_SCAN_EXCLUDED_FILENAMES`                  | secret 走査から外れる                            |                                             |
# | B12 | `_MINIFIED_SUFFIXES`                               | secret 走査から外れる                            |                                             |
# | B13 | 値を取る git の短形式                              | 後ろの文字をフラグと読まない                     |                                             |
# | B14 | `WINDOWS_WRITE_COMMAND_ALIASES` の全別名           | bash_config_protection と commit_risk の両方で書込み | 片方だけ知っていると素通りする          |
#
# C. 関数: claq.hooks.block_no_verify の env 注入判定（main 経由）
# | ID | 前置の代入                                                  | 期待 exit | 備考                                            |
# |----|-------------------------------------------------------------|-----------|-------------------------------------------------|
# | C1 | 危険な変数名（wrapper・オプションが前に何個あっても）       | 2         | ADR: 前置トークンをすべて走査する               |
# | C2 | 危険な変数名 + git 以外のコマンドの引数に `git`             | 2         | 受容済みの誤検出                                |
# | C3 | 危険でない変数名・代入でないオプション（`--author=`）       | 0         |                                                 |

"""保護フックの語彙集合の固定と、個別の迂回回帰。

保護フックの語彙集合（`config_protection` / `conditional_protection` / `bash_config_protection` /
`block_no_verify` / `commit_risk` / `shell_tokens` / `commit_quality_scanner` ほか）を層2（完全一致）と層1（全要素を
フックへ流して判定を実測）で固定し、`claq.hooks` 配下の語彙集合の台帳が漏れなく宣言されていることを
検査する。期待値表（`_EXPECTED_VOCABULARIES` と `_EXTERNALLY_PINNED_VOCABULARIES`）は
`_support.py` に置き、保護ファイル名の全数検査（`test_protection_bypass_regressions.py`）と共有する。
末尾は env 注入の迂回回帰。
"""

from __future__ import annotations

import ast
import importlib
import pkgutil
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

import claq.hooks
from claq.hooks import (
    bash_config_protection,
    commit_message,
    commit_quality_scanner,
    commit_risk,
    heredoc,
    hook_common,
)

from ._support import (
    _EXPECTED_VOCABULARIES,
    _EXTERNALLY_PINNED_VOCABULARIES,
    _NO_VERIFY,
    _bash,
    _run,
    _write,
    _write_content,
)
from ._support import _repo_scope as _repo_scope

# --------------------------------------------------------------------------
# 全語彙集合の固定
#
# `test_protection_bypass_regressions.py` の全数検査は保護**ファイル名**の集合だけを固定する。
# 同じ盲点は保護フックの他の語彙集合すべてに残っている: 集合リテラルは複数行にまたがっても 1 statement なので、
# 要素を 1 個消しても実行行は変わらず `fail_under=100` では原理的に検出できない。
# 代表値をフックへ流す検査（`test_protection_bypass_regressions._VERDICT_CASES`）はサンプルしか見ないため、消えた
# 要素がサンプル外なら緑のまま通る。
#
# 検査は保護ファイル名の全数検査と同じ 2 層で行う。
#
#   層2（固定）: チェックイン済みの期待値に対する**完全一致**。語彙の増減を
#       人間の意識的な変更に限定する関門。これが本項目の非交渉部分。
#   層1（列挙）: 期待値の**全要素**をフックへ流し、要素ごとに判定が変わることを
#       実測する。「集合には載っているが実際には効いていない」要素を検出する。
#
# 層1 の入力は必ず期待値（`_EXPECTED_VOCABULARIES`）側から取る。実装の集合を
# parametrize の入力にすると、要素を消したときにテストケースも一緒に消えて
# スイートが緑のまま通る。
#
# さらに「期待値表そのものから行を消す」という 1 段上の盲点を
# `test_vocabulary_inventory_is_complete` が塞ぐ。`claq.hooks` 配下の全モジュールを
# 走査して、モジュール自身が定義した文字列コレクション定数を機械的に数え上げ、
# 期待値表の見出し集合と完全一致することを要求する。新しい語彙集合を実装へ足して
# 表へ足し忘れた場合も、表から行を消した場合も、ここで落ちる。
# --------------------------------------------------------------------------

def _is_vocabulary(value: Any) -> bool:
    """値が「文字列の語彙集合」かを判定する。

    要素がすべて文字列の集合／タプル（``PROTECTED_FILES`` 等）と、要素が
    すべて文字列タプルの集合／タプル（``_PROTECTED_PATH_SEGMENTS`` 等）を
    語彙として扱う。空の集合は語彙とみなさない（判定材料が無いため）。
    """
    if not isinstance(value, (frozenset, set, tuple)) or not value:
        return False
    if all(isinstance(element, str) for element in value):
        return True
    return all(isinstance(element, tuple) and all(isinstance(part, str) for part in element) for element in value)


def _declared_vocabularies(module: ModuleType) -> dict[str, Any]:
    """モジュール**自身が定義した**語彙集合を返す。

    `vars(module)` だけを見ると import した名前（`bash_config_protection` へ
    import された `PROTECTED_FILES` 等）まで数え上げ、同じ集合が定義元と
    参照側の両方で期待値を要求されてしまう。ソースを AST で読み、モジュール
    トップレベルの代入文で束縛された名前だけに絞り、``{定数名: 値}`` を返す。
    """
    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    declared: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Assign):
            declared |= {target.id for target in node.targets if isinstance(target, ast.Name)}
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            declared.add(node.target.id)
    return {name: getattr(module, name) for name in sorted(declared) if _is_vocabulary(getattr(module, name, None))}


def _hook_modules() -> dict[str, ModuleType]:
    """`claq.hooks` 配下の全モジュールを import して返す。

    モジュール名を表へ書き写さず実際のパッケージから数え上げるため、新しい
    フックモジュールを足しても語彙の数え上げから漏れない。
    """
    return {
        info.name: importlib.import_module(f"claq.hooks.{info.name}")
        for info in pkgutil.iter_modules(claq.hooks.__path__)
    }


def test_vocabulary_inventory_is_complete() -> None:
    """A1: `claq.hooks` 配下の語彙集合が 1 つ残らず期待値表に載っていること（層2 の関門）。

    層2 の完全一致検査は「表に載っている集合」しか守れない。表から行を消せば、
    その集合は無検査に戻る（層1 にある罠と同じものが 1 段上で
    再現する）。実装側を機械的に数え上げて見出し集合と突き合わせることで、
    表の行を消す・新しい語彙を足して表へ書き忘れる、のどちらも赤くする。
    """
    actual = {
        f"{module_name}.{name}"
        for module_name, module in _hook_modules().items()
        for name in _declared_vocabularies(module)
    }
    assert actual == set(_EXPECTED_VOCABULARIES) | set(_EXTERNALLY_PINNED_VOCABULARIES)


@pytest.mark.parametrize("qualified", sorted(_EXTERNALLY_PINNED_VOCABULARIES))
def test_externally_pinned_vocabulary_still_exists(qualified: str) -> None:
    """A2: 完全一致検査を免除した語彙が、実装側に今も存在すること。

    免除の一覧は「表に載せない理由」を書く場所であって、消えた集合を隠す場所では
    ない。名前ごと消えたら免除の前提（外部の突き合わせ先がある）も消えている。
    """
    module_name, _, name = qualified.partition(".")
    assert _is_vocabulary(getattr(_hook_modules()[module_name], name))


@pytest.mark.parametrize("qualified", sorted(_EXPECTED_VOCABULARIES))
def test_vocabulary_is_exactly_as_declared(qualified: str) -> None:
    """A3: 語彙集合の内容が完全一致で固定されていること（層2）。

    集合リテラルは複数行でも 1 statement なので、要素を消しても実行行は変わらず
    `fail_under=100` では検出できない。語彙の増減をここでレビュー対象へ上げる。
    """
    module_name, _, name = qualified.partition(".")
    assert getattr(_hook_modules()[module_name], name) == _EXPECTED_VOCABULARIES[qualified]


# `hook_common.WINDOWS_WRITE_COMMAND_ALIASES` の期待内容（dict は語彙の自動棚卸しに載らないため個別に固定する）。
_EXPECTED_WINDOWS_WRITE_COMMAND_ALIASES = {
    **dict.fromkeys(("copy-item", "copy", "cpi"), "cp"),
    **dict.fromkeys(("move-item", "move", "mi", "rename-item", "rename", "ren", "rni"), "mv"),
    **dict.fromkeys(("remove-item", "del", "erase", "rd", "rmdir", "ri"), "rm"),
    **dict.fromkeys(("clear-content", "clc"), "truncate"),
    **dict.fromkeys(("tee-object", "set-content", "add-content", "out-file", "sc", "ac", "new-item", "ni"), "tee"),
}


def test_windows_write_command_aliases_are_exactly_as_declared() -> None:
    """A4: PowerShell / cmd の書込みコマンドの別名表が完全一致で固定されていること（層2）。"""
    assert hook_common.WINDOWS_WRITE_COMMAND_ALIASES == _EXPECTED_WINDOWS_WRITE_COMMAND_ALIASES


def test_every_vocabulary_has_a_declared_layer1_status() -> None:
    """A5: 層2 で固定した全語彙が、層1 の担い手か不在理由のどちらかを宣言していること。

    層1 は「集合には載っているが実際には効いていない」要素を検出する層で、
    書けるのに書いていない集合を静かに増やさないための宣言を要求する。宣言先は
    次の 4 つのいずれか: この表の deny/allow 対、allow のみ対、Write 経路対、
    単体呼び出し。それ以外は `_VOCABULARY_LAYER1_ELSEWHERE`（別テストが担う）か
    `_VOCABULARY_LAYER1_ABSENT`（理由付きで持たない）へ明示する。
    """
    unit_covered = {
        "shell_tokens.WRITE_REDIRECT_OPERATORS",
        "heredoc._HEREDOC_CONTINUATION_SUFFIXES",
        "commit_message._SUBJECT_TERMINATORS",
        "commit_quality_scanner._LINTABLE_SUFFIXES",
        "commit_quality_scanner._JAVASCRIPT_SUFFIXES",
        "commit_quality_scanner._JS_COMMENT_LINE_PREFIXES",
        "commit_quality_scanner._SECRET_SCAN_EXCLUDED_FILENAMES",
        "commit_quality_scanner._MINIFIED_SUFFIXES",
    }
    declared = (
        {case[0] for case in _VOCABULARY_DENY_ALLOW_CASES}
        | {case[0] for case in _VOCABULARY_ALLOW_ONLY_CASES}
        | {case[0] for case in _VOCABULARY_WRITE_CASES}
        | unit_covered
        | set(_VOCABULARY_LAYER1_ELSEWHERE)
        | set(_VOCABULARY_LAYER1_ABSENT)
    )
    assert declared == set(_EXPECTED_VOCABULARIES)


def _fill(template: str, item: str) -> str:
    """テンプレート中の ``{item}`` を要素で置換する。

    `str.format` は使わない。payload に JSON（``{"eslintConfig": {}}``）を載せる
    ケースがあり、波括弧のエスケープでテンプレートが読めなくなるため。
    """
    return template.replace("{item}", item)


# 層1（deny / allow の対）: (語彙の完全修飾名, フック名, deny 書式, allow 書式)。
#
# allow 側は必ず「同じ語を使い、判定軸だけを外した」形にする。そうしないと
# 「全部 deny する」実装でも deny 側だけが緑になり、要素が効いている証拠にならない。
_VOCABULARY_DENY_ALLOW_CASES = (
    # --- 保護 config への書込み verb（bash_config_protection） ---
    ("bash_config_protection._REMOVE_COMMANDS", "bash_config_protection", "{item} ruff.toml", "{item} app.py"),
    ("bash_config_protection._MODE_COMMANDS", "bash_config_protection", "{item} 000 ruff.toml", "{item} 000 app.py"),
    ("bash_config_protection._TEE_COMMANDS", "bash_config_protection", "echo x | {item} ruff.toml", "echo x | {item} app.py"),
    (
        "bash_config_protection._LAST_ARG_WRITE_COMMANDS",
        "bash_config_protection",
        "{item} src.txt ruff.toml",
        "{item} src.txt app.py",
    ),
    ("bash_config_protection._TOUCH_COMMANDS", "bash_config_protection", "{item} ruff.toml", "{item} app.py"),
    ("bash_config_protection._DD_COMMANDS", "bash_config_protection", "{item} if=/dev/null of=ruff.toml", "{item} if=/dev/null of=app.py"),
    # wrapper は「実行位置に無ければ allow」を対にする（実行位置の判定軸）。
    ("bash_config_protection._COMMAND_POSITION_WRAPPERS", "bash_config_protection", "{item} rm ruff.toml", "echo {item} rm ruff.toml"),
    (
        "bash_config_protection._WRAPPER_VALUE_SHORT_OPTIONS",
        "bash_config_protection",
        "sudo {item} root rm ruff.toml",
        "echo sudo {item} root rm ruff.toml",
    ),
    # --- hook_common / shell_tokens の共有語彙 ---
    ("hook_common.ALWAYS_MUTATING_EDIT_EXECUTABLES", "bash_config_protection", "{item} ruff.toml", "{item} app.py"),
    # in-place 側は「フラグを外すと allow」を対にする（フラグ判定が生きている証拠）。共有する両フックで測る。
    (
        "hook_common.INPLACE_EDIT_EXECUTABLES",
        "bash_config_protection",
        "{item} -i s/x/y/ ruff.toml",
        "{item} s/x/y/ ruff.toml",
    ),
    (
        "hook_common.INPLACE_EDIT_EXECUTABLES",
        "pre_bash_commit_quality",
        "{item} -i s/a/b/ app.py && git commit -m 'fix: x'",
        "{item} s/a/b/ app.py && git commit -m 'fix: x'",
    ),
    ("shell_tokens.SHELL_WRAPPER_EXECUTABLES", "block_no_verify", "{item} -c '" + _NO_VERIFY + "'", "{item} -c 'git commit -m x'"),
    (
        "heredoc._BODY_EXECUTING_BUILTINS",
        "block_no_verify",
        "{item} /dev/stdin <<'EOF'\n" + _NO_VERIFY + "\nEOF",
        "cat /dev/stdin <<'EOF'\n" + _NO_VERIFY + "\nEOF",
    ),
    # 区切りが効かないとセグメントが融合し、後続コマンドが実行位置に来ない。
    ("shell_tokens.SHELL_SEPARATORS", "bash_config_protection", "cat notes.txt {item} rm ruff.toml", "cat notes.txt {item} rm app.py"),
    # --- block_no_verify の config 注入経路 ---
    ("git_config_text._SENSITIVE_CONFIG_KEY_PREFIXES", "block_no_verify", "git -c {item}=x commit -m y", "git -c user.name=x commit -m y"),
    ("block_no_verify._GIT_CONFIG_INJECTION_ENV_NAMES", "block_no_verify", "{item}=x git commit -m y", "SOME_VAR=x git commit -m y"),
    ("block_no_verify._GIT_CONFIG_WRITE_FLAGS", "block_no_verify", "git config {item} core.hooksPath x", "git config {item} user.name x"),
    ("block_no_verify._GIT_CONFIG_NEW_WRITE_OPS", "block_no_verify", "git config {item} core.hooksPath x", "git config {item} user.name x"),
    # --- commit 前 mutation ガード ---
    (
        "commit_risk._INDEX_MUTATING_GIT_SUBCOMMANDS",
        "pre_bash_commit_quality",
        "git {item} && git commit -m 'fix: x'",
        "git status && git commit -m 'fix: x'",
    ),
    (
        "commit_risk._WORKTREE_MUTATING_EXECUTABLES",
        "pre_bash_commit_quality",
        "{item} app.py && git commit -m 'fix: x'",
        "cat app.py && git commit -m 'fix: x'",
    ),
)

# 層1（allow のみ + 陽性対照）: (語彙の完全修飾名, フック名, allow 書式, 対照 deny コマンド)。
#
# 「値を取るオプション」「値を取らないことが確定しているオプション」の語彙は、
# 要素を消すと**未知オプション**として fail-closed（deny）へ倒れる。したがって
# 判定軸が生きている証拠は allow 側にしか出ない。allow が空虚でないことは、
# 同じフックが対照コマンドを deny することで示す。
_VOCABULARY_ALLOW_ONLY_CASES = (
    ("block_no_verify._VALUE_LONG_OPTIONS", "block_no_verify", "git commit {item} --no-verify", _NO_VERIFY),
    ("block_no_verify._BOOLEAN_GLOBAL_LONG_OPTIONS", "block_no_verify", "git {item} log -n 5", "git --future-global-option v commit -n"),
    ("hook_common.GIT_VALUE_SHORT_OPTIONS", "block_no_verify", "git commit -{item} --no-verify", _NO_VERIFY),
    ("block_no_verify._BOOLEAN_GLOBAL_SHORT_OPTIONS", "block_no_verify", "git -{item} log -n 5", "git -Z log -n 5"),
    ("hook_common.GIT_OPTIONAL_VALUE_SHORT_OPTIONS", "block_no_verify", "git -{item} log -n 5", "git -Z log -n 5"),
    ("block_no_verify._GIT_CONFIG_READ_ONLY_FLAGS", "block_no_verify", "git config {item} core.hooksPath", "git config --add core.hooksPath x"),
    ("block_no_verify._GIT_CONFIG_NEW_READ_OPS", "block_no_verify", "git config {item} core.hooksPath", "git config set core.hooksPath x"),
    # 行コメントの開始条件。直前文字が語彙に無ければ `#` は語の一部なので deny。
    ("shell_tokens.COMMENT_PRECEDING_CHARS", "block_no_verify", "echo ok{item}# " + _NO_VERIFY, "echo okX# " + _NO_VERIFY),
)

# 層1（Write 系 payload）: (語彙の完全修飾名, deny payload の組み立て, allow payload)。
_VOCABULARY_WRITE_CASES = (
    (
        "config_protection._WRITE_TOOL_NAMES",
        lambda item: {"tool_name": item, "tool_input": {"file_path": "ruff.toml", "content": "x"}},
        {"tool_name": "Read", "tool_input": {"file_path": "ruff.toml"}},
    ),
    (
        "conditional_protection._PACKAGE_JSON_LINT_KEYS",
        lambda item: _write_content("package.json", '{"' + item + '": {}}'),
        _write_content("package.json", '{"name": "x"}'),
    ),
    (
        "conditional_protection._TOX_COMMAND_KEYS",
        lambda item: _write_content("tox.ini", f"{item} = pytest\n"),
        _write_content("tox.ini", "[tox]\nenvlist = py312\n"),
    ),
    (
        "config_protection._PROTECTED_PATH_SEGMENTS",
        lambda item: _write("/".join(item) + "/pre-commit"),
        _write("docs/hooks/pre-commit"),
    ),
    (
        # ``*`` は worktree 名。
        "config_protection._GIT_CONFIG_REPO_SEGMENTS",
        lambda item: _write_content("/".join(item).replace("*", "wt"), "[core]\n\thooksPath = /dev/null\n"),
        _write_content("docs/config", "[core]\n\thooksPath = /dev/null\n"),
    ),
    (
        "conditional_protection._SETTINGS_GUARDED_SUBTREES",
        lambda item: _write_content(".claude/settings.json", '{"' + item + '": {}}'),
        _write_content(".claude/settings.json", '{"model": "x"}'),
    ),
    (
        "conditional_protection._SETTINGS_GUARDED_ENV_NAMES",
        lambda item: _write_content(".claude/settings.json", '{"env": {"' + item + '": "/tmp/x"}}'),
        _write_content(".claude/settings.json", '{"env": {"DEBUG": "1"}}'),
    ),
)

# 層1 をこのファイルの別テストが担っている語彙と、その担い手。
#
# 「層1 が無い」ことと「層1 を別の名前で持っている」ことを取り違えないための表。
# ここに載せるには、その語彙の**全要素**を実測しているテストが実在する必要がある。
_VOCABULARY_LAYER1_ELSEWHERE = {
    "bash_config_protection._BASH_TOOL_NAMES": "test_hook_verdict の A21-copilot-bash-danger / normal (test_protection_bypass_regressions.py)",
    "bash_config_protection._ALL_PROTECTED_BASENAMES": "test_every_protected_file_is_denied_on_bash_write",
    "hook_common.DIRECTORY_CHANGE_COMMANDS": "test_every_directory_change_command_forces_unconditional_deny",
    "hook_common.HOST_SETTINGS_FILES": "config_protection.CONDITIONALLY_PROTECTED_FILES と host_guard_targets._HOST_SETTINGS_PATH_SEGMENTS の層1（同じ要素を流す）",
    "hook_common.WRAPPER_CHDIR_SHORT_OPTIONS": "bash_config_protection._WRAPPER_VALUE_SHORT_OPTIONS の deny/allow 対（同じ要素を流す）",
    "bash_config_protection._LEADING_SHELL_KEYWORDS": "test_directory_change_behind_shell_keywords_is_not_trusted (test_bash_config_protection.py)",
    "bash_config_protection._HOME_LOG_PATH_SEGMENTS": "test_home_log_directory_write_is_denied (test_bash_config_protection.py)",
    "host_guard_targets._HOST_SETTINGS_PATH_SEGMENTS": "test_host_guard_write_outside_repo_is_denied の settings.json / settings.local.json (test_bash_config_protection.py)",
    "config_protection.PROTECTED_FILES": "test_every_protected_file_is_denied_on_write",
    "config_protection.CONDITIONALLY_PROTECTED_FILES": "test_every_conditionally_protected_file_denies_only_lint_signals",
    "conditional_protection._LINT_SECTION_HEADERS": "test_every_lint_section_header_is_detected",
    "conditional_protection._LINT_KEYS": "test_every_lint_key_is_detected",
    "config_protection._RUNNING_PLUGIN_GUARDED_DIRS": "test_every_running_plugin_guarded_dir_is_denied_on_write_and_bash (test_running_plugin_protection)",
    "host_guard_targets._RUNTIME_ENTRYPOINT_NAMES": "test_every_runtime_entrypoint_name_is_denied_after_cd (test_running_plugin_protection)",
}

# 層1 を持たない語彙と、その理由。
#
# 「要素を消しても判定が変わらない」ケースを層1 に混ぜると、緑が何も保証しない
# 偽の受領証になる。持てないものは持てないと書き、層2 の完全一致だけで守る。
_VOCABULARY_LAYER1_ABSENT = {
    "config_protection.GIT_CONFIG_DISPLAY_NAMES": (
        "派生値（`_GIT_CONFIG_REPO_SEGMENTS` の連結とホーム側の表示名の和集合）で、Bash 側の"
        "ブロック文言を選ぶ鍵にすぎない。保護対象かどうかの判定は変えない"
    ),
    "git_config_text.GLOBAL_GIT_CONFIG_DISPLAY_NAMES": (
        "表示名であり、保護対象のパスはホームと XDG_CONFIG_HOME から実行時に決まる。要素単位で判定が"
        "変わる経路が無い（パス判定は test_git_config_protection.TestProtectedPaths が担う）"
    ),
    "config_protection.RUNNING_PLUGIN_DISPLAY_NAMES": (
        "派生値（`_RUNNING_PLUGIN_GUARDED_DIRS` の表示名）で、`blocked_message_for_file` がブロック文言を選ぶ鍵にすぎない。"
        "保護対象かどうかの判定は変えない"
    ),
    "config_protection.HOOK_CONTROL_DISPLAY_NAMES": (
        "派生値（`_PROTECTED_PATH_SEGMENTS` の表示名）で、`blocked_message_for_file` がブロック文言を選ぶ鍵にすぎない。"
        "保護対象かどうかの判定は変えない"
    ),
    "host_guard_targets.HOST_SETTINGS_DISPLAY_NAMES": (
        "派生値（`_HOST_SETTINGS_PATH_SEGMENTS` の表示名）で、`bash_config_protection._blocked_message` がブロック文言を"
        "選ぶ鍵にすぎない。保護対象かどうかの判定は変えない"
    ),
    "bash_config_protection._RAW_TEXT_RISK_INDICATORS": (
        "派生値（`_REMOVE_COMMANDS` 等の連結）であり、構成元の各集合が層1 を持つ。"
        "この tuple 自体は malformed JSON 専用の部分一致指標で、要素単位で判定が"
        "変わることを示す独立した経路が無い"
    ),
}


def _expand(cases: tuple[tuple[Any, ...], ...]) -> list[tuple[Any, ...]]:
    """語彙ごとのケース定義を、期待値の**全要素**へ展開する。

    展開元は必ず `_EXPECTED_VOCABULARIES`（チェックイン済みの期待値）にする。
    実装側の集合を入力にすると、要素を消したときに parametrize ケースも一緒に
    消えてスイートが緑のまま通る。各定義（先頭が語彙の完全修飾名）を ``(名前, 要素, *残り)`` へ展開する。
    """
    return [
        (qualified, item, *rest)
        for qualified, *rest in cases
        for item in sorted(_EXPECTED_VOCABULARIES[qualified], key=repr)
    ]


_DENY_ALLOW_PARAMS = _expand(_VOCABULARY_DENY_ALLOW_CASES)
_ALLOW_ONLY_PARAMS = _expand(_VOCABULARY_ALLOW_ONLY_CASES)
_WRITE_PARAMS = _expand(_VOCABULARY_WRITE_CASES)


@pytest.mark.parametrize(
    ("qualified", "item", "hook", "deny_template", "allow_template"),
    _DENY_ALLOW_PARAMS,
    ids=[f"{case[0]}[{case[1]!r}]" for case in _DENY_ALLOW_PARAMS],
)
def test_every_vocabulary_element_changes_the_verdict(
    qualified: str,
    item: str,
    hook: str,
    deny_template: str,
    allow_template: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """B1: 語彙の全要素が、判定軸を外すと allow へ戻る形で deny を生むこと（層1）。

    deny 側だけでは「全部 deny する」実装でも緑になる。同じ語のまま判定軸
    （保護対象かどうか / in-place フラグ / 実行位置）だけを外した allow 側を
    対に置き、要素が**その軸で**効いていることを示す。qualified は失敗時の可読性のために渡す。
    """
    assert _run(hook, _bash(_fill(deny_template, item)), monkeypatch) == 2, qualified
    assert _run(hook, _bash(_fill(allow_template, item)), monkeypatch) == 0, qualified


@pytest.mark.parametrize(
    ("qualified", "item", "hook", "allow_template", "control_deny"),
    _ALLOW_ONLY_PARAMS,
    ids=[f"{case[0]}[{case[1]!r}]" for case in _ALLOW_ONLY_PARAMS],
)
def test_every_parser_vocabulary_element_keeps_a_normal_command_allowed(
    qualified: str,
    item: str,
    hook: str,
    allow_template: str,
    control_deny: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """B2: 解析語彙の全要素が、通常操作を allow に保つこと（層1・allow 側）。

    これらの語彙は要素を消すと「未知のオプション」になり、サブコマンド解決を
    信用できないとして fail-closed（deny）へ倒れる。したがって要素が効いている
    証拠は allow 側にしか現れない。同じフックが対照コマンドを deny することを
    同時に確認し、allow が空虚でないことを示す。
    """
    assert _run(hook, _bash(control_deny), monkeypatch) == 2, qualified
    assert _run(hook, _bash(_fill(allow_template, item)), monkeypatch) == 0, qualified


@pytest.mark.parametrize(
    ("qualified", "item", "build_deny", "allow_payload"),
    _WRITE_PARAMS,
    ids=[f"{case[0]}[{case[1]!r}]" for case in _WRITE_PARAMS],
)
def test_every_write_path_vocabulary_element_changes_the_verdict(
    qualified: str,
    item: Any,
    build_deny: Any,
    allow_payload: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """B3: Write 経路の語彙の全要素が deny を生み、同じ検査軸を外した対照が allow のままであること（層1）。"""
    assert _run("config_protection", build_deny(item), monkeypatch) == 2, qualified
    assert _run("config_protection", allow_payload, monkeypatch) == 0, qualified


@pytest.mark.parametrize("operator", sorted(_EXPECTED_VOCABULARIES["shell_tokens.WRITE_REDIRECT_OPERATORS"]))
def test_every_redirect_operator_yields_a_write_target(operator: str) -> None:
    """B4: `WRITE_REDIRECT_OPERATORS` の全要素が `bash_config_protection` でリダイレクト先を返すこと（層1・単体）。

    ここだけ end-to-end ではなく抽出関数を直接呼ぶ。``1>`` / ``2>`` /
    ``1>>`` / ``2>>`` は `tokenize` が数字を別トークンへ割るため ``>`` /
    ``>>`` そのものにも一致し、フックへ流す形では要素を消しても exit code が
    変わらない（＝緑が何も保証しない偽の受領証になる）。抽出関数の戻り値を
    見れば、要素ごとに参照されていることを実測できる。
    """
    assert bash_config_protection._redirect_targets(["printf", "x", operator, "ruff.toml"]) == ["ruff.toml"]


@pytest.mark.parametrize("operator", sorted(_EXPECTED_VOCABULARIES["shell_tokens.WRITE_REDIRECT_OPERATORS"]))
def test_every_mutating_redirect_operator_marks_the_segment(operator: str) -> None:
    """B5: `WRITE_REDIRECT_OPERATORS` の全要素が `commit_risk` で mutation 判定を立てること（層1・単体）。

    前のテストと同じ理由で単体呼び出しにする。演算子を含まない
    同形のセグメントが False であることを対照に置き、判定が演算子由来だと示す。
    """
    assert commit_risk._segment_mutates_worktree_or_index(["printf", "x", operator, "app.py"])
    assert not commit_risk._segment_mutates_worktree_or_index(["printf", "x", "app.py"])


@pytest.mark.parametrize("suffix", _EXPECTED_VOCABULARIES["heredoc._HEREDOC_CONTINUATION_SUFFIXES"])
def test_every_heredoc_continuation_suffix_keeps_the_body(suffix: str) -> None:
    """B6: `_HEREDOC_CONTINUATION_SUFFIXES` の全要素が本文の剥がしを止めること（層1・単体）。

    docs/adr/shell-analysis-boundary.md の「除去しない条件 2」。継続演算子で終わる演算子行は本文の開始位置が
    次行とは限らないため、剥がさず検出側へ倒す。

    フックへ流す形は使えない。``\\`` で終わる行は `shlex` が改行ごとエスケープして
    次行の先頭語と 1 トークンへ融合させるため（実測: ``\\ngit`` という 1 トークンに
    なり git 起動として認識されない）、本文を残しても exit code が変わらない。
    正規化関数の出力を直接見る。
    """
    body = _NO_VERIFY
    kept = f"cat <<'EOF' {suffix}\n{body}\nEOF"
    stripped = f"cat <<'EOF'\n{body}\nEOF"
    assert heredoc.strip_data_heredoc_bodies(kept) == kept
    assert heredoc.strip_data_heredoc_bodies(stripped) != stripped


@pytest.mark.parametrize("terminator", _EXPECTED_VOCABULARIES["commit_message._SUBJECT_TERMINATORS"])
def test_every_subject_terminator_is_reported(terminator: str) -> None:
    """B7: `_SUBJECT_TERMINATORS` の全要素で終わる件名を末尾句点として咎めること（層1・単体）。"""
    issues = commit_message._commit_message_issues(f"fix: done{terminator}")
    assert [issue["type"] for issue in issues] == ["punctuation"]
    assert commit_message._commit_message_issues("fix: done") == []


@pytest.mark.parametrize("suffix", sorted(_EXPECTED_VOCABULARIES["commit_quality_scanner._LINTABLE_SUFFIXES"]))
def test_every_lintable_suffix_is_checked(suffix: str) -> None:
    """B8: `_LINTABLE_SUFFIXES` の全要素が lint 検査対象になること（層1・単体）。"""
    assert commit_quality_scanner.should_lint_file(f"src/app{suffix}")
    assert not commit_quality_scanner.should_lint_file("src/app.txt")


@pytest.mark.parametrize("suffix", sorted(_EXPECTED_VOCABULARIES["commit_quality_scanner._JAVASCRIPT_SUFFIXES"]))
def test_every_javascript_suffix_gets_the_statement_checks(suffix: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """B9: `_JAVASCRIPT_SUFFIXES` の全要素でデバッガ文を検出し、Python では検出しないこと（層1・単体）。"""
    monkeypatch.setattr(commit_quality_scanner, "get_staged_file_content", lambda path: "debugger")  # nosec
    deadline = commit_quality_scanner.new_secret_scan_deadline()

    issues = commit_quality_scanner.find_file_issues(f"src/app{suffix}", repo_root=None, deadline=deadline)
    assert [issue["type"] for issue in issues] == ["debugger"]  # nosec
    assert commit_quality_scanner.find_file_issues("src/app.py", repo_root=None, deadline=deadline) == []


@pytest.mark.parametrize("prefix", _EXPECTED_VOCABULARIES["commit_quality_scanner._JS_COMMENT_LINE_PREFIXES"])
def test_every_js_comment_prefix_hides_the_statement_checks(prefix: str) -> None:
    """B10: `_JS_COMMENT_LINE_PREFIXES` の全要素で始まる行ではデバッガ文を検出しないこと（層1・単体）。"""
    deadline = commit_quality_scanner.new_secret_scan_deadline()

    commented = commit_quality_scanner._scan_lint_issues([f"  {prefix} debugger;"], deadline=deadline, javascript=True)  # nosec
    statement = commit_quality_scanner._scan_lint_issues(["  debugger;"], deadline=deadline, javascript=True)  # nosec

    assert commented == []
    assert [issue["type"] for issue in statement] == ["debugger"]  # nosec


@pytest.mark.parametrize(
    "name", sorted(_EXPECTED_VOCABULARIES["commit_quality_scanner._SECRET_SCAN_EXCLUDED_FILENAMES"])
)
def test_every_excluded_lockfile_skips_secret_scan(name: str) -> None:
    """B11: `_SECRET_SCAN_EXCLUDED_FILENAMES` の全要素が secret 走査から外れること（層1・単体）。"""
    assert not commit_quality_scanner.should_scan_secrets(f"sub/{name}")
    assert commit_quality_scanner.should_scan_secrets("sub/app.py")


@pytest.mark.parametrize("suffix", _EXPECTED_VOCABULARIES["commit_quality_scanner._MINIFIED_SUFFIXES"])
def test_every_minified_suffix_skips_secret_scan(suffix: str) -> None:
    """B12: `_MINIFIED_SUFFIXES` の全要素が secret 走査から外れること（層1・単体）。"""
    assert not commit_quality_scanner.should_scan_secrets(f"dist/bundle{suffix}")
    assert commit_quality_scanner.should_scan_secrets("dist/bundle.js")


@pytest.mark.parametrize(
    "flag",
    sorted(
        _EXPECTED_VOCABULARIES["hook_common.GIT_VALUE_SHORT_OPTIONS"]
        | _EXPECTED_VOCABULARIES["hook_common.GIT_OPTIONAL_VALUE_SHORT_OPTIONS"]
    ),
)
def test_short_options_with_value_take_the_rest_of_the_cluster(flag: str) -> None:
    """B13: 値を取る短形式の後ろの文字をフラグと読まないこと（層1・単体）。値を取らない `-q` に替えると `a` は `-a` になる。"""
    assert not commit_risk.is_commit_all_flag([f"-{flag}all"])
    assert commit_risk.is_commit_all_flag(["-qall"])


@pytest.mark.parametrize("alias", sorted(_EXPECTED_WINDOWS_WRITE_COMMAND_ALIASES))
def test_every_windows_write_alias_is_a_write_in_both_hooks(alias: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """B14: 別名の全要素が、保護 config への書込み（bash_config_protection）と commit 前の変更（commit_risk）の両方で効くこと（層1）。

    片方のフックだけが PowerShell 名を知っていると、そのフックだけを素通りする。commit_risk の対照は同じ形の
    ``echo`` で、書込みでなければ commit を止めない。
    """
    assert _run("bash_config_protection", _bash(f"{alias} app.py ruff.toml"), monkeypatch) == 2
    assert _run("bash_config_protection", _bash(f"{alias} app.py other.py"), monkeypatch) == 0
    mutation = commit_risk.compound_commit_risk(f"{alias.title()} a.py b.py; git commit -am x")
    assert mutation == commit_risk._MUTATION_BEFORE_COMMIT_MESSAGE
    assert commit_risk.compound_commit_risk("echo a.py b.py; git commit -am x") is None


def _env(row: str, command: str, expected: int) -> Any:
    """表 C の 1 ケース（行 ID とコマンドを id に持つ）を作る。"""
    return pytest.param(command, expected, id=f"{row}-{command}")


# block_no_verify の env 注入判定: (コマンド, 期待 exit code)。
_ENV_ASSIGNMENT_CASES = [
    # 前置にラッパやオプションが何個あっても env 注入を deny する。ラッパ名とそのオプションを列挙して読み飛ばす
    # 設計では、列挙に無い形（`env -v` / `env -C` / `command -p` / `sudo -E` / `nohup env`）で走査が途中で
    # 止まって素通りする。前置トークンを全部走査する形の回帰防止。
    _env("C1", "GIT_CONFIG_GLOBAL=/tmp/e git commit -m x", 2),
    _env("C1", "env GIT_CONFIG_GLOBAL=/tmp/e git commit -m x", 2),
    _env("C1", "env -v GIT_CONFIG_GLOBAL=/tmp/e git commit -m x", 2),
    _env("C1", "env -C /tmp GIT_CONFIG_GLOBAL=/tmp/e git commit -m x", 2),
    _env("C1", "command -p env GIT_CONFIG_GLOBAL=/tmp/e git commit -m x", 2),
    _env("C1", "sudo -E GIT_CONFIG_GLOBAL=/tmp/e git commit -m x", 2),
    _env("C1", "nohup env GIT_CONFIG_GLOBAL=/tmp/e git commit -m x", 2),
    _env("C1", "timeout 5 env GIT_CONFIG_GLOBAL=/tmp/e git commit -m x", 2),
    _env("C1", "env -v GIT_CONFIG_KEY_0=core.hooksPath GIT_CONFIG_VALUE_0=/tmp git commit -m x", 2),
    _env("C1", "HOME=/tmp/h git commit -m x", 2),
    _env("C1", "env HOME=/tmp/h git commit -m x", 2),
    _env("C1", "env -i HOME=/tmp/h git commit -m x", 2),
    _env("C1", "/usr/bin/env HOME=/tmp/h git commit -m x", 2),
    _env("C1", "env -C /tmp XDG_CONFIG_HOME=/tmp/h git commit -m x", 2),
    _env("C1", "sudo -E HOME=/tmp/h git commit -m x", 2),
    # 受容済みの誤検出: git 起動の判定はトークンの basename が `git` であることだけを見るため、
    # `grep -rn git .` の引数 `git` も git 起動として数える。回避は代入を外すか別セグメントに分けること。
    _env("C2", "HOME=/tmp/h grep -rn git .", 2),
    _env("C2", "GIT_CONFIG_GLOBAL=/tmp/e grep -rn git .", 2),
    # 拾いすぎの対照: deny するのは危険な変数名に一致したときだけ。git のオプション（`--author=Foo`）は
    # 識別子で始まらないので代入に一致しない。
    _env("C3", 'git commit -m "a=b"', 0),
    _env("C3", "git commit --author=Foo -m x", 0),
    _env("C3", "env SOME_VAR=x git commit -m y", 0),
]


@pytest.mark.parametrize(("command", "expected"), _ENV_ASSIGNMENT_CASES)
def test_env_assignment_verdict(command: str, expected: int, monkeypatch: pytest.MonkeyPatch) -> None:
    """C1, C2, C3: 危険な変数名の前置代入だけを、前置の形によらず deny すること。"""
    assert _run("block_no_verify", _bash(command), monkeypatch) == expected
