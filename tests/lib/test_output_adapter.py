# デシジョンテーブル
#
# A. 関数: claq.lib.output_adapter.adapt_deny_output
# | ID | reason | 期待値                                                       | 備考                     |
# |----|--------|--------------------------------------------------------------|--------------------------|
# | A1 | 任意   | {"permissionDecision": "deny", "permissionDecisionReason": reason} | host 分岐なしの合併出力 |
#
# B. 関数: claq.lib.output_adapter.print_session_start_output
# | ID | additional_context | 期待値                                                                        | 備考                         |
# |----|--------------------|-------------------------------------------------------------------------------|------------------------------|
# | B1 | 非 ASCII を含む    | stdout に additionalContext と hookSpecificOutput を同梱した 1 行 JSON（非エスケープ） | Copilot と Claude Code の両方が読む |

"""claq.lib.output_adapter のテスト（host 分岐ゼロの合併出力。環境変数やハーネス値に関わらず出力は常に同一）。"""

from __future__ import annotations

import json

import pytest

from claq.lib import output_adapter


def test_adapt_deny_output_returns_deny_json() -> None:
    """A1: stdout 用の permissionDecision: deny JSON を返す。"""
    stdout = output_adapter.adapt_deny_output("dangerous flag")

    assert json.loads(stdout) == {"permissionDecision": "deny", "permissionDecisionReason": "dangerous flag"}


def test_print_session_start_output_writes_merged_json(capsys: pytest.CaptureFixture[str]) -> None:
    """B1: トップレベルの additionalContext と hookSpecificOutput を同梱した JSON を 1 行で書き、非 ASCII はエスケープしない。"""
    output_adapter.print_session_start_output("文脈")

    out = capsys.readouterr().out
    assert out.endswith("\n") and out.count("\n") == 1
    assert "文脈" in out
    assert json.loads(out) == {
        "additionalContext": "文脈",
        "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "文脈"},
    }
