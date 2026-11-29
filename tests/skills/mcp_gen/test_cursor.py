# デシジョンテーブル
#
# A. クラス: facade.signed_cursor.CursorCodec
# | ID | 状況                                                       | 期待値                                         | 備考                          |
# |----|------------------------------------------------------------|------------------------------------------------|-------------------------------|
# | A1 | 発行した cursor を同じ結び付けで開く（別インスタンス・サロゲート混じりの主体） | 封じた位置を返す        | 状態を持たない                |
# | A2 | 発行した cursor の本体                                     | 版・位置・期限だけ（用途・主体・指紋は載せない） | MAC の入力でだけ結ぶ        |
# | A3 | 別の主体・指紋・用途・境目をずらした組                     | 同じ拒否の文面で CursorError                   | JSON 配列で連結               |
# | A4 | 別の鍵・書き換え・`.` 無し・空の本体や署名・非 ASCII       | 同じ拒否の文面                                 | `verified_body`               |
# | A5 | 署名は合うが読めない・版違い・pos が dict でない・exp が int でない | 同じ拒否の文面                       | `read_payload`・`is_int(exp)` |
# | A6 | 期限ちょうど / 過ぎた / 過ぎて別の主体                     | 開ける / 期限切れの文面 / 通常の拒否の文面     | 署名の後で期限を見る          |
# | A7 | 鍵が 32 バイト未満                                         | ValueError                                     | `_MIN_SECRET_BYTES`           |
#
# B. クラス: facade.errors.CursorError
# | ID | 操作         | 期待値                                      | 備考 |
# |----|--------------|---------------------------------------------|------|
# | B1 | 既定で作る   | FacadeError の子で、文面は拒否の既定文      |      |
#
# C. 関数: facade.cursor.query_fingerprint
# | ID | 引数                                 | 期待値               | 備考              |
# |----|--------------------------------------|----------------------|-------------------|
# | C1 | 順序違い・cursor の有無だけが違う    | 同じ指紋             | cursor を除き整列 |
# | C2 | 値が違う                             | 違う指紋             |                   |
# | C3 | 空                                   | 32 桁                |                   |
#
# D. クラス: facade.signed_cursor.SignedPageCursor
# | ID | 状況                                         | 期待値                                         | 備考                 |
# |----|----------------------------------------------|------------------------------------------------|----------------------|
# | D1 | ページトークンが上限ちょうど（512）          | 発行でき、開け、監査ログは空                   | 境界値               |
# | D2 | ページトークン 513 / cursor が上限を超える   | 発行せず FacadeError（監査ログは空）           | `_accepts` が偽      |
# | D3 | 署名は合うが位置の形が違う                   | 拒否し、監査ログに WARNING 1 行                | `accepts_position`   |
# | D4 | 改ざん                                       | 拒否し、監査ログに 1 行                        | codec が拒否         |
# | D5 | cursor の長さが開く側の上限を超える          | 拒否し、監査ログに 1 行                        |                      |
# | D6 | 別の用途の SignedPageCursor が発行           | 拒否し、監査ログに 1 行                        |                      |
#
# E. クラス: facade.cursor.PageCursor（accepts_position・read_payload・verified_body を含む）
# | ID  | 状況                                             | 期待値                              | 備考                   |
# |-----|--------------------------------------------------|-------------------------------------|------------------------|
# | E1  | ページトークンが上限ちょうど（512）              | 発行でき、別インスタンスでも開ける  | 境界値                 |
# | E2  | ページトークン 513 / cursor が上限を超える       | 発行せず FacadeError                |                        |
# | E3  | 照合値は合うが位置の形・版・pos・本体の型が違う  | CursorError                         | `read_payload`         |
# | E4  | 照合値・本体の書き換え・`.` 無し・非 ASCII       | CursorError                         | `verified_body`        |
# | E5  | 照合値は合うが本体を base64 として読めない       | CursorError                         | ValueError             |
# | E6  | 別の検索条件（指紋）で開く                       | CursorError                         |                        |
# | E7  | 別の用途の PageCursor が発行                     | CursorError                         |                        |
# | E8  | cursor の長さが開く側の上限を超える              | CursorError                         |                        |

"""facade/cursor.py（既定の署名なしの一覧の続きの cursor）と、upstream-protection-overlay の facade/signed_cursor.py（署名付きの cursor）のテスト。"""

from __future__ import annotations

import json
import logging
import types
from typing import Any

import pytest

from ._support import _audit_log, _Clock, _logged

_SECRET = b"s" * 32
_CURSOR_REJECTED = "この cursor は使えません。cursor を外して、同じ条件で検索し直してください。"
_BINDING = {"scope": "orders_search", "principal": "alice", "fingerprint": "q1"}


def _flipped(token: str) -> str:
    """token の末尾の 1 文字を別の文字に書き換える。"""
    return token[:-1] + ("A" if token[-1] != "A" else "B")


class TestCursor:
    """署名付きの自己完結カーソル。"""

    @pytest.mark.parametrize("principal", ["alice", "user" + chr(0xDC80)], ids=["A1-plain", "A1-lone-surrogate"])
    def test_round_trip(self, facade: types.SimpleNamespace, principal: str) -> None:
        """A1: 発行したカーソルから封じた位置を取り出せ、鍵が同じなら別のインスタンスでも検証できる（状態を持たない）。主体に対になっていないサロゲート（環境変数の不正なバイト）が混じっても、例外を出さずに結びつける。"""
        binding = {**_BINDING, "principal": principal}
        codec = facade.signed_cursor.CursorCodec(_SECRET)
        token = codec.issue(**binding, position={"page": "o:3", "skip": 1})
        assert codec.open(token, **binding) == facade.signed_cursor.CursorCodec(_SECRET).open(token, **binding) == {"page": "o:3", "skip": 1}

    def test_payload_holds_only_position_and_expiry(self, facade: types.SimpleNamespace) -> None:
        """A2: payload は版・位置・期限だけで、用途・主体・指紋は載せない（MAC の入力でだけ結びつける）。"""
        codec = facade.signed_cursor.CursorCodec(_SECRET)
        binding = {"scope": "orders_search", "principal": "alice@example.com", "fingerprint": "f0" * 16}
        token = codec.issue(**binding, position={"page": "o:3"})
        payload = json.loads(facade.cursor.decode(token.partition(".")[0]))
        assert set(payload) == {"v", "pos", "exp"}
        assert payload["pos"] == {"page": "o:3"}
        for value in binding.values():
            assert value not in json.dumps(payload)

    @pytest.mark.parametrize(
        "binding",
        [
            {**_BINDING, "principal": "mallory"},
            {**_BINDING, "fingerprint": "q2"},
            {**_BINDING, "scope": "invoices_search"},
            # 境目をずらしても同じ MAC にならない（単純な連結なら "aliceq1" で一致してしまう）
            {**_BINDING, "principal": "aliceq", "fingerprint": "1"},
        ],
        ids=["A3-principal", "A3-fingerprint", "A3-scope", "A3-shifted-boundary"],
    )
    def test_rejects_other_binding(self, facade: types.SimpleNamespace, binding: dict[str, str]) -> None:
        """A3: 別の主体・別の検索条件・別の用途のカーソルは、理由を区別しない同じ文面で拒否する。"""
        codec = facade.signed_cursor.CursorCodec(_SECRET)
        token = codec.issue(**_BINDING, position={})
        with pytest.raises(facade.errors.CursorError) as rejected:
            codec.open(token, **binding)
        assert str(rejected.value) == _CURSOR_REJECTED

    def test_rejects_tampering_and_malformed(self, facade: types.SimpleNamespace) -> None:
        """A4: 別の鍵の署名・書き換え・形式の不正・ASCII でない文字を、例外を漏らさず同じ文面で拒否する。"""
        codec = facade.signed_cursor.CursorCodec(_SECRET)
        token = codec.issue(**_BINDING, position={})
        other = facade.signed_cursor.CursorCodec(b"t" * 32).issue(**_BINDING, position={})
        for bad in (other, _flipped(token), "no-dot", ".sig", "body.", token + "あ", "あ" + token, token.replace(".", "。")):
            with pytest.raises(facade.errors.CursorError) as rejected:
                codec.open(bad, **_BINDING)
            assert str(rejected.value) == _CURSOR_REJECTED, bad
        assert token.count(".") == 1

    @pytest.mark.parametrize(
        "payload",
        [
            b"",
            b"\xff\xfe\xfd",
            b"[1, 2]",
            b'{"v": 0, "pos": {}, "exp": 9999999999}',
            b'{"v": true, "pos": {}, "exp": 9999999999}',
            b'{"v": 1, "pos": [], "exp": 9999999999}',
            b'{"v": 1, "pos": {}, "exp": "9999999999"}',
            b'{"v": 1, "pos": {}, "exp": true}',
            b'{"v": 1, "pos": {}}',
        ],
        ids=["A5-empty", "A5-not-utf8", "A5-not-object", "A5-version-0", "A5-version-bool", "A5-pos-list", "A5-exp-str", "A5-exp-bool", "A5-no-exp"],
    )
    def test_rejects_signed_but_malformed_payload(self, facade: types.SimpleNamespace, payload: bytes) -> None:
        """A5: 署名は合うが読めない・版が違う・形が違う payload も、例外を漏らさず同じ文面で拒否する。"""
        codec = facade.signed_cursor.CursorCodec(_SECRET)
        body = facade.cursor.encode(payload)
        token = f"{body}.{codec._sign(body, **_BINDING)}"
        with pytest.raises(facade.errors.CursorError) as rejected:
            codec.open(token, **_BINDING)
        assert str(rejected.value) == _CURSOR_REJECTED

    def test_expires(self, facade: types.SimpleNamespace) -> None:
        """A6: 有効期間を過ぎたカーソルは、署名を確かめた後でだけ、期限切れと分かる文面で拒否する。"""
        clock = _Clock()
        codec = facade.signed_cursor.CursorCodec(_SECRET, ttl_seconds=10, clock=clock)
        token = codec.issue(**_BINDING, position={})
        clock.now += 10
        assert codec.open(token, **_BINDING) == {}
        clock.now += 1
        with pytest.raises(facade.errors.CursorError, match="有効期限") as expired:
            codec.open(token, **_BINDING)
        assert "cursor" in str(expired.value)
        with pytest.raises(facade.errors.CursorError) as other:
            codec.open(token, **{**_BINDING, "principal": "mallory"})
        assert str(other.value) == _CURSOR_REJECTED

    def test_requires_long_secret(self, facade: types.SimpleNamespace) -> None:
        """A7: 32 バイト未満の鍵は受け付けない。"""
        with pytest.raises(ValueError, match="32"):
            facade.signed_cursor.CursorCodec(b"short")

    def test_cursor_error_is_facade_error(self, facade: types.SimpleNamespace) -> None:
        """B1: CursorError は FacadeError として model_errors() で ToolError に変換され、既定は拒否の文面。"""
        assert issubclass(facade.errors.CursorError, facade.errors.FacadeError)
        assert str(facade.errors.CursorError()) == _CURSOR_REJECTED

    def test_fingerprint(self, facade: types.SimpleNamespace) -> None:
        """C1, C2, C3: 指紋は cursor とキーの順序に依存せず、値が変われば変わる。"""
        fingerprint = facade.cursor.query_fingerprint
        assert fingerprint({"a": 1, "b": [1, 2], "cursor": "x"}) == fingerprint({"b": [1, 2], "a": 1})
        assert fingerprint({"a": 1}) != fingerprint({"a": 2})
        assert len(fingerprint({})) == 32


_PAGE_BINDING = {"principal": "alice", "fingerprint": "q1"}


def _page_cursor(
    facade: types.SimpleNamespace,
    caplog: pytest.LogCaptureFixture,
    *,
    scope: str = "orders_search",
    max_cursor_chars: int = 2000,
) -> tuple[Any, Any]:
    """見本と同じ上限（ページトークン 512 文字、既定の cursor 2000 文字）の SignedPageCursor と、その監査ログを作る。"""
    audit = _audit_log(facade, caplog, "test-page-cursor")
    codec = facade.signed_cursor.CursorCodec(_SECRET)
    cursors = facade.signed_cursor.SignedPageCursor(
        codec, scope=scope, audit=audit, max_page_token_chars=512, max_cursor_chars=max_cursor_chars
    )
    return cursors, audit


def _assert_rejected_and_audited(
    facade: types.SimpleNamespace, caplog: pytest.LogCaptureFixture, cursors: Any, audit: Any, token: str
) -> None:
    """orders_search の SignedPageCursor が token を理由を区別しない文面で拒否し、拒否を WARNING で 1 行だけ監査ログに残す。"""
    with pytest.raises(facade.errors.CursorError, match="使えません"):
        cursors.open(token, **_PAGE_BINDING)
    assert _logged(caplog) == [(logging.WARNING, f"cursor rejected: subject={audit.subject('alice')} tool=orders_search")]


class TestSignedPageCursor:
    """署名付きの一覧の続きの cursor（発行と開封で同じ述語と上限を確かめる）。"""

    def test_round_trip_at_page_token_limit(self, facade: types.SimpleNamespace, caplog: pytest.LogCaptureFixture) -> None:
        """D1: 上限ちょうど（ASCII 512 文字）のページトークンを封じた cursor は、発行でき、開けて、監査ログに何も残さない。"""
        cursors, _ = _page_cursor(facade, caplog)
        position = {"page": "o" * 512, "skip": 3}
        token = cursors.issue(position, **_PAGE_BINDING)
        assert (cursors.open(token, **_PAGE_BINDING), _logged(caplog)) == (position, [])

    @pytest.mark.parametrize("page", ["o" * 513, "あ" * 512], ids=["D2-over-512-chars", "D2-cursor-over-2000-chars"])
    def test_issue_unopenable_raises_facade_error(self, facade: types.SimpleNamespace, caplog: pytest.LogCaptureFixture, page: str) -> None:
        """D2: 開けない cursor は発行せず、MAX_PAGE_TOKEN_CHARS を名指しした FacadeError にする（cursor の拒否としては残さない）。

        "あ" は 512 文字に収まっても、本体の JSON で \\uXXXX の 6 文字に広がり、cursor が 2000 文字を超える。
        """
        cursors, _ = _page_cursor(facade, caplog)
        with pytest.raises(facade.errors.FacadeError, match="MAX_PAGE_TOKEN_CHARS") as refused:
            cursors.issue({"page": page, "skip": 0}, **_PAGE_BINDING)
        assert (type(refused.value), _logged(caplog)) == (facade.errors.FacadeError, [])

    @pytest.mark.parametrize(
        "position",
        [
            {"page": None},
            {"skip": 0},
            {"page": None, "skip": 0, "extra": 1},
            {"page": None, "skip": -1},
            {"page": None, "skip": True},
            {"page": None, "skip": 1.0},
            {"page": None, "skip": "1"},
            {"page": 5, "skip": 0},
            {"page": "o" * 513, "skip": 0},
        ],
        ids=["D3-no-skip", "D3-no-page", "D3-extra-key", "D3-negative-skip", "D3-bool-skip", "D3-float-skip", "D3-str-skip", "D3-int-page", "D3-long-page"],
    )
    def test_open_bad_position_rejected_and_audited(
        self, facade: types.SimpleNamespace, caplog: pytest.LogCaptureFixture, position: dict[str, Any]
    ) -> None:
        """D3: 署名は合うが位置の形が違う cursor は、理由を区別しない文面で拒否し、拒否を監査ログに残す。"""
        cursors, audit = _page_cursor(facade, caplog)
        token = facade.signed_cursor.CursorCodec(_SECRET).issue(scope="orders_search", **_PAGE_BINDING, position=position)
        _assert_rejected_and_audited(facade, caplog, cursors, audit, token)

    def test_open_tampered_rejected_and_audited(self, facade: types.SimpleNamespace, caplog: pytest.LogCaptureFixture) -> None:
        """D4: 改ざんした cursor は拒否し、拒否を監査ログに残す。"""
        cursors, audit = _page_cursor(facade, caplog)
        token = cursors.issue({"page": "o:3", "skip": 0}, **_PAGE_BINDING)
        _assert_rejected_and_audited(facade, caplog, cursors, audit, _flipped(token))

    def test_open_over_cursor_limit_rejected(self, facade: types.SimpleNamespace, caplog: pytest.LogCaptureFixture) -> None:
        """D5: cursor の長さの上限を超えるものは、署名が合っても拒否する（発行側と同じ上限）。"""
        cursors, audit = _page_cursor(facade, caplog, max_cursor_chars=60)
        token = facade.signed_cursor.CursorCodec(_SECRET).issue(scope="orders_search", **_PAGE_BINDING, position={"page": None, "skip": 0})
        _assert_rejected_and_audited(facade, caplog, cursors, audit, token)

    def test_open_other_scope_rejected(self, facade: types.SimpleNamespace, caplog: pytest.LogCaptureFixture) -> None:
        """D6: 別の用途（ツール）の SignedPageCursor が発行した cursor は開けない。"""
        invoices, _ = _page_cursor(facade, caplog, scope="invoices_search")
        orders, audit = _page_cursor(facade, caplog)
        _assert_rejected_and_audited(facade, caplog, orders, audit, invoices.issue({"page": None, "skip": 0}, **_PAGE_BINDING))


_FP = "q1"


def _unsigned(facade: types.SimpleNamespace, *, scope: str = "orders_search", max_cursor_chars: int = 2000) -> Any:
    """見本と同じ上限（ページトークン 512 文字、既定の cursor 2000 文字）の署名なしの PageCursor を作る。"""
    return facade.cursor.PageCursor(scope=scope, max_page_token_chars=512, max_cursor_chars=max_cursor_chars)


def _sealed(facade: types.SimpleNamespace, cursors: Any, payload: Any) -> str:
    """任意の本体に、正しい照合値を付けた cursor を作る（照合値は合うが中身の形が違う cursor の検査用）。"""
    body = facade.cursor.encode(json.dumps(payload).encode("utf-8"))
    return f"{body}.{cursors._check(body, _FP)}"


class TestPageCursor:
    """既定の署名なしの一覧の続きの cursor。"""

    def test_round_trip_at_page_token_limit(self, facade: types.SimpleNamespace) -> None:
        """E1: 上限ちょうど（ASCII 512 文字）のページトークンを封じた cursor は、発行でき、別のインスタンスでも開ける。"""
        position = {"page": "o" * 512, "skip": 3}
        token = _unsigned(facade).issue(position, fingerprint=_FP)
        assert _unsigned(facade).open(token, fingerprint=_FP) == position

    @pytest.mark.parametrize("page", ["o" * 513, "あ" * 512], ids=["E2-over-512-chars", "E2-cursor-over-2000-chars"])
    def test_issue_unopenable_raises_facade_error(self, facade: types.SimpleNamespace, page: str) -> None:
        """E2: 開けない cursor は発行せず、MAX_PAGE_TOKEN_CHARS を名指しした FacadeError にする。"""
        with pytest.raises(facade.errors.FacadeError, match="MAX_PAGE_TOKEN_CHARS") as refused:
            _unsigned(facade).issue({"page": page, "skip": 0}, fingerprint=_FP)
        assert type(refused.value) is facade.errors.FacadeError

    @pytest.mark.parametrize(
        "payload",
        [
            {"v": 1, "pos": {"page": None}},
            {"v": 1, "pos": {"page": None, "skip": -1}},
            {"v": 1, "pos": {"page": None, "skip": True}},
            {"v": 1, "pos": {"page": 5, "skip": 0}},
            {"v": 2, "pos": {"page": None, "skip": 0}},
            {"v": 1, "pos": []},
            [1, 2],
        ],
        ids=["E3-no-skip", "E3-negative-skip", "E3-bool-skip", "E3-int-page", "E3-version-2", "E3-pos-list", "E3-not-object"],
    )
    def test_open_bad_body_rejected(self, facade: types.SimpleNamespace, payload: Any) -> None:
        """E3: 照合値は合うが版・位置の形が違う cursor は、理由を区別しない文面で拒否する。"""
        cursors = _unsigned(facade)
        with pytest.raises(facade.errors.CursorError, match="使えません"):
            cursors.open(_sealed(facade, cursors, payload), fingerprint=_FP)

    @pytest.mark.parametrize(
        "mutate",
        [
            lambda cursor: cursor[:-2] + ("AA" if cursor[-2:] != "AA" else "BB"),
            lambda cursor: "x" + cursor,
            lambda cursor: cursor.replace(".", ""),
            lambda cursor: cursor + "\u3042",
        ],
        ids=["E4-tampered-check", "E4-tampered-body", "E4-no-separator", "E4-non-ascii"],
    )
    def test_open_tampered_rejected(self, facade: types.SimpleNamespace, mutate: Any) -> None:
        """E4: 書き換えた cursor は拒否する。"""
        cursors = _unsigned(facade)
        token = cursors.issue({"page": "o:3", "skip": 0}, fingerprint=_FP)
        with pytest.raises(facade.errors.CursorError, match="使えません"):
            cursors.open(mutate(token), fingerprint=_FP)

    def test_open_undecodable_body_rejected(self, facade: types.SimpleNamespace) -> None:
        """E5: 照合値が合っても、本体を読めない cursor は拒否する。"""
        cursors = _unsigned(facade)
        body = "!!!"
        with pytest.raises(facade.errors.CursorError, match="使えません"):
            cursors.open(f"{body}.{cursors._check(body, _FP)}", fingerprint=_FP)

    def test_open_other_fingerprint_rejected(self, facade: types.SimpleNamespace) -> None:
        """E6: 検索条件を変えて開くと拒否する。"""
        cursors = _unsigned(facade)
        token = cursors.issue({"page": None, "skip": 0}, fingerprint=_FP)
        with pytest.raises(facade.errors.CursorError, match="使えません"):
            cursors.open(token, fingerprint="q2")

    def test_open_other_scope_rejected(self, facade: types.SimpleNamespace) -> None:
        """E7: 別の用途（ツール）の PageCursor が発行した cursor は開けない。"""
        token = _unsigned(facade, scope="invoices_search").issue({"page": None, "skip": 0}, fingerprint=_FP)
        with pytest.raises(facade.errors.CursorError, match="使えません"):
            _unsigned(facade).open(token, fingerprint=_FP)

    def test_open_over_cursor_limit_rejected(self, facade: types.SimpleNamespace) -> None:
        """E8: cursor の長さの上限を超えるものは、照合値が合っても拒否する（発行側と同じ上限）。"""
        token = _unsigned(facade).issue({"page": "o" * 100, "skip": 0}, fingerprint=_FP)
        with pytest.raises(facade.errors.CursorError, match="使えません"):
            _unsigned(facade, max_cursor_chars=60).open(token, fingerprint=_FP)
