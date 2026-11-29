# デシジョンテーブル
#
# A. 関数: facade.audit_log.AuditLog.subject
# | ID | 主体の文字列             | 期待値                                              | 備考               |
# |----|--------------------------|-----------------------------------------------------|--------------------|
# | A1 | 通常の文字だけ           | 用途名を前置した鍵の HMAC-SHA256 の先頭 32 桁       |                    |
# | A2 | 対になっていないサロゲート | 例外を出さず A1 と同じ式で要約                      | surrogatepass      |
#
# B. 関数: facade.audit_log.AuditLog.personal_returned
# | ID | paths | count | 主体の関数 | 期待値                                   | 備考                  |
# |----|-------|-------|------------|------------------------------------------|-----------------------|
# | B1 | 非空  | 1 以上 | 値を返す   | INFO で 1 行（要約・ツール・パス・件数） | `if paths and count`  |
# | B2 | 空    | 1 以上 | 呼ばない   | 記録しない                               | 主体を引かない        |
# | B3 | 非空  | 0     | 呼ばない   | 記録しない                               | 主体を引かない        |
# | B4 | 非空  | 1 以上 | 例外を投げる | 主体の例外をそのまま投げる             | fail-closed           |
#
# C. 関数: facade.audit_log.AuditLog.cursor_rejected
# | ID | 操作         | 期待値                               | 備考 |
# |----|--------------|--------------------------------------|------|
# | C1 | 拒否を記録   | WARNING で 1 行（要約・ツール）      |      |

"""upstream-protection-overlay の facade/audit_log.py（監査ログ）のテスト。"""

from __future__ import annotations

import hashlib
import hmac
import logging
import types

import pytest

from ._support import _AUDIT_SECRET, _audit_log, _logged


def _never() -> str:
    """呼ばれたら落とす（引いてはいけない主体の代わり）。"""
    raise AssertionError("引いてはいけない主体を引きました")


class TestAuditLog:
    """監査ログ（主体の鍵付きの要約と、残す行）。"""

    @pytest.mark.parametrize("principal", ["alice", "user" + chr(0xDC80)], ids=["A1-plain", "A2-lone-surrogate"])
    def test_subject_is_domain_separated_hmac(self, facade: types.SimpleNamespace, caplog: pytest.LogCaptureFixture, principal: str) -> None:
        """A1, A2: 主体の要約は、鍵の素材に用途名を前置した鍵の HMAC-SHA256 の先頭 32 桁（主体そのものはログに出ない）。対になっていないサロゲート（環境変数の不正なバイト）が混じっても、例外を出さずに要約する。"""
        audit = _audit_log(facade, caplog, "test-audit-subject")
        expected = hmac.new(b"audit-subject:" + _AUDIT_SECRET, principal.encode("utf-8", "surrogatepass"), hashlib.sha256)
        assert audit.subject(principal) == expected.hexdigest()[:32]

    def test_personal_returned_logs_one_info_line(self, facade: types.SimpleNamespace, caplog: pytest.LogCaptureFixture) -> None:
        """B1: 個人情報の項目を返したら、主体の要約・ツール・パス・件数を INFO で 1 行残す（値は残さない）。"""
        audit = _audit_log(facade, caplog, "test-audit-personal")
        audit.personal_returned("orders_get", ["a.b", "c"], 2, principal=lambda: "alice")
        assert _logged(caplog) == [
            (logging.INFO, f"personal fields returned: subject={audit.subject('alice')} tool=orders_get paths=a.b,c count=2")
        ]

    @pytest.mark.parametrize(("paths", "count"), [([], 3), (["a.b"], 0)], ids=["B2-no-paths", "B3-zero-count"])
    def test_personal_returned_nothing_returned_skips_principal(
        self, facade: types.SimpleNamespace, caplog: pytest.LogCaptureFixture, paths: list[str], count: int
    ) -> None:
        """B2, B3: 個人情報の項目が無いか 0 件なら、記録せず、主体も引かない（主体を決められなくても失敗にしない）。"""
        audit = _audit_log(facade, caplog, "test-audit-skip")
        audit.personal_returned("orders_search", paths, count, principal=_never)
        assert _logged(caplog) == []

    def test_personal_returned_unknown_principal_fails_closed(self, facade: types.SimpleNamespace, caplog: pytest.LogCaptureFixture) -> None:
        """B4: 主体を決められなければ、記録できないまま個人情報を返さない（主体の失敗をそのまま投げる）。"""
        audit = _audit_log(facade, caplog, "test-audit-unknown")

        def unknown() -> str:
            """主体を決められない。"""
            raise facade.errors.FacadeError("主体を決められません")

        with pytest.raises(facade.errors.FacadeError, match="主体を決められません"):
            audit.personal_returned("orders_get", ["a.b"], 1, principal=unknown)

    def test_cursor_rejected_logs_one_warning(self, facade: types.SimpleNamespace, caplog: pytest.LogCaptureFixture) -> None:
        """C1: cursor を拒否したら、主体の要約とツールを WARNING で 1 行残す。"""
        audit = _audit_log(facade, caplog, "test-audit-cursor")
        audit.cursor_rejected("orders_search", "alice")
        assert _logged(caplog) == [(logging.WARNING, f"cursor rejected: subject={audit.subject('alice')} tool=orders_search")]
