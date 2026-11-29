# デシジョンテーブル
#
# A. 関数: claq.mem.learn_payload.build_payload
# | ID | CLAQ_LEARN_<対象フィールド> | CLAQ_LEARN_SOURCE / STATUS | 期待値                 | 備考                                                    |
# |----|-----------------------------|----------------------------|------------------------|---------------------------------------------------------|
# | A1 | 8 フィールドすべて非空      | 未設定                     | 全キーを持つ payload   |                                                         |
# | A2 | 一部が空文字                | 未設定                     | 空のキーを落とす       | learn 側の既定値を活かす                                |
# | A3 | 一部だけ設定                | 設定あり                   | source / status を無視 | ADR untrusted-input: 呼び出し元に authority が無い      |
# | A4 | すべて未設定                | 未設定                     | 空の payload           |                                                         |
#
# B. 関数: claq.mem.learn_payload.main
# | ID | 環境                   | 期待値                                          | 備考 |
# |----|------------------------|-------------------------------------------------|------|
# | B1 | 非 ASCII を含む値あり  | ensure_ascii=False の JSON を stdout、0 を返す  |      |
#
# C. 軸: モジュール実行（python -m claq.mem.learn_payload）
# | ID | 起動              | 期待値          | 備考                     |
# |----|-------------------|-----------------|--------------------------|
# | C1 | run_name=__main__ | SystemExit(0)   | launcher の runpy 経路   |

"""claq.mem.learn_payload のテスト。"""

from __future__ import annotations

import json
import runpy
import sys

import pytest

from claq.mem.learn_payload import build_payload, main


@pytest.mark.parametrize(
    ("environ", "expected"),
    [
        (
            {
                "CLAQ_LEARN_KEY": "k",
                "CLAQ_LEARN_KIND": "pitfall",
                "CLAQ_LEARN_SCOPE": "repo",
                "CLAQ_LEARN_TITLE": "t",
                "CLAQ_LEARN_BODY": "b",
                "CLAQ_LEARN_DOMAIN": "testing",
                "CLAQ_LEARN_CONFIDENCE": "0.8",
                "CLAQ_LEARN_SOURCE_REF": "docs/x.md",
            },
            {
                "key": "k",
                "kind": "pitfall",
                "scope": "repo",
                "title": "t",
                "body": "b",
                "domain": "testing",
                "confidence": "0.8",
                "source_ref": "docs/x.md",
            },
        ),
        (
            {"CLAQ_LEARN_KIND": "fact", "CLAQ_LEARN_TITLE": "t", "CLAQ_LEARN_BODY": ""},
            {"kind": "fact", "title": "t"},
        ),
        (
            {
                "CLAQ_LEARN_KIND": "fact",
                "CLAQ_LEARN_TITLE": "t",
                "CLAQ_LEARN_SOURCE": "human",
                "CLAQ_LEARN_STATUS": "active",
            },
            {"kind": "fact", "title": "t"},
        ),
        ({}, {}),
    ],
    ids=["A1-all-fields", "A2-empty-dropped", "A3-source-status-ignored", "A4-no-env"],
)
def test_build_payload(environ: dict[str, str], expected: dict[str, str]) -> None:
    """A1, A2, A3, A4: ``CLAQ_LEARN_*`` の空でない対象フィールドだけを payload へ載せる。"""
    assert build_payload(environ) == expected


def test_main_writes_json_to_stdout(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """B1: main が payload を JSON として stdout へ書き、0 を返すこと。"""
    monkeypatch.setenv("CLAQ_LEARN_KIND", "howto")
    monkeypatch.setenv("CLAQ_LEARN_TITLE", "非 ASCII も素通しする ✓")

    assert main() == 0
    assert json.loads(capsys.readouterr().out) == {"kind": "howto", "title": "非 ASCII も素通しする ✓"}


def test_module_entrypoint_exits_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    """C1: ``-m`` 実行（launcher の runpy 経路）が SystemExit(0) で終わること。"""
    monkeypatch.setattr(sys, "argv", ["claq.mem.learn_payload"])

    with pytest.raises(SystemExit) as excinfo:
        runpy.run_module("claq.mem.learn_payload", run_name="__main__")

    assert excinfo.value.code == 0
