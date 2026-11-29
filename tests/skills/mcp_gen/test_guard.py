# デシジョンテーブル
#
# A. 関数: guard.normalize_input_schema（_normalize_node を含む）
# | ID | 入力のスキーマ                                     | 期待値                                         | 備考                         |
# |----|----------------------------------------------------|------------------------------------------------|------------------------------|
# | A1 | `anyOf: [X, null]`・`default: null`・`title`、root に additionalProperties なし | X にし、default と title を除き、root を閉じる | setdefault |
# | A2 | `anyOf: [X, null]` と null 以外の default          | default を残す                                 | `default is None` のときだけ除く |
# | A3 | `title` という名前の引数                           | 名前は残し、注釈の title だけ除く              | properties はキーに触れない  |
# | A4 | 真偽値の子スキーマ（`true`）                       | そのまま残す                                   | dict でない子                |
# | A5 | `items` と `$defs` の中                            | 再帰して整える                                 |                              |
# | A6 | root に additionalProperties が既にある            | その値を残す                                   |                              |
# | A7 | null を含まない `anyOf`                            | 触れない                                       |                              |
# | A8 | 任意                                               | 元の辞書を書き換えない                         | deepcopy                     |
#
# B. 関数: guard.compact_text
# | ID | 結果の形                                         | 期待値                       | 備考                           |
# |----|--------------------------------------------------|------------------------------|--------------------------------|
# | B1 | text 1 ブロックが structuredContent の写し       | 詰めた JSON（日本語のまま）  |                                |
# | B2 | text が JSON でない（要約文）                    | 触れない                     | ValueError                     |
# | B3 | text が JSON だが structuredContent と違う       | 触れない                     | `mirrored == structured` が偽  |
# | B4 | content が複数ブロック                           | 触れない                     | `len(content) != 1`            |
# | B5 | text 以外のブロック                              | 触れない                     | `type != "text"`               |
# | B6 | structuredContent が無い                         | 触れない                     |                                |
# | B7 | ブロックが dict でない                           | 触れない                     |                                |
# | B8 | 入れ子が深すぎる text                            | 例外を出さず触れない         | RecursionError                 |
#
# C. 関数: guard.rejection
# | ID | 受け付ける引数 | 期待値                                                     | 備考 |
# |----|----------------|------------------------------------------------------------|------|
# | C1 | あり           | 未知・使える引数を名指しした isError（resultType complete・serverInfo） | |
# | C2 | なし           | 「使える引数: なし」                                       |      |
#
# D. クラス: guard.CallLimiter
# | ID | 状況                                   | 期待値                                   | 備考                  |
# |----|----------------------------------------|------------------------------------------|-----------------------|
# | D1 | 同じ窓で calls 回を超える              | calls 回まで通し、以降は断る（断りは数えない） | `used >= calls`   |
# | D2 | 窓が変わる                             | 断られていた組もまた通す                 | `window != _window`   |
# | D3 | 別の主体・別のツール                   | 別々に数える                             | キーは主体 × ツール   |
# | D4 | 窓が変わる                             | 前の窓の記録を丸ごと消す                 | `_counts.clear()`     |
#
# E. 関数: guard.install_guard（登録した middleware と _refuse_call）
# | ID  | method         | params                          | 期待値                                         | 備考                      |
# |-----|----------------|---------------------------------|------------------------------------------------|---------------------------|
# | E1  | tools/call     | 未知の引数                      | 後続へ渡さず拒否（isError）                    | `if unknown`              |
# | E2  | tools/call     | 既知の引数                      | 後続へ渡し、text を詰める                      |                           |
# | E3  | tools/call     | 未知のツール                    | 後続へ渡す（SDK に任せる）                     | `tool is None`            |
# | E4  | tools/call     | arguments が object でない      | 後続へ渡す                                     | `not isinstance(Mapping)` |
# | E5  | tools/call     | params が Mapping でない        | 後続へ渡す                                     |                           |
# | E6  | tools/list     | 任意                            | 各ツールの inputSchema を整える                |                           |
# | E7  | その他         | 任意                            | 結果に触れない                                 |                           |
# | E8  | tools/call     | 主体 × ツールが上限を超える     | 後続へ渡さず isError、他の組み合わせは通す     | `limiter.admit` が偽      |
# | E9  | tools/call     | 上限で断られた後に窓が変わる    | 後続へ渡す                                     |                           |
# | E10 | tools/call     | 未知のツール・非 object・未知の引数 | 回数に数えない                             | admit より前に返す        |
#
# F. 関数: guard.limited
# | ID | 入力                     | 期待値                                                   | 備考 |
# |----|--------------------------|----------------------------------------------------------|------|
# | F1 | ツール名・回数・窓       | ツール名と上限を示し、間隔か条件の絞り込みを促す isError | `:g` |

"""guard.py（未知の引数の拒否・主体 × ツールの呼び出しの制限と、公開する inputSchema・text の整形）のテスト。"""

from __future__ import annotations

import asyncio
import types
from typing import Any

import pytest

from ._support import _TEMPLATE, _Clock, _load


@pytest.fixture(scope="module")
def guard() -> types.ModuleType:
    """共通スケルトンの guard.py を読み込む。"""
    return _load("mcp_gen_guard", _TEMPLATE / "guard.py")


class TestNormalizeInputSchema:
    """公開する inputSchema の整形。"""

    def test_closes_root_and_collapses_optional(self, guard: types.ModuleType) -> None:
        """A1: root を閉じ、`anyOf` と `null` の組を外し、`default: null` と `title` を除く。"""
        schema = {
            "type": "object",
            "title": "toolArguments",
            "properties": {
                "query": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None, "title": "Query"},
                "limit": {"type": "integer", "default": 10, "title": "Limit"},
            },
        }
        assert guard.normalize_input_schema(schema) == {
            "type": "object",
            "properties": {"query": {"type": "string"}, "limit": {"type": "integer", "default": 10}},
            "additionalProperties": False,
        }

    def test_keeps_non_null_default(self, guard: types.ModuleType) -> None:
        """A2: 省略可能な引数でも、null 以外の既定値は残す。"""
        schema = {"type": "object", "properties": {"unit": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": "ms"}}}
        assert guard.normalize_input_schema(schema)["properties"]["unit"] == {"type": "string", "default": "ms"}

    def test_keeps_argument_named_title(self, guard: types.ModuleType) -> None:
        """A3: `title` という名前の引数は消さない（消すのは注釈としての `title` だけ）。"""
        schema = {"type": "object", "properties": {"title": {"type": "string", "title": "Title"}}}
        assert guard.normalize_input_schema(schema)["properties"] == {"title": {"type": "string"}}

    def test_keeps_boolean_subschemas(self, guard: types.ModuleType) -> None:
        """A4: 真偽値のスキーマ（任意の値を許す `true`）は落とさない（落とすと引数を禁止してしまう）。"""
        schema = {"type": "object", "properties": {"extra": True, "a": {"title": "A", "type": "string"}}}
        assert guard.normalize_input_schema(schema)["properties"] == {"extra": True, "a": {"type": "string"}}

    def test_recurses_into_items_and_defs(self, guard: types.ModuleType) -> None:
        """A5: 配列の要素と `$defs` の中も整える。"""
        schema = {
            "type": "object",
            "properties": {
                "status": {
                    "anyOf": [{"type": "array", "items": {"type": "string", "title": "S"}}, {"type": "null"}],
                    "default": None,
                },
            },
            "$defs": {"Range": {"title": "Range", "type": "object", "properties": {"start": {"title": "Start"}}}},
        }
        normalized = guard.normalize_input_schema(schema)
        assert normalized["properties"]["status"] == {"type": "array", "items": {"type": "string"}}
        assert normalized["$defs"] == {"Range": {"type": "object", "properties": {"start": {}}}}

    def test_keeps_explicit_closure_and_other_anyof(self, guard: types.ModuleType) -> None:
        """A6, A7: 既に指定された `additionalProperties` と、null を含まない `anyOf` には触れない。"""
        union = {"anyOf": [{"type": "string"}, {"type": "integer"}]}
        schema = {"type": "object", "additionalProperties": True, "properties": {"value": dict(union)}}
        normalized = guard.normalize_input_schema(schema)
        assert normalized["additionalProperties"] is True
        assert normalized["properties"]["value"] == union

    def test_does_not_mutate_input(self, guard: types.ModuleType) -> None:
        """A8: 元のスキーマは書き換えない。"""
        schema = {"type": "object", "title": "x", "properties": {"a": {"title": "A", "type": "string"}}}
        guard.normalize_input_schema(schema)
        assert schema == {"type": "object", "title": "x", "properties": {"a": {"title": "A", "type": "string"}}}


class TestCompactText:
    """structuredContent の写しの text を詰める。"""

    def test_compacts_mirrored_json(self, guard: types.ModuleType) -> None:
        """B1: 字下げ付きの写しを、詰めた JSON（日本語はそのまま）に置き換える。"""
        result = {
            "structuredContent": {"label": "田中商事", "n": [1, 2]},
            "content": [{"type": "text", "text": '{\n  "label": "田中商事",\n  "n": [\n    1,\n    2\n  ]\n}'}],
        }
        guard.compact_text(result)
        assert result["content"][0]["text"] == '{"label":"田中商事","n":[1,2]}'

    @pytest.mark.parametrize(
        "result",
        [
            {"structuredContent": {"a": 1}, "content": [{"type": "text", "text": "要約: a は 1"}]},
            {"structuredContent": {"a": 1}, "content": [{"type": "text", "text": '{"a": 2}'}]},
            {"structuredContent": {"a": 1}, "content": [{"type": "text", "text": "x"}, {"type": "text", "text": "y"}]},
            {"structuredContent": {"a": 1}, "content": [{"type": "image", "data": "", "mimeType": "image/png"}]},
            {"content": [{"type": "text", "text": "{}"}]},
            {"structuredContent": {"a": 1}, "content": ["not a block"]},
        ],
        ids=["B2-summary", "B3-different-json", "B4-two-blocks", "B5-image", "B6-no-structured", "B7-not-a-block"],
    )
    def test_leaves_other_results(self, guard: types.ModuleType, result: dict[str, Any]) -> None:
        """B2, B3, B4, B5, B6, B7: 写しではない text・複数ブロック・text 以外・構造化結果なしには触れない。"""
        before = repr(result)
        guard.compact_text(result)
        assert repr(result) == before

    def test_leaves_too_deeply_nested_text(self, guard: types.ModuleType) -> None:
        """B8: 入れ子が深すぎて json.loads が RecursionError を出す text にも、例外を出さずに触れない。"""
        depth = 1_000_000
        text = "[" * depth + "]" * depth
        result = {"structuredContent": {"a": 1}, "content": [{"type": "text", "text": text}]}
        guard.compact_text(result)
        assert result["content"][0]["text"] == text


class TestRejection:
    """未知の引数の判定と拒否の形。"""

    def test_rejection_is_tool_execution_error(self, guard: types.ModuleType) -> None:
        """C1: プロトコルエラーではなく、名指しした `isError` の結果になる。"""
        rejected = guard.rejection(["stauts"], ["status"], server_name="s", server_version="1")
        assert rejected["isError"] is True
        assert rejected["resultType"] == "complete"
        assert "stauts" in rejected["content"][0]["text"]
        assert "status" in rejected["content"][0]["text"]
        assert rejected["_meta"]["io.modelcontextprotocol/serverInfo"] == {"name": "s", "version": "1"}

    def test_rejection_without_arguments(self, guard: types.ModuleType) -> None:
        """C2: 引数を取らないツールでは「使える引数: なし」と示す。"""
        assert "なし" in guard.rejection(["x"], [], server_name="s", server_version="1")["content"][0]["text"]


class TestCallLimiter:
    """主体 × ツールの呼び出しの回数を、全キー共通の固定窓で数える。"""

    def test_admits_up_to_limit_then_refuses(self, guard: types.ModuleType) -> None:
        """D1: 同じ窓の中では calls 回まで通し、それを超えたら断る（断った呼び出しは数えない）。"""
        limiter = guard.CallLimiter(2, 60.0, clock=_Clock())
        assert [limiter.admit("alice", "t") for _ in range(4)] == [True, True, False, False]

    def test_recovers_in_next_window(self, guard: types.ModuleType) -> None:
        """D2: 窓が変われば、断られていた主体 × ツールもまた通す。"""
        clock = _Clock(0.0)
        limiter = guard.CallLimiter(1, 60.0, clock=clock)
        admitted = [limiter.admit("alice", "t"), limiter.admit("alice", "t")]
        clock.now = 60.0
        admitted.append(limiter.admit("alice", "t"))
        assert admitted == [True, False, True]

    def test_counts_per_principal_and_tool(self, guard: types.ModuleType) -> None:
        """D3: 回数は主体 × ツールごとに数える（ある主体のあるツールが上限でも、他の組み合わせは通す）。"""
        limiter = guard.CallLimiter(1, 60.0, clock=_Clock())
        limiter.admit("alice", "t")
        assert [limiter.admit("alice", "t"), limiter.admit("alice", "u"), limiter.admit("bob", "t")] == [False, True, True]

    def test_forgets_previous_window(self, guard: types.ModuleType) -> None:
        """D4: 窓が変わったら前の窓の記録を丸ごと消す（主体 × ツールの数だけ記録が増え続けない）。"""
        clock = _Clock(0.0)
        limiter = guard.CallLimiter(5, 60.0, clock=clock)
        for principal in ("alice", "bob", "carol"):
            limiter.admit(principal, "t")
        clock.now = 120.0
        limiter.admit("dave", "t")
        assert limiter._counts == {("dave", "t"): 1}


class _FakeServer:
    """install_guard が使う最小限のサーバ面。"""

    def __init__(self) -> None:
        """middleware の登録先と、サーバの名前・版を持つ。"""
        self.middleware: list[Any] = []
        self.name = "fake"
        self.version = "0.0.1"

    async def list_tools(self) -> list[Any]:
        """公開中のツール定義を返す。"""
        return [
            types.SimpleNamespace(name="orders_search", input_schema={"properties": {"status": {}}}),
            types.SimpleNamespace(name="orders_get", input_schema={"properties": {"order_id": {}}}),
        ]


def _installed(guard: types.ModuleType, limiter: Any, principal: Any = lambda: "alice") -> tuple[Any, list[Any]]:
    """ガードを掛けたサーバの middleware へ要求を通す send と、後続が受け取った文脈の記録を返す。"""
    server = _FakeServer()
    guard.install_guard(server, limiter=limiter, principal=principal)
    calls: list[Any] = []
    middleware = server.middleware[0]

    def send(method: str, params: Any, result: Any = None) -> Any:
        """middleware を 1 回通し、その結果を返す（後続は result の写しを返す）。"""

        async def call_next(ctx: Any) -> Any:
            """後続の処理の代わりに、渡された文脈を記録して結果を返す。"""
            calls.append(ctx)
            return {"content": []} if result is None else result

        return asyncio.run(middleware(types.SimpleNamespace(method=method, params=params), call_next))

    return send, calls


def _tool_call(name: str, arguments: Any) -> dict[str, Any]:
    """tools/call の検証前のパラメータを組み立てる。"""
    return {"name": name, "arguments": arguments}


class TestInstalledGuard:
    """登録した middleware の振る舞い。"""

    @staticmethod
    def _run(guard: types.ModuleType, method: str, params: Any, result: Any) -> tuple[Any, list[Any]]:
        """どの上限にも当たらない制限で middleware を 1 回通し、結果と後続の呼び出し記録を返す。"""
        send, calls = _installed(guard, guard.CallLimiter(100, 60.0, clock=_Clock()))
        return send(method, params, result), calls

    def test_rejects_unknown_argument_before_handler(self, guard: types.ModuleType) -> None:
        """E1: 未知の引数は後続へ渡さずに拒否する。"""
        outcome, calls = self._run(guard, "tools/call", _tool_call("orders_search", {"stauts": "open"}), {"content": []})
        assert calls == []
        assert outcome["isError"] is True

    @pytest.mark.parametrize(
        "params",
        [
            {"name": "orders_search", "arguments": {"status": "open"}},
            {"name": "unknown_tool", "arguments": {"x": 1}},
            {"name": "orders_search", "arguments": ["not", "a", "mapping"]},
            None,
        ],
        ids=["E2-known-arguments", "E3-unknown-tool", "E4-arguments-not-object", "E5-no-params"],
    )
    def test_passes_through_otherwise(self, guard: types.ModuleType, params: Any) -> None:
        """E2, E3, E4, E5: 既知の引数・未知のツール・object でない引数・params なしは後続へ渡す。"""
        result = {"structuredContent": {"a": 1}, "content": [{"type": "text", "text": '{\n  "a": 1\n}'}]}
        outcome, calls = self._run(guard, "tools/call", params, result)
        assert len(calls) == 1
        assert outcome["content"][0]["text"] == '{"a":1}'

    def test_normalizes_tools_list(self, guard: types.ModuleType) -> None:
        """E6: tools/list の各ツールの inputSchema を整える。"""
        result = {"tools": [{"name": "t", "inputSchema": {"type": "object", "title": "x"}}]}
        outcome, _ = self._run(guard, "tools/list", {}, result)
        assert outcome["tools"][0]["inputSchema"] == {"type": "object", "additionalProperties": False}

    def test_leaves_other_methods(self, guard: types.ModuleType) -> None:
        """E7: 対象外のメソッドの結果には触れない。"""
        untouched = {"content": [{"type": "text", "text": '{\n "a": 1\n}'}], "structuredContent": {"a": 1}}
        assert self._run(guard, "resources/read", {}, untouched)[0]["content"][0]["text"] == '{\n "a": 1\n}'

    def test_limits_calls_per_principal_and_tool(self, guard: types.ModuleType) -> None:
        """E8: 主体 × ツールごとに上限まで通し、超えた呼び出しは後続へ渡さずに isError で返す（他の組み合わせは通す）。"""
        caller = ["alice"]
        send, calls = _installed(guard, guard.CallLimiter(1, 60.0, clock=_Clock()), principal=lambda: caller[0])
        refused = [
            send("tools/call", _tool_call("orders_search", {})).get("isError") is True,
            send("tools/call", _tool_call("orders_search", {"status": "open"})).get("isError") is True,
            send("tools/call", _tool_call("orders_get", {"order_id": "ord_000001"})).get("isError") is True,
        ]
        caller[0] = "bob"
        refused.append(send("tools/call", _tool_call("orders_search", {})).get("isError") is True)
        assert (refused, len(calls)) == ([False, True, False, False], 3)

    def test_limit_recovers_after_window(self, guard: types.ModuleType) -> None:
        """E9: 窓が変われば、上限で断られていた呼び出しもまた後続へ渡す。"""
        clock = _Clock(0.0)
        send, calls = _installed(guard, guard.CallLimiter(1, 60.0, clock=clock))
        send("tools/call", _tool_call("orders_search", {}))
        send("tools/call", _tool_call("orders_search", {}))
        clock.now = 60.0
        send("tools/call", _tool_call("orders_search", {}))
        assert len(calls) == 2

    def test_unknown_tool_and_unknown_argument_are_not_counted(self, guard: types.ModuleType) -> None:
        """E10: 未知のツール・object でない引数（SDK に任せる）と、未知の引数で拒否した呼び出しは回数に数えない。"""
        send, _ = _installed(guard, guard.CallLimiter(1, 60.0, clock=_Clock()))
        send("tools/call", _tool_call("unknown_tool", {"x": 1}))
        send("tools/call", _tool_call("orders_search", ["not", "a", "mapping"]))
        send("tools/call", _tool_call("orders_search", {"stauts": "open"}))
        assert send("tools/call", _tool_call("orders_search", {})).get("isError") is not True


def test_limited_is_tool_execution_error(guard: types.ModuleType) -> None:
    """F1: 上限を超えた呼び出しは、ツール名と上限を示し、間隔を空けるか条件を絞るよう促す isError の結果にする。"""
    limited = guard.limited("orders_search", 30, 60.0, server_name="s", server_version="1")
    assert limited == {
        "resultType": "complete",
        "isError": True,
        "content": [
            {
                "type": "text",
                "text": "orders_search の呼び出しが多すぎます（60 秒に 30 回まで）。"
                "間隔を空けて呼び直すか、条件を絞って呼び出しの回数を減らしてください。",
            }
        ],
        "_meta": {"io.modelcontextprotocol/serverInfo": {"name": "s", "version": "1"}},
    }
