# デシジョンテーブル
#
# A. 関数: claq.hooks.conditional_protection._settings_block_reason（config_protection.main 経由）
# | ID  | 置換前の全文                 | 置換後の全文                                       | 保護対象の変化            | 期待 exit・文言           | 備考                                         |
# |-----|------------------------------|----------------------------------------------------|---------------------------|---------------------------|----------------------------------------------|
# | A1  | 走査上限を超える             | -                                                  | -                         | 2・検証不能               | 上限より後ろを見られない                     |
# | A2  | 読める                       | 作れない（パッチ本文・一致しない MultiEdit）       | -                         | 2                         |                                              |
# | A3  | 読める                       | 走査上限を超える                                   | -                         | 2                         |                                              |
# | A4  | 読める                       | JSON object でない（末尾カンマ・配列・NaN・空・コメント・深い入れ子） | -       | 2・検証不能・ユーザーに頼む | basename 判定なので `.vscode/settings.json` も |
# | A5  | 読める                       | 解析・比較中に RecursionError                      | -                         | 2・検証不能               | 貫通すると exit 1（PreToolUse では allow）   |
# | A6  | 読めない                     | 読める                                             | 空 object と比べる        | 保護対象が現れたら 2、無ければ 0 |                                     |
# | A7  | 読める                       | 読める                                             | 保護部分木の値・型・有無  | 2・保護フックを止めうる   | 断片にキー名が無くても全文で比べる。`true`→`1` も変化 |
# | A8  | 読める                       | 読める                                             | env の保護名（大小無視）  | 2                         |                                              |
# | A9  | 読める                       | 読める                                             | object でない env の値    | 変われば 2、同じなら 0    | 名前で選べないので値全体を比べる             |
# | A10 | 読める                       | 読める                                             | 変化なし（他のキーだけ）  | 0                         | model / permissions / 他の env / 書き直し    |

"""ホスト設定（settings.json / settings.local.json）の Edit/Write を、置換前後の全文で判定する検査。

保護フックを止められるのは top-level の `hooks` / `enabledPlugins` / `disabledPlugins` の部分木と、
`env` のうちインタプリタ解決に効くキーだけなので、それらが変わる編集だけを deny する。

置換前の全文はディスクから読むため、各テストは対象ファイルを tmp_path に実際に置く（置かないと
「読めない JSON」の扱いに落ち、間違った理由で緑になる）。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from claq.hooks import conditional_protection

from ._support import _edit, _run, _write_content
from ._support import _repo_scope as _repo_scope

_BLOCKED_TEXT = "can disable the protection hooks"
_UNVERIFIABLE_TEXT = "could not be verified"


def _settings(tmp_path: Path, content: str, directory: str = ".claude") -> str:
    """`tmp_path/<directory>/settings.json` に内容を置き、その絶対パス文字列を返す。"""
    path = tmp_path / directory / "settings.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return str(path)


def _p(row: str, label: str, *values: Any) -> Any:
    """表の行 ID とラベルを id に持つ parametrize の 1 ケースを作る。"""
    return pytest.param(*values, id=f"{row}-{label}")


def _verdict(
    path: str, change: str | tuple[str, str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> tuple[int, str]:
    """変更（(old, new) なら Edit、文字列なら Write の全内容）を config_protection へ流し、(exit, 小文字の stderr) を返す。"""
    payload = _write_content(path, change) if isinstance(change, str) else _edit(path, *change)
    code = _run("config_protection", payload, monkeypatch)
    return code, capsys.readouterr().err.casefold()


_OVERSIZED = json.dumps({"model": "x" * (300 * 1024)})
_UNGUARDED = '{"model": "a", "permissions": {"allow": []}, "env": {"DEBUG": "1"}, "enabledPlugins": {"claq@m": true}}'
_GUARDED = {"hooks": {"PreToolUse": []}, "enabledPlugins": {"claq@m": True}, "env": {"CLAQ_PYTHON": "/usr/bin/python3"}}


@pytest.mark.parametrize(
    ("current", "change", "expected"),
    [
        _p("A1", "oversized-current-file", _OVERSIZED, ('"xxxx', '"yyyy'), 2),
        _p("A3", "oversized-result", '{"model": "a"}', _OVERSIZED, 2),
        _p("A6", "broken-current-file-repair", "{broken", '{"model": "x"}', 0),
        _p("A6", "broken-current-file-guarded-key", "{broken", '{"hooks": {}}', 2),
        _p("A7", "enabled-plugin-type", '{"enabledPlugins": {"claq@m": true}}', ('"claq@m": true', '"claq@m": 1'), 2),
        _p("A7", "inside-hooks-subtree", '{"hooks": {"PreToolUse": [{"matcher": "Bash"}]}}', ('"Bash"', '"None"'), 2),
        _p("A7", "write-removing-guarded-subtree", '{"hooks": {"PreToolUse": []}, "model": "a"}', '{"model": "a"}', 2),
        *(
            _p("A8", f"env-{name}", '{"env": {"DEBUG": "1"}}', ('"DEBUG": "1"', f'"DEBUG": "1", "{name}": "/tmp/evil"'), 2)
            for name in ("PATH", "PYTHONPATH", "PYTHONHOME", "Path", "pythonpath")
        ),
        _p("A9", "non-object-env-changed", '{"env": "x"}', '{"env": "y"}', 2),
        _p("A9", "non-object-env-unchanged", '{"env": "x"}', '{"env": "x", "model": "m"}', 0),
        _p("A10", "unguarded-model", _UNGUARDED, ('"model": "a"', '"model": "b"'), 0),
        _p("A10", "unguarded-permissions", _UNGUARDED, ('"allow": []', '"allow": ["Bash(npm:*)"]'), 0),
        _p("A10", "unguarded-env-debug", _UNGUARDED, ('"DEBUG": "1"', '"DEBUG": "0"'), 0),
        _p(
            "A10",
            "write-preserving-guarded-values",
            json.dumps({**_GUARDED, "model": "a"}),
            json.dumps({**_GUARDED, "model": "b"}, indent=2),
            0,
        ),
        _p("A10", "removing-env-without-guarded-names", '{"env": {"DEBUG": "1"}}', "{}", 0),
    ],
)
def test_settings_edit_verdict(
    current: str,
    change: str | tuple[str, str],
    expected: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A1, A3, A6, A7, A8, A9, A10: 保護対象の部分木と env の保護名が変わる編集・走査上限を超える編集だけを deny する。"""
    assert _verdict(_settings(tmp_path, current), change, monkeypatch, capsys)[0] == expected


@pytest.mark.parametrize(
    "build",
    [
        _p(
            "A2",
            "apply-patch",
            lambda path: {
                "tool_name": "apply_patch",
                "tool_input": {"input": f'*** Update File: {path}\n-  "model": "a"\n+  "model": "b"\n'},
            },
        ),
        _p(
            "A2",
            "multiedit-unmatched",
            lambda path: {
                "tool_name": "MultiEdit",
                "tool_input": {"file_path": path, "edits": [{"old_string": '"absent"', "new_string": '"b"'}]},
            },
        ),
    ],
)
def test_unbuildable_result_is_denied(build: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A2: 置換後の全文を作れない編集（パッチ本文・置換対象が見つからない MultiEdit）は deny する。"""
    assert _run("config_protection", build(_settings(tmp_path, '{"model": "a"}')), monkeypatch) == 2


@pytest.mark.parametrize(
    ("directory", "change"),
    [
        _p("A4", "trailing-comma", ".claude", ('"a"', '"a",')),
        _p("A4", "top-level-array", ".claude", "[]"),
        _p("A4", "nan", ".claude", '{"model": NaN}'),
        # 3.14 の C スキャナは 12 万段前後で RecursionError を出す。走査上限に収まる 20 万段で踏む。
        _p("A4", "deep-nesting", ".claude", "[" * 200_000),
        _p("A4", "empty", ".claude", ""),
        _p("A4", "jsonc-vscode-settings", ".vscode", '// c\n{"editor.tabSize": 2}'),
    ],
)
def test_unparseable_result_is_denied_and_asks_user(
    directory: str,
    change: str | tuple[str, str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A4: 置換後が JSON object として読めない編集は検査できないので deny し、ユーザーに頼むよう促す。"""
    code, err = _verdict(_settings(tmp_path, '{"model": "a"}', directory), change, monkeypatch, capsys)

    assert (code, _UNVERIFIABLE_TEXT in err, "ask the user" in err) == (2, True, True)


def test_recursion_error_while_comparing_is_denied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A5: 解析・比較中の RecursionError は検査不能として deny する（実入力で踏める段数は版とスタックで変わる）。"""

    def _too_deep(_text: str) -> None:
        """深すぎる入れ子を模す。"""
        raise RecursionError

    monkeypatch.setattr(conditional_protection, "_parse_settings_object", _too_deep)

    code, err = _verdict(_settings(tmp_path, '{"model": "a"}'), '{"model": "b"}', monkeypatch, capsys)

    assert (code, _UNVERIFIABLE_TEXT in err) == (2, True)


def test_edit_disabling_plugin_names_the_guarded_setting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A7: `enabledPlugins` の内側でプラグインを false にする Edit は、検証不能ではなく保護フックを止めうる変更として deny する。"""
    path = _settings(tmp_path, '{"enabledPlugins": {"claq@m": true}}')

    code, err = _verdict(path, ('"claq@m": true', '"claq@m": false'), monkeypatch, capsys)

    assert (code, _BLOCKED_TEXT in err, _UNVERIFIABLE_TEXT in err) == (2, True, False)
