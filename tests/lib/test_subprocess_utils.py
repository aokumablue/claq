# デシジョンテーブル
#
# A. 関数: claq.lib.subprocess_utils.run_text
# | ID | extra_env | 実行      | 期待値                                                         | 備考                      |
# |----|-----------|-----------|----------------------------------------------------------------|---------------------------|
# | A1 | 非空      | 差し替え  | UTF-8 text・check なし・出力捕捉、env は現在の環境 + extra_env | `if extra_env` 真          |
# | A2 | None      | 差し替え  | 同上、env は現在の環境のコピー                                 | `if extra_env` 偽          |
# | A3 | None      | 実コマンド | 引数の組が subprocess.run に受理され returncode を返す         | 差し替えでは型の誤りを見逃す |

"""subprocess_utils のテスト。"""

from __future__ import annotations

import os
import subprocess

import pytest

from claq.lib.subprocess_utils import run_text


@pytest.mark.parametrize("extra_env", [{"EXTRA_ENV": "2"}, None], ids=["A1-extra-env", "A2-without-extra-env"])
def test_run_text_enforces_text_encoding_and_env(
    monkeypatch: pytest.MonkeyPatch, extra_env: dict[str, str] | None
) -> None:
    """A1, A2: UTF-8 text モード・check なし・出力捕捉で呼び、環境は現在の環境に extra_env を重ねたものにする。"""
    calls: list[tuple[list[str], dict[str, object]]] = []

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        """呼び出しを記録して成功を返す。"""
        calls.append((cmd, kwargs))
        return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

    monkeypatch.setenv("BASE_ENV", "1")
    monkeypatch.setattr(subprocess, "run", fake_run)

    result = run_text(["echo", "hi"], timeout=1.5, extra_env=extra_env)

    assert result.stdout == "ok"
    expected_kwargs = {
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "capture_output": True,
        "check": False,
        "timeout": 1.5,
        "env": {**os.environ, **(extra_env or {})},
    }
    assert calls == [(["echo", "hi"], expected_kwargs)]


def test_run_text_runs_real_command() -> None:
    """A3: 実際の subprocess.run へ渡す引数の組み合わせが有効で、コマンドを実行できる。"""
    assert run_text(["true"], timeout=10).returncode == 0
