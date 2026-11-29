# デシジョンテーブル
#
# A. 関数: claq.launcher.build_env
# | ID | CLAUDE_PLUGIN_ROOT | PYTHONPATH | PATH   | 期待値                                           | 備考                                   |
# |----|--------------------|------------|--------|--------------------------------------------------|----------------------------------------|
# | A1 | 未設定             | 未設定     | 設定   | CLAUDE_PLUGIN_ROOT=PLUGIN_ROOT・PYTHONPATH=src   | setdefault                             |
# | A2 | 設定               | 未設定     | 設定   | CLAUDE_PLUGIN_ROOT を保つ                        |                                        |
# | A3 | 未設定             | 設定       | 設定   | PYTHONPATH=src + 既存                            |                                        |
# | A4 | 未設定             | 未設定     | 未設定 | PATH を足さない                                  | .venv を見ず VIRTUAL_ENV も付けない     |
#
# B. 関数: claq.launcher.force_utf8_streams
# | ID | reconfigure         | 期待値                                                  | 備考                               |
# |----|---------------------|---------------------------------------------------------|------------------------------------|
# | B1 | 成功                | stdout を utf-8/replace、stderr を utf-8/backslashreplace | stderr の不正 UTF-8 を ? に潰さない |
# | B2 | OSError・ValueError | 握って次のストリームへ進む                              |                                    |
# | B3 | 持たない            | 何もしない                                              | テストの差し替え                   |
#
# C. 関数: claq.launcher._python_is_unsupported
# | ID | sys.version_info | 期待値                                                        | 備考                         |
# |----|------------------|---------------------------------------------------------------|------------------------------|
# | C1 | 3.12 以上        | False・何も書かない                                           |                              |
# | C2 | 3.12 未満        | True・実インタプリタと版の 1 行 + claqProtectionDisabled JSON | fail-open を見落とさせない   |
#
# D. 関数: claq.launcher._run_module_in_process
# | ID | runpy の結果          | 対象         | 期待値                                   | 備考                                |
# |----|-----------------------|--------------|------------------------------------------|-------------------------------------|
# | D1 | 正常終了              | 任意         | 0                                        | sys.argv を [target, *args] にする  |
# | D2 | SystemExit(None / 0)  | 任意         | 0                                        |                                     |
# | D3 | SystemExit(int)       | 任意         | その int                                 |                                     |
# | D4 | SystemExit(文字列)    | 任意         | 1・stderr に文字列                       |                                     |
# | D5 | 例外                  | 保護フック外 | 1・stderr に ERROR                       |                                     |
# | D6 | 例外                  | 保護フック   | 1・ERROR + claqProtectionDisabled JSON   | 保護の喪失を見えるようにする        |
#
# E. 関数: claq.launcher.main
# | ID | Python    | 引数                 | detach    | 期待値                                         | 備考                                     |
# |----|-----------|----------------------|-----------|------------------------------------------------|------------------------------------------|
# | E1 | 3.12 未満 | 任意                 | -         | 0・対象を実行しない・stdout を汚さない         | fail-open                                |
# | E2 | 3.12 以上 | 対象あり             | -         | src が sys.path に無ければ先頭へ足す           |                                          |
# | E3 | 3.12 以上 | 無し・`--bg` だけ    | -         | 1・usage                                       |                                          |
# | E4 | 3.12 以上 | 対象 [args]          | -         | write_env_pointer の後にインプロセス実行       | ADR plugin-root-resolution: 全 hook 起動で更新 |
# | E5 | 3.12 以上 | `--bg` 対象 [args]   | 受付      | `python -m` で detach・stdin を渡し 0          |                                          |
# | E6 | 3.12 以上 | `--bg` 対象 [args]   | OSError   | 1・stderr にエラー                             | exit code は子の起動を受け付けたか       |
# | E7 | -         | `__main__` として引数なし | -    | SystemExit(1)                                  |                                          |
#
# F. 軸: 非 UTF-8 ロケールの実プロセス
# | ID | 経路         | 期待値                                       | 備考                                |
# |----|--------------|----------------------------------------------|-------------------------------------|
# | F1 | インプロセス | 非 ASCII の注入が壊れず exit 0               | force_utf8_streams                  |
# | F2 | `--bg` の子  | bg ログに UnicodeEncodeError が出ない        | build_env の PYTHONIOENCODING       |
#
# G. 軸: PROTECTION_HOOKS と hooks.json の同期
# | ID | 対象                                | 期待値 | 備考 |
# |----|-------------------------------------|--------|------|
# | G1 | hooks.json の PreToolUse のモジュール | PROTECTION_HOOKS と一致 |  |

"""launcher モジュール（インプロセス実行版）のテスト。"""

from __future__ import annotations

import json
import os
import runpy
import subprocess
import sys
import time
from pathlib import Path

import pytest

import claq.launcher as launcher

from ..mem._support import _seed

LAUNCHER_PATH = Path(launcher.__file__).resolve()


@pytest.fixture(autouse=True)
def _isolate_claq_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """main() が全 hook 起動で書く ~/.claq/env.sh 等を、実 HOME ではなく tmp へ向ける（state dir は ``$HOME`` 固定）。"""
    monkeypatch.setenv("HOME", str(tmp_path))


def _stub_run_in_process(monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    """_run_module_in_process を呼び出し記録用スタブ（終了コード 0）に差し替える。"""
    captured: dict[str, object] = {}

    def fake_run_in_process(target: str, target_args: list[str]) -> int:
        """ターゲットと引数を記録して 0 を返す。"""
        captured["target"] = target
        captured["args"] = target_args
        return 0

    monkeypatch.setattr(launcher, "_run_module_in_process", fake_run_in_process)
    return captured


def _non_utf8_env(home: Path) -> dict[str, str]:
    """ホスト固有の変数を除き、Windows の既定コードページを POSIX で近似した非 UTF-8 ロケールの環境を返す。"""
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("CODEX_", "GROK_", "COPILOT_"))
        and key not in {"CLAUDECODE", "CLAQ_HOME", "CLAUDE_PLUGIN_ROOT"}
    }
    env.update(
        {"HOME": str(home), "CLAQ_DATA_PATH": str(home), "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}
    )
    return env


def _run_launcher(home: Path, *args: str, stdin: str) -> subprocess.CompletedProcess[str]:
    """非 UTF-8 ロケールの実プロセスとして launcher を起動する。"""
    return subprocess.run(
        [sys.executable, str(LAUNCHER_PATH), *args],
        input=stdin,
        capture_output=True,
        text=True,
        env=_non_utf8_env(home),
        timeout=60,
        check=False,
    )


@pytest.mark.parametrize(
    ("path", "pythonpath", "plugin_root"),
    [
        ("/usr/local/bin", None, None),
        ("/usr/local/bin", "base-path", None),
        ("/usr/local/bin", None, "/already/set"),
        (None, None, None),
    ],
    ids=["A1-defaults", "A3-appends-existing-pythonpath", "A2-keeps-existing-plugin-root", "A4-without-path"],
)
def test_build_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, path: str | None, pythonpath: str | None, plugin_root: str | None
) -> None:
    """A1, A2, A3, A4: build_env は repo-local .venv を見ず、PYTHONPATH・CLAUDE_PLUGIN_ROOT・PYTHONIOENCODING だけを整える。

    PYTHONIOENCODING は detach 子（`-m <module>` 起動で force_utf8_streams を通らない）の日本語警告を
    非 UTF-8 ロケールの bg ログで壊さないため。errors を ``strict`` にするとサロゲートで子だけが落ちる。
    """
    venv_python = tmp_path / ".venv" / "bin" / "python3"
    venv_python.parent.mkdir(parents=True)
    venv_python.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
    monkeypatch.setattr(launcher, "PLUGIN_ROOT", tmp_path)
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    for name, value in (("PATH", path), ("PYTHONPATH", pythonpath), ("CLAUDE_PLUGIN_ROOT", plugin_root)):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)

    env = launcher.build_env()

    assert "VIRTUAL_ENV" not in env
    assert env.get("PATH") == path
    assert env["PYTHONPATH"] == os.pathsep.join([str(tmp_path / "src"), *filter(None, [pythonpath])])
    assert env["CLAUDE_PLUGIN_ROOT"] == (plugin_root or str(tmp_path))
    assert env["PYTHONIOENCODING"] == "utf-8:replace"


class TestForceUtf8Streams:
    """`force_utf8_streams`（出力エンコーディングの固定）のテスト。

    stdout がパイプかつ UTF-8 モード無効のとき、Python はロケール由来のエンコーディングを使う
    （Windows の既定コードページ、`LC_ALL=C` の Linux では ASCII）。その状態で日本語を書くと
    UnicodeEncodeError になり、フックは注入も deny もできないまま exit 1 で落ちる。
    """

    @pytest.mark.parametrize("error", [None, OSError("bad fd"), ValueError("detached")], ids=["B1-ok", "B2-oserror", "B2-valueerror"])
    def test_reconfigures_both_streams_to_utf8(self, monkeypatch: pytest.MonkeyPatch, error: Exception | None) -> None:
        """B1, B2: stdout は host が読むデータなので `replace`、stderr は既定の `backslashreplace` で UTF-8 にする。

        stderr を `replace` にすると surrogateescape 由来の不正 UTF-8 ファイル名が ``\\udcXX`` から `?` に落ち、
        診断情報が消える。reconfigure 自体が失敗してもフック本来の処理を止めず、もう一方の設定へ進む。
        """
        calls: list[tuple[str, dict]] = []

        class _Stream:
            """reconfigure の引数を記録し、``error`` があれば送出するストリーム。"""

            def __init__(self, name: str) -> None:
                """記録に使うストリーム名を持つ。"""
                self._name = name

            def reconfigure(self, **kwargs: object) -> None:
                """引数を記録する。"""
                calls.append((self._name, dict(kwargs)))
                if error is not None:
                    raise error

        monkeypatch.setattr(launcher.sys, "stdout", _Stream("stdout"))
        monkeypatch.setattr(launcher.sys, "stderr", _Stream("stderr"))

        launcher.force_utf8_streams()

        assert calls == [
            ("stdout", {"encoding": "utf-8", "errors": "replace"}),
            ("stderr", {"encoding": "utf-8", "errors": "backslashreplace"}),
        ]

    def test_stream_without_reconfigure_is_skipped(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """B3: `reconfigure` を持たないストリーム（テストの差し替え等）でも落ちないこと。"""
        monkeypatch.setattr(launcher.sys, "stdout", object())
        monkeypatch.setattr(launcher.sys, "stderr", object())

        launcher.force_utf8_streams()


class TestPythonIsUnsupported:
    """Python 3.12 未満の fail-open 判定。"""

    def test_supported_on_312(self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
        """C1: 3.12.0 なら何も書かず False を返す。"""
        monkeypatch.setattr(launcher.sys, "version_info", (3, 12, 0))

        assert launcher._python_is_unsupported() is False
        assert capsys.readouterr().err == ""

    @pytest.mark.parametrize("version", [(3, 9, 6), (3, 11, 9)], ids=["C2-3.9", "C2-3.11"])
    def test_unsupported_on_old_python_and_writes_stderr(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], version: tuple[int, int, int]
    ) -> None:
        """C2: 3.12 未満なら stderr に実際に動いたインタプリタとその版、構造化 JSON を書いて True を返す。

        wrapper は CLAQ_PYTHON も採るため、`python3` と決め打ちで書くと CLAQ_PYTHON が古いときに
        直す対象を取り違える。
        """
        monkeypatch.setattr(launcher.sys, "version_info", version)
        displayed = ".".join(str(part) for part in version)

        assert launcher._python_is_unsupported() is True
        lines = capsys.readouterr().err.splitlines()
        assert lines[0] == (
            f"ERROR: claq requires Python 3.12+; {launcher.sys.executable} is {displayed}. "
            "Put Python 3.12+ on PATH as `python3`, or set CLAQ_PYTHON to its absolute path "
            "(claq does not create a venv)."
        )
        assert json.loads(lines[1]) == {
            "claqProtectionDisabled": True,
            "reason": "unsupported_python_version",
            "detectedVersion": displayed,
            "requiredVersion": "3.12+",
        }


@pytest.mark.parametrize(
    ("raised", "expected_code", "expected_err"),
    [
        (None, 0, ""),
        (SystemExit(0), 0, ""),
        (SystemExit(), 0, ""),
        (SystemExit(2), 2, ""),
        (SystemExit("bad"), 1, "bad\n"),
        (RuntimeError("boom"), 1, "ERROR: target: boom\n"),
    ],
    ids=["D1-normal-completion", "D2-exit-0", "D2-exit-none", "D3-exit-2", "D4-exit-message", "D5-unexpected-exception"],
)
def test_run_module_in_process(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    raised: BaseException | None,
    expected_code: int,
    expected_err: str,
) -> None:
    """D1, D2, D3, D4, D5: sys.argv を target と引数へ差し替えて __main__ として runpy し、終了の仕方を終了コードへ変換する。"""
    monkeypatch.setattr(sys, "argv", ["placeholder"])
    calls: list[tuple[object, ...]] = []

    def fake_run_module(target: str, run_name: str | None = None, alter_sys: bool | None = None) -> None:
        """呼び出し時の引数と sys.argv を記録し、``raised`` があれば送出する。"""
        calls.append((target, list(sys.argv), run_name, alter_sys))
        if raised is not None:
            raise raised

    monkeypatch.setattr(launcher.runpy, "run_module", fake_run_module)

    assert launcher._run_module_in_process("target", ["arg"]) == expected_code
    assert calls == [("target", ["target", "arg"], "__main__", True)]
    assert capsys.readouterr().err == expected_err


def test_protection_hook_exception_marks_protection_disabled(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """D6: 保護フックが例外で落ちたときだけ claqProtectionDisabled の印を出す（保護の喪失を見えるようにする）。"""
    target = "claq.hooks.config_protection"

    def fake_run_module(*_args: object, **_kwargs: object) -> None:
        """保護フックの例外を模す。"""
        raise RuntimeError("boom")

    monkeypatch.setattr(launcher.runpy, "run_module", fake_run_module)

    assert launcher._run_module_in_process(target, []) == 1
    assert capsys.readouterr().err == (
        f'ERROR: {target}: boom\n{{"claqProtectionDisabled": true, "reason": "hook_raised", "module": "{target}"}}\n'
    )


class TestMain:
    """main() の引数処理・detach・バージョンガード。"""

    @pytest.fixture(autouse=True)
    def _assume_python_312(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """main の 3.12 ガードを通過させる。古い版のテストは上書きする。"""
        monkeypatch.setattr(launcher.sys, "version_info", (3, 12, 0))

    @staticmethod
    def _stub_detach(monkeypatch: pytest.MonkeyPatch, accepted: bool) -> dict[str, object]:
        """stdin を ``{}`` にし、detach_process を記録用スタブへ差し替える（``accepted`` が False なら OSError）。"""
        captured: dict[str, object] = {}

        def fake_detach(cmd: list[str], raw: str, *, env: dict[str, str] | None = None) -> None:
            """コマンドと stdin を記録し、受付に失敗する場合は OSError を送出する。"""
            captured.update(cmd=cmd, raw=raw)
            if not accepted:
                raise OSError("no log dir")

        monkeypatch.setattr("claq.lib.stdin_io.read_raw_stdin", lambda: "{}")
        monkeypatch.setattr("claq.lib.detach.detach_process", fake_detach)
        monkeypatch.setattr(launcher, "build_env", lambda: {})
        return captured

    @pytest.mark.parametrize("version", [(3, 9, 6), (3, 11, 9)], ids=["E1-3.9", "E1-3.11"])
    def test_old_python_returns_zero_without_running(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], version: tuple[int, int, int]
    ) -> None:
        """E1: 3.12 未満ではターゲットを実行せず、stdout を汚さず 0 を返す。"""
        monkeypatch.setattr(launcher.sys, "version_info", version)
        in_process = _stub_run_in_process(monkeypatch)

        assert launcher.main(["claq.mem.cli", "context"]) == 0
        assert in_process == {}
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "3.12" in captured.err
        assert ".".join(str(part) for part in version) in captured.err

    def test_inserts_src_dir_when_missing(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """E2: src ディレクトリが sys.path に無ければ先頭へ挿入する。"""
        src = str(launcher.PLUGIN_ROOT / "src")
        monkeypatch.setattr(sys, "path", [p for p in sys.path if p != src])
        _stub_run_in_process(monkeypatch)

        assert launcher.main(["some.target"]) == 0
        assert sys.path[0] == src

    @pytest.mark.parametrize("argv", [[], ["--bg"]], ids=["E3-no-args", "E3-bg-without-target"])
    def test_missing_target_prints_usage(self, capsys: pytest.CaptureFixture[str], argv: list[str]) -> None:
        """E3: ターゲットが無ければ usage を出して 1。"""
        assert launcher.main(argv) == 1
        assert "Usage: runtime/claq-hook" in capsys.readouterr().err

    def test_normal_invocation_runs_in_process(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """E4: 通常起動は env.sh ポインタを更新してから、ターゲットと引数をインプロセス実行する。"""
        order: list[str] = []
        monkeypatch.setattr("claq.lib.env_pointer.write_env_pointer", lambda: order.append("pointer"))
        monkeypatch.setattr(launcher, "_run_module_in_process", lambda target, args: order.append(f"{target}{args}") or 0)

        assert launcher.main(["claq.hooks.config_protection", "extra"]) == 0
        assert order == ["pointer", "claq.hooks.config_protection['extra']"]

    @pytest.mark.parametrize(
        ("target", "args"),
        [("claq.hooks.config_protection", ["a", "b"]), ("claq.mem.cli", [])],
        ids=["E5-with-args", "E5-without-args"],
    )
    def test_bg_detaches_module_invocation(self, monkeypatch: pytest.MonkeyPatch, target: str, args: list[str]) -> None:
        """E5: --bg は host に関わらずインプロセス実行せず ``python -m`` で detach し、stdin を渡して 0 を返す。"""
        captured = self._stub_detach(monkeypatch, accepted=True)
        in_process = _stub_run_in_process(monkeypatch)

        assert launcher.main(["--bg", target, *args]) == 0
        assert in_process == {}
        assert captured == {"cmd": [sys.executable, "-m", target, *args], "raw": "{}"}

    def test_bg_detach_failure_returns_nonzero(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """E6: detach の受付失敗は非 0 を返し、stderr にエラーを書く。

        docs/adr/hook-failure-direction.md は親の exit code を「子の起動を受け付けたか」と定義する。
        受付に失敗したのに 0 を返すと、呼び出し側は起動されていない処理を受付成功と誤認する。
        """
        self._stub_detach(monkeypatch, accepted=False)

        assert launcher.main(["--bg", "claq.mem.cli", "handoff"]) == 1
        assert capsys.readouterr().err == "[Hook] Error detaching claq.mem.cli: no log dir\n"

    def test_entrypoint_returns_usage_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """E7: ``python3 -m claq.launcher`` 相当は引数なしで usage 終了する。"""
        monkeypatch.setattr(sys, "argv", ["launcher.py"])

        with pytest.raises(SystemExit) as excinfo:
            runpy.run_module("claq.launcher", run_name="__main__")

        assert excinfo.value.code == 1



def test_non_ascii_output_survives_a_non_utf8_locale(tmp_path: Path) -> None:
    """F1: UTF-8 でないロケールでも、非 ASCII を含む注入が壊れず exit 0 で返ること（本プロセスの stdout は UTF-8 なので実プロセスで見る）。"""
    _seed(tmp_path, key="k", title="検査 ✓ の知識", body="b")

    result = _run_launcher(
        tmp_path, "claq.mem.cli", "context", stdin=json.dumps({"session_id": "s", "source": "startup"})
    )

    assert result.returncode == 0, result.stderr
    assert "検査 ✓ の知識" in result.stdout


def test_background_child_writes_non_ascii_log_under_non_utf8_locale(tmp_path: Path) -> None:
    """F2: 非 UTF-8 ロケールでも、detach 子の日本語ログが壊れず書けること。

    `--bg` 経路は実プロセスでしか再現しない。壊れた handoff payload を渡して
    子に警告を書かせ、bg ログに UnicodeEncodeError が出ないことを見る。
    """
    result = _run_launcher(tmp_path, "--bg", "claq.mem.cli", "handoff", stdin='{"handoff": "日本語の引き継ぎ ✓"}')
    assert result.returncode == 0, result.stderr

    # ログが出ないのが正常系なので、短い猶予だけ待って判定する。
    deadline = time.monotonic() + 5
    log_dir = tmp_path / ".claq" / "logs"
    while time.monotonic() < deadline:
        logs = sorted(log_dir.glob("bg-*.log"))
        if logs and logs[-1].stat().st_size:
            break
        time.sleep(0.1)

    for log in log_dir.glob("bg-*.log"):
        assert "UnicodeEncodeError" not in log.read_text(encoding="utf-8", errors="replace")


def test_protection_hooks_match_hooks_json_pre_tool_use_entries() -> None:
    """G1: `PROTECTION_HOOKS` が hooks.json の PreToolUse エントリが起動するモジュールと一致すること。"""
    hooks = json.loads((launcher.PLUGIN_ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
    modules = {hook["command"].split()[-1] for entry in hooks["PreToolUse"] for hook in entry["hooks"]}

    assert modules == launcher.PROTECTION_HOOKS
