# デシジョンテーブル
#
# A. 関数: claq.lib.harness.normalize_tool_name
# | ID | tool_name                                      | 期待値               | 備考                               |
# |----|------------------------------------------------|----------------------|------------------------------------|
# | A1 | _TOOL_NAME_MAP にある名前（大文字小文字を問わない） | Claude Code 表記  | Codex・Copilot・Grok の runtime 名 |
# | A2 | 無い名前（Claude Code 表記・未知・空）         | そのまま             |                                    |
#
# B. 関数: claq.lib.harness.extract_raw_tool_name
# | ID | tool_name          | toolName           | 期待値     | 備考                      |
# |----|--------------------|--------------------|------------|---------------------------|
# | B1 | 非空の文字列       | 任意               | tool_name  | 正規化しない              |
# | B2 | 空・非文字列・無い | 非空の文字列       | toolName   | 正規化しない              |
# | B3 | 空・非文字列・無い | 空・非文字列・無い | ""         |                           |
#
# C. 関数: claq.lib.harness.extract_tool_input / iter_tool_input_containers（_parse_container_value を含む）
# | ID | コンテナキー | 値                                               | 期待値                                         | 備考                                          |
# |----|--------------|--------------------------------------------------|------------------------------------------------|-----------------------------------------------|
# | C1 | 無い         | -                                                | extract は None・iter は空                     |                                               |
# | C2 | 複数         | 任意                                             | extract は INPUT_CONTAINER_KEYS 順の先頭（None でも）・iter は全キーを順に | 先勝ちで後続の危険な入力を素通りさせない |
# | C3 | 1 つ         | 文字列以外（dict・list・数値・None）             | そのまま                                       |                                               |
# | C4 | 1 つ         | 先頭空白（\x0c・\x0b 含む）後に { / [ で始まる JSON | デコードした値                              | 判定とパースを同じ lstrip 後の文字列で行う    |
# | C5 | 1 つ         | { / [ で始まらない文字列                         | 元の文字列                                     |                                               |
# | C6 | 1 つ         | { / [ で始まるが読めない（壊れた・深いネスト・桁上限超の整数） | 元の文字列                       | JSON_PARSE_FAILURES（RecursionError・ValueError） |
#
# D. 関数: claq.lib.harness.iter_bash_command_groups / iter_bash_commands（_commands_from_tool_input を含む）
# | ID | tool 入力                                          | 期待値                                               | 備考                                  |
# |----|----------------------------------------------------|------------------------------------------------------|---------------------------------------|
# | D1 | dict の command・cmd（片方・両方）                 | 両キーの値をキー順にすべて                           | 先勝ちで cmd を外さない               |
# | D2 | dict に command・cmd が無い                        | 無し                                                 |                                       |
# | D3 | 文字列                                             | 非空なら 1 要素グループ・空なら無し                  |                                       |
# | D4 | 要素 2 つ以上で全て str の list（argv）            | (非空の要素…, shlex.join) の 1 グループ              | 結合は shlex.split で argv に戻る     |
# | D5 | 要素 1 つ・str 以外を含む list・入れ子 list        | 要素ごとに再帰して連結                               |                                       |
# | D6 | 複数のコンテナキー                                 | キーごとのグループを順にすべて                       |                                       |
# | D7 | 数値など他の型                                     | 無し                                                 |                                       |
#
# E. 関数: claq.lib.harness.is_known_tool_outside
# | ID | 正規化後の名前 | scope に含まれる | 期待値 | 備考                                             |
# |----|----------------|------------------|--------|--------------------------------------------------|
# | E1 | 既知           | いいえ           | True   | 既知の対象外ツールだけ skip                      |
# | E2 | 既知           | はい             | False  |                                                  |
# | E3 | 未知・空       | いいえ           | False  | 特定できない名前は検査側へ倒す（誤検出 > 誤通過） |
#
# F. 関数: claq.lib.harness.extract_file_paths（_extract_patch_text・_path_strings を含む）
# | ID  | tool_name    | tool_input                                         | 期待値                       | 備考                                      |
# |-----|--------------|----------------------------------------------------|------------------------------|-------------------------------------------|
# | F1  | 任意         | パッチ本文（dict の input・生文字列・JSON 文字列）にマーカーあり | マーカーのパス       | ツール名に頼らず内容でも判定              |
# | F2  | apply_patch  | マーカー無し・本文を取り出せない・list で取り出せない | None                      | 判定不能は fail-closed                    |
# | F3  | 他           | マーカーの無い文字列                               | 非空なら [文字列]・空なら [] | 読めない JSON 文字列も生のパス候補         |
# | F4  | 他           | list                                               | 要素ごとの結果を連結（1 つでも None なら None） |                          |
# | F5  | 他           | dict の file_path・file（str・str の list）        | 両キーのパスをすべて（空文字は除く） | 先勝ちで file を外さない          |
# | F6  | 他           | dict の file_path が str/list 以外・list に混在    | None                         | 静かに許可しない                          |
# | F7  | 他           | dict に file_path・file が無い                     | []                           |                                           |
# | F8  | 他           | None・数値                                         | []                           |                                           |
# | F9  | 任意         | { で始まるが読めない（深いネスト・桁上限超の整数） | パッチ本文候補は元の文字列   | _extract_patch_text も JSON_PARSE_FAILURES |
#
# G. 軸: コンテナ走査の単一情報源
# | ID | 対象                                          | 期待値                                   | 備考                       |
# |----|-----------------------------------------------|------------------------------------------|----------------------------|
# | G1 | config_protection・block_no_verify・bash_config_protection | harness の走査関数そのものを使う | 手書きの走査で片側だけ緩くしない |

"""claq.lib.harness のうち、ツール名の正規化と tool_input の取り出し側のテスト。

ツール名の別名解決、JSON 文字列コンテナの解釈、Bash コマンドの取り出し、
入力コンテナ・ファイルパスの抽出、深いネストの JSON の扱いを検査する。
ユーザーメッセージの正規化（claq.lib.scaffold）は test_scaffold.py が検査する。
"""

from __future__ import annotations

import json
import shlex

import pytest

from claq.hooks import bash_config_protection, block_no_verify, config_protection
from claq.lib import harness

_NO_VERIFY = "git commit --no-verify"

#: json.loads が JSONDecodeError 以外で拒む入力と、その例外型（崩れると C6・F9 が何も守らない）。
_UNPARSEABLE_JSON = [
    pytest.param("[" * 200_000 + "]" * 200_000, RecursionError, id="deep-nesting"),
    pytest.param('{"a": 1' + "0" * 5000 + "}", ValueError, id="huge-int"),
]


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        pytest.param("apply_patch", "Edit", id="A1-apply_patch"),
        pytest.param("shell", "Bash", id="A1-shell"),
        pytest.param("powershell", "Bash", id="A1-powershell"),
        pytest.param("write", "Write", id="A1-write"),
        pytest.param("edit", "Edit", id="A1-edit"),
        pytest.param("bash", "Bash", id="A1-bash"),
        pytest.param("multiedit", "MultiEdit", id="A1-multiedit"),
        pytest.param("read", "Read", id="A1-read"),
        pytest.param("view", "Read", id="A1-view"),
        pytest.param("glob", "Glob", id="A1-glob"),
        pytest.param("grep", "Grep", id="A1-grep"),
        pytest.param("task", "Agent", id="A1-task"),
        pytest.param("agent", "Agent", id="A1-agent"),
        pytest.param("notebookedit", "NotebookEdit", id="A1-notebookedit"),
        pytest.param("search_replace", "Edit", id="A1-search_replace"),
        pytest.param("run_terminal_command", "Bash", id="A1-run_terminal_command"),
        pytest.param("spawn_subagent", "Agent", id="A1-spawn_subagent"),
        pytest.param("read_file", "Read", id="A1-read_file"),
        pytest.param("list_dir", "Glob", id="A1-list_dir"),
        pytest.param("Bash", "Bash", id="A2-Bash"),
        pytest.param("MultiEdit", "MultiEdit", id="A2-MultiEdit"),
        pytest.param("Skill", "Skill", id="A2-Skill"),
        pytest.param("", "", id="A2-empty"),
    ],
)
def test_normalize_tool_name(name: str, expected: str) -> None:
    """A1, A2: 各ハーネスの runtime tool 名を大文字小文字によらず Claude Code 表記へ正規化し、対象外はそのまま返す。"""
    assert harness.normalize_tool_name(name) == expected


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        pytest.param({"tool_name": "Edit"}, "Edit", id="B1-tool_name"),
        pytest.param({"tool_name": "Write", "toolName": "edit"}, "Write", id="B1-prefer-tool_name"),
        pytest.param({"toolName": "edit"}, "edit", id="B2-toolName-not-normalized"),
        pytest.param({"tool_name": 123, "toolName": "edit"}, "edit", id="B2-nonstring-falls-through"),
        pytest.param({"tool_name": "", "toolName": "edit"}, "edit", id="B2-empty-falls-through"),
        pytest.param({}, "", id="B3-missing"),
        pytest.param({"toolName": 123}, "", id="B3-toolName-nonstring"),
        pytest.param({"tool_name": "", "toolName": ""}, "", id="B3-both-empty"),
    ],
)
def test_extract_raw_tool_name(payload: dict, expected: str) -> None:
    """B1, B2, B3: tool_name → toolName の順に有効な文字列を正規化せず返し、どちらも無効なら空文字。"""
    assert harness.extract_raw_tool_name(payload) == expected


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        pytest.param({}, None, id="C1-missing"),
        pytest.param(
            {"tool_input": {"file_path": "canonical.py"}, "toolArgs": {"file_path": "native.py"}},
            {"file_path": "canonical.py"},
            id="C2-tool_input-wins",
        ),
        pytest.param({"tool_input": None, "toolArgs": {"file_path": "x.py"}}, None, id="C2-tool_input-none-wins"),
        pytest.param({"tool_input": {"file_path": "x.py"}}, {"file_path": "x.py"}, id="C3-tool_input-dict"),
        pytest.param({"toolInput": {"command": "ls"}}, {"command": "ls"}, id="C3-toolInput-dict"),
        pytest.param({"toolArgs": {"file_path": "x.py"}}, {"file_path": "x.py"}, id="C3-toolArgs-dict"),
        pytest.param({"tool_args": {"file_path": "x.py"}}, {"file_path": "x.py"}, id="C3-tool_args-dict"),
        pytest.param({"toolArgs": None}, None, id="C3-none"),
        pytest.param({"toolArgs": [1, 2]}, [1, 2], id="C3-list"),
        pytest.param({"toolArgs": 3}, 3, id="C3-number"),
        pytest.param({"toolArgs": json.dumps({"file_path": "x.py"})}, {"file_path": "x.py"}, id="C4-json-object"),
        pytest.param({"toolArgs": '["raw"]'}, ["raw"], id="C4-json-array"),
        pytest.param({"toolArgs": "raw command"}, "raw command", id="C5-plain-string"),
        pytest.param({"toolArgs": "{bad"}, "{bad", id="C6-malformed-json"),
    ],
)
def test_extract_tool_input(payload: dict, expected: object) -> None:
    """C1, C2, C3, C4, C5, C6: 存在するコンテナを優先順に 1 つ選び、JSON 文字列はデコードし、それ以外は型を保って返す。"""
    assert harness.extract_tool_input(payload) == expected


def test_iter_containers_yields_every_key_in_order() -> None:
    """C2: iter_tool_input_containers は全コンテナキーの正規化済み値をキー順に返す。"""
    payload = {"toolArgs": json.dumps({"file_path": "b"}), "tool_input": {"file_path": "a"}}

    assert list(harness.iter_tool_input_containers(payload)) == [{"file_path": "a"}, {"file_path": "b"}]


@pytest.mark.parametrize("prefix", ["", " ", "\t", "\n", "\r", "\x0c", "\x0b"])
def test_json_string_container_is_parsed_regardless_of_leading_whitespace(prefix: str) -> None:
    """C4, F1: 先頭の空白種別によらず JSON 文字列コンテナ（コマンド・パッチ本文）をパースする。

    判定を lstrip 後の文字列で、パースを元の文字列で行うとずれる。実測では \\x0c を
    1 文字前置しただけで json.loads が拒否して生文字列扱いになり、block_no_verify が
    exit 0 になった（危険なコマンドが JSON のクォート内に入り実行トークンに見えない）。
    パッチ側では本来の対象 `.git/hooks/pre-commit` がパス候補から消える。
    """
    payload = {"tool_input": prefix + json.dumps({"command": _NO_VERIFY})}
    patch = "*** Begin Patch\n*** Update File: .git/hooks/pre-commit\n*** End Patch"
    patch_input = prefix + json.dumps({"input": patch})

    assert harness.extract_tool_input(payload) == {"command": _NO_VERIFY}
    assert list(harness.iter_bash_commands(payload)) == [_NO_VERIFY]
    assert harness.extract_file_paths("str_replace_editor", patch_input) == [".git/hooks/pre-commit"]
    assert harness.extract_file_paths("apply_patch", patch_input) == [".git/hooks/pre-commit"]


@pytest.mark.parametrize(("text", "error"), _UNPARSEABLE_JSON)
def test_unparseable_json_is_raw_string_not_crash(text: str, error: type[Exception]) -> None:
    """C6, F9: json.loads が JSONDecodeError 以外（RecursionError・素の ValueError）で拒む入力も、両方の呼び出し箇所が生文字列を返す。

    取りこぼすと保護フックが例外で exit 1（PreToolUse の non-blocking error = ツールは実行される）へ倒れる。
    """
    with pytest.raises(error) as excinfo:
        json.loads(text)
    assert not isinstance(excinfo.value, json.JSONDecodeError)

    assert harness.extract_tool_input({"toolArgs": text}) == text
    assert harness._extract_patch_text(text) == text


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        pytest.param({"tool_input": {"command": "ls -la"}}, ["ls -la"], id="D1-command"),
        pytest.param({"tool_input": {"cmd": "whoami"}}, ["whoami"], id="D1-cmd-alias"),
        pytest.param({"toolArgs": json.dumps({"command": "git status"})}, ["git status"], id="D1-toolArgs-json"),
        # Grok の camelCase toolInput を落とすと PreToolUse が全拒否になる。
        pytest.param({"toolInput": {"command": _NO_VERIFY}}, [_NO_VERIFY], id="D1-toolInput"),
        # 先勝ちで command だけ返すと、無害な command を足すだけで cmd が外れる（実測: 4 フックが exit 0）。
        pytest.param(
            {"tool_input": {"command": "echo safe", "cmd": _NO_VERIFY}}, ["echo safe", _NO_VERIFY], id="D1-both"
        ),
        pytest.param({}, [], id="D2-no-container"),
        pytest.param({"tool_input": {}}, [], id="D2-dict-without-command"),
        pytest.param({"tool_input": "echo hi"}, ["echo hi"], id="D3-string"),
        pytest.param({"tool_input": "{not-json"}, ["{not-json"], id="D3-malformed-json-string"),
        pytest.param({"tool_input": {"command": ""}}, [], id="D3-empty-string"),
        # 要素だけでは無害に見える argv も、結合した 1 文字列でフラグが git commit の引数として読める。
        pytest.param(
            {"tool_input": {"command": ["git", "commit", "--no-verify"]}},
            ["git", "commit", "--no-verify", _NO_VERIFY],
            id="D4-argv-also-yields-joined",
        ),
        pytest.param({"tool_input": ["rm", "", "ruff.toml"]}, ["rm", "ruff.toml", "rm '' ruff.toml"], id="D4-bare-argv"),
        # 要素が 1 つなら結合しても引用が付くだけなので返さない。
        pytest.param({"tool_input": {"command": ["git status"]}}, ["git status"], id="D5-single-element"),
        pytest.param({"tool_input": {"command": ["git", 1, "status"]}}, ["git", "status"], id="D5-non-string-item"),
        pytest.param(
            {"tool_input": [{"command": "ls"}, {"command": _NO_VERIFY}]}, ["ls", _NO_VERIFY], id="D5-list-of-dicts"
        ),
        pytest.param({"tool_input": [["rm", "x"]]}, ["rm", "x", "rm x"], id="D5-nested-argv"),
        # 先勝ちで 1 キーだけ見ると後続キーの危険なコマンドを素通りさせる（実測: 2 フックが exit 0）。
        pytest.param(
            {
                "tool_input": {"command": "echo safe"},
                "toolInput": {"command": "echo safe2"},
                "toolArgs": {"command": _NO_VERIFY},
                "tool_args": {"command": "echo safe3"},
            },
            ["echo safe", "echo safe2", _NO_VERIFY, "echo safe3"],
            id="D6-every-container-key",
        ),
        pytest.param({"tool_input": {"command": 1}}, [], id="D7-non-string-command"),
        pytest.param({"tool_input": [1, 2]}, [], id="D7-list-of-numbers"),
    ],
)
def test_iter_bash_commands(payload: dict, expected: list[str]) -> None:
    """D1, D2, D3, D4, D5, D6, D7: 全コンテナキー・全フィールド別名・list 形状から command を取り出し、argv は結合も返す。"""
    assert list(harness.iter_bash_commands(payload)) == expected


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        # フラット化すると「同じ 1 コマンドの別表現」と「別コマンド」を区別できない。
        pytest.param({"tool_input": [{"command": "ls"}, {"cmd": "pwd"}]}, [("ls",), ("pwd",)], id="D3-singletons"),
        pytest.param(
            {"tool_input": {"command": ["git", "commit", "-m", "fix: git commit"]}},
            [("git", "commit", "-m", "fix: git commit", "git commit -m 'fix: git commit'")],
            id="D4-argv-is-one-group",
        ),
        pytest.param(
            {"tool_input": ["git commit -m a", "git commit -m b"]},
            [("git commit -m a", "git commit -m b", "'git commit -m a' 'git commit -m b'")],
            id="D4-flat-strings-one-group",
        ),
        pytest.param(
            {"tool_input": [["git", "commit", "-m", "a"], ["git", "commit", "-m", "b"]]},
            [("git", "commit", "-m", "a", "git commit -m a"), ("git", "commit", "-m", "b", "git commit -m b")],
            id="D5-nested-argv-separate-groups",
        ),
        pytest.param(
            {"tool_input": {"command": "echo safe"}, "toolArgs": {"command": ["git", "commit", "--no-verify"]}},
            [("echo safe",), ("git", "commit", "--no-verify", _NO_VERIFY)],
            id="D6-group-per-container-key",
        ),
    ],
)
def test_iter_bash_command_groups(payload: dict, expected: list[tuple[str, ...]]) -> None:
    """D3, D4, D5, D6: argv 配列は（要素…, 結合）の 1 グループ、文字列は 1 要素グループになり、平坦化が iter_bash_commands。"""
    groups = list(harness.iter_bash_command_groups(payload))

    assert groups == expected
    assert list(harness.iter_bash_commands(payload)) == [command for group in groups for command in group]


@pytest.mark.parametrize(
    "argv",
    [
        ["git", "commit", "-m", "a b"],
        ["echo", "it's"],
        ["echo", 'say "hi"'],
        ["printf", "a\nb", "line1\nline2"],
        ["echo", "$HOME", "`id`", "$(id)"],
        ["echo", "日本語", "é​"],
        ["echo", "", "x"],
        ["echo", "a;b", "c&&d", "e|f", "#g"],
        ["x", "\\"],
    ],
)
def test_joined_command_round_trips_to_the_argv(argv: list[str]) -> None:
    """D4: 結合文字列は ``shlex.split`` で元の argv に戻る（引用が 1 語を保つ）。"""
    group = next(harness.iter_bash_command_groups({"tool_input": {"command": argv}}))

    assert shlex.split(group[-1]) == argv


@pytest.mark.parametrize(
    ("tool_name", "expected"),
    [
        pytest.param("Read", True, id="E1-known-outside"),
        pytest.param("view", True, id="E1-alias-outside"),
        pytest.param("Write", False, id="E2-known-inside"),
        pytest.param("apply_patch", False, id="E2-alias-inside"),
        pytest.param("mcp__fs__write", False, id="E3-unknown"),
        pytest.param("", False, id="E3-empty"),
    ],
)
def test_is_known_tool_outside(tool_name: str, expected: bool) -> None:
    """E1, E2, E3: 既知かつ scope 外のツールだけ True、scope 内と特定できない名前は False（検査側へ倒す）。"""
    assert harness.is_known_tool_outside(tool_name, frozenset({"write", "edit"})) is expected


_PATCH = "*** Begin Patch\n*** Add File: new.py\n+x = 1\n*** Update File: mod.py\n@@\n*** Delete File: old.py\n*** End Patch"


# 判定不能は None（fail-closed）。空リストへ丸めると呼び出し側（config_protection）が
# 「対象ファイルが 1 つも無い書き込み」として静かに許可する（誤検出 > 誤通過）。
@pytest.mark.parametrize(
    ("tool_name", "tool_input", "expected"),
    [
        pytest.param("apply_patch", {"input": _PATCH}, ["new.py", "mod.py", "old.py"], id="F1-dict-add-update-delete"),
        pytest.param("apply_patch", "*** Update File: /tmp/e.txt\n@@\n", ["/tmp/e.txt"], id="F1-raw-string"),
        pytest.param("apply_patch", json.dumps({"input": _PATCH}), ["new.py", "mod.py", "old.py"], id="F1-json-string"),
        # ツール名の表記ゆれで保護対象が漏れないよう、パッチは内容ベースでも検出する
        pytest.param("edit", "*** Update File: model.json\n@@\n", ["model.json"], id="F1-other-name-raw"),
        pytest.param("unknown-tool", {"input": _PATCH}, ["new.py", "mod.py", "old.py"], id="F1-other-name-dict"),
        pytest.param(
            "Edit", json.dumps({"input": "*** Update File: eslint.config.js\n"}), ["eslint.config.js"], id="F1-other-json"
        ),
        pytest.param("apply_patch", {"input": "garbage"}, None, id="F2-without-markers"),
        pytest.param("apply_patch", "{not valid json", None, id="F2-malformed-json-without-markers"),
        pytest.param("apply_patch", {"input": None}, None, id="F2-input-none"),
        pytest.param("apply_patch", {}, None, id="F2-input-missing"),
        pytest.param("apply_patch", json.dumps({"input": 123}), None, id="F2-json-non-string-input"),
        pytest.param("apply_patch", None, None, id="F2-none"),
        pytest.param("apply_patch", 123, None, id="F2-int"),
        pytest.param("apply_patch", [{"input": "garbage"}], None, id="F2-list-undecidable"),
        pytest.param("apply_patch", [], None, id="F2-empty-list"),
        # マーカーが無ければパス候補として扱う。誤ブロックの抑止は呼び出し側の basename・repo 判定が担う。
        pytest.param("Write", "ruff.toml", ["ruff.toml"], id="F3-bare-string"),
        pytest.param("edit", "echo *** not a patch ***", ["echo *** not a patch ***"], id="F3-without-markers"),
        pytest.param("str_replace_editor", "{not-json", ["{not-json"], id="F3-unparseable-json"),
        pytest.param("Edit", "", [], id="F3-empty-string"),
        pytest.param("Write", [{"file_path": "ruff.toml"}, {"file": "a.py"}], ["ruff.toml", "a.py"], id="F4-dicts"),
        pytest.param("Write", ["ruff.toml", "a.py"], ["ruff.toml", "a.py"], id="F4-strings"),
        pytest.param("Write", [], [], id="F4-empty-list"),
        pytest.param("Write", [{"file_path": "a.py"}, {"file_path": 1}], None, id="F4-element-undecidable"),
        pytest.param("Edit", {"file_path": "/a/b.py"}, ["/a/b.py"], id="F5-file_path"),
        pytest.param("Edit", {"file": "ruff.toml"}, ["ruff.toml"], id="F5-legacy-file"),
        # どちらが編集されるかは実行前に確定できない。先勝ちだと無害な file_path で file が外れる。
        pytest.param("Edit", {"file_path": "new.py", "file": "old.py"}, ["new.py", "old.py"], id="F5-both-keys"),
        pytest.param("Write", {"file_path": ["ruff.toml", ["a.py"]]}, ["ruff.toml", "a.py"], id="F5-list-valued"),
        pytest.param("Write", {"file_path": ""}, [], id="F5-empty"),
        pytest.param("Write", {"file_path": 123}, None, id="F6-int"),
        pytest.param("Write", {"file_path": {"nested": "ruff.toml"}}, None, id="F6-dict"),
        pytest.param("Write", {"file_path": ["ruff.toml", 123]}, None, id="F6-mixed-list"),
        pytest.param("Bash", {"command": "ls"}, [], id="F7-no-path-key"),
        pytest.param("Edit", None, [], id="F8-none"),
        pytest.param("Edit", 123, [], id="F8-int"),
    ],
)
def test_extract_file_paths(tool_name: str, tool_input: object, expected: list[str] | None) -> None:
    """F1, F2, F3, F4, F5, F6, F7, F8: フィールド・生文字列・list・パッチマーカーから対象パスを取り出し、判定不能なら None を返す。"""
    assert harness.extract_file_paths(tool_name, tool_input) == expected


def test_container_scanning_is_the_single_source() -> None:
    """G1: コンテナキーの定義と全キー走査は harness の 1 か所だけに置く。

    フック側が走査を手書きすると片側だけ緩い状態が再発する（実測: 走査を
    手書きしていない 2 フックが複数コンテナキー payload を素通りさせた）。
    """
    assert config_protection.iter_tool_input_containers is harness.iter_tool_input_containers
    for module in (block_no_verify, bash_config_protection):
        assert module.iter_bash_commands is harness.iter_bash_commands
