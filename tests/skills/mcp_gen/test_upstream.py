# デシジョンテーブル
#
# A. クラス: facade.upstream.UpstreamError
# | ID | status / detail                          | 期待値                                         | 備考                   |
# |----|------------------------------------------|------------------------------------------------|------------------------|
# | A1 | None・429・502・503・504                 | retryable が真                                 | RETRYABLE_STATUSES     |
# | A2 | 404・500                                 | retryable が偽                                 |                        |
# | A3 | detail に CR/LF・ESC・NUL                | 制御文字を除いて持ち、文面は `upstream status=… detail` | `_loggable`    |
#
# B. 関数: facade.upstream.model_message
# | ID | status        | 期待値                                   | 備考                   |
# |----|---------------|------------------------------------------|------------------------|
# | B1 | 400           | 引数を見直す文面                         |                        |
# | B2 | 401           | 管理者に連絡する文面                     |                        |
# | B3 | 403・404      | 同じ「見つからないか」の文面             | 存在を漏らさない       |
# | B4 | 409・412      | 取得し直す文面                           |                        |
# | B5 | 429           | 混み合っている文面                       |                        |
# | B6 | 500・None     | 一時的の文面                             | どの文面も detail を含めない |
#
# C. 関数: facade.upstream.call_with_retry（_retry_delay を含む）
# | ID | 失敗の列                          | retry_after | 締切・回数           | 期待値                                      | 備考                          |
# |----|-----------------------------------|-------------|----------------------|---------------------------------------------|-------------------------------|
# | C1 | 503・None・成功                   | なし        | 十分                 | 指数バックオフ（ジッタ込み）で再試行して成功、各回を WARNING | `base * 2**n * (0.5+j/2)` |
# | C2 | 404                               | なし        | 十分                 | 待たずに投げる                              | `not error.retryable`         |
# | C3 | 429 が続く                        | 1.5         | attempts=2           | 1 回待って最後の失敗を投げる                | 最後の試行は外で              |
# | C4 | 503                               | なし        | 待つと締切を越える   | 待たずに投げる                              | `clock() + delay >= deadline` |
# | C5 | 429                               | 30          | 締切内               | retry_after だけ待つ                        |                               |
# | C6 | 429                               | 30          | 待つと締切を越える   | 待たずに投げる                              |                               |
# | C7 | 429                               | 負          | attempts=2           | 0 秒待つ                                    | `max(0.0, …)`                 |
# | C8 | 429                               | NaN         | 十分                 | 待たずに投げる                              | `delay is None`               |
#
# D. クラス: facade.breaker.CircuitBreaker
# | ID | 状況                                                | 期待値                                         | 備考                         |
# |----|-----------------------------------------------------|------------------------------------------------|------------------------------|
# | D1 | 再試行しない失敗（404）が続く                       | 数えない                                       | `error.retryable` が偽       |
# | D2 | 一時的な失敗が threshold 回続く                     | 遮断し、呼ばずに "circuit open"                | `_hold(reset_seconds)`       |
# | D3 | 遮断から reset_seconds 経過して成功                 | 試しに通し、成功で戻る                         |                              |
# | D4 | 正の有限の retry_after（threshold 未満）            | 回数を待たずにその時刻まで遮断                 |                              |
# | D5 | retry_after と reset の両方が掛かる                 | 長いほうの期間                                 | `until > _open_until`        |
# | D6 | retry_after が 0・負・NaN・inf                      | 従わない（遮断しない）                         | `isfinite and > 0`           |
#
# E. 関数: facade.upstream.fan_out
# | ID | 呼び出し                          | 期待値                                         | 備考                   |
# |----|-----------------------------------|------------------------------------------------|------------------------|
# | E1 | 成功・上流の失敗・締切超えが混在 | 結果と失敗を分け、締切超えは UpstreamError(None) | 全体は失敗にしない  |
# | E2 | 空                                | `({}, {})`                                     | 早期 return            |
# | E3 | 待つ間に呼び出し元が取り消される  | 終わっていない呼び出しも取り消してから終える   | finally                |
# | E4 | UpstreamError 以外の例外          | そのまま投げる                                 | プログラムの誤り       |
#
# F. 関数: facade.breaker.call_upstream
# | ID | 状況                                  | 期待値                                                   | 備考 |
# |----|---------------------------------------|----------------------------------------------------------|------|
# | F1 | 締切までに成功                        | 結果を返し、それまでの連続失敗を戻す                     |      |
# | F2 | 再試行しない失敗                      | そのまま投げ、遮断器は数えない                           |      |
# | F3 | 実時間では締切越え・渡した時計では間に合う | 渡した時計で再試行して成功                          |      |
# | F4 | 締切超え                              | 取り消して後始末し、UpstreamError(None)、遮断器が数える  |      |
#
# G. 関数: facade.upstream.call_with_deadline
# | ID | 状況            | 期待値                                                 | 備考 |
# |----|-----------------|--------------------------------------------------------|------|
# | G1 | 締切までに成功  | 結果を返す                                             |      |
# | G2 | 締切超え        | 取り消して後始末し、UpstreamError(None, "deadline exceeded") | TimeoutError |

"""facade/upstream.py（上流の呼び出しを包む部品と、締切付きの上流呼び出し）のテスト。"""

from __future__ import annotations

import asyncio
import logging
import math
import types
from typing import Any

import pytest

from ._support import _Clock, _scripted


class _Sleeper:
    """待ち時間を記録するだけの sleep。"""

    def __init__(self) -> None:
        """記録を空にする。"""
        self.delays: list[float] = []

    async def __call__(self, delay: float) -> None:
        """待たずに記録する。"""
        self.delays.append(delay)


async def _ok() -> str:
    """成功する。"""
    return "ok"


def _raising(error: Exception) -> Any:
    """呼ぶたびに同じ例外を投げる operation を作る。"""

    async def operation() -> None:
        """例外を投げる。"""
        raise error

    return operation


def _late(events: list[str]) -> Any:
    """1 回だけ制御を返してから終わる operation を作る（締切を過ぎていれば、その間に取り消される）。"""

    async def operation() -> str:
        """制御を返して終わる。取り消しと後始末を events に記録する。"""
        try:
            await asyncio.sleep(0)
            return "late"
        except asyncio.CancelledError:
            events.append("cancelled")
            raise
        finally:
            events.append("closed")

    return operation


class TestUpstream:
    """上流の呼び出しを包む部品。"""

    @pytest.mark.parametrize(
        ("status", "retryable"),
        [(None, True), (429, True), (502, True), (503, True), (504, True), (404, False), (500, False)],
        ids=["A1-none", "A1-429", "A1-502", "A1-503", "A1-504", "A2-404", "A2-500"],
    )
    def test_retryable(self, facade: types.SimpleNamespace, status: int | None, retryable: bool) -> None:
        """A1, A2: status が無い（通信の失敗）か 429・502・503・504 のときだけ一時的な失敗として再試行する。"""
        assert facade.upstream.UpstreamError(status).retryable is retryable

    def test_detail_is_safe_to_log(self, facade: types.SimpleNamespace) -> None:
        """A3: detail は制御文字と CR/LF を除いてから持つ（例外の文面も同じ）。"""
        error = facade.upstream.UpstreamError(502, "bad\r\ngateway\x1b[2J\x00" + "x" * 300)
        assert error.detail == "badgateway[2J" + "x" * 300
        for char in "\n\r\x1b":
            assert char not in str(error), repr(char)
        assert str(error) == f"upstream status=502 {error.detail}"

    @pytest.mark.parametrize(
        ("status", "phrase"),
        [(400, "引数"), (401, "管理者"), (403, "見つからないか"), (404, "見つからないか"), (409, "取得し直して"), (412, "取得し直して"), (429, "混み合って"), (500, "一時的"), (None, "一時的")],
        ids=["B1-400", "B2-401", "B3-403", "B3-404", "B4-409", "B4-412", "B5-429", "B6-500", "B6-none"],
    )
    def test_model_message(self, facade: types.SimpleNamespace, status: int | None, phrase: str) -> None:
        """B1, B2, B3, B4, B5, B6: status ごとの次の行動を示す文面にし、内部の詳細は含めない（403 は存在を漏らさないよう 404 と同じ文面）。"""
        error = facade.upstream.UpstreamError
        text = facade.upstream.model_message(error(status, "secret internal detail"))
        assert phrase in text
        assert "secret" not in text
        assert facade.upstream.model_message(error(403)) == facade.upstream.model_message(error(404))

    def test_retry_until_success_is_logged(self, facade: types.SimpleNamespace, caplog: pytest.LogCaptureFixture) -> None:
        """C1: 一時的な失敗は指数バックオフ（ジッタ込み）で再試行し、そのたびに試行回数・待ち時間・status を警告ログに残す。"""
        error = facade.upstream.UpstreamError
        sleeper = _Sleeper()
        operation = _scripted([error(503, "orders.list"), error(None), "ok"])
        with caplog.at_level(logging.WARNING):
            result = asyncio.run(
                facade.upstream.call_with_retry(operation, base_delay=0.2, deadline=math.inf, sleep=sleeper, jitter=lambda: 1.0)
            )
        assert (result, sleeper.delays) == ("ok", [0.2, 0.4])
        assert [record.getMessage() for record in caplog.records if record.levelno == logging.WARNING] == [
            "upstream retry: attempt=1/3 delay=0.20s status=503 orders.list",
            "upstream retry: attempt=2/3 delay=0.40s status=None ",
        ]

    @pytest.mark.parametrize(
        ("status", "retry_after", "options", "delays"),
        [
            (404, None, {}, []),
            (429, 1.5, {"attempts": 2}, [1.5]),
            (503, None, {"deadline": 100.1, "clock": _Clock(100.0)}, []),
            (429, 30.0, {"attempts": 2}, [30.0]),
            (429, 30.0, {"deadline": 120.0, "clock": _Clock(100.0)}, []),
            (429, -1.0, {"attempts": 2}, [0.0]),
            (429, math.nan, {}, []),
        ],
        ids=[
            "C2-not-retryable",
            "C3-attempts-exhausted-after-retry-after",
            "C4-deadline-exceeded",
            "C5-long-retry-after-within-deadline",
            "C6-retry-after-beyond-deadline",
            "C7-retry-after-negative-is-no-wait",
            "C8-retry-after-nan",
        ],
    )
    def test_retry_gives_up(
        self, facade: types.SimpleNamespace, status: int, retry_after: float | None, options: dict[str, Any], delays: list[float]
    ) -> None:
        """C2, C3, C4, C5, C6, C7, C8: 再試行しない失敗・回数切れ・締切越え・NaN の retry_after では、その失敗を投げて諦める。待ちは上流の retry_after に従い（負は 0）、上限は締切だけが決める。"""
        error = facade.upstream.UpstreamError(status, retry_after=retry_after)
        sleeper = _Sleeper()
        with pytest.raises(facade.upstream.UpstreamError) as raised:
            asyncio.run(facade.upstream.call_with_retry(_raising(error), sleep=sleeper, **{"deadline": math.inf, **options}))
        assert (raised.value is error, sleeper.delays) == (True, delays)

    def test_circuit_breaker(self, facade: types.SimpleNamespace) -> None:
        """D1, D2, D3: 再試行しない失敗は数えず、連続した一時的な失敗で遮断し、時間が経てば試しに通し、成功で戻る。"""
        error = facade.upstream.UpstreamError
        clock = _Clock()
        breaker = facade.breaker.CircuitBreaker(failure_threshold=2, reset_seconds=30, clock=clock)
        for status in (404, 404, 503, 503):
            with pytest.raises(error):
                asyncio.run(breaker.call(_raising(error(status))))
        with pytest.raises(error, match="circuit open"):
            asyncio.run(breaker.call(_ok))
        clock.now += 30
        assert asyncio.run(breaker.call(_ok)) == "ok"

    @pytest.mark.parametrize(
        ("threshold", "retry_after", "open_for"),
        [
            (5, 60.0, 60.0),
            (1, 60.0, 60.0),
            (1, 5.0, 30.0),
            (5, 0.0, 0.0),
            (5, -1.0, 0.0),
            (5, math.nan, 0.0),
            (5, math.inf, 0.0),
        ],
        ids=[
            "D4-retry-after-opens-before-threshold",
            "D5-retry-after-longer-than-reset",
            "D5-retry-after-shorter-than-reset",
            "D6-retry-after-zero",
            "D6-retry-after-negative",
            "D6-retry-after-nan",
            "D6-retry-after-inf",
        ],
    )
    def test_circuit_breaker_follows_retry_after(
        self, facade: types.SimpleNamespace, threshold: int, retry_after: float, open_for: float
    ) -> None:
        """D4, D5, D6: 上流が retry_after を示したら、回数を待たずにその時刻まで呼ばない（長いほうの期間を取り、有限の正の数だけ従う）。"""
        error = facade.upstream.UpstreamError
        clock = _Clock()
        breaker = facade.breaker.CircuitBreaker(failure_threshold=threshold, reset_seconds=30, clock=clock)
        with pytest.raises(error):
            asyncio.run(breaker.call(_raising(error(429, retry_after=retry_after))))
        if open_for:
            clock.now += open_for - 1
            assert _breaker_is_closed(facade, breaker) is False
            clock.now += 1
        assert _breaker_is_closed(facade, breaker) is True

    def test_fan_out(self, facade: types.SimpleNamespace) -> None:
        """E1, E2: 成功・失敗・締切超えを分けて返し（呼び出しが無ければ空）、全体は失敗にしない。"""

        async def slow() -> None:
            """締切に間に合わない。"""
            await asyncio.sleep(10)

        calls = {"a": _ok, "b": _raising(facade.upstream.UpstreamError(503)), "c": slow}
        results, failures = asyncio.run(facade.upstream.fan_out(calls, timeout=0.05))
        assert results == {"a": "ok"}
        assert failures["b"].status == 503
        assert failures["c"].status is None
        assert asyncio.run(facade.upstream.fan_out({}, timeout=1)) == ({}, {})

    def test_fan_out_cancellation_stops_unfinished_calls(self, facade: types.SimpleNamespace) -> None:
        """E3: fan_out を待っている間に呼び出し元が取り消されたら、終わっていない上流の呼び出しも取り消してから終える。"""
        observed: list[str] = []

        async def scenario() -> list[str]:
            """遅い呼び出しが始まった後で fan_out を取り消し、取り消しが終わった時点の記録を返す。"""
            started = asyncio.Event()

            async def slow() -> None:
                """取り消されるまで待つ。"""
                started.set()
                try:
                    await asyncio.Event().wait()
                except asyncio.CancelledError:
                    observed.append("cancelled")
                    raise

            task = asyncio.ensure_future(facade.upstream.fan_out({"a": slow}, timeout=10))
            await started.wait()
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            return list(observed)

        assert asyncio.run(scenario()) == ["cancelled"]

    def test_fan_out_reraises_bugs(self, facade: types.SimpleNamespace) -> None:
        """E4: 上流の失敗以外の例外（プログラムの誤り）は握りつぶさない。"""
        with pytest.raises(KeyError):
            asyncio.run(facade.upstream.fan_out({"x": _raising(KeyError("bug"))}, timeout=1))


def _breaker_is_closed(facade: types.SimpleNamespace, breaker: Any) -> bool:
    """遮断器が上流を呼ぶか（遮断中なら呼ばずに "circuit open" で失敗する）。"""
    try:
        return asyncio.run(breaker.call(_ok)) == "ok"
    except facade.upstream.UpstreamError as error:
        assert error.detail == "circuit open"
        return False


def _fail_once(facade: types.SimpleNamespace, breaker: Any) -> None:
    """遮断器を通して、一時的な失敗（503）を 1 回起こす。"""
    with pytest.raises(facade.upstream.UpstreamError):
        asyncio.run(breaker.call(_raising(facade.upstream.UpstreamError(503))))


class TestCallUpstream:
    """締切付きの上流呼び出し（遮断器の内側で、再試行を含む全体を締切で打ち切る）。

    テスト契約:
    - 対象: `facade.breaker.call_upstream(breaker, operation, *, deadline, clock)`
    - 結果: 成功は operation の値。締切超えは `UpstreamError(None, "deadline exceeded")` で、遮断器が
      失敗として数える。再試行しない失敗はそのまま投げ、遮断器は数えない
    - 許容時間: 各テスト 1 秒未満（実時間の待ちは `asyncio.sleep(0)` だけ）
    - 後始末: 締切超えでは operation を取り消し、operation の finally が走る
    - モックの境界: 時計と operation を偽物にする。イベントループ・`asyncio.timeout`・
      `CircuitBreaker`・`call_with_retry` は実物
    """

    def test_call_upstream_success_returns_result(self, facade: types.SimpleNamespace) -> None:
        """F1: 締切までに終われば operation の結果を返し、遮断器に成功を記録する（それまでの連続失敗を戻す）。"""
        breaker = facade.breaker.CircuitBreaker(failure_threshold=2)
        _fail_once(facade, breaker)
        result = asyncio.run(facade.breaker.call_upstream(breaker, _ok, deadline=10.0, clock=_Clock(0.0)))
        _fail_once(facade, breaker)
        assert (result, _breaker_is_closed(facade, breaker)) == ("ok", True)

    def test_call_upstream_non_retryable_passes_through(self, facade: types.SimpleNamespace) -> None:
        """F2: 再試行しない失敗（404）は、そのまま投げ、遮断器の失敗として数えない。"""
        error = facade.upstream.UpstreamError(404, "missing")
        breaker = facade.breaker.CircuitBreaker(failure_threshold=1)
        with pytest.raises(facade.upstream.UpstreamError) as raised:
            asyncio.run(facade.breaker.call_upstream(breaker, _raising(error), deadline=10.0, clock=_Clock(0.0)))
        assert (raised.value is error, _breaker_is_closed(facade, breaker)) == (True, True)

    def test_call_upstream_retries_on_given_clock(self, facade: types.SimpleNamespace) -> None:
        """F3: 再試行の締切は渡した時計で測る（実時間の時計では締切を過ぎていても、渡した時計で間に合えば再試行する）。"""
        operation = _scripted([facade.upstream.UpstreamError(503, retry_after=0.0), "ok"])
        breaker = facade.breaker.CircuitBreaker()
        assert asyncio.run(facade.breaker.call_upstream(breaker, operation, deadline=-1e9, clock=_Clock(-2e9))) == "ok"

    def test_call_upstream_deadline_exceeded_cancels_and_counts_as_failure(self, facade: types.SimpleNamespace) -> None:
        """F4: 締切を過ぎたら operation の完了を待たずに取り消して後始末（finally）を走らせ、UpstreamError(None, "deadline exceeded") にし、遮断器が失敗として数える。"""
        breaker = facade.breaker.CircuitBreaker(failure_threshold=1)
        events: list[str] = []
        with pytest.raises(facade.upstream.UpstreamError) as exceeded:
            asyncio.run(facade.breaker.call_upstream(breaker, _late(events), deadline=50.0, clock=_Clock(100.0)))
        assert (exceeded.value.status, exceeded.value.detail, events) == (None, "deadline exceeded", ["cancelled", "closed"])
        assert _breaker_is_closed(facade, breaker) is False


class TestCallWithDeadline:
    """既定の締切付きの上流呼び出し（再試行を含む全体を締切で打ち切る）。"""

    def test_success_returns_result(self, facade: types.SimpleNamespace) -> None:
        """G1: 締切までに終われば operation の結果を返す。"""
        assert asyncio.run(facade.upstream.call_with_deadline(_ok, deadline=10.0, clock=_Clock(0.0))) == "ok"

    def test_deadline_exceeded_cancels_operation(self, facade: types.SimpleNamespace) -> None:
        """G2: 締切を過ぎたら operation を取り消して後始末を走らせ、UpstreamError(None, "deadline exceeded") にする。"""
        events: list[str] = []
        with pytest.raises(facade.upstream.UpstreamError) as exceeded:
            asyncio.run(facade.upstream.call_with_deadline(_late(events), deadline=50.0, clock=_Clock(100.0)))
        assert (exceeded.value.status, exceeded.value.detail, events) == (None, "deadline exceeded", ["cancelled", "closed"])
