# デシジョンテーブル
#
# A. 関数: claq.mem.cli.main
# | ID | argv[1]                 | 準備（引数・設定）            | ハンドラ                          | 期待値                                                        | 備考                                                   |
# |----|-------------------------|-------------------------------|-----------------------------------|---------------------------------------------------------------|--------------------------------------------------------|
# | A1 | 無し・-h・--help        | -                             | -                                 | HELP_TEXT、0                                                  |                                                        |
# | A2 | 未知（後続引数は任意）  | 引数を解析しない              | -                                 | 不明なコマンドを stderr、2                                    | オプションの誤りと取り違えさせない                     |
# | A3 | 既知                    | CommandError                  | -                                 | stderr 1 行、stdout 空、1、DB を作らない                      |                                                        |
# | A4 | 既知                    | 設定・ログ初期化で例外        | -                                 | 「設定/ログ初期化失敗」、stdout 空、1                         |                                                        |
# | A5 | 既知                    | 成功                          | CommandError・KnowledgeInputError | stderr 1 行だけ、stdout 空、1                                 | 入力の誤りはファイルへ記録しない                       |
# | A6 | 既知                    | 成功                          | その他の例外                      | 「コマンド X 失敗」1 行、stdout 空、1                         | 記録は FILE_ONLY で stderr に重複させない              |
# | A7 | context                 | 成功                          | 文字列を返す                      | SessionStart の JSON を stdout、0                             | 失敗時に JSON を出すと host が成功扱いにする           |
# | A8 | init                    | 成功                          | None を返す                       | stdout 空、0                                                  |                                                        |
# | A9 | -m 実行                 | -                             | -                                 | main の終了コードで SystemExit                                | launcher の runpy 経路                                 |
#
# B. 関数: claq.mem.cli._parse_options
# | ID | トークン                     | 期待値                              | 備考 |
# |----|------------------------------|-------------------------------------|------|
# | B1 | 位置引数・フラグ・値付き     | 3 種へ分離                          |      |
# | B2 | 値付きオプションの値が無い   | CommandError（値がありません）      |      |
# | B3 | 未知の - 始まり              | CommandError（不明なオプション）    |      |
#
# C. 関数: claq.mem.cli._read_stdin_json
# | ID | read_raw_stdin の結果         | 期待値                                | 備考                               |
# |----|-------------------------------|---------------------------------------|------------------------------------|
# | C1 | 空・空白だけ                  | 空 dict                               | tty・未接続・期限到達も空で返る    |
# | C2 | JSON object                   | その dict                             | read_raw_stdin を 1 回だけ呼ぶ     |
# | C3 | object 以外の JSON            | CommandError（object ではありません） |                                    |
# | C4 | 壊れた JSON                   | CommandError（JSON として読めません） |                                    |
# | C5 | 入れ子が深すぎ RecursionError | C4 と同じ CommandError                | JSON_PARSE_FAILURES                |
#
# D. 関数: claq.mem.cli._parse_args_and_stdin
# | ID | subcommand                       | 期待値                 | 備考                                         |
# |----|----------------------------------|------------------------|----------------------------------------------|
# | D1 | learn / context / handoff        | stdin を読む           | reads_stdin=True                             |
# | D2 | それ以外                         | stdin を読まない       | 閉じない pipe で待たされ誤警告が出るのを防ぐ |
#
# E. 関数: claq.mem.cli._check_positional_arity
# | ID | arity | 位置引数 | 期待値                                  | 備考                                  |
# |----|-------|----------|-----------------------------------------|---------------------------------------|
# | E1 | 0     | 1 つ以上 | CommandError（位置引数を取りません）    | init unexpected で DB を再作成しない  |
# | E2 | 1     | 無し     | CommandError（key を指定）              |                                       |
# | E3 | 1     | 2 つ以上 | CommandError（key を1つだけ）           |                                       |
# | E4 | None  | 複数     | 通す（search は連結して検索語にする）   |                                       |
# | E5 | 0 / 1 | 契約どおり | 通す                                  |                                       |
#
# F. 関数: claq.mem.cli._check_learn_options
# | ID | subcommand | --status | 期待値                                    | 備考                                                 |
# |----|------------|----------|-------------------------------------------|------------------------------------------------------|
# | F1 | learn      | あり     | CommandError（learn --status は指定できません） | ADR untrusted-input: CLI から authority を剥奪する |
# | F2 | list       | あり     | 通す                                      | 絞り込みとしては有効                                 |
#
# G. 関数: claq.mem.cli._check_supported_options
# | ID | オプション                      | 期待値                                     | 備考                                          |
# |----|---------------------------------|--------------------------------------------|-----------------------------------------------|
# | G1 | subcommand が受理しない         | CommandError（次のオプションを取りません） | promote --global が repo 側を昇格させない     |
# | G2 | --global と --repo を同時       | CommandError（同時に指定できません）       |                                               |
# | G3 | 受理するものだけ                | 通す                                       |                                               |
#
# H. 関数: claq.mem.cli._handle_init
# | ID | 既存 DB・sidecar | 期待値                                     | 備考 |
# |----|------------------|--------------------------------------------|------|
# | H1 | あり             | 行と sidecar を捨てて空の DB を作り直す    |      |
# | H2 | 無し             | 例外なく空の DB を作る                     |      |

"""claq.mem.cli のテスト（main・引数解析・init・SessionStart 契約・subcommand のオプション検証）"""

from __future__ import annotations

import json
import runpy
import sys
from pathlib import Path

import pytest

from claq.mem import cli, command_support
from claq.mem.command_support import CommandArgs
from claq.mem.database import Database
from claq.mem.knowledge_input import KnowledgeInputError

from ._support import _raising, _repo_row, _run_cli, _seed


class TestMain:
    """main の dispatch・終了コード・SessionStart の出力契約。"""

    @pytest.mark.parametrize("argv", [[], ["--help"], ["-h"]], ids=["A1-no-command", "A1-help", "A1-h"])
    def test_help_is_printed(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], argv: list[str]
    ) -> None:
        """A1: 引数なし・--help・-h は HELP_TEXT を出力する。"""
        monkeypatch.setattr(sys, "argv", ["python", *argv])
        assert cli.main() == 0
        assert "CLI Commands for mem" in capsys.readouterr().out

    @pytest.mark.parametrize(
        "extra", [[], ["--kind", "pitfall"], ["--help"]], ids=["A2-bare", "A2-with-option", "A2-with-help"]
    )
    def test_unknown_command_returns_2(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, extra: list[str]) -> None:
        """A2: 未知のコマンドは、続く引数によらず不明なコマンドとして exit_code=2 で報告すること。

        オプションの誤り（exit 1）として報告すると、``add --kind pitfall`` の誤りが ``learn`` の打ち間違いだと分からない。
        """
        _stdout, stderr, exit_code = _run_cli(monkeypatch, tmp_path, ["nonexistent", *extra])
        assert exit_code == 2
        assert "不明なコマンド: nonexistent" in stderr

    @pytest.mark.parametrize("command", ["context", "init"], ids=["context", "init"])
    @pytest.mark.parametrize(
        ("extra", "target", "error", "expected"),
        [
            ([], "settings", RuntimeError("設定失敗"), "設定/ログ初期化失敗: 設定失敗"),
            ([], "handler", RuntimeError("boom"), "コマンド {command} 失敗: boom"),
            ([], "handler", command_support.CommandError("bad handler input"), "bad handler input"),
            ([], "handler", KnowledgeInputError("bad knowledge input"), "bad knowledge input"),
            (["--unknown-option"], None, None, "不明なオプション: --unknown-option"),
            (["unexpected"], None, None, "{command} は位置引数を取りません: 'unexpected'"),
        ],
        ids=[
            "A4-settings-failure",
            "A6-handler-exception",
            "A5-handler-command-error",
            "A5-handler-knowledge-input-error",
            "A3-unknown-option",
            "A3-extra-positional",
        ],
    )
    def test_failure_reports_to_stderr_with_contract_exit_code(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        command: str,
        extra: list[str],
        target: str | None,
        error: Exception | None,
        expected: str,
    ) -> None:
        """A3, A4, A5, A6: どの失敗経路でも原因を stderr へ 1 行出し、stdout を空にして exit 1 で終え、DB を作らない。

        SessionStart で JSON を出すと Claude Code は成功扱いにして通知を出さないので、失敗時は出さない。
        typo の位置引数を無視すると `init unexpected` が exit 0 で DB を再作成し、呼出元が失敗を検知できない。
        """
        stub = _raising(error) if error is not None else None
        if target == "settings":
            monkeypatch.setattr(cli, "_load_settings_or_raise", stub)
        elif target == "handler":
            monkeypatch.setitem(cli._COMMANDS, command, cli._COMMANDS[command]._replace(handler=stub))

        stdout, stderr, exit_code = _run_cli(monkeypatch, tmp_path, [command, *extra])

        assert (stdout, exit_code) == ("", 1)
        assert stderr == expected.format(command=command) + "\n"
        if stub is not None:
            assert len(stub.calls) == 1
        assert not (tmp_path / "mem.db").exists()

    def test_creates_database_and_emits_session_start_json(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """A7: DB が無くても作成し、SessionStart 契約の JSON を stdout に出す。"""
        stdout, stderr, exit_code = _run_cli(monkeypatch, tmp_path, ["context"])
        assert (stderr, exit_code) == ("", 0)
        assert json.loads(stdout)["hookSpecificOutput"]["hookEventName"] == "SessionStart"
        assert (tmp_path / "mem.db").exists()

    def test_module_entrypoint_exits_with_main_result(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A9: ``-m`` 実行（launcher の runpy 経路）が main の終了コードで SystemExit すること。"""
        monkeypatch.setattr(sys, "argv", ["claq.mem.cli", "--help"])

        with pytest.raises(SystemExit) as excinfo:
            runpy.run_module("claq.mem.cli", run_name="__main__")

        assert excinfo.value.code == 0


class TestArgvAndStdin:
    """引数と stdin の解釈。"""

    def test_positionals_flags_and_values(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """B1: 位置引数・真偽フラグ・値付きオプションを分離する。"""
        monkeypatch.setattr(cli, "read_raw_stdin", lambda: "")
        args = cli._parse_args_and_stdin("search", ["pipefail", "--global", "--limit", "5"])
        assert args.positionals == ("pipefail",)
        assert args.flags == frozenset({"--global"})
        assert args.values == {"--limit": "5"}

    @pytest.mark.parametrize(
        ("argv", "match"),
        [(["--limit"], "--limit"), (["--bogus"], "不明なオプション")],
        ids=["B2-value-option-without-value", "B3-unknown-option"],
    )
    def test_parse_options_errors(self, argv: list[str], match: str) -> None:
        """B2, B3: 値付きオプションに値が無い・未知のオプションは CommandError。"""
        with pytest.raises(command_support.CommandError, match=match):
            cli._parse_options(argv)

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("", {}),
            ("   ", {}),
            ('{"cwd": "/tmp"}', {"cwd": "/tmp"}),
        ],
        ids=["C1-empty", "C1-blank", "C2-dict"],
    )
    def test_read_stdin_json_parses_bounded_reader_output(
        self, monkeypatch: pytest.MonkeyPatch, raw: str, expected: dict
    ) -> None:
        """C1, C2: read_raw_stdin() を 1 回だけ呼び、dict の JSON を返し、空は空 dict にする。

        sys.stdin.read() は EOF まで無期限ブロックしうる（context は launcher の in-process
        実行で host の実 pipe を直接読む）ため、到着と読み取り全体に上限を持つ
        read_raw_stdin() に委譲する。空文字列は tty・stdin 未接続・deadline 到達のいずれでも
        返る値で、原因ごとの分岐は test_stdin_io.py が検証済み。
        """
        calls: list[int] = []
        monkeypatch.setattr(cli, "read_raw_stdin", lambda: calls.append(1) or raw)
        assert cli._read_stdin_json() == expected
        assert calls == [1]

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [("[1, 2]", "JSON object ではありません"), ("{ broken", "JSON として読めません")],
        ids=["C3-non-dict", "C4-broken-json"],
    )
    def test_read_stdin_json_rejects_non_object(self, monkeypatch: pytest.MonkeyPatch, raw: str, expected: str) -> None:
        """C3, C4: JSON object として読めない stdin は CommandError にする（learn に「title は必須」と誤った文面を出さない）。"""
        monkeypatch.setattr(cli, "read_raw_stdin", lambda: raw)
        with pytest.raises(command_support.CommandError, match=expected):
            cli._read_stdin_json()

    def test_read_stdin_json_rejects_too_deep_json(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """C5: 深すぎる入れ子で JSON 解析が RecursionError を送出しても、不正 JSON と同じ CommandError にする。"""
        monkeypatch.setattr(cli, "read_raw_stdin", lambda: "[[[]]]")
        monkeypatch.setattr(cli.json, "loads", _raising(RecursionError("maximum recursion depth exceeded")))
        with pytest.raises(command_support.CommandError, match="JSON として読めません"):
            cli._read_stdin_json()

    @pytest.mark.parametrize(
        ("command", "reads_stdin"),
        [
            ("list", False),
            ("search", False),
            ("show", False),
            ("promote", False),
            ("forget", False),
            ("init", False),
            ("learn", True),
            ("context", True),
            ("handoff", True),
        ],
        ids=[
            "D2-list",
            "D2-search",
            "D2-show",
            "D2-promote",
            "D2-forget",
            "D2-init",
            "D1-learn",
            "D1-context",
            "D1-handoff",
        ],
    )
    def test_stdin_is_read_only_for_commands_that_use_it(
        self, monkeypatch: pytest.MonkeyPatch, command: str, reads_stdin: bool
    ) -> None:
        """D1, D2: stdin を使う subcommand だけが stdin を読む。

        全 subcommand で無条件に読むと、書き手が pipe を閉じない呼ばれ方で
        `list` / `search` / `show` まで STDIN_FIRST_BYTE_TIMEOUT ぶん待たされ
        （実測 2.10 秒）、さらに「stdin リダイレクト漏れの可能性」という
        渡すべき stdin が無い操作には誤った警告が出る。
        """
        calls: list[int] = []
        monkeypatch.setattr(cli, "read_raw_stdin", lambda: calls.append(1) or '{"probe": true}')

        args = cli._parse_args_and_stdin(command, [])

        assert calls == ([1] if reads_stdin else [])
        assert args.stdin_data == ({"probe": True} if reads_stdin else {})


class TestUsageErrors:
    """副作用より先に検出する usage error（位置引数の個数・learn --status・未対応/排他/不明なオプション）。"""

    @pytest.mark.parametrize(
        ("argv", "expected"),
        [
            (["learn", "unexpected"], "learn は位置引数を取りません: 'unexpected'"),
            (["list", "unexpected"], "list は位置引数を取りません: 'unexpected'"),
            (["handoff", "unexpected"], "handoff は位置引数を取りません: 'unexpected'"),
            (["show"], "key を指定してください"),
            (["promote"], "key を指定してください"),
            (["forget"], "key を指定してください"),
            (["show", "key", "extra"], "show は key を1つだけ指定してください: 'key extra'"),
            (["promote", "key", "extra"], "promote は key を1つだけ指定してください: 'key extra'"),
            (["forget", "key", "extra"], "forget は key を1つだけ指定してください: 'key extra'"),
            (["promote", "some-key", "--global"], "promote は次のオプションを取りません: --global"),
            (["show", "some-key", "--repo"], "show は次のオプションを取りません: --repo"),
            (["forget", "some-key", "--kind", "fact"], "forget は次のオプションを取りません: --kind"),
            (["init", "--json"], "init は次のオプションを取りません: --json"),
            (["list", "--global", "--repo"], "--global と --repo は同時に指定できません"),
            (["search", "alpha", "--global", "--repo"], "--global と --repo は同時に指定できません"),
            (["learn", "--status", "active"], "learn --status は指定できません"),
        ],
        ids=[
            "E1-learn",
            "E1-list",
            "E1-handoff",
            "E2-show",
            "E2-promote",
            "E2-forget",
            "E3-show",
            "E3-promote",
            "E3-forget",
            "G1-promote-global",
            "G1-show-repo",
            "G1-forget-kind",
            "G1-init-json",
            "G2-list",
            "G2-search",
            "F1-learn-status",
        ],
    )
    def test_usage_error_returns_1_without_touching_db(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, argv: list[str], expected: str
    ) -> None:
        """E1, E2, E3, G1, G2, F1: usage error は stderr 1 行と exit_code=1 で返し、DB を作らない。

        未対応オプションを黙って無視すると、`promote <key> --global` が repo 側のカードを
        昇格させ、利用者が指定した global 側は pending のまま残る。排他チェックが
        `_collect_list_rows` にしか無いと、それを呼ばない経路では素通りする。
        ``learn --status`` を受け付けると caller が書くだけで注入を自己承認できる（ADR untrusted-input）。
        """
        stdout, stderr, exit_code = _run_cli(monkeypatch, tmp_path, argv)
        assert (stdout, exit_code) == ("", 1)
        assert stderr.startswith(expected)
        assert len(stderr.splitlines()) == 1
        assert not (tmp_path / "mem.db").exists()

    def test_search_still_accepts_multiple_positionals(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """E4: search は複数 positional を検索語として連結する既存契約を維持する（回帰防止）。"""
        _seed(tmp_path, key="multi-word-hit", title="two words here")

        stdout, _stderr, exit_code = _run_cli(monkeypatch, tmp_path, ["search", "two", "words"])

        assert exit_code == 0
        assert "multi-word-hit" in stdout

    @pytest.mark.parametrize(
        ("command", "positionals"),
        [("init", ()), ("show", ("some-key",))],
        ids=["E5-arity-0", "E5-arity-1"],
    )
    def test_arity_matching_contract_passes(self, command: str, positionals: tuple[str, ...]) -> None:
        """E5: 契約どおりの個数の位置引数は通す。"""
        assert cli._check_positional_arity(command, CommandArgs(positionals=positionals)) is None

    def test_supported_options_are_accepted(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """G3, F2: 対応済みオプションは通り、list の --status は絞り込みとして受け付ける。"""
        argv = ["list", "--global", "--status", "pending", "--limit", "3"]
        _stdout, _stderr, exit_code = _run_cli(monkeypatch, tmp_path, argv)
        assert exit_code == 0


class TestInit:
    """init コマンド（DB 再作成）。"""

    def test_recreates_database_dropping_old_rows(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """H1, A8: 既存 DB と sidecar を破棄して空の DB を作り直す。"""
        db_path = tmp_path / "mem.db"
        with Database(db_path) as db:
            db.upsert_repo(_repo_row("old", "key-old", "/tmp/old"))
        for suffix in ("-wal", "-shm", "-journal"):
            (tmp_path / f"mem.db{suffix}").write_text("stale", encoding="utf-8")

        assert _run_cli(monkeypatch, tmp_path, ["init"]) == ("", "", 0)
        for suffix in ("-wal", "-shm", "-journal"):
            assert not (tmp_path / f"mem.db{suffix}").exists()
        with Database(db_path) as db:
            assert db.list_repos() == []

    def test_creates_database_when_nothing_exists(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """H2: DB も sidecar も無い状態でも例外を出さず、空の DB を作る。"""
        assert _run_cli(monkeypatch, tmp_path, ["init"]) == ("", "", 0)
        with Database(tmp_path / "mem.db") as db:
            assert db.list_repos() == []
