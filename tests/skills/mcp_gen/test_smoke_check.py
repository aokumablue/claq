# デシジョンテーブル
#
# A. 関数: smoke_check._walk_keys
# | ID | スキーマの形                          | 期待値             | 備考                                   |
# |----|---------------------------------------|--------------------|----------------------------------------|
# | A1 | properties 直下の引数名 `title`       | キーとして数えない | `key == "properties"` は値の子だけ辿る |
# | A2 | 入れ子の dict と list の中の anyOf    | 数える             | dict / list の両分岐                   |
#
# B. 定数: smoke_check.DOCSTRING_SECTION_PATTERN
# | ID | 説明の文面                 | 期待値   | 備考       |
# |----|----------------------------|----------|------------|
# | B1 | 行単独の `Args:`           | 当たる   | 節の漏れ   |
# | B2 | 文中の `Args`              | 当たらない |          |
#
# C. 定数: smoke_check.TOOL_NAME_PATTERN
# | ID | ツール名                               | 期待値   | 備考 |
# |----|----------------------------------------|----------|------|
# | C1 | 英小文字・数字・`_`                    | 当たる   |      |
# | C2 | `.`・大文字・`-`・数字始まり           | 当たらない |    |
#
# D. 軸: smoke_check.py と smoke_static.py の import
# | ID | ファイル        | 期待値                                            | 備考 |
# |----|-----------------|---------------------------------------------------|------|
# | D1 | 両ファイル      | smoke_check は標準ライブラリ + 設定 + smoke_static、smoke_static は標準ライブラリだけ | |
#
# E. 関数: smoke_check.test_settings_are_known（_missing_expectations を含む）
# | ID | 設定                                            | 期待値                       | 備考                              |
# |----|-------------------------------------------------|------------------------------|-----------------------------------|
# | E1 | 両スケルトンの smoke_config                     | 通る                         |                                   |
# | E2 | 必須（HAPPY_*）の欠落                           | 欠けた名前を名指しで落とす   | REQUIRED_SETTINGS                 |
# | E3 | 知らない名前（綴り誤り）                        | その名前を名指しで落とす     | OPTIONAL_SETTINGS の外            |
# | E4 | 有効にした検査の対の期待値が無い・空            | 期待値の名前を名指しで落とす | PAIRED_SETTINGS                   |
# | E5 | PAGED_CHANGED_ARGS が PAGED_ARGS と同じ         | PAGED_CHANGED_ARGS を名指し  |                                   |
# | E6 | MRTR のケースのキー欠落・dict でない            | 欠けたキー・添字を名指し     | MRTR_CASE_KEYS                    |
# | E7 | MRTR のケースの expected_text が空              | 「expected_text が空」で落とす | `elif not case["expected_text"]` |
# | E8 | MRTR のケースが完全                             | 通る                         |                                   |
# | E9 | 任意の名前を省略                                | 既定値になる                 | cfg = 既定値 + 定義               |
#
# F. 関数: smoke_check._spawn
# | ID | SERVER_ENV         | 期待値                       | 備考 |
# |----|--------------------|------------------------------|------|
# | F1 | 値あり             | 子プロセスの環境変数へ足す   |      |
#
# G. 関数: smoke_check._assert_server_has_mcp
# | ID | サーバの stderr の末尾                    | 期待値                                   | 備考 |
# |----|-------------------------------------------|------------------------------------------|------|
# | G1 | ModuleNotFoundError と mcp を含む         | interpreter を名指しして落とす           |      |
# | G2 | どちらかを含まない                        | 何もしない                               |      |
#
# H. 関数: smoke_check._assert_tool_follows_design
# | ID  | ツール定義                                        | READ_ONLY_SERVER | 期待値                         | 備考                          |
# |-----|---------------------------------------------------|------------------|--------------------------------|-------------------------------|
# | H1  | 規則どおり（readOnlyHint=True）                   | 真               | 通る                           |                               |
# | H2  | 名前が TOOL_NAME_PATTERN に外れる                 | 真               | 名前の書式で落とす             |                               |
# | H3  | 名前が MAX_TOOL_NAME_LENGTH を超える              | 真               | 長すぎで落とす                 |                               |
# | H4  | description が無い                                | 真               | 空で落とす                     | `or ""`                       |
# | H5  | description に docstring の節                     | 真               | docstring 漏れで落とす         |                               |
# | H6  | outputSchema が無い                               | 真               | outputSchema で落とす          |                               |
# | H7  | inputSchema が閉じていない                        | 真               | guard 未登録で落とす           |                               |
# | H8  | inputSchema に禁止キー                            | 真               | 残ったキーを名指し             | FORBIDDEN_INPUT_SCHEMA_KEYS   |
# | H9  | 注釈が無い                                        | 真               | readOnlyHint=True を求めて落とす | `or {}`                     |
# | H10 | readOnlyHint=True と destructiveHint              | 真               | 置き違いの注釈を名指し         |                               |
# | H11 | 注釈が無い                                        | 偽               | 通る                           | 書き込みツールを持つサーバ    |
#
# I. 関数: smoke_check.test_tool_definitions_follow_design
# | ID | tools/list の件数   | 期待値                               | 備考 |
# |----|---------------------|--------------------------------------|------|
# | I1 | MAX_TOOLS を超える  | 件数と上限を書いて落とす             |      |
# | I2 | MAX_TOOLS 以下      | 各ツールを H の規則で検査する        |      |
#
# J. 関数: smoke_check._require（任意の検査の入口）
# | ID | 設定                 | 期待値                                         | 備考 |
# |----|----------------------|------------------------------------------------|------|
# | J1 | 任意の検査の設定なし | サーバを起動せず unittest.SkipTest（設定名つき） | 6 検査 |
#
# K. 関数: smoke_check.test_unknown_field_gets_suggestion
# | ID | FIELDS_TOOL の公開   | 期待値                                       | 備考                 |
# |----|----------------------|----------------------------------------------|----------------------|
# | K1 | 未公開               | tools/list で名指しして落とす                | 空振り合格をさせない |
# | K2 | 公開・提案を含む     | 通る                                         |                      |
#
# L. 関数: smoke_check.sdk_protocol_warning
# | ID | 子プロセス                         | 期待値                                 | 備考 |
# |----|------------------------------------|----------------------------------------|------|
# | L1 | 成功・版が違う                     | 新しい版を書いた警告                   |      |
# | L2 | 成功・版が同じ                     | None                                   |      |
# | L3 | 失敗（SDK を読めない）             | None                                   | 起動の検査が落とす |
# | L4 | 時間切れ                           | 確かめられなかったことの警告           |      |
#
# M. 関数: smoke_check.main（_run_check を含む）
# | ID | 状況                                         | 期待値                                              | 備考 |
# |----|----------------------------------------------|-----------------------------------------------------|------|
# | M1 | PASS・FAIL・SKIP が混じる                    | 検査ごとに表示し、FAIL があれば 1                   |      |
# | M2 | PASS と SKIP だけ                            | 0                                                   |      |
# | M3 | 設定の検査が落ちる                           | 他の検査を回さず 1                                  |      |
# | M4 | SDK の版の警告がある                         | 最後に WARN、終了コードは変えない                   |      |
# | M5 | 検査が SmokeWarning と別の警告を出す         | SmokeWarning は WARN 行、別の警告は showwarning へ  |      |
# | M6 | CHECKS                                       | 設定の検査以外の全ての検査を含む                    |      |
# | M7 | 検査が AssertionError 以外の例外で落ちる     | その検査を「FAIL 名: 型: 内容（発生箇所 file:line 行）」と直す先・traceback で表示し、残りを続けて 1 | 生成先に無い道具（pytest）を案内しない |
#
# N. 関数: smoke_check._exchange・_stop・_read_result（サーバとの入出力。偽のプロセスで確かめる）
# | ID | 状況                                                    | 期待値                                              | 備考                         |
# |----|---------------------------------------------------------|-----------------------------------------------------|------------------------------|
# | N1 | 空行・id の無い通知を挟んで全応答が揃う                 | id → 応答を返し、要求を 1 行ずつ書いて最後に stdin を閉じる | `if not stripped`・`"id" in` |
# | N2 | 応答が足りないまま時間切れ                              | 件数・終了と時間切れの両方の調べる先・stderr を書いて落とす | `assert got_all`     |
# | N3 | stderr が mcp の ModuleNotFoundError                    | 件数より先に interpreter を名指しして落とす         | `_assert_server_has_mcp`     |
# | N4 | サーバが 10 秒で終わらない                              | kill する                                           | TimeoutExpired               |
# | N5 | _read_result の stdout に空行の後の応答                 | 最初の応答の result                                 |                              |
# | N6 | _read_result の stdout が応答なしで閉じる               | 終了の調べる先（時間切れは書かない）と stderr を書いて落とす | `for line in`        |
# | N7 | _read_result の stdout が閉じも返りもしない             | 時間切れの調べる先を書いて落とす（stderr は読まない） | `thread.is_alive()`  |
# | N8 | 応答が足りないまま stdout が閉じる（サーバが終了）      | 時間切れまで待たずにすぐ落ちる                      | `reader.join`        |
# | N9 | _send の stdin が壊れている（サーバが先に終了）         | 例外にせず戻る（失敗は応答の欠落として読み取り側が書く） | `BrokenPipeError`    |
# | N10 | _stop の stdin を閉じるとき壊れている                   | 例外にせず、終了を待って終わる                      | `BrokenPipeError`    |
# | N11 | 起動直後に mcp を import できず落ちたサーバへ書く       | BrokenPipe を漏らさず、mcp 未導入を名指しして落とす | `_assert_server_has_mcp` |
#
# O. 関数: smoke_check.elicit_round_trip
# | ID | 事前呼び出し・1 往復目・応答                             | 期待値                                                     | 備考                        |
# |----|----------------------------------------------------------|------------------------------------------------------------|-----------------------------|
# | O1 | setup 成功・input_required・accept                       | content と requestState を付け、別の id で再送して最終結果 | 終わりにサーバを止める      |
# | O2 | setup なし・input_required・decline                      | content を付けずに再送                                     | `action == "accept"` が偽   |
# | O3 | setup が isError                                         | 事前呼び出しの失敗で落とし、サーバを止める                 | finally                     |
# | O4 | 1 往復目が input_required でない                         | 落とす                                                     |                             |
#
# P. 関数: smoke_check.test_protocol_surface
# | ID | 応答                                                  | 期待値                       | 備考                    |
# |----|-------------------------------------------------------|------------------------------|-------------------------|
# | P1 | 仕様どおり（INVALID_TOOL も公開）                     | 通る                         |                         |
# | P2 | INVALID_TOOL を設定しない                             | 公開を確かめない             | `if cfg.INVALID_TOOL`   |
# | P3 | 版が無い・ツールが空・INVALID_TOOL が未公開・ttlMs 0・cacheScope が不正・順序が揺れる | 落とす | 各 assert |
# | P4 | structuredContent が HAPPY_EXPECTED_STRUCTURED と違う | 設定名・期待値・実際の値・直す先を書いて落とす | SKILL.md の「FAIL の文面には直し方」 |
# | P5 | HAPPY_TOOL の呼び出しが isError                       | ツール名・エラー文・直す先（HAPPY_ARGS / server.py）を書いて落とす | SKILL.md の「FAIL の文面には直し方」 |
#
# Q. 関数: smoke_check.test_unknown_argument_is_rejected
# | ID | 結果                              | 期待値   | 備考 |
# |----|-----------------------------------|----------|------|
# | Q1 | isError で未知の引数を名指し      | 通る     |      |
# | Q2 | 受け付けた / 名指しが無い         | 落とす   |      |
#
# R. 関数: smoke_check.test_text_mirrors_structured_content
# | ID | text                                       | 期待値   | 備考 |
# |----|--------------------------------------------|----------|------|
# | R1 | structuredContent の詰めた JSON・予算内    | 通る     |      |
# | R2 | 字下げ付き / 予算超え                      | 落とす   |      |
# | R3 | HAPPY_TOOL の呼び出しが isError            | P5 と同じ文面で落とす | 想定外例外（KeyError）にしない |
#
# S. 関数: smoke_check.test_tool_error_reaches_the_model
# | ID | 応答                                                         | 期待値 | 備考                         |
# |----|--------------------------------------------------------------|--------|------------------------------|
# | S1 | isError で期待の文面が届く                                   | 通る   |                              |
# | S2 | 未公開・プロトコルエラー・isError が偽・引数検証で弾く・文面が届かない | 落とす | ToolError の経路を確かめる |
#
# T. 関数: smoke_check.test_resource_is_served・test_prompt_is_served
# | ID | 応答                                          | 期待値 | 備考                 |
# |----|-----------------------------------------------|--------|----------------------|
# | T1 | リソースの本文が期待どおり・ttlMs > 0         | 通る   |                      |
# | T2 | リソースの本文が違う / ttlMs 0                | 落とす |                      |
# | T3 | プロンプトの本文が期待どおり / 違う           | 通る / 落とす | ttlMs は見ない |
#
# U. 関数: smoke_check.test_paging_round_trip
# | ID | 応答                                                                  | 期待値                                  | 備考                       |
# |----|-----------------------------------------------------------------------|-----------------------------------------|----------------------------|
# | U1 | 続きが別プロセスで取れ、改ざんと条件変更を拒む（cursor の末尾 AA / それ以外） | 通り、改ざんは末尾を BB / AA にして送る | `cursor.endswith("AA")` |
# | U2 | 1 ページ目が isError・next_cursor が無い・予算超え                    | 落とす                                  |                            |
# | U3 | 2 ページ目が isError・空・重複                                        | 落とす                                  |                            |
# | U4 | 改ざん・条件変更の cursor を受け付ける / 拒否に文面が無い             | 落とす                                  |                            |
#
# V. 関数: smoke_check.test_mrtr_round_trips
# | ID | 再送の結果                         | 期待値                                   | 備考 |
# |----|------------------------------------|------------------------------------------|------|
# | V1 | 全ケースが期待どおり               | 通り、ケースの値を elicit_round_trip へ渡す |    |
# | V2 | isError / text が期待と違う        | ツールと応答を書いて落とす               |      |

"""smoke_check.py（実起動の適合検査）のうち、サーバを起動せずに確かめられる部分のテスト。

サーバとの入出力（_exchange・elicit_round_trip）は偽のプロセスで、検査本体は _exchange と
elicit_round_trip を差し替えて確かめる。実際のサーバの起動（_spawn の子プロセス）は、mcp を入れた
環境で生成先のサーバに対して実行して確かめる。
"""

from __future__ import annotations

import ast
import io
import json
import subprocess
import sys
import threading
import time
import types
import unittest
import warnings
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from ._support import _MINIMAL_SETTINGS, _OVERLAY, _TEMPLATE, _config, _load_smoke_check


def _no_spawn(*args: Any, **kwargs: Any) -> Any:
    """サーバの起動の代わりに置き、呼ばれたら落とす（SKIP する検査が起動しないことを確かめる）。"""
    raise AssertionError("SKIP するはずの検査がサーバを起動しました")


def _tool(**overrides: Any) -> dict[str, Any]:
    """設計規則どおりのツール定義に overrides を上書きした定義を作る（値が None の項目は消す）。"""
    tool: dict[str, Any] = {
        "name": "orders_search",
        "description": "注文を探す。",
        "outputSchema": {"type": "object"},
        "inputSchema": {"type": "object", "properties": {"q": {"type": "string"}}, "additionalProperties": False},
        "annotations": {"readOnlyHint": True},
    }
    tool.update(overrides)
    return {key: value for key, value in tool.items() if value is not None}


def _main_with(module: types.ModuleType, monkeypatch: pytest.MonkeyPatch, *checks: Any, sdk: str | None = None) -> int:
    """CHECKS と SDK の版の警告を差し替えて main を実行し、終了コードを返す。"""
    monkeypatch.setattr(module, "CHECKS", checks)
    monkeypatch.setattr(module, "sdk_protocol_warning", lambda: sdk)
    return module.main()


def _fake_run(returncode: int, stdout: str) -> Any:
    """subprocess.run の代わりに固定の結果を返す関数を作る。"""

    def run(*args: Any, **kwargs: Any) -> Any:
        """固定の完了結果を返す。"""
        return types.SimpleNamespace(returncode=returncode, stdout=stdout)

    return run


def test_walk_keys_skips_argument_names(smoke_check: types.ModuleType) -> None:
    """A1: 引数名としての `title` は、禁止キーとして数えない。"""
    schema = {"type": "object", "properties": {"title": {"type": "string"}}}
    assert "title" not in set(smoke_check._walk_keys(schema))


def test_walk_keys_finds_nested_keys(smoke_check: types.ModuleType) -> None:
    """A2: 入れ子の dict と list の中のキーも数える。"""
    assert "anyOf" in set(smoke_check._walk_keys({"properties": {"x": {"anyOf": [{"$ref": "#/a"}]}}}))


@pytest.mark.parametrize(("text", "found"), [("説明。\n\nArgs:\n    x: 値\n", True), ("使う場面: Args の値を確かめるとき", False)], ids=["B1-heading", "B2-in-sentence"])
def test_docstring_section_pattern(smoke_check: types.ModuleType, text: str, found: bool) -> None:
    """B1, B2: docstring の節見出しが行単独で説明へ漏れたときだけ当たる。"""
    assert bool(smoke_check.DOCSTRING_SECTION_PATTERN.search(text)) is found


@pytest.mark.parametrize(
    ("name", "ok"),
    [("orders_search", True), ("orders.search", False), ("OrdersSearch", False), ("orders-search", False), ("1orders", False)],
    ids=["C1-snake", "C2-dot", "C2-upper", "C2-hyphen", "C2-digit-first"],
)
def test_tool_name_pattern(smoke_check: types.ModuleType, name: str, ok: bool) -> None:
    """C1, C2: ツール名は英小文字で始まり、英小文字・数字・`_` だけを許す。"""
    assert bool(smoke_check.TOOL_NAME_PATTERN.match(name)) is ok


@pytest.mark.parametrize(("name", "allowed"), [("smoke_check.py", {"smoke_config", "smoke_static"}), ("smoke_static.py", set())], ids=["D1-check", "D1-static"])
def test_smoke_modules_import_only_stdlib(name: str, allowed: set[str]) -> None:
    """D1: smoke_check.py は標準ライブラリと設定モジュール・smoke_static だけを、smoke_static.py は標準ライブラリだけを import する。"""
    tree = ast.parse((_TEMPLATE / name).read_text(encoding="utf-8"))
    imported = {
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import | ast.ImportFrom)
        for alias in (node.names if isinstance(node, ast.Import) else [ast.alias(node.module or "")])
    }
    assert imported - allowed <= set(sys.stdlib_module_names) | {"__future__"}


@pytest.mark.parametrize("skeleton", [_TEMPLATE, _OVERLAY], ids=["E1-template", "E1-overlay"])
def test_settings_known_pass(monkeypatch: pytest.MonkeyPatch, skeleton: Path) -> None:
    """E1: 両スケルトンの設定は、知らない名前を持たず、有効にした検査の期待値を揃えている。"""
    _load_smoke_check(monkeypatch, _config(skeleton / "smoke_config.py")).test_settings_are_known()


@pytest.mark.parametrize(
    ("settings", "named"),
    [
        ({key: value for key, value in _config(_TEMPLATE / "smoke_config.py").items() if key != "HAPPY_ARGS"}, "HAPPY_ARGS"),
        ({**_config(_TEMPLATE / "smoke_config.py"), "PAGE_TOOL": "orders_search"}, "PAGE_TOOL"),
        ({**_MINIMAL_SETTINGS, "INVALID_TOOL": "t"}, "INVALID_EXPECTED_MESSAGE"),
        ({**_MINIMAL_SETTINGS, "INVALID_TOOL": "t", "INVALID_EXPECTED_MESSAGE": ""}, "INVALID_EXPECTED_MESSAGE"),
        ({**_MINIMAL_SETTINGS, "RESOURCE_URI": "config://x"}, "RESOURCE_EXPECTED_SUBSTRING"),
        ({**_MINIMAL_SETTINGS, "PROMPT_NAME": "p"}, "PROMPT_EXPECTED_SUBSTRING"),
        ({**_MINIMAL_SETTINGS, "FIELDS_TOOL": "t", "FIELDS_EXPECTED_SUGGESTION": "a.b"}, "FIELDS_BAD_ARGS"),
        ({**_MINIMAL_SETTINGS, "FIELDS_TOOL": "t", "FIELDS_BAD_ARGS": {"fields": ["x"]}}, "FIELDS_EXPECTED_SUGGESTION"),
        ({**_MINIMAL_SETTINGS, "PAGED_TOOL": "t", "PAGED_CHANGED_ARGS": {"a": 2}}, "PAGED_ARGS"),
        ({**_MINIMAL_SETTINGS, "PAGED_TOOL": "t", "PAGED_ARGS": {"a": 1}}, "PAGED_CHANGED_ARGS"),
        ({**_MINIMAL_SETTINGS, "PAGED_TOOL": "t", "PAGED_ARGS": {"a": 1}, "PAGED_CHANGED_ARGS": {"a": 2}, "CURSOR_ERROR_SUBSTRING": ""}, "CURSOR_ERROR_SUBSTRING"),
        ({**_MINIMAL_SETTINGS, "PAGED_TOOL": "t", "PAGED_ARGS": {"a": 1}, "PAGED_CHANGED_ARGS": {"a": 1}}, "PAGED_CHANGED_ARGS"),
        ({**_MINIMAL_SETTINGS, "MRTR_CASES": [{"tool": "t", "arguments": {}, "action": "decline", "expected_is_error": False}]}, r"\['expected_text'\]"),
        ({**_MINIMAL_SETTINGS, "MRTR_CASES": [{"arguments": {}, "action": "decline", "expected_is_error": False, "expected_text": "x"}]}, r"\['tool'\]"),
        ({**_MINIMAL_SETTINGS, "MRTR_CASES": ["not a case"]}, r"MRTR_CASES\[0\]"),
        ({**_MINIMAL_SETTINGS, "MRTR_CASES": [{"tool": "t", "arguments": {}, "action": "decline", "expected_is_error": False, "expected_text": ""}]}, "expected_text が空"),
    ],
    ids=[
        "E2-missing-required",
        "E3-typo",
        "E4-invalid-missing",
        "E4-invalid-empty",
        "E4-resource",
        "E4-prompt",
        "E4-fields-bad-args",
        "E4-fields-suggestion",
        "E4-paged-args",
        "E4-paged-changed",
        "E4-cursor-substring-empty",
        "E5-paged-unchanged",
        "E6-mrtr-no-text",
        "E6-mrtr-no-tool",
        "E6-mrtr-not-dict",
        "E7-mrtr-empty-text",
    ],
)
def test_settings_problem_is_named(monkeypatch: pytest.MonkeyPatch, settings: dict[str, Any], named: str) -> None:
    """E2, E3, E4, E5, E6, E7: 必須の欠落・知らない名前・有効にした検査の期待値の欠落や空は、名指しで落とす（空文字はどの文面にも含まれ、検査が必ず通る）。"""
    module = _load_smoke_check(monkeypatch, settings)
    with pytest.raises(AssertionError, match=named):
        module.test_settings_are_known()


def test_complete_mrtr_case_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    """E8: 必須のキーが揃い、expected_text が空でない MRTR のケースは通す。"""
    case = {"tool": "items_delete", "arguments": {"item_id": "item-1"}, "action": "decline", "expected_is_error": False, "expected_text": "中止しました"}
    _load_smoke_check(monkeypatch, {**_MINIMAL_SETTINGS, "MRTR_CASES": [case]}).test_settings_are_known()


def test_omitted_settings_use_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    """E9: 書かなかった任意の名前は既定値になる（検査は SKIP）。"""
    module = _load_smoke_check(monkeypatch, _MINIMAL_SETTINGS)
    assert (module.cfg.INVALID_TOOL, module.cfg.PAGED_TOOL, module.cfg.MRTR_CASES) == ("", "", [])
    assert module.REQUEST_META["io.modelcontextprotocol/clientCapabilities"] == {}


def test_server_env_reaches_every_spawn(monkeypatch: pytest.MonkeyPatch) -> None:
    """F1: SERVER_ENV は、どの検査の起動でも環境変数へ足される（署名付きカーソルの鍵が無いとサーバが起動時に落ちる）。"""
    module = _load_smoke_check(monkeypatch, {**_MINIMAL_SETTINGS, "SERVER_ENV": {"FACADE_CURSOR_SECRET": "k"}})
    seen: dict[str, Any] = {}
    monkeypatch.setattr(module.subprocess, "Popen", lambda command, **options: seen.update(options))
    module._spawn()
    assert seen["env"]["FACADE_CURSOR_SECRET"] == "k"


def test_missing_mcp_is_named(smoke_check: types.ModuleType) -> None:
    """G1: サーバが mcp を import できずに死んだなら、起動した interpreter を名指しして落とす。"""
    with pytest.raises(AssertionError, match="mcp が入っていません") as failed:
        smoke_check._assert_server_has_mcp("ModuleNotFoundError: No module named 'mcp'")
    assert sys.executable in str(failed.value)


@pytest.mark.parametrize("tail", ["", "ModuleNotFoundError: No module named 'httpx'", "Traceback ... mcp"], ids=["G2-empty", "G2-other-module", "G2-no-error"])
def test_other_stderr_is_left_alone(smoke_check: types.ModuleType, tail: str) -> None:
    """G2: mcp の ModuleNotFoundError でなければ何もしない（件数の検査に任せる）。"""
    smoke_check._assert_server_has_mcp(tail)


def test_tool_following_design_passes(smoke_check: types.ModuleType) -> None:
    """H1: 名前・説明・スキーマ・注釈が規則どおりのツールは通る。"""
    smoke_check._assert_tool_follows_design(_tool())


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"name": "Orders.Search"}, "英小文字・数字・_ だけ"),
        ({"name": "a" * 41}, "長すぎます"),
        ({"description": None}, "description が空"),
        ({"description": "説明。\n\nArgs:\n    q: 語\n"}, "docstring がそのまま"),
        ({"outputSchema": None}, "outputSchema がありません"),
        ({"inputSchema": {"type": "object"}}, "閉じていません"),
        ({"inputSchema": {"additionalProperties": False, "properties": {"q": {"anyOf": [], "title": "Q"}}}}, r"\['anyOf', 'title'\]"),
        ({"annotations": None}, "readOnlyHint=True を付けて"),
        ({"annotations": {"readOnlyHint": True, "destructiveHint": False}}, r"\['destructiveHint'\]"),
    ],
    ids=["H2-name-format", "H3-name-length", "H4-no-description", "H5-docstring-leak", "H6-no-output-schema", "H7-open-schema", "H8-forbidden-keys", "H9-no-read-only", "H10-misplaced-hint"],
)
def test_tool_breaking_design_fails(smoke_check: types.ModuleType, overrides: dict[str, Any], message: str) -> None:
    """H2, H3, H4, H5, H6, H7, H8, H9, H10: 規則に外れたツールは、外れた規則を書いて落とす。"""
    with pytest.raises(AssertionError, match=message):
        smoke_check._assert_tool_follows_design(_tool(**overrides))


def test_writable_server_needs_no_read_only_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    """H11: READ_ONLY_SERVER が偽なら、注釈の無いツールも通る。"""
    module = _load_smoke_check(monkeypatch, {**_MINIMAL_SETTINGS, "READ_ONLY_SERVER": False})
    module._assert_tool_follows_design(_tool(annotations=None))


@pytest.mark.parametrize(("count", "error"), [(11, "ツールが 11 個あります（上限 10）"), (10, None)], ids=["I1-over", "I2-within"])
def test_tool_definitions_count_and_design(smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch, count: int, error: str | None) -> None:
    """I1, I2: tools/list の件数が MAX_TOOLS を超えれば落とし、上限以内なら各ツールを設計規則で検査する。"""
    checked: list[str] = []
    tools = [_tool(name=f"tool_{index}") for index in range(count)]
    monkeypatch.setattr(smoke_check, "_exchange", lambda requests: {1: {"result": {"tools": tools}}})
    monkeypatch.setattr(smoke_check, "_assert_tool_follows_design", lambda tool: checked.append(tool["name"]))
    if error is None:
        smoke_check.test_tool_definitions_follow_design()
        assert checked == [tool["name"] for tool in tools]
    else:
        with pytest.raises(AssertionError, match=error):
            smoke_check.test_tool_definitions_follow_design()


@pytest.mark.parametrize(
    ("check", "setting"),
    [
        ("test_tool_error_reaches_the_model", "INVALID_TOOL"),
        ("test_resource_is_served", "RESOURCE_URI"),
        ("test_prompt_is_served", "PROMPT_NAME"),
        ("test_paging_round_trip", "PAGED_TOOL"),
        ("test_unknown_field_gets_suggestion", "FIELDS_TOOL"),
        ("test_mrtr_round_trips", "MRTR_CASES"),
    ],
    ids=["J1-invalid", "J1-resource", "J1-prompt", "J1-paged", "J1-fields", "J1-mrtr"],
)
def test_unset_optional_check_skips(monkeypatch: pytest.MonkeyPatch, check: str, setting: str) -> None:
    """J1: 設定の無い任意の検査は、サーバを起動せずに unittest.SkipTest を投げる（pytest でも SKIP になる）。"""
    module = _load_smoke_check(monkeypatch, _MINIMAL_SETTINGS)
    monkeypatch.setattr(module, "_spawn", _no_spawn)
    with pytest.raises(unittest.SkipTest, match=setting):
        getattr(module, check)()


@pytest.mark.parametrize(("published", "error"), [(["other"], "orders_get が未公開"), (["orders_get"], None)], ids=["K1-unpublished", "K2-published"])
def test_fields_check_requires_published_tool(monkeypatch: pytest.MonkeyPatch, published: list[str], error: str | None) -> None:
    """K1, K2: FIELDS_TOOL が未公開なら、未知ツールの isError で空振り合格させず tools/list で名指しして落とし、公開していれば提案を確かめて通す。"""
    fields = {"FIELDS_TOOL": "orders_get", "FIELDS_BAD_ARGS": {"fields": ["shiping"]}, "FIELDS_EXPECTED_SUGGESTION": "shipping"}
    module = _load_smoke_check(monkeypatch, {**_MINIMAL_SETTINGS, **fields})
    unknown_tool = {"isError": True, "content": [{"type": "text", "text": "Unknown tool: orders_get (shipping)"}]}
    tools = {"result": {"tools": [{"name": name} for name in published]}}
    monkeypatch.setattr(module, "_exchange", lambda requests: {1: tools, 2: {"result": unknown_tool}})
    if error is None:
        module.test_unknown_field_gets_suggestion()
    else:
        with pytest.raises(AssertionError, match=error):
            module.test_unknown_field_gets_suggestion()


@pytest.mark.parametrize(("returncode", "stdout", "warned"), [(0, "2099-01-01\n", True), (0, None, False), (1, "", False)], ids=["L1-moved", "L2-same", "L3-unreadable"])
def test_sdk_warning_only_when_sdk_moved(smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch, returncode: int, stdout: str | None, warned: bool) -> None:
    """L1, L2, L3: SDK の版が違えば新しい版を書いて警告し、同じとき・SDK を読めないときは黙る（None）。"""
    monkeypatch.setattr(smoke_check.subprocess, "run", _fake_run(returncode, smoke_check.PROTOCOL_VERSION if stdout is None else stdout))
    warning = smoke_check.sdk_protocol_warning()
    assert (warning is not None and "2099-01-01" in warning) if warned else warning is None


def test_sdk_warning_when_probe_times_out(smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """L4: SDK の版を確かめる子プロセスが時間切れなら、例外を出さずに確かめられなかったことを警告する。"""

    def run(*args: Any, **kwargs: Any) -> Any:
        """時間切れを起こす。"""
        raise smoke_check.subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    monkeypatch.setattr(smoke_check.subprocess, "run", run)
    warning = smoke_check.sdk_protocol_warning()
    assert "確かめられません" in warning
    assert smoke_check.PROTOCOL_VERSION in warning


def test_main_reports_pass_fail_and_skip(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """M1, M2: main は検査ごとに PASS・FAIL・SKIP（理由付き）を表示し、FAIL があれば 1、無ければ 0 を返す。"""
    module = _load_smoke_check(monkeypatch, _MINIMAL_SETTINGS)

    def passing() -> None:
        """通る。"""

    def failing() -> None:
        """落ちる。"""
        raise AssertionError("壊れている")

    def skipped() -> None:
        """設定が無いので SKIP する。"""
        raise unittest.SkipTest("X 未設定")

    assert _main_with(module, monkeypatch, passing, failing, skipped) == 1
    assert capsys.readouterr().err.splitlines() == [
        "PASS test_settings_are_known",
        "PASS passing",
        "FAIL failing: 壊れている",
        "SKIP skipped (X 未設定)",
    ]
    assert _main_with(module, monkeypatch, passing, skipped) == 0


def test_main_stops_on_bad_settings(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """M3: 設定が足りなければ、サーバを起動する検査を回さずに 1 を返す。"""
    module = _load_smoke_check(monkeypatch, {"HAPPY_TOOL": "t", "HAPPY_EXPECTED_STRUCTURED": {}})
    ran: list[str] = []
    assert _main_with(module, monkeypatch, lambda: ran.append("ran")) == 1
    assert ran == []
    assert capsys.readouterr().err.startswith("FAIL test_settings_are_known:")


def test_main_prints_sdk_warning(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """M4: SDK のプロトコル版の知らせは最後に WARN として出し、終了コードは変えない。"""
    module = _load_smoke_check(monkeypatch, _MINIMAL_SETTINGS)
    assert _main_with(module, monkeypatch, sdk="SDK が進んでいます") == 0
    assert capsys.readouterr().err.splitlines() == ["PASS test_settings_are_known", "WARN SDK が進んでいます"]


def test_main_reports_smoke_warnings(smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """M5: main は SmokeWarning を WARN <検査名>: <文面> と表示し、それ以外の警告は元どおり showwarning に渡す。"""
    shown: list[str] = []

    def noisy() -> None:
        """知らせを 2 種類出して通る。"""
        warnings.warn("見ていないファイル", smoke_check.SmokeWarning, stacklevel=1)
        warnings.warn("別の警告", UserWarning, stacklevel=1)

    monkeypatch.setattr(warnings, "showwarning", lambda message, *args, **kwargs: shown.append(str(message)))
    assert _main_with(smoke_check, monkeypatch, noisy) == 0
    assert capsys.readouterr().err.splitlines()[1:] == ["PASS noisy", "WARN noisy: 見ていないファイル"]
    assert shown == ["別の警告"]


def test_main_lists_every_check(smoke_check: types.ModuleType) -> None:
    """M6: main が回す検査の一覧に、モジュールの全ての検査（設定の検査を除く）が入っている。"""
    defined = {name for name in vars(smoke_check) if name.startswith("test_")} - {"test_settings_are_known"}
    assert {check.__name__ for check in smoke_check.CHECKS} == defined


def test_main_reports_unexpected_exception_and_continues(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """M7: AssertionError 以外の例外で落ちた検査も、発生箇所と調べ方つきの FAIL として表示し、後続の検査を回して 1 を返す。"""
    module = _load_smoke_check(monkeypatch, _MINIMAL_SETTINGS)

    def crashing() -> None:
        """結果の形が想定と違って KeyError になる。"""
        raise KeyError("structuredContent")

    def passing() -> None:
        """通る。"""

    assert _main_with(module, monkeypatch, crashing, passing) == 1
    lines = capsys.readouterr().err.splitlines()
    raised_at = crashing.__code__.co_firstlineno + 2
    assert lines[0] == "PASS test_settings_are_known"
    assert lines[1] == f"FAIL crashing: KeyError: 'structuredContent'（test_smoke_check.py:{raised_at} raise KeyError(\"structuredContent\")）"
    assert "smoke_config.py" in lines[2]
    assert "pytest" not in "\n".join(lines)
    assert lines[3] == "  Traceback (most recent call last):"
    assert lines[-2] == "  KeyError: 'structuredContent'"
    assert lines[-1] == "PASS passing"


class _Pipe:
    """サーバの stdin の代わり（書いた行を記録し、閉じたかを持つ）。"""

    def __init__(self) -> None:
        """記録を空にする。"""
        self.written: list[str] = []
        self.closed = False
        self.broken = False

    def write(self, text: str) -> None:
        """書いた文字列を記録する（broken なら読み手が居ない pipe として壊れる）。"""
        if self.broken:
            raise BrokenPipeError
        self.written.append(text)

    def flush(self) -> None:
        """何もしない（書いた時点で記録済み）。"""

    def close(self) -> None:
        """閉じたことを記録する（broken なら溜まった分を流そうとして壊れる）。"""
        self.closed = True
        if self.broken:
            raise BrokenPipeError


class _FakeProcess:
    """_spawn が返すサーバの子プロセスの代わり（stdout の行を順に返し、stderr と終了の振る舞いを決められる）。"""

    def __init__(self, lines: list[str], stderr: str = "", hang: bool = False) -> None:
        """stdout に出す行・stderr の中身・終了を待つと時間切れになるかを設定する。"""
        self.stdin = _Pipe()
        self.stdout = iter(lines)
        self.stderr = io.StringIO(stderr)
        self.hang = hang
        self.killed = False

    def wait(self, timeout: float) -> None:
        """hang なら時間切れを起こす。"""
        if self.hang:
            raise subprocess.TimeoutExpired("server.py", timeout)

    def kill(self) -> None:
        """kill されたことを記録する。"""
        self.killed = True

    def sent(self) -> list[dict[str, Any]]:
        """stdin へ書かれた JSON-RPC の要求を順に返す。"""
        return [json.loads(line) for line in self.stdin.written]


def _reply(request_id: int, result: dict[str, Any]) -> str:
    """id と result を持つ応答の 1 行を作る。"""
    return json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}) + "\n"


def _spawning(module: types.ModuleType, monkeypatch: pytest.MonkeyPatch, process: _FakeProcess) -> _FakeProcess:
    """module の _spawn を、process を返す偽物に差し替えて process を返す。"""
    monkeypatch.setattr(module, "_spawn", lambda: process)
    return process


def test_exchange_collects_replies_by_id(smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """N1: 空行と id の無い通知を読み飛ばして id ごとの応答を集め、要求は 1 行ずつ書き、全応答が揃ってから stdin を閉じる。"""
    notice = json.dumps({"jsonrpc": "2.0", "method": "notifications/message"}) + "\n"
    process = _spawning(smoke_check, monkeypatch, _FakeProcess(["\n", notice, _reply(2, {"b": 2}), _reply(1, {"a": 1})]))
    requests = [smoke_check._request(1, "server/discover"), smoke_check._request(2, "tools/list")]
    assert smoke_check._exchange(requests) == {1: json.loads(_reply(1, {"a": 1})), 2: json.loads(_reply(2, {"b": 2}))}
    assert (process.sent(), process.stdin.closed, process.killed) == (requests, True, False)


def test_exchange_fails_when_replies_are_missing(smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """N2: 時間内に応答が揃わなければ、揃った件数・終了と時間切れの両方の調べる先・サーバの stderr を書いて落とす。"""
    _spawning(smoke_check, monkeypatch, _FakeProcess([_reply(1, {})], stderr="boom"))
    monkeypatch.setattr(smoke_check, "RESPONSE_TIMEOUT_SECONDS", 0.01)
    with pytest.raises(AssertionError, match=r"1/2 件しか返りませんでした。") as raised:
        smoke_check._exchange([smoke_check._request(1, "a"), smoke_check._request(2, "b")])
    assert str(raised.value).endswith(f"{smoke_check.EXITED_HINT}\n{smoke_check.TIMEOUT_HINT}\nstderr:\nboom")


def test_exchange_names_missing_mcp_first(smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """N3: サーバが mcp を import できずに死んだら、件数の失敗より先に起動した interpreter を名指しする。"""
    _spawning(smoke_check, monkeypatch, _FakeProcess([], stderr="ModuleNotFoundError: No module named 'mcp'"))
    monkeypatch.setattr(smoke_check, "RESPONSE_TIMEOUT_SECONDS", 0.01)
    with pytest.raises(AssertionError, match="mcp が入っていません"):
        smoke_check._exchange([smoke_check._request(1, "a")])


def test_stop_kills_a_server_that_does_not_exit(smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """N4: stdin を閉じても 10 秒で終わらないサーバは kill する。"""
    process = _spawning(smoke_check, monkeypatch, _FakeProcess([_reply(1, {})], hang=True))
    smoke_check._exchange([smoke_check._request(1, "a")])
    assert (process.stdin.closed, process.killed) == (True, True)


def test_read_result_skips_blank_lines(smoke_check: types.ModuleType) -> None:
    """N5: 空行を読み飛ばし、最初の応答の result を返す。"""
    assert smoke_check._read_result(_FakeProcess(["\n", _reply(1, {"ok": True}), _reply(2, {})])) == {"ok": True}


def test_read_result_fails_without_reply(smoke_check: types.ModuleType) -> None:
    """N6: 応答が来ないまま stdout が閉じたら、終了の調べる先と stderr を書いて落とす（待ってはいないので時間切れは書かない）。"""
    with pytest.raises(AssertionError, match="応答が返りませんでした。") as raised:
        smoke_check._read_result(_FakeProcess(["\n"], stderr="Traceback"))
    assert str(raised.value).endswith(f"{smoke_check.EXITED_HINT}\nstderr:\nTraceback")
    assert smoke_check.TIMEOUT_HINT not in str(raised.value)


def test_read_result_fails_when_server_never_replies(smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """N7: サーバが生きたまま返さなければ、永久に待たず時間切れの調べる先を書いて落とす（生きたサーバの stderr は読むと塞がるので読まない）。"""
    release = threading.Event()

    def _silent() -> Iterator[str]:
        """release されるまで 1 行も返さず、その後に閉じる stdout。"""
        release.wait()
        return
        yield ""

    process = _FakeProcess([], stderr="never read")
    process.stdout = _silent()
    monkeypatch.setattr(smoke_check, "RESPONSE_TIMEOUT_SECONDS", 0.01)
    try:
        with pytest.raises(AssertionError, match="秒以内に応答が返りませんでした。") as raised:
            smoke_check._read_result(process)
    finally:
        release.set()
    assert str(raised.value).endswith(smoke_check.TIMEOUT_HINT)
    assert "stderr" not in str(raised.value)


def test_exchange_fails_fast_when_server_exits(smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """N8: 応答が足りないまま stdout が閉じたら（サーバが終了）、時間切れまで待たずにすぐ落ちる。"""
    _spawning(smoke_check, monkeypatch, _FakeProcess([_reply(1, {})], stderr="boom"))
    monkeypatch.setattr(smoke_check, "RESPONSE_TIMEOUT_SECONDS", 60.0)
    started = time.monotonic()
    with pytest.raises(AssertionError, match=r"1/2 件しか返りませんでした。"):
        smoke_check._exchange([smoke_check._request(1, "a"), smoke_check._request(2, "b")])
    assert time.monotonic() - started < 5


def test_send_ignores_a_server_that_already_exited(smoke_check: types.ModuleType) -> None:
    """N9: サーバが先に終了して stdin が壊れていても _send は例外にしない（失敗は読み取り側が応答の欠落として書く）。"""
    process = _FakeProcess([])
    process.stdin.broken = True
    smoke_check._send(process, smoke_check._request(1, "a"))
    assert process.stdin.written == []


def test_stop_ignores_a_broken_stdin(smoke_check: types.ModuleType) -> None:
    """N10: stdin を閉じるときに壊れていても、例外にせず終了を待って終わる。"""
    process = _FakeProcess([], hang=True)
    process.stdin.broken = True
    smoke_check._stop(process)
    assert (process.stdin.closed, process.killed) == (True, True)


def test_exchange_names_missing_mcp_when_server_died_before_write(
    smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """N11: 起動直後に mcp を import できず落ちたサーバへ書いても、BrokenPipe を漏らさず mcp 未導入を名指しして落とす。"""
    process = _spawning(
        smoke_check, monkeypatch, _FakeProcess([], stderr="ModuleNotFoundError: No module named 'mcp'")
    )
    process.stdin.broken = True
    with pytest.raises(AssertionError, match="mcp が入っていません"):
        smoke_check._exchange([smoke_check._request(1, "a")])


_INPUT_REQUIRED = {"resultType": "input_required", "inputRequests": {"confirm": {}}, "requestState": "state-1"}


def test_elicit_round_trip_accepts_after_setup(smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """O1: 事前呼び出しの後に 1 往復目を送り、承認なら content と requestState を付けて別の id で再送し、最終結果を返してサーバを止める。"""
    lines = [_reply(1, {"isError": False}), _reply(2, _INPUT_REQUIRED), _reply(3, {"done": True})]
    process = _spawning(smoke_check, monkeypatch, _FakeProcess(lines))
    result = smoke_check.elicit_round_trip("items_delete", {"item_id": "i1"}, "accept", {"ok": True}, setup=[("items_put", {"item_id": "i1"})])
    setup, first, retry = process.sent()
    assert result == {"done": True}
    assert (setup["id"], setup["params"]["name"], first["id"], first["params"]["name"]) == (1, "items_put", 2, "items_delete")
    assert retry["id"] == 3
    assert retry["params"]["inputResponses"] == {"confirm": {"action": "accept", "content": {"ok": True}}}
    assert (retry["params"]["requestState"], retry["params"]["arguments"], process.stdin.closed) == ("state-1", {"item_id": "i1"}, True)


def test_elicit_round_trip_declines_without_content(smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """O2: 事前呼び出しが無ければ id 1 から始め、拒否なら content を付けずに再送する。"""
    process = _spawning(smoke_check, monkeypatch, _FakeProcess([_reply(1, _INPUT_REQUIRED), _reply(2, {"done": True})]))
    assert smoke_check.elicit_round_trip("items_delete", {}, "decline") == {"done": True}
    assert process.sent()[1]["params"]["inputResponses"] == {"confirm": {"action": "decline"}}


@pytest.mark.parametrize(
    ("lines", "message"),
    [([_reply(1, {"isError": True})], "事前呼び出し items_put が失敗しました"), ([_reply(1, {"resultType": "complete"})], "input_required を返しませんでした")],
    ids=["O3-setup-failed", "O4-not-input-required"],
)
def test_elicit_round_trip_failures_stop_the_server(smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch, lines: list[str], message: str) -> None:
    """O3, O4: 事前呼び出しが失敗するか、1 往復目が input_required でなければ落とし、どちらでもサーバを止める。"""
    process = _spawning(smoke_check, monkeypatch, _FakeProcess(lines))
    setup = [("items_put", {})] if "事前" in message else None
    with pytest.raises(AssertionError, match=message):
        smoke_check.elicit_round_trip("items_delete", {}, "accept", setup=setup)
    assert process.stdin.closed is True


def _serving(module: types.ModuleType, monkeypatch: pytest.MonkeyPatch, *batches: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """_exchange を、呼ばれた順に batches の result を id 1 から並べた応答で返す偽物に差し替え、受け取った要求の記録を返す。

    result の代わりに `{"error": …}` のように "result" を持たない応答全体を置くときは、キー "message" に包む。
    """
    sent: list[list[dict[str, Any]]] = []
    queue = list(batches)

    def exchange(requests: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
        """要求を記録し、次の応答の組を返す。"""
        sent.append(requests)
        return {index: item.get("message", {"result": item}) for index, item in enumerate(queue.pop(0), 1)}

    monkeypatch.setattr(module, "_exchange", exchange)
    return sent


def _text_result(text: str, **fields: Any) -> dict[str, Any]:
    """text を 1 ブロック持つ result を作る。"""
    return {"resultType": "complete", "content": [{"type": "text", "text": text}], **fields}


_SURFACE_SETTINGS = {**_MINIMAL_SETTINGS, "HAPPY_EXPECTED_STRUCTURED": {"v": 1}, "INVALID_TOOL": "bad", "INVALID_EXPECTED_MESSAGE": "id"}


def _surface(**changes: Any) -> list[dict[str, Any]]:
    """test_protocol_surface が受け取る仕様どおりの 4 応答（discover・tools/list・tools/call・tools/list）に changes を上書きして返す。

    changes のキーは `<応答名>__<項目名>`（応答名は discover・tools・call・again）。
    """
    parts: dict[str, dict[str, Any]] = {
        "discover": {"resultType": "complete", "supportedVersions": ["2026-07-28"], "_meta": {"io.modelcontextprotocol/serverInfo": {"name": "s"}}},
        "tools": {"resultType": "complete", "tools": [{"name": "t"}, {"name": "bad"}], "ttlMs": 60_000, "cacheScope": "public"},
        "call": {"resultType": "complete", "structuredContent": {"v": 1}},
        "again": {"resultType": "complete", "tools": [{"name": "t"}, {"name": "bad"}]},
    }
    for key, value in changes.items():
        part, field = key.split("__")
        parts[part] = {**parts[part], field: value}
    return [parts["discover"], parts["tools"], parts["call"], parts["again"]]


@pytest.mark.parametrize(
    ("settings", "tools"),
    [(_SURFACE_SETTINGS, [{"name": "t"}, {"name": "bad"}]), (_MINIMAL_SETTINGS, [{"name": "t"}])],
    ids=["P1-invalid-tool-published", "P2-no-invalid-tool"],
)
def test_protocol_surface_passes(monkeypatch: pytest.MonkeyPatch, settings: dict[str, Any], tools: list[dict[str, str]]) -> None:
    """P1, P2: 仕様どおりの discover・tools/list・tools/call なら通り、INVALID_TOOL を設定しなければその公開は確かめない。"""
    module = _load_smoke_check(monkeypatch, settings)
    _serving(module, monkeypatch, _surface(tools__tools=tools, again__tools=tools, call__structuredContent=settings["HAPPY_EXPECTED_STRUCTURED"]))
    module.test_protocol_surface()


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"discover__supportedVersions": ["2025-06-18"]}, "2025-06-18"),
        ({"tools__tools": []}, "ツールが 1 つも公開されていません"),
        ({"tools__tools": [{"name": "t"}], "again__tools": [{"name": "t"}]}, "bad が未公開"),
        ({"tools__ttlMs": 0}, "cache_hints が効いていません"),
        ({"tools__cacheScope": "shared"}, "shared"),
        ({"again__tools": [{"name": "bad"}, {"name": "t"}]}, "順序が決定的ではありません"),
    ],
    ids=["P3-version", "P3-no-tools", "P3-invalid-unpublished", "P3-ttl-zero", "P3-cache-scope", "P3-unstable-order"],
)
def test_protocol_surface_failures(monkeypatch: pytest.MonkeyPatch, changes: dict[str, Any], message: str) -> None:
    """P3: 版・ツールの公開・キャッシュヒント・一覧の順序・呼び出しの結果のどれかが仕様と違えば落とす。"""
    module = _load_smoke_check(monkeypatch, _SURFACE_SETTINGS)
    _serving(module, monkeypatch, _surface(**changes))
    with pytest.raises(AssertionError, match=message):
        module.test_protocol_surface()


def test_protocol_surface_names_expected_structured_content(monkeypatch: pytest.MonkeyPatch) -> None:
    """P4: structuredContent が期待と違えば、設定名・期待値・実際の値・直す先を書いて落とす。"""
    module = _load_smoke_check(monkeypatch, _SURFACE_SETTINGS)
    _serving(module, monkeypatch, _surface(call__structuredContent={"v": 2}))
    with pytest.raises(AssertionError) as raised:
        module.test_protocol_surface()
    message = str(raised.value)
    assert "HAPPY_EXPECTED_STRUCTURED" in message
    assert f"期待: {module.cfg.HAPPY_EXPECTED_STRUCTURED!r}" in message
    assert "実際: {'v': 2}" in message
    assert "server.py" in message and "smoke_config.py" in message


def test_protocol_surface_names_failing_happy_call(monkeypatch: pytest.MonkeyPatch) -> None:
    """P5: HAPPY_TOOL の呼び出しが isError なら、ツール名・エラー文・直す先を書いて落とす。"""
    module = _load_smoke_check(monkeypatch, _SURFACE_SETTINGS)
    _serving(module, monkeypatch, _surface(call__isError=True, call__content=[{"type": "text", "text": "price が読めません"}]))
    with pytest.raises(AssertionError) as raised:
        module.test_protocol_surface()
    message = str(raised.value)
    assert f"{module.cfg.HAPPY_TOOL} を HAPPY_ARGS で呼ぶとエラーが返りました" in message
    assert "price が読めません" in message
    assert "HAPPY_ARGS" in message and "server.py" in message


@pytest.mark.parametrize(
    ("result", "passes"),
    [
        (_text_result("未知の引数 zz_unknown_argument は受け付けません", isError=True), True),
        (_text_result("ok"), False),
        (_text_result("未知の引数があります", isError=True), False),
    ],
    ids=["Q1-rejected-by-name", "Q2-accepted", "Q2-not-named"],
)
def test_unknown_argument_check(smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch, result: dict[str, Any], passes: bool) -> None:
    """Q1, Q2: 未知の引数を isError で名指ししていれば通り、受け付けたか名指しが無ければ落とす。"""
    sent = _serving(smoke_check, monkeypatch, [result])
    if passes:
        smoke_check.test_unknown_argument_is_rejected()
        assert smoke_check.UNKNOWN_ARGUMENT in sent[0][0]["params"]["arguments"]
    else:
        with pytest.raises(AssertionError):
            smoke_check.test_unknown_argument_is_rejected()


@pytest.mark.parametrize(
    ("text", "limit", "message"),
    [('{"a":"田中"}', 100, None), ('{\n  "a": "田中"\n}', 100, "詰めた JSON ではありません"), ('{"a":"田中"}', 5, "上限 5")],
    ids=["R1-compact", "R2-indented", "R2-over-budget"],
)
def test_text_mirror_check(monkeypatch: pytest.MonkeyPatch, text: str, limit: int, message: str | None) -> None:
    """R1, R2: text が structuredContent の詰めた JSON で予算内なら通り、字下げ付きか予算を超えれば落とす。"""
    module = _load_smoke_check(monkeypatch, {**_MINIMAL_SETTINGS, "MAX_RESULT_CHARS": limit})
    _serving(module, monkeypatch, [_text_result(text, structuredContent={"a": "田中"})])
    if message is None:
        module.test_text_mirrors_structured_content()
    else:
        with pytest.raises(AssertionError, match=message):
            module.test_text_mirrors_structured_content()


def test_text_mirror_check_names_failing_happy_call(monkeypatch: pytest.MonkeyPatch) -> None:
    """R3: HAPPY_TOOL の呼び出しが isError なら、想定外例外ではなく P5 と同じ文面で落とす。"""
    module = _load_smoke_check(monkeypatch, _MINIMAL_SETTINGS)
    _serving(module, monkeypatch, [_text_result("price が読めません", isError=True)])
    with pytest.raises(AssertionError, match="を HAPPY_ARGS で呼ぶとエラーが返りました: 'price が読めません'"):
        module.test_text_mirrors_structured_content()


_ERROR_SETTINGS = {**_MINIMAL_SETTINGS, "INVALID_TOOL": "items_get", "INVALID_EXPECTED_MESSAGE": "item-"}
_PUBLISHED = {"resultType": "complete", "tools": [{"name": "items_get"}]}


@pytest.mark.parametrize(
    ("batch", "message"),
    [
        ([_PUBLISHED, _text_result("item- で始まる ID を指定してください", isError=True)], None),
        ([{"tools": [{"name": "other"}]}, _text_result("x", isError=True)], "items_get が未公開"),
        ([_PUBLISHED, {"message": {"error": {"code": -32602}}}], "プロトコルエラー"),
        ([_PUBLISHED, _text_result("item- が無い", isError=False)], "isError"),
        ([_PUBLISHED, _text_result("1 validation error for item-", isError=True)], "引数検証で弾かれています"),
        ([_PUBLISHED, _text_result("Error executing tool items_get", isError=True)], "メッセージがモデルに届いていません"),
    ],
    ids=["S1-tool-error", "S2-unpublished", "S2-protocol-error", "S2-not-error", "S2-validation-error", "S2-message-hidden"],
)
def test_tool_error_check(monkeypatch: pytest.MonkeyPatch, batch: list[dict[str, Any]], message: str | None) -> None:
    """S1, S2: ツール実行エラーが isError で期待の文面まで届けば通り、未公開・プロトコルエラー・isError が偽・引数検証で弾く・文面が伏せられると落とす。"""
    module = _load_smoke_check(monkeypatch, _ERROR_SETTINGS)
    _serving(module, monkeypatch, batch)
    if message is None:
        module.test_tool_error_reaches_the_model()
    else:
        with pytest.raises(AssertionError, match=message):
            module.test_tool_error_reaches_the_model()


@pytest.mark.parametrize(
    ("text", "ttl", "message"),
    [("name: example-server", 60_000, None), ("name: other", 60_000, "リソース本文が期待と違います"), ("name: example-server", 0, "cache_hints が未設定")],
    ids=["T1-served", "T2-other-body", "T2-ttl-zero"],
)
def test_resource_check(monkeypatch: pytest.MonkeyPatch, text: str, ttl: int, message: str | None) -> None:
    """T1, T2: リソースの本文が期待を含み ttlMs が正なら通り、本文が違うか ttlMs が 0 なら落とす。"""
    module = _load_smoke_check(monkeypatch, {**_MINIMAL_SETTINGS, "RESOURCE_URI": "config://runtime", "RESOURCE_EXPECTED_SUBSTRING": "example-server"})
    _serving(module, monkeypatch, [{"resultType": "complete", "contents": [{"text": text}], "ttlMs": ttl}])
    if message is None:
        module.test_resource_is_served()
    else:
        with pytest.raises(AssertionError, match=message):
            module.test_resource_is_served()


@pytest.mark.parametrize(("text", "passes"), [("server.py を確認して", True), ("別の本文", False)], ids=["T3-served", "T3-other-body"])
def test_prompt_check(monkeypatch: pytest.MonkeyPatch, text: str, passes: bool) -> None:
    """T3: プロンプトの本文が引数を反映していれば通り、違えば落とす（ttlMs は見ない）。"""
    module = _load_smoke_check(monkeypatch, {**_MINIMAL_SETTINGS, "PROMPT_NAME": "review", "PROMPT_EXPECTED_SUBSTRING": "server.py"})
    _serving(module, monkeypatch, [{"resultType": "complete", "messages": [{"content": {"type": "text", "text": text}}]}])
    if passes:
        module.test_prompt_is_served()
    else:
        with pytest.raises(AssertionError, match="プロンプト本文が期待と違います"):
            module.test_prompt_is_served()


_PAGING_SETTINGS = {**_MINIMAL_SETTINGS, "PAGED_TOOL": "orders_search", "PAGED_ARGS": {"q": 1}, "PAGED_CHANGED_ARGS": {"q": 2}}


def _pages(cursor: str = "abcAA", **changes: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """test_paging_round_trip が受け取る 2 回分の応答（1 ページ目 / 続き・改ざん・条件変更）に changes を上書きして返す。

    changes のキーは first・second・tampered・changed で、値はその result の全体。
    """
    page1 = {"items": [{"id": 1}, {"id": 2}], "next_cursor": cursor}
    results = {
        "first": _text_result(json.dumps(page1), structuredContent=page1),
        "second": {"structuredContent": {"items": [{"id": 3}]}},
        "tampered": _text_result("この cursor は使えません", isError=True),
        "changed": _text_result("この cursor は使えません", isError=True),
        **changes,
    }
    return [results["first"]], [results["second"], results["tampered"], results["changed"]]


@pytest.mark.parametrize(("cursor", "tampered"), [("abcAA", "abcBB"), ("abcde", "abcAA")], ids=["U1-ends-with-aa", "U1-other-end"])
def test_paging_check_passes(monkeypatch: pytest.MonkeyPatch, cursor: str, tampered: str) -> None:
    """U1: 続きを別のプロセスで取れ、改ざん（末尾 2 文字を書き換える）と条件変更の cursor を拒めば通る。"""
    module = _load_smoke_check(monkeypatch, _PAGING_SETTINGS)
    sent = _serving(module, monkeypatch, *_pages(cursor))
    module.test_paging_round_trip()
    continued, forged, changed = (request["params"]["arguments"] for request in sent[1])
    assert (continued, forged, changed) == ({"q": 1, "cursor": cursor}, {"q": 1, "cursor": tampered}, {"q": 2, "cursor": cursor})


@pytest.mark.parametrize(
    ("changes", "message", "limit"),
    [
        ({"first": _text_result("x", isError=True)}, "isError", 20_000),
        ({"first": _text_result("{}", structuredContent={"items": []})}, "next_cursor がありません", 20_000),
        ({}, "予算を超えています", 10),
        ({"second": {"isError": True}}, "別のプロセスで続きを取れません", 20_000),
        ({"second": {"structuredContent": {"items": []}}}, "2 ページ目が空です", 20_000),
        ({"second": {"structuredContent": {"items": [{"id": 2}]}}}, "ページが重複しています", 20_000),
        ({"tampered": {"structuredContent": {"items": []}}}, "改ざんしたカーソルが受け付けられました", 20_000),
        ({"changed": _text_result("ok")}, "条件を変えたカーソルが受け付けられました", 20_000),
        ({"tampered": _text_result("invalid", isError=True)}, "invalid", 20_000),
    ],
    ids=["U2-first-error", "U2-no-cursor", "U2-over-budget", "U3-second-error", "U3-empty", "U3-duplicate", "U4-tampered-accepted", "U4-changed-accepted", "U4-no-cursor-message"],
)
def test_paging_check_failures(monkeypatch: pytest.MonkeyPatch, changes: dict[str, Any], message: str, limit: int) -> None:
    """U2, U3, U4: 1 ページ目・続き・改ざんや条件変更の拒否のどれかが崩れれば落とす。"""
    module = _load_smoke_check(monkeypatch, {**_PAGING_SETTINGS, "MAX_RESULT_CHARS": limit})
    _serving(module, monkeypatch, *_pages(**changes))
    with pytest.raises(AssertionError, match=message):
        module.test_paging_round_trip()


_MRTR_CASE = {"tool": "items_delete", "arguments": {"item_id": "i1"}, "action": "decline", "expected_is_error": False, "expected_text": "中止しました"}


@pytest.mark.parametrize(
    ("result", "message"),
    [(_text_result("中止しました", isError=False), None), (_text_result("中止しました", isError=True), "items_delete / decline"), (_text_result("削除しました"), "items_delete / decline")],
    ids=["V1-as-expected", "V2-is-error", "V2-text"],
)
def test_mrtr_check(monkeypatch: pytest.MonkeyPatch, result: dict[str, Any], message: str | None) -> None:
    """V1, V2: 各ケースのツール・引数・応答・content・setup を elicit_round_trip へ渡し、再送の結果が期待どおりなら通り、isError か text が違えば落とす。"""
    case = {**_MRTR_CASE, "content": {"ok": True}, "setup": [("items_put", {})]}
    module = _load_smoke_check(monkeypatch, {**_MINIMAL_SETTINGS, "MRTR_CASES": [case]})
    calls: list[tuple[Any, ...]] = []
    monkeypatch.setattr(module, "elicit_round_trip", lambda *args: calls.append(args) or result)
    if message is None:
        module.test_mrtr_round_trips()
    else:
        with pytest.raises(AssertionError, match=message):
            module.test_mrtr_round_trips()
    assert calls == [("items_delete", {"item_id": "i1"}, "decline", {"ok": True}, [("items_put", {})])]
