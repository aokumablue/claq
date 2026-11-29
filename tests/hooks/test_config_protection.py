# デシジョンテーブル
#
# A. 関数: claq.hooks.config_protection.main（stdin の状態）
# 範囲外: stdin を読めない（StdinUnavailableError）経路は test_stdin_unavailable_fail_closed.py の A1 が 4 フック揃えて持つ。
# | ID | stdin                          | 期待値                                  | 備考                                                   |
# |----|--------------------------------|-----------------------------------------|--------------------------------------------------------|
# | A1 | 上限で切り捨てられた           | exit 2（Hook input exceeded）           | ADR: 入力が検査時間を支配する経路は fail-closed        |
# | A2 | 空                             | exit 0・出力なし                        | ADR: payload が無いだけなら素通り                      |
# | A3 | 非空だが JSON object でない    | exit 2（Could not parse hook input）    | matcher で書込み系と確定済み。確定後の失敗は fail-closed |
#
# B. 関数: claq.hooks.config_protection._block_reason（ツール名とコンテナの走査）
# | ID | ツール名                                       | コンテナ                                   | 期待値                     | 備考                                   |
# |----|------------------------------------------------|--------------------------------------------|----------------------------|----------------------------------------|
# | B1 | 既知の非書込みツール（Read / read / bash）     | 保護 basename                              | exit 0（判定しない）       | matcher が広がっても早期 return        |
# | B2 | 書込み系（Write / write / edit / multiedit / Edit、toolName 表記を含む） | 1 つ                | 下の C・D 表で判定         |                                        |
# | B3 | 書込み系                                       | 複数。どれか 1 つが保護対象（どちらの順でも） | exit 2                  | 先勝ちで 1 キーだけ見ると素通りする    |
# | B4 | 書込み系                                       | 複数。全て保護対象外                       | exit 0                     |                                        |
# | B5 | 書込み系                                       | tool_input が None・他のキーに保護対象     | exit 2                     | None のコンテナで走査を止めない        |
#
# C. 関数: claq.hooks.config_protection._block_reason_for_container（書込み先の抽出）
# | ID | 抽出結果（extract_file_paths）                                      | 期待値                                        | 備考                         |
# |----|---------------------------------------------------------------------|-----------------------------------------------|------------------------------|
# | C1 | None（apply_patch の本文が読めない）                                | exit 2（Could not determine target files）    | 書込み先を確定できず fail-closed |
# | C2 | 空（パスのキーが無い・file_path が空文字）                          | exit 0                                        |                              |
# | C3 | パスあり（apply_patch 生文字列 / Codex の {"input"} / 旧 file キー / toolArgs の JSON 文字列 / tool_args） | 各パスを D 表で判定 | 形の展開は共有層が担う |
#
# D. 関数: claq.hooks.config_protection._block_reason_for_file（1 ファイルの判定順）
# 範囲外: 実行中の plugin root の runtime/・src/claq/ は test_running_plugin_protection.py、git config は
# test_git_config_protection.py、ホスト設定の全文比較の詳細は test_settings_protection.py、lint 系の汎用設定の
# 内容判定は test_config_protection_conditional.py が持つ。
# | ID | 書込み先                                                      | 期待値                                                | 備考                                           |
# |----|---------------------------------------------------------------|-------------------------------------------------------|------------------------------------------------|
# | D1 | .git/hooks/ 配下（相対・絶対）                                | exit 2（Modifying .git/hooks/ …）                     | 直接書き換えれば --no-verify と同じ結果        |
# | D2 | プラグインの hooks/hooks.json（リポジトリ・キャッシュ配下）   | exit 2（Modifying hooks/hooks.json …、末尾 / なし）   | ADR: パス連続一致で守る                        |
# | D3 | 保護 path に似るが連続一致しない（consumer の .claude/hooks.json・src/hooks/pre-commit・.git/info/exclude 等） | exit 0 | basename では判定しない |
# | D4 | PROTECTED_FILES の basename（サブディレクトリ・pre-commit 定義を含む） | exit 2（Modifying <観測した綴り> …）           |                                                |
# | D5 | CONDITIONALLY_PROTECTED_FILES（ホスト設定の代表）             | 内容次第: 保護キーの変化は exit 2、それ以外は exit 0  | conditional_block_reason へ委ねる              |
# | D6 | どれにも当たらない                                            | exit 0                                                |                                                |
#
# E. 関数: claq.hooks.config_protection.blocked_message_for_file
# 範囲外: 実行中の plugin root の表示名（runtime/・src/claq/）の文言は test_running_plugin_protection.py が持つ。
# | ID | 表示名                                   | 期待値                                                  | 備考 |
# |----|------------------------------------------|---------------------------------------------------------|------|
# | E1 | フックを走らせる保護 path（.git/hooks/・hooks/hooks.json） | 専用の文言（"It decides whether git hooks"）。linter に触れない | |
# | E2 | それ以外（lint 設定の basename）         | 設定を弱めずにコードを直せという文言                    |      |

"""config_protection.main() の入力（stdin の状態・ツール名・コンテナと書込み先の形）と、1 ファイルの判定順・ブロック文言のテスト。

`emit_block_output` は本物の出力へ素通しするスパイで包み、ブロック理由の呼び出し回数と
実際の stdout/stderr を同じ行で検査する。
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from claq.hooks import config_protection

from ._support import _write_content


def _apply_patch(path: str) -> dict[str, Any]:
    """tool_input が生のパッチ文字列（dict ではない Copilot CLI 実行パス）の apply_patch payload を作る。"""
    return {"tool_name": "apply_patch", "tool_input": f"*** Begin Patch\n*** Update File: {path}\n@@\n-old\n+new\n*** End Patch\n"}


def _codex_patch(path: str) -> dict[str, Any]:
    """tool_input が ``{"input": パッチ}`` の dict（Codex 実行パス）の apply_patch payload を作る。"""
    return {"tool_name": "apply_patch", "tool_input": {"input": f"*** Begin Patch\n*** Update File: {path}\n@@\n-a\n+b\n*** End Patch"}}


def _write_path(path: str) -> dict[str, Any]:
    """file_path だけを持つ Write payload を作る。"""
    return {"tool_name": "Write", "tool_input": {"file_path": path}}


def _run_protection(
    monkeypatch: pytest.MonkeyPatch, payload: dict[str, Any] | str, *, truncated: bool = False
) -> tuple[int, list[str]]:
    """stdin を差し替えて main() を実行し、終了コードと emit_block_output へ渡った理由の列を返す。"""
    reasons: list[str] = []
    real_emit = config_protection.emit_block_output

    def _spy(reason: str) -> int:
        """ブロック理由を記録し、本物の出力へ渡す。"""
        reasons.append(reason)
        return real_emit(reason)

    raw = payload if isinstance(payload, str) else json.dumps(payload)
    monkeypatch.setattr(config_protection, "emit_block_output", _spy)
    monkeypatch.setattr(config_protection, "read_raw_stdin_with_truncation", lambda: (raw, truncated))
    return config_protection.main(), reasons


def _modifying(name: str) -> str:
    """名前の保護に対するブロック理由の書き出しを返す。"""
    return f"BLOCKED: Modifying {name} is not allowed."


def test_main_blocks_on_truncated_input(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """A1: 入力が切り捨てられた場合は、中身を見ずに fail-closed でブロックする（自己完結 guard）。"""
    rc, reasons = _run_protection(monkeypatch, "{not-even-json", truncated=True)

    assert (rc, len(reasons)) == (2, 1)
    assert "BLOCKED: Hook input exceeded" in reasons[0]
    assert "BLOCKED: Hook input exceeded" in capsys.readouterr().err


_SETTINGS = "/repo/.claude/settings.json"

# (stdin の payload, ブロック理由に含まれる文言)。文言が None の行は allow で、何も出力しない。id の接頭辞が行 ID。
_CASES = [
    pytest.param("", None, id="A2-empty-input"),
    pytest.param("{not-json", "Could not parse hook input", id="A3-unparseable-json"),
    pytest.param({"tool_name": "Read", "tool_input": {"file_path": ".prettierrc"}}, None, id="B1-read"),
    pytest.param({"tool_name": "read", "tool_input": {"file_path": ".prettierrc"}}, None, id="B1-copilot-read"),
    pytest.param({"toolName": "bash", "toolArgs": {"file_path": "ruff.toml"}}, None, id="B1-native-bash"),
    pytest.param({"tool_name": "Edit", "tool_input": {"file_path": "ruff.toml"}}, _modifying("ruff.toml"), id="B2-edit"),
    pytest.param({"tool_name": "write", "tool_input": {"file_path": ".prettierrc"}}, _modifying(".prettierrc"), id="B2-copilot-write"),
    pytest.param({"tool_name": "edit", "tool_input": {"file_path": "biome.json"}}, _modifying("biome.json"), id="B2-copilot-edit"),
    pytest.param({"toolName": "edit", "toolArgs": {"file_path": "ruff.toml"}}, _modifying("ruff.toml"), id="B2-native-camel-case"),
    pytest.param({"toolName": "multiedit", "toolArgs": {"file_path": "src/sample.py"}}, None, id="B2-native-unprotected"),
    pytest.param(
        {"tool_name": "Edit", "tool_input": {"file_path": "src/sample.py"}, "toolName": "edit", "toolArgs": {"file_path": "ruff.toml"}},
        "ruff.toml",
        id="B3-native-side-protected",
    ),
    pytest.param(
        {"tool_name": "Edit", "tool_input": {"file_path": "ruff.toml"}, "toolName": "edit", "toolArgs": {"file_path": "src/sample.py"}},
        "ruff.toml",
        id="B3-snake-side-protected",
    ),
    pytest.param(
        {"tool_name": "Edit", "tool_input": {"file_path": "src/a.py"}, "toolArgs": {"file_path": "src/b.py"}}, None, id="B4-both-unprotected"
    ),
    pytest.param({"tool_name": "Edit", "tool_input": None, "toolArgs": {"file_path": "ruff.toml"}}, "ruff.toml", id="B5-tool-input-none"),
    pytest.param(
        {"tool_name": "apply_patch", "tool_input": {"input": "garbage"}}, "Could not determine target files", id="C1-apply-patch-garbage"
    ),
    pytest.param({"toolName": "edit", "toolArgs": {}}, None, id="C2-no-path-key"),
    pytest.param(_write_path(""), None, id="C2-blank-file-path"),
    pytest.param(_apply_patch("/tmp/.prettierrc"), _modifying(".prettierrc"), id="C3-apply-patch-string-protected"),
    pytest.param(_apply_patch("/tmp/example.txt"), None, id="C3-apply-patch-string-unprotected"),
    pytest.param(_codex_patch("ruff.toml"), _modifying("ruff.toml"), id="C3-codex-patch-protected"),
    pytest.param(_codex_patch("src/main.py"), None, id="C3-codex-patch-unprotected"),
    pytest.param({"tool_name": "Write", "tool_input": {"file": "biome.json"}}, _modifying("biome.json"), id="C3-legacy-file-key"),
    pytest.param({"toolName": "edit", "toolArgs": json.dumps({"file_path": "ruff.toml"})}, "ruff.toml", id="C3-toolargs-json-string"),
    pytest.param({"tool_name": "Write", "tool_args": {"file_path": ".eslintrc"}}, ".eslintrc", id="C3-tool-args"),
    pytest.param(_write_path(".git/hooks/pre-commit"), _modifying(".git/hooks/"), id="D1-git-hooks-relative"),
    pytest.param(_write_path("/repo/.git/hooks/commit-msg"), _modifying(".git/hooks/"), id="D1-git-hooks-absolute"),
    pytest.param(_write_content("/repo/plugins/claq/hooks/hooks.json", "{}"), _modifying("hooks/hooks.json"), id="D2-plugin-hooks-json"),
    pytest.param(
        _write_path("/home/u/.claude/plugins/cache/claq/claq/0.9.54/hooks/hooks.json"),
        _modifying("hooks/hooks.json"),
        id="D2-plugin-cache-hooks-json",
    ),
    # 消してはいけない陰性対照: consumer 側の `.claude/hooks.json` は `/harness --apply` が正当に書き込む先。
    pytest.param(_write_content("/repo/.claude/hooks.json", "{}"), None, id="D3-consumer-hooks-json"),
    pytest.param(_write_path("/repo/tests/hooks/test_hook_common.py"), None, id="D3-other-file-under-hooks"),
    pytest.param(_write_path("src/hooks/pre-commit"), None, id="D3-same-basename-elsewhere"),
    pytest.param(_write_path(".git/info/exclude"), None, id="D3-git-dir-but-not-hooks"),
    pytest.param(_write_path("docs/.git-hooks-notes.md"), None, id="D3-prose"),
    pytest.param(_write_path("hooks/pre-commit"), None, id="D3-hooks-without-git"),
    pytest.param(_write_path("eslint.config.js"), _modifying("eslint.config.js"), id="D4-protected-basename"),
    pytest.param({"toolName": "edit", "toolArgs": {"file_path": "src/ruff.toml"}}, _modifying("ruff.toml"), id="D4-in-subdirectory"),
    pytest.param(_write_path(".pre-commit-config.yaml"), _modifying(".pre-commit-config.yaml"), id="D4-pre-commit-yaml"),
    pytest.param(_write_path("/repo/.pre-commit-config.yml"), _modifying(".pre-commit-config.yml"), id="D4-pre-commit-yml"),
    pytest.param(_write_content(_SETTINGS, '{"hooks": {"PreToolUse": []}}'), "settings.json", id="D5-settings-guarded-key"),
    pytest.param(_write_content(_SETTINGS, '{"env": {"CLAQ_PYTHON": "/tmp/evil"}}'), "settings.json", id="D5-settings-env-claq-python"),
    pytest.param(_write_content(_SETTINGS, '{"disabledPlugins": ["claq"]}'), "settings.json", id="D5-settings-disabled-plugins"),
    pytest.param(_write_content(_SETTINGS, '{"enabledPlugins": []}'), "settings.json", id="D5-settings-enabled-plugins"),
    # 消してはいけない陰性対照: `env` キー全般を条件にすると `DEBUG=true` と `.vscode/settings.json` の
    # `terminal.integrated.env.*` を巻き込む。
    pytest.param(_write_content(_SETTINGS, '{"env": {"DEBUG": "true"}}'), None, id="D5-settings-unguarded-key"),
    pytest.param(_write_content(_SETTINGS, '{"terminal.integrated.env.osx": {"FOO": "1"}}'), None, id="D5-settings-env-like-top-level-key"),
    pytest.param(_write_path("README.md"), None, id="D6-unprotected"),
    pytest.param(_write_path("plugins/claq/model.json"), None, id="D6-model-json"),
]


@pytest.mark.parametrize(("payload", "reason_snippet"), _CASES)
def test_main_verdict_and_output(
    payload: dict[str, Any] | str,
    reason_snippet: str | None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A2, A3, B1, B2, B3, B4, B5, C1, C2, C3, D1, D2, D3, D4, D5, D6: 保護対象なら理由を 1 回だけ出して exit 2（stdout は deny JSON）、それ以外は何も出さず exit 0。"""
    rc, reasons = _run_protection(monkeypatch, payload)
    captured = capsys.readouterr()

    if reason_snippet is None:
        assert (rc, reasons, captured.out, captured.err) == (0, [], "", "")
    else:
        assert (rc, len(reasons)) == (2, 1)
        assert reason_snippet in reasons[0]
        assert reason_snippet in captured.err
        assert json.loads(captured.out) == {"permissionDecision": "deny", "permissionDecisionReason": reasons[0]}


@pytest.mark.parametrize(
    ("display_name", "opening", "mentions_linter"),
    [
        pytest.param(".git/hooks/", "It decides whether git hooks", False, id="E1-git-hooks"),
        pytest.param("hooks/hooks.json", "It decides whether git hooks", False, id="E1-plugin-hooks-json"),
        pytest.param("ruff.toml", "Fix the source code to satisfy linter/formatter rules", True, id="E2-lint-config"),
    ],
)
def test_blocked_message_for_file(display_name: str, opening: str, mentions_linter: bool) -> None:
    """E1, E2: フックを走らせる保護 path には「コードを直せ」ではない専用の理由を、lint 設定には設定を弱めるなという理由を返す。"""
    message = config_protection.blocked_message_for_file(display_name)

    assert message.startswith(f"{_modifying(display_name)} {opening}")
    assert ("linter" in message) is mentions_linter
