# デシジョンテーブル
#
# A. 軸: runtime/claq-hook（POSIX 版）を実行したときの起動契約
# | ID  | 状況                                                       | 期待値                                                  | 備考                               |
# |-----|------------------------------------------------------------|---------------------------------------------------------|------------------------------------|
# | A1  | 配布物の wrapper                                           | 実行ビットが立っている                                  |                                    |
# | A2  | launcher が無い・読めない・`sh claq-hook` で root を見失う | 起動せず exit 0 + launcher_not_found（パスは人間可読行） | インタプリタ選択より前。exit 2 = 偽 deny を防ぐ |
# | A3  | CLAQ_PYTHON が実行可能な絶対パス                           | そのインタプリタで launcher → モジュールへ到達          | 最優先                             |
# | A4  | CLAQ_PYTHON が実行できない絶対パス                         | 起動せず exit 0 + claq_python_not_executable            | 126/127 で痕跡なく落ちない         |
# | A5  | CLAQ_PYTHON なし・python3 あり（python 同居含む）          | python3 で起動（版の検査なし）                          |                                    |
# | A6  | python3 なし・python が 3.12+                              | python で起動                                           |                                    |
# | A7  | PATH に WindowsApps（大文字小文字問わず）                  | その要素を落とし、後ろの実体を使う                      | Store alias stub は 9009           |
# | A8  | 使える候補が無い（Store stub だけ・3.12 未満・何も無い）   | 起動せず exit 0 + python_not_found                      | fail-open                          |
# | A9  | python の 3.12+ probe                                      | hook の stdin を食わない                                | `</dev/null`                       |
# | A10 | PATH の空要素・`.`・相対エントリだけが cwd の python3 に届く | cwd の python3 を採用せず python_not_found              | PATH を洗う                        |
# | A11 | PATH に絶対エントリが 1 つも無い                           | CLAQ_PYTHON があっても起動せず path_not_absolute        | hook の git 解決も cwd に落ちるため |
# | A12 | 空要素・`.`・相対エントリを含む PATH                       | 洗った PATH を子へ export                               | ./git の乗っ取りも塞ぐ             |
# | A13 | CLAQ_PYTHON が相対（裸の名前・./・サブ・親）               | 起動せず PATH へも落とさず claq_python_not_absolute     |                                    |
#
# B. 軸: runtime/claq-hook.cmd（Windows 版）と両 wrapper の静的テキスト契約
# | ID  | 規則                                                                      | 期待値 | 備考                                   |
# |-----|---------------------------------------------------------------------------|--------|----------------------------------------|
# | B1  | 両 wrapper の診断 JSON にパスを展開しない                                 | 満たす | パスは JSON を壊す                     |
# | B2  | .cmd が fail-open し、CLAQ_PYTHON > py -3 > python > python3 の順で解決   | 満たす |                                        |
# | B3  | 共通の失敗理由を同じ文字列で出し、PATH の非対称は KNOWN RESIDUAL に明記   | 満たす |                                        |
# | B4  | .cmd の launcher 不在・不読検査がインタプリタ選択より前で exit /b 0       | 満たす |                                        |
# | B5  | .cmd が PATH の空要素を反復・遅延展開なしで検出し :claq_path_unsafe へ    | 満たす | CLAQ_PYTHON 分岐が先なのは residual    |
# | B6  | PATH の診断が exit /b 0 で終わり、CLAQ_PYTHON での回復を案内              | 満たす |                                        |
# | B7  | .cmd の CLAQ_PYTHON は 4 形の絶対パスだけ受け、拒否時は PATH 候補へ落ちない | 満たす | `|` 番兵                              |
# | B8  | パスを持ちうる %VAR% は引用符の内側で展開                                 | 満たす | `&` を含むパス                         |
# | B9  | 候補ごとに exec と同じ引数・stdin を閉じて 3.12+ probe                     | 満たす |                                        |
# | B10 | python3 も probe を免除しない                                             | 満たす | stub の設置先が変わっても採らない      |
# | B11 | %ERRORLEVEL% は起動行の直後の `exit /b %ERRORLEVEL%` 1 行だけ             | 満たす | parse 時展開                           |
# | B12 | インタプリタ起動行がカッコブロックの外                                    | 満たす |                                        |
# | B13 | where は "$PATH:%1.exe" で cwd を見ず、WindowsApps 除外はパイプライン側   | 満たす | findstr の `\"`                       |

"""runtime/claq-hook（POSIX 版）の起動契約と、Windows 版 .cmd・両 wrapper の静的テキスト契約のテスト。

hooks.json の全エントリはこの wrapper 経由で launcher を起動する。裸の ``python3`` を hooks.json へ書くと、
Windows で ``python3`` が Microsoft Store の App execution alias に解決され、launcher へ到達する前に
全 PreToolUse が hook error になる。インタプリタ解決の責務をこの 1 ファイルへ寄せた以上、解決順・見つからない
場合の終了コード・診断出力は機械的に固定する。開発機では .cmd を実行できないため、Windows 版は POSIX 版と
同じ解決順・同じ fail-open・同じ診断理由を宣言していることをテキストで固定する（実際の起動は
test_hook_windows_routes.py が Windows の CI ジョブで見る）。
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

_PLUGIN_ROOT = Path(__file__).resolve().parents[2] / "plugins" / "claq"
_WRAPPER = _PLUGIN_ROOT / "runtime" / "claq-hook"
_HOOK = "claq.hooks.pre_compact"

_PROTECTION_DISABLED_KEY = "claqProtectionDisabled"

_POSIX_TEXT = _WRAPPER.read_text(encoding="utf-8")
_CMD_TEXT = (_PLUGIN_ROOT / "runtime" / "claq-hook.cmd").read_text(encoding="utf-8")
# Windows wrapper の実行行。`rem` コメント（区切りの裸 `rem` を含む）と空行を落とす。
_LINES = [
    line
    for line in (raw.strip() for raw in _CMD_TEXT.splitlines())
    if line and line.lower() != "rem" and not line.lower().startswith("rem ")
]

# cwd 由来の偽インタプリタが動いたことだけを示す印。実際の攻撃はここで hook の
# stdin（ツール入力 JSON）を読み、exit code も自由に決められる。
_HIJACK_MARKER = "CLAQ-HIJACKED"
_HIJACK_BODY = f'printf "{_HIJACK_MARKER}\\n"\nexit 0'
# 3.12+ probe（`-c`）に通り、起動されたら選ばれた名前と launcher のパスを出す python。
_RECENT_PYTHON = 'if [ "$1" = "-c" ]; then exit 0; fi\nprintf "python:%s\\n" "$1"'
# Windows の Store の App execution alias の代わり。Python を動かさず 9009 で終わる。
_STORE_STUB = 'printf "STORE-STUB\\n"\nexit 9009'


def _stub_dir(parent: Path, name: str, **stubs: str) -> Path:
    """`parent/name` を作り、各キー名の実行可能シェルスタブ（値はシェバン以降の本文）を置く。"""
    directory = parent / name
    directory.mkdir(parents=True, exist_ok=True)
    for stub, body in stubs.items():
        (directory / stub).write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
        (directory / stub).chmod(0o755)
    return directory


def _env(home: Path, path: str, **extra: str) -> dict[str, str]:
    """PATH を生の文字列で差し替えた最小環境を組み立てる（空要素や `.` もそのまま渡せる）。"""
    return {"PATH": path, "HOME": str(home), "LANG": "C", **extra}


def _run_wrapper(
    env: dict[str, str], *, cmd: list[str] | None = None, cwd: Path | None = None, stdin: str | None = None
) -> subprocess.CompletedProcess[str]:
    """wrapper（既定はリポジトリ内の実体で pre_compact を起動）を隔離環境で実行する。"""
    return subprocess.run(
        cmd or [str(_WRAPPER), _HOOK],
        input=stdin,
        capture_output=True,
        text=True,
        env=env,
        cwd=cwd,
        timeout=60,
        check=False,
    )


def _diagnostic(result: subprocess.CompletedProcess[str]) -> dict[str, object]:
    """stderr 末尾の構造化診断行を読む。"""
    return json.loads(result.stderr.strip().splitlines()[-1])


def _hijack_tree(tmp_path: Path) -> tuple[Path, Path]:
    """偽 python3/python 入りの「悪意あるリポジトリ」と、PATH 上の唯一の絶対ディレクトリ（空）を用意する。

    PATH 側を空にしないと `/usr/bin/python3` のような実在候補が順序で勝ち、修正が無くても
    テストが緑になる（実測でその取り違えを確認済み）。
    """
    repo = _stub_dir(tmp_path, "hostile-repo", python3=_HIJACK_BODY, python=_HIJACK_BODY)
    return repo, _stub_dir(tmp_path, "empty-bin")


def _unreadable_prefix(launcher: Path, variant: str) -> list[str]:
    """unreadable のとき、launcher が本当に読めない状態で wrapper を起動するための前置きを返す。

    root（CAP_DAC_OVERRIDE）は chmod 000 のファイルも読めるので、その場合は setpriv で
    dac_override と dac_read_search を落とす。読めない状態を作れなければ skip する。
    """
    if variant != "unreadable" or not os.access(launcher, os.R_OK):
        return []
    setpriv = shutil.which("setpriv")
    prefix = [setpriv, "--bounding-set=-dac_override,-dac_read_search", "--"] if setpriv else []
    probe = subprocess.run([*prefix, "sh", "-c", 'test ! -r "$0"', str(launcher)], check=False)
    if not prefix or probe.returncode != 0:
        pytest.skip("読めない launcher を作れない（特権のあるプロセスで setpriv が使えない）")
    return prefix


def test_wrapper_is_executable() -> None:
    """A1: wrapper に実行ビットが立っていること（配布物でも exec できる前提）。"""
    assert os.access(_WRAPPER, os.X_OK)


@pytest.mark.parametrize("variant", ["missing", "unreadable", "bare_dollar0"], ids=lambda v: f"A2-{v}")
def test_wrapper_fails_open_when_launcher_is_unusable(tmp_path: Path, variant: str) -> None:
    """A2: launcher が不在・不読・cwd 依存の root 解決で見つからないとき、exit 2 ではなく exit 0 + 診断で終わること。

    `python3 <存在しない/読めないファイル>` は **exit 2** を返し、PreToolUse の「exit 2 = deny」契約で
    4 つの保護 hook が全ツール呼び出しを偽 deny する。復旧手段の Bash ごと塞がるのでセッション内から
    直せない。不完全インストール・Grok の hash symlink 切れと同じく `<root>/src` を作らない。

    - unreadable: 存在検査だけで可読性検査を落とすと、パーミッション事故が偽 deny に化ける。
    - bare_dollar0: `sh claq-hook` だと `$0` にスラッシュが無く、`*) _claq_hook_dir=.` 分岐が root を
      `$PWD/..` として解決する（PATH 経由の起動では到達しない）。人間可読行に実際に探したパスが載る。

    `CLAQ_PYTHON` に実在するインタプリタを渡すのが要点。使えない PATH だと後段の分岐でも exit 0 になり、
    launcher 検査がインタプリタ選択より前にあることを証明できない。
    """
    wrapper_dir = tmp_path / ("bare" if variant == "bare_dollar0" else "runtime")
    wrapper_dir.mkdir()
    copy = wrapper_dir / _WRAPPER.name
    copy.write_bytes(_WRAPPER.read_bytes())
    copy.chmod(0o755)
    launcher = tmp_path / "src" / "claq" / "launcher.py"
    if variant == "unreadable":
        launcher.parent.mkdir(parents=True)
        launcher.write_text("raise SystemExit(0)\n", encoding="utf-8")
        launcher.chmod(0o000)
    # PATH には空の絶対ディレクトリだけを置く（ambient な python3 を拾わせない）。
    env = _env(tmp_path, str(_stub_dir(tmp_path, "empty-bin")), CLAQ_PYTHON=sys.executable)
    if variant == "bare_dollar0":
        result = _run_wrapper(env, cmd=["/bin/sh", copy.name, _HOOK], cwd=wrapper_dir)
    else:
        result = _run_wrapper(env, cmd=[*_unreadable_prefix(launcher, variant), str(copy), _HOOK])

    assert result.returncode == 0, f"deny に化けている: {result.returncode} / {result.stderr}"
    assert result.stdout == ""
    assert _diagnostic(result) == {_PROTECTION_DISABLED_KEY: True, "reason": "launcher_not_found"}
    # 探したパスは人間可読行だけに載る（JSON へ生連結すると壊れる）。
    assert str(launcher) in result.stderr.splitlines()[0]


def test_wrapper_uses_claq_python_override(tmp_path: Path) -> None:
    """A3: CLAQ_PYTHON（絶対パス）が最優先で使われ、launcher と対象モジュールまで到達する。"""
    env = _env(
        tmp_path,
        str(_stub_dir(tmp_path, "empty-bin")),
        CLAQ_PYTHON=sys.executable,
        CLAQ_LEARN_KIND="fact",
        CLAQ_LEARN_TITLE="wrapper reached the module",
    )

    result = _run_wrapper(env, cmd=[str(_WRAPPER), "claq.mem.learn_payload"])

    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {"kind": "fact", "title": "wrapper reached the module"}


@pytest.mark.parametrize("kind", ["missing", "not-executable"], ids=["A4-missing", "A4-not-executable"])
def test_wrapper_fails_open_when_claq_python_is_not_executable(tmp_path: Path, kind: str) -> None:
    """A4: 絶対パスの CLAQ_PYTHON が無い・実行できないなら、exec で 126/127 に落ちず exit 0 + 診断で終わる。"""
    interpreter = tmp_path / "python"
    if kind == "not-executable":
        interpreter.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        interpreter.chmod(0o644)

    result = _run_wrapper(_env(tmp_path, str(_stub_dir(tmp_path, "empty-bin")), CLAQ_PYTHON=str(interpreter)))

    assert result.returncode == 0
    assert result.stdout == ""
    assert _diagnostic(result) == {_PROTECTION_DISABLED_KEY: True, "reason": "claq_python_not_executable"}


@pytest.mark.parametrize("with_python", [False, True], ids=["A5-python3-only", "A5-python-too"])
def test_wrapper_prefers_python3_on_path(tmp_path: Path, with_python: bool) -> None:
    """A5: CLAQ_PYTHON が無ければ PATH 上の python3 を版の検査なしで使い、python が同居しても python3 が勝つこと。

    片方だけを stub する行では順序を入れ替えても緑のままなので、両方置く行で CLAUDE.md 規定の順序を踏む。
    PATH 洗浄が「PATH を空にするだけ」に退化していないことの陽性対照でもある（ここが赤なら下の乗っ取り
    テスト群が緑でも意味がない）。
    """
    stubs = {"python3": 'printf "python3:%s\\n" "$1"\nexit 0'}
    if with_python:
        stubs["python"] = 'printf "PY-WON\\n"\nexit 0'

    result = _run_wrapper(_env(tmp_path, str(_stub_dir(tmp_path, "bin", **stubs))))

    assert result.returncode == 0
    assert "PY-WON" not in result.stdout
    assert result.stdout.startswith("python3:")
    assert result.stdout.strip().endswith("src/claq/launcher.py")


def test_wrapper_falls_back_to_python_when_recent_enough(tmp_path: Path) -> None:
    """A6: python3 が無く python が 3.12+ なら python で起動する。"""
    bin_dir = _stub_dir(tmp_path, "bin", python=_RECENT_PYTHON)

    result = _run_wrapper(_env(tmp_path, str(bin_dir)))

    assert result.returncode == 0
    assert result.stdout.startswith("python:")


@pytest.mark.parametrize("dirname", ["WindowsApps", "windowsapps"], ids=["A7-WindowsApps", "A7-windowsapps"])
def test_wrapper_drops_store_alias_directory_from_path(tmp_path: Path, dirname: str) -> None:
    """A7: `WindowsApps` の PATH 要素を落とし、その後ろにある実体の python を使うこと。

    Git Bash では Store の App execution alias（python3 / python）が PATH に並ぶ。スタブは
    Python を動かさず exit 9009 で終わるので、採ると保護が診断無しで外れる。
    """
    store = _stub_dir(tmp_path / "AppData" / "Local" / "Microsoft", dirname, python3=_STORE_STUB, python=_STORE_STUB)
    real = _stub_dir(tmp_path, "bin", python=_RECENT_PYTHON)

    result = _run_wrapper(_env(tmp_path, f"{store}:{real}"))

    assert result.returncode == 0
    assert "STORE-STUB" not in result.stdout
    assert result.stdout.startswith("python:")


def test_wrapper_reports_python_not_found_when_only_store_stubs_exist(tmp_path: Path) -> None:
    """A8: Store のスタブしか無ければ、9009 で黙って落ちずに診断付きで fail-open すること。"""
    store = _stub_dir(tmp_path / "AppData" / "Local" / "Microsoft", "WindowsApps", python3=_STORE_STUB, python=_STORE_STUB)

    result = _run_wrapper(_env(tmp_path, f"{store}:{_stub_dir(tmp_path, 'empty-bin')}"))

    assert result.returncode == 0
    assert result.stdout == ""
    assert _diagnostic(result)["reason"] == "python_not_found"


@pytest.mark.parametrize(
    "stubs",
    [{"python": 'if [ "$1" = "-c" ]; then exit 1; fi\nprintf "python:%s\\n" "$1"'}, {}],
    ids=["A8-python-older-than-312", "A8-no-interpreter"],
)
def test_wrapper_reports_python_not_found(tmp_path: Path, stubs: dict[str, str]) -> None:
    """A8: 使えるインタプリタが無ければ起動せず exit 0 + 構造化診断（stdout は汚さない）。

    fail-closed（非 0）にすると保護 hook が全 Bash/Edit を拒否し、PATH を直す手段ごとセッション内から
    塞がれる。launcher.py の未対応 Python 時と同じ fail-open ポリシーに揃える（CLAUDE.md「ランタイム前提」）。
    """
    result = _run_wrapper(_env(tmp_path, str(_stub_dir(tmp_path, "bin", **stubs))))

    assert result.returncode == 0
    assert result.stdout == ""
    diagnostic = _diagnostic(result)
    assert diagnostic[_PROTECTION_DISABLED_KEY] is True
    assert diagnostic["reason"] == "python_not_found"
    assert diagnostic["requiredVersion"] == "3.12+"


def test_wrapper_probe_does_not_consume_the_hook_payload(tmp_path: Path) -> None:
    """A9: 3.12+ probe が hook の stdin を食わないこと。

    probe を stdin を閉じずに起動すると、コード側が読みさえすればツール入力 JSON がそこで消費され、
    本体は空の payload を読む（保護 hook は検査対象を失う）。`python -c` が今は読まないから安全、
    というのは実装依存なので、`</dev/null` で構造として保証していることを実測で固定する。
    """
    bin_dir = _stub_dir(
        tmp_path,
        "bin",
        python='if [ "$1" = "-c" ]; then cat >/dev/null; exit 0; fi\nprintf "payload=[%s]\\n" "$(cat)"',
    )
    # スタブは `cat` を呼ぶので cat だけを置いた絶対ディレクトリも足す（/bin を足すと Linux では実在の
    # python3 が先に選ばれる）。洗浄がフィルタであって置き換えではないことの確認も兼ねる。
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "cat").symlink_to(shutil.which("cat"))
    result = _run_wrapper(_env(tmp_path, f"{bin_dir}:{tools}"), stdin='{"tool_name":"Bash"}')

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'payload=[{"tool_name":"Bash"}]'


# --- cwd 由来インタプリタの採用（実測で悪用可能な経路） -------------------------
#
# POSIX は PATH の長さ 0 の要素（先頭 `:`・末尾 `:`・連続 `::`）と `.` を
# 「カレントディレクトリ」と規定する。hook は cwd=プロジェクトルートで起動する
# ため、リポジトリが同梱した `./python3` が `command -v python3` と
# `exec python3` の両方で採用され、hook の stdin（ツール入力 JSON）を受け取り
# exit code まで支配できる（= 保護の完全な乗っ取り。実測で再現する）。
#
# 表の各行は「空要素/`.`/相対エントリが**唯一解決しうるエントリ**」になるよう
# 組む。`/usr/bin` のような実在ディレクトリを同居させると、そちらが順序で勝って
# 修正が無くても緑になる（実測でこの取り違えを確認済み）。
@pytest.mark.parametrize(
    ("label", "path_template"),
    [
        ("先頭の空要素", ":{empty}"),
        ("末尾の空要素", "{empty}:"),
        ("連続する空要素", "{empty}::"),
        ("明示的な .", ".:{empty}"),
        ("末尾の .", "{empty}:."),
        ("相対ディレクトリ", "relative/bin:{empty}"),
    ],
    ids=["A10-leading-empty", "A10-trailing-empty", "A10-double-colon", "A10-dot", "A10-trailing-dot", "A10-relative"],
)
def test_wrapper_never_adopts_a_cwd_interpreter(tmp_path: Path, label: str, path_template: str) -> None:
    """A10: cwd の `python3` が PATH の空要素・`.`・相対エントリ経由で採用されないこと。"""
    repo, empty = _hijack_tree(tmp_path)

    result = _run_wrapper(_env(tmp_path, path_template.format(empty=empty)), cwd=repo)

    assert _HIJACK_MARKER not in result.stdout, f"{label}: cwd のインタプリタが動いた"
    assert _HIJACK_MARKER not in result.stderr, f"{label}: cwd のインタプリタが動いた"
    assert result.returncode == 0, f"{label}: fail-open していない"
    assert _diagnostic(result)["reason"] == "python_not_found", label


def test_wrapper_refuses_a_path_without_any_absolute_entry(tmp_path: Path) -> None:
    """A11: 絶対エントリが 1 つも無い PATH では、CLAQ_PYTHON が絶対パスでも hook を起動しないこと。

    洗浄後に何も残らない PATH で hook を動かすと、hook 自身の `subprocess.run(["git", ...])` が
    cwd の `./git` に解決される（execvp も空要素を cwd として扱う）。攻撃者が得るのが「保護のバイパス」
    ではなく「hook 権限での任意コード実行」になるので、明確に軽い前者へ倒す。
    """
    repo, _ = _hijack_tree(tmp_path)

    result = _run_wrapper(_env(tmp_path, ".:relative/bin:", CLAQ_PYTHON=sys.executable), cwd=repo)

    assert result.returncode == 0
    assert _HIJACK_MARKER not in result.stdout
    assert _diagnostic(result) == {_PROTECTION_DISABLED_KEY: True, "reason": "path_not_absolute"}


def test_wrapper_exports_a_sanitized_path_to_the_interpreter(tmp_path: Path) -> None:
    """A12: 洗浄した PATH が子プロセスへ export されること。

    元の PATH を渡し直すと、`./python3` を塞いだ端から hook 本体の `git` 解決が `./git` に落ちて
    同じ乗っ取りが成立する（hook_common.py と commit_quality_scanner.py はどちらも名前で git を起動する）。
    wrapper の責務を「信頼できる PATH の下で解決する」へ意図的に広げた決定を固定する。
    """
    bin_dir = _stub_dir(tmp_path, "bin", python3='printf "PATH=[%s]\\n" "$PATH"\nexit 0')

    result = _run_wrapper(_env(tmp_path, f":{bin_dir}:.:relative/bin:"), cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == f"PATH=[{bin_dir}]"


@pytest.mark.parametrize(
    ("label", "value"),
    [
        ("裸の名前", "python3"),
        ("明示的な相対パス", "./python3"),
        ("サブディレクトリ相対", "bin/python3"),
        ("親ディレクトリ相対", "../hostile-repo/python3"),
    ],
    ids=["A13-bare-name", "A13-dot-slash", "A13-subdirectory", "A13-parent"],
)
def test_wrapper_rejects_a_relative_claq_python(tmp_path: Path, label: str, value: str) -> None:
    """A13: CLAQ_PYTHON が相対なら cwd のインタプリタを起動せず、PATH 探索へも落とさないこと。

    `CLAQ_PYTHON=./python3` は POSIX 側でも実測で乗っ取りが成立する。裸の名前も PATH に空要素があれば
    同じ穴になる。明示的な override が黙って別のインタプリタに化けるのは利用者の前提を破る。
    """
    repo, empty = _hijack_tree(tmp_path)
    _stub_dir(repo, "bin", python3=_HIJACK_BODY)
    # PATH 側には正規の python3 を置く。「PATH へ落ちて別物が動く」ことも防ぐ。
    _stub_dir(tmp_path, "empty-bin", python3='printf "FELL-THROUGH-TO-PATH\\n"\nexit 0')

    result = _run_wrapper(_env(tmp_path, str(empty), CLAQ_PYTHON=value), cwd=repo)

    assert _HIJACK_MARKER not in result.stdout, f"{label}: cwd のインタプリタが動いた"
    assert "FELL-THROUGH-TO-PATH" not in result.stdout, f"{label}: PATH 探索へ落ちた"
    assert result.returncode == 0, label
    assert _diagnostic(result)["reason"] == "claq_python_not_absolute", label


def _at(matches: Callable[[str], bool]) -> int:
    """`matches` が真になる最初の実行行の位置を返す。"""
    return next(i for i, line in enumerate(_LINES) if matches(line))


def test_launcher_diagnostics_never_embed_a_path_in_json() -> None:
    """B1: 診断 JSON にパスを載せないこと。

    POSIX のパスは `"`・`\\`・改行を全て含んでよい。生のまま JSON へ連結すると壊れ、改行を含むパスなら
    偽の構造化行を 1 本注入できる。移植可能なエスケープ手段が無い（`${var//}` は bash 専用、`sed` は PATH が
    壊れたこの状況では呼べない）ので、パスは人間可読行だけに載せる。Windows 側も `%CLAQ_LAUNCHER_JSON%`
    ごと落としてある（片側だけ塞がない）。
    """
    posix_json = [line for line in _POSIX_TEXT.splitlines() if _PROTECTION_DISABLED_KEY in line]
    windows_json = [line for line in _LINES if _PROTECTION_DISABLED_KEY in line]

    assert posix_json
    assert windows_json
    # 検査するのは変数**展開**であって、候補名としての文字列ではない（`"candidates": [...]` は固定文字列）。
    for line in posix_json:
        assert "$_claq_launcher" not in line
        assert "$CLAQ_PYTHON" not in line
        assert "${CLAQ_PYTHON" not in line
    for line in windows_json:
        assert "%CLAQ_LAUNCHER" not in line
        assert "%CLAQ_PYTHON%" not in line
    assert "CLAQ_LAUNCHER_JSON" not in _CMD_TEXT


def test_windows_wrapper_shares_the_posix_contract() -> None:
    """B2: Windows 版 .cmd が POSIX 版と同じ fail-open を宣言し、解決順が CLAUDE.md 規定どおりであること。

    存在検査だけでは `python` と `python3` を入れ替えても緑のままなので、
    `CLAQ_PYTHON` > `py -3` > `python` > `python3` の**順序**を固定する。
    """
    picks = ["call :claq_pick py -3\n", "call :claq_pick python\n", "call :claq_pick python3\n"]
    indexes = [_CMD_TEXT.find(pick) for pick in picks]

    assert "%CLAQ_PYTHON%" in _CMD_TEXT
    assert all(index != -1 for index in indexes), picks
    assert indexes == sorted(indexes), f"インタプリタ解決順が CLAUDE.md 規定と違う: {indexes}"
    assert '"%CLAQ_LAUNCHER%"' in _CMD_TEXT
    assert _PROTECTION_DISABLED_KEY in _CMD_TEXT
    assert "exit /b 0" in _CMD_TEXT


def test_both_wrappers_use_the_same_diagnostic_reasons() -> None:
    """B3: 両 OS で共通の失敗理由が同じ文字列で出ること（「片方だけ塞ぐ」再発を止める対称性ガード）。

    PATH 由来の穴は塞ぎ方が違うので理由文字列も違う: POSIX は非絶対要素を除去して続行する
    （`path_not_absolute`）。cmd は除去に遅延展開が要り `!` を含むパスを壊すため、零長要素を検出して
    fail-open する（`path_has_empty_entry`）。残る非対称は .cmd の KNOWN RESIDUAL に明記してある。
    """
    for reason in ("launcher_not_found", "python_not_found", "claq_python_not_absolute"):
        assert reason in _POSIX_TEXT, reason
        assert reason in _CMD_TEXT, reason
    assert "path_not_absolute" in _POSIX_TEXT
    assert "path_has_empty_entry" in _CMD_TEXT
    assert "KNOWN RESIDUAL" in _CMD_TEXT


def test_windows_wrapper_checks_the_launcher_before_choosing_an_interpreter() -> None:
    """B4: launcher の不在・不読検査がインタプリタ選択より前にあり、exit 0 で終わること（Windows 側）。

    POSIX 側だけ塞ぐと、同じ不完全インストールが Windows でだけ exit 2 の偽 deny になる。順序が契約の
    本体なので位置を見る。POSIX 側は `[ -f ]` と `[ -r ]` を対で見ており、`type` を欠くと「存在するが
    読めない launcher」が Windows でだけ偽 deny に戻る。
    """
    guard = _at(lambda line: line.startswith("if not exist"))
    readable = _at(lambda line: line.startswith('type "%CLAQ_LAUNCHER%"'))
    first_pick = _at(lambda line: line.startswith("call :claq_pick"))
    pythonenv = _at(lambda line: line.startswith("if defined CLAQ_PYTHON"))
    diag = _at(lambda line: "launcher_not_found" in line)

    assert guard < readable < pythonenv < first_pick
    assert "%CLAQ_LAUNCHER%" in _LINES[guard]
    assert _LINES[guard].endswith("goto :claq_no_launcher")
    assert _LINES[readable + 1] == "if errorlevel 1 goto :claq_no_launcher"
    # 診断行より後ろに素の exit /b 0 があり、deny(2) に化けないこと。
    assert "exit /b 0" in _LINES[diag + 1 :]


def test_windows_wrapper_detects_empty_path_entries() -> None:
    """B5: PATH の空要素を検出して fail-open へ倒す分岐があること（形の検査）。

    cmd.exe は零長の PATH 要素（``;;``・先頭 ``;``・末尾 ``;``）を現在ディレクトリとして解決し、
    フックは cwd=プロジェクトルートで動くので、``where "$PATH:..."`` を使っていても cwd の python.exe に届く。
    darwin から cmd.exe を実行できないので、固定するのは「既定は未設定 → 一致したときだけ立つ →
    立ったら ``:claq_path_unsafe`` へ飛ぶ」構造だけ。検査行が壊れても ``CLAQ_PATH_RISK`` は未設定のまま
    残り、壊れた検査が「Windows で保護が無効」へ倒れることはない。
    """
    reset = _LINES.index('set "CLAQ_PATH_RISK="')
    branch = _LINES.index("if defined CLAQ_PATH_RISK goto :claq_path_unsafe")
    first_pick = _at(lambda line: line.startswith("call :claq_pick"))
    override = _LINES.index("if defined CLAQ_PYTHON goto :claq_override")

    assert reset < branch < first_pick
    # CLAQ_PYTHON の分岐が PATH 検査より前にあることを **residual として** 固定する。POSIX 側は逆順で、
    # 順序を揃えるのが正しい変更だが、cmd.exe を実行できない開発ホストでの並べ替えは Windows で保護を
    # 黙って無効化しうる（`claq-hook.cmd` の KNOWN RESIDUAL と docs/adr/hook-failure-direction.md）。
    assert override < reset

    section = _LINES[reset:branch]
    setters = [line for line in section[1:] if line.endswith('set "CLAQ_PATH_RISK=1"')]
    # `;;` の置換比較と、先頭・末尾の substring 検査で 3 本。
    assert len(setters) == 3
    assert all(line.startswith("if ") for line in setters)
    assert any("CLAQ_PATH_PROBE" in line for line in setters)
    assert any('"%PATH:~0,1%|"==";|"' in line for line in setters)
    assert any('"%PATH:~-1%|"==";|"' in line for line in setters)
    # 反復も遅延展開も使わないこと（`!` を含む Windows パスを壊さないため）。
    assert next(line for line in section if line.startswith('set "CLAQ_PATH_PROBE=')) == (
        'set "CLAQ_PATH_PROBE=%PATH:;;=;@;%"'
    )
    assert not any(line.lstrip().lower().startswith("for ") for line in section)
    assert "EnableDelayedExpansion" not in "\n".join(_LINES)


def test_windows_wrapper_path_diagnostic_fails_open() -> None:
    """B6: PATH 検査の診断が deny(2) ではなく exit 0 で終わり、診断 JSON にパスを埋め込まないこと。

    PreToolUse の 2 は deny なので、非 0 だと PATH の直し方（Bash / Edit）ごと塞がって復旧不能になる。
    """
    label = _LINES.index(":claq_path_unsafe")
    diag = _at(lambda line: "path_has_empty_entry" in line)

    assert label < diag
    assert "exit /b 0" in _LINES[diag + 1 : diag + 3]
    assert "%PATH%" not in _LINES[diag]
    # 回復手段（絶対パスの CLAQ_PYTHON）を人間可読行で案内していること。
    assert any("CLAQ_PYTHON" in line for line in _LINES[label:diag])


def test_windows_wrapper_requires_an_absolute_claq_python() -> None:
    """B7: CLAQ_PYTHON の絶対パス検査が Windows 側にもあること（形の検査）。

    cmd.exe は裸の名前も `.\\name` も常に cwd から先に解決するので、この穴は Windows では無条件に成立する。
    受け付ける形は `C:\\...` / `C:/...` / UNC `\\\\...` / `//...` の 4 つ。比較に `|` の番兵を挟むのは、
    閉じ引用符の直前でバックスラッシュを終端させないため。
    """
    override = _LINES.index(":claq_override")
    exec_label = _LINES.index(":claq_exec")
    gates = [line for line in _LINES if line.startswith('if "%CLAQ_PYTHON:~')]
    reject = _at(lambda line: "claq_python_not_absolute" in line)

    assert len(gates) == 4
    for gate in gates:
        assert gate.endswith("goto :claq_override_ok")
        assert '|"==' in gate, f"番兵なしの比較: {gate}"
        assert '\\"' not in gate, f"閉じ引用符の直前がバックスラッシュ: {gate}"
        assert override < _LINES.index(gate) < exec_label
    # `if "<左辺>"=="<右辺>" goto ...` の右辺だけを取り出す。
    assert {gate.split("==", 1)[1].split(" ", 1)[0] for gate in gates} == {'":\\|"', '":/|"', '"\\\\|"', '"//|"'}
    # 拒否したら PATH 候補へ落とさず、その場で fail-open すること。
    assert _LINES[reject + 1] == "exit /b 0"
    assert not any(line.startswith("call :claq_pick") for line in _LINES[override:])


def test_windows_wrapper_quotes_every_path_expansion() -> None:
    """B8: パスを持ちうる %VAR% が必ず引用符の内側で展開されること。

    cmd はパーセント展開の後に行を再パースするので、裸の展開はインストールパスに `&` があると
    コマンド実行になる（Windows のアカウント名は `&` を許す）。
    """
    unquoted = [
        line
        for line in _LINES
        for var in ("%CLAQ_LAUNCHER%", "%CLAQ_PYTHON%", "%CLAQ_PY%", "%CLAQ_ROOT%")
        for match in re.finditer(f"(?={var})", line)
        # 直前までの `"` が奇数個なら、その展開は引用符の内側にある。
        if line.count('"', 0, match.start()) % 2 == 0
    ]
    assert unquoted == [], f"引用符の外で展開している: {unquoted}"


def test_windows_wrapper_probes_each_candidate_with_its_exec_arguments() -> None:
    """B9: 採用前に 3.12+ probe を `%CLAQ_PYARGS%` 付き・stdin を閉じて通し、失敗した候補は捨てること。

    `py.exe` だけで Python 3 未登録の host では `py -3` が非 0 で終わり、probe が無いと launcher が
    一度も動かないまま診断も出ない。bare `py` と `py -3` は別ランタイムを選びうるので probe と exec の
    引数を揃える。`<nul` が無いと probe が hook のツール入力 JSON を食いうる。
    """
    probe = _LINES[_at(lambda line: "sys.version_info" in line)]

    assert probe.startswith('"%CLAQ_PY%"')
    assert "%CLAQ_PYARGS%" in probe
    assert "(3, 12)" in probe
    assert "<nul" in probe
    assert 'if errorlevel 1 set "CLAQ_PY="' in _LINES


def test_windows_wrapper_probes_python3_as_well() -> None:
    """B10: `python3` だけ probe を免除しないこと。

    候補フィルタは `\\WindowsApps` の denylist なので、alias stub の設置先が変わるとフィルタを抜けた stub が
    無 probe で採用され、exit 9009 ＝保護無効へ倒れる。POSIX 側の `python3` 無 probe は launcher.py の
    `unsupported_python_version` に支えられた措置だが、9009 は launcher へ到達しないので同じ理屈が使えない。
    """
    assert not any(line.lower().startswith('if /i "%1"=="python3"') for line in _LINES)
    # probe が `:claq_pick` の唯一の出口条件であること（候補名で分岐しない）。
    pick = _LINES[_LINES.index(":claq_pick") :]
    assert [line for line in pick if line.startswith("if not defined CLAQ_PY exit /b")] == [
        "if not defined CLAQ_PY exit /b 0"
    ]


def test_windows_wrapper_returns_errorlevel_on_the_line_after_running_python() -> None:
    """B11: `%ERRORLEVEL%` は launcher 起動行の直後の `exit /b %ERRORLEVEL%` 1 行にだけ現れること。

    cmd は行（`if (...)` ブロック・`&` で繋いだ列を含む）をパースする時に `%VAR%` を展開するので、起動行や
    同じブロックで展開すると起動前の値を返す。素の `exit /b` は cmd 内の errorlevel を残すが、`cmd /c` や
    PowerShell の `&` が起動した cmd.exe は 0 で終わり、保護 hook の exit 2 が許可として報告される。
    コメントは対象外（この落とし穴の説明そのものが本文に書いてある）。
    """
    exec_index = _at(lambda line: line.startswith('"%CLAQ_PY%"') and "%CLAQ_LAUNCHER%" in line)

    assert [index for index, line in enumerate(_LINES) if "%ERRORLEVEL%" in line.upper()] == [exec_index + 1]
    assert _LINES[exec_index + 1] == "exit /b %ERRORLEVEL%"


def test_windows_wrapper_launches_python_outside_any_block() -> None:
    """B12: インタプリタ起動行がカッコブロックの中に無いこと（%ERRORLEVEL% の parse 時展開に戻さない）。"""
    depth = 0
    for line in _LINES:
        if line.startswith(('"%CLAQ_PY%"', '"%CLAQ_PYTHON%"')):
            assert depth == 0, f"インタプリタ起動がブロック内にある: {line}"
        depth += line.count("(") - line.count(")")


def test_windows_wrapper_where_pipeline_searches_path_only_and_filters_store_alias() -> None:
    """B13: `where` の検索範囲を PATH に限定し、WindowsApps 除外を `where` のパイプライン側で行うこと。

    `where` は仕様上 PATH より先にカレントディレクトリを見るので、リポジトリ直下の `python.exe` が hook の
    stdin ごと採用される（POSIX の `command -v` は cwd を見ない）。for 変数は展開後に再パースされるため、
    `echo %%P| findstr ...` だと `C:\\Program Files (x86)\\...` でブロックが壊れる。findstr のパターンが
    閉じ引用符直前でバックスラッシュを終端すると、`\\"` がエスケープと読まれて永久に一致しなくなる。
    """
    pick = _LINES[_at(lambda line: line.startswith("for /f") and "where " in line)]

    assert 'where "$PATH:%1.exe"' in pick
    assert "where %1" not in pick
    assert "^| findstr /i /v /c:" in pick
    assert '"\\WindowsApps"' in pick
    assert '\\"' not in pick
    assert "echo" not in pick
