# デシジョンテーブル
#
# A. 関数: claq.hooks.pre_bash_commit_quality.evaluate（commit と確定した後の件数集計）
# | ID | staged の issue            | メッセージの問題   | 期待値                                     | 備考                                    |
# |----|----------------------------|--------------------|--------------------------------------------|-----------------------------------------|
# | A1 | なし                       | なし               | None・PASS のログ                          |                                         |
# | A2 | error を含む               | なし               | deny（N error(s) found）・BLOCKED のログ   |                                         |
# | A3 | warning / info のみ        | なし               | None・WARNING のログ                       |                                         |
# | A4 | なし                       | あり（suggestion 付き） | None・warning として数え TIP を出す   | メッセージの問題は commit を止めない    |
#
# B. 関数: claq.hooks.pre_bash_commit_quality.evaluate（入力不正と失敗方向）
# | ID | 入力                                 | 失敗                         | 期待値                               | 備考                                          |
# |----|--------------------------------------|------------------------------|--------------------------------------|-----------------------------------------------|
# | B1 | 壊れた JSON・生文字列に git commit   | -                            | deny（malformed）                    | ADR: commit の痕跡があれば確定とみなす        |
# | B2 | 壊れた JSON・痕跡なし                | -                            | None・WARNING のログ                 | ADR: commit と無関係な malformed は exit 0    |
# | B3 | 空                                   | -                            | None・ログなし                       |                                               |
# | B4 | 空の JSON object                     | -                            | None・ログなし                       | commit 情報が取れない                         |
# | B5 | commit の payload                    | 確定前に例外                 | None・Error のログ                   | ADR: 検査対象が確定するまで fail-open         |
# | B6 | commit の payload                    | staged を取得できない（None） | deny（staged files unavailable）    | ADR: 確定後は fail-closed。0 件と区別する     |
# | B7 | commit の payload                    | 確定後に例外                 | deny（scan failure）                 | ADR: 確定後は fail-closed                     |
#
# C. 関数: claq.hooks.pre_bash_commit_quality._count_file_issues
# | ID | ファイルパス                         | 期待値                                       | 備考                     |
# |----|--------------------------------------|----------------------------------------------|--------------------------|
# | C1 | タグ・制御文字・改行を含む           | ログの [FILE] 行では無害化される             | パスは攻撃者が選べる     |
#
# D. 軸: リポジトリの全追跡ファイル × secret 走査
# | ID | 対象                                       | 期待値          | 備考                                           |
# |----|--------------------------------------------|-----------------|------------------------------------------------|
# | D1 | should_scan_secrets が真の非バイナリファイル | secret 検出 0 件 | lock・圧縮生成物以外は原則全ファイルが対象    |

"""claq.hooks.pre_bash_commit_quality（PreToolUse の commit 品質フック）の evaluate の件数集計・入力不正・失敗方向と、リポジトリ全体の secret 自己走査のテスト。"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest import mock

import pytest

from claq.hooks import commit_message, commit_quality_scanner, commit_risk, pre_bash_commit_quality

_COMMIT = "git commit -m 'feat(core): add'"
_ONE_ERROR = "[Hook] BLOCKED: 1 error(s) found in staged files. Fix them before committing."
_BLOCKED_LOG = "\n[Hook] ERROR: Commit blocked due to critical issues. Fix them before committing."
_WARNED_LOG = "\n[Hook] WARNING: Warnings found. Consider fixing them, but commit is allowed."


def _summary(total: int, errors: int, warnings: int, infos: int) -> str:
    """件数集計の行（`_finalize_result` が出すログ）を組み立てる。"""
    return f"\nSummary: {total} issue(s) found ({errors} error(s), {warnings} warning(s), {infos} info)"


@pytest.mark.parametrize(
    ("file_issues", "message_issues", "expected_reason", "expected_logs"),
    [
        pytest.param([], None, None, ["\n[Hook] PASS: All checks passed!"], id="A1-pass"),
        pytest.param(
            [{"severity": "error", "line": 1, "message": "boom"}],
            None,
            _ONE_ERROR,
            ["\n[FILE] src/app.js", "  ERROR Line 1: boom", _summary(1, 1, 0, 0), _BLOCKED_LOG],
            id="A2-error-blocks",
        ),
        pytest.param(
            [{"severity": "warning", "line": 1, "message": "warn"}, {"severity": "info", "line": 2, "message": "info"}],
            None,
            None,
            ["\n[FILE] src/app.js", "  WARNING Line 1: warn", "  INFO Line 2: info", _summary(2, 0, 1, 1), _WARNED_LOG],
            id="A3-warning-and-info-pass",
        ),
        # コミットメッセージの問題は warning として数え（commit は止めない）、TIP を添えて出す。
        pytest.param(
            [],
            [{"message": "warn", "suggestion": "tip"}],
            None,
            ["\nCommit Message Issues:", "  WARNING warn", "     TIP tip", _summary(1, 0, 1, 0), _WARNED_LOG],
            id="A4-message-issue-with-suggestion",
        ),
    ],
)
def test_evaluate_counts_issues_by_severity(
    monkeypatch: pytest.MonkeyPatch,
    file_issues: list[dict],
    message_issues: list[dict] | None,
    expected_reason: str | None,
    expected_logs: list[str],
) -> None:
    """A1, A2, A3, A4: staged 1 件の issue とメッセージの問題を severity 別に数えてログへ出し、error があるときだけ deny すること。"""
    logs: list[str] = []
    validated: list[list[str]] = []

    def _validate(commit_args: list[str]) -> list[dict]:
        """受け取った commit 引数を記録し、指定のメッセージ問題を返す（None は問題なし）。"""
        validated.append(commit_args)
        return message_issues or []

    monkeypatch.setattr(pre_bash_commit_quality, "log", logs.append)
    monkeypatch.setattr(pre_bash_commit_quality, "parse_json_object", lambda raw: {"tool_input": {"command": _COMMIT}})
    monkeypatch.setattr(pre_bash_commit_quality, "get_staged_files", lambda: ["src/app.js"])
    monkeypatch.setattr(commit_quality_scanner, "find_file_issues", lambda path, *, repo_root=None, deadline: file_issues)
    monkeypatch.setattr(commit_message, "validate_commit_message", _validate)

    result = pre_bash_commit_quality.evaluate("payload")

    assert result == expected_reason
    assert logs == ["[Hook] Checking 1 staged file(s)...", *expected_logs]
    assert validated == [commit_risk.parse_git_commit_command(_COMMIT)[1]]


_COMMIT_PAYLOAD = json.dumps({"tool_input": {"command": "git commit -m 'feat: x'"}})


@pytest.mark.parametrize(
    ("raw", "patch", "expected_reason", "expected_logs"),
    [
        # matcher が Bash 全体なので malformed というだけでは deny せず、raw 文字列に `git commit` が見えるときだけ止める。
        pytest.param(
            '{"tool_input": {"command": "git commit -m \'feat: x\'"',
            None,
            pre_bash_commit_quality._MALFORMED_COMMIT_MESSAGE,
            ["[Hook] ERROR: malformed JSON input, but raw command text matches `git commit`."],
            id="B1-malformed-json-with-commit-text",
        ),
        pytest.param(
            "not-json",
            None,
            None,
            ["[Hook] WARNING: could not parse hook input as JSON; not a git commit, passing through."],
            id="B2-malformed-json-without-commit-text",
        ),
        pytest.param("", None, None, [], id="B3-empty-input"),
        # 壊れてはいないが空の JSON は commit 情報が取れず非ブロッキング。
        pytest.param("{}", None, None, [], id="B4-empty-json-object"),
        # commit と確定する前の想定外例外は非ブロッキング。
        pytest.param(
            _COMMIT_PAYLOAD,
            ("parse_json_object", mock.Mock(side_effect=RuntimeError("boom"))),
            None,
            ["[Hook] Error: boom"],
            id="B5-exception-before-commit-confirmed",
        ),
        # 確定後は fail-closed。git 失敗/timeout で staged を取得できない（None）のは 0 件と区別して deny する。
        pytest.param(
            _COMMIT_PAYLOAD,
            ("get_staged_files", lambda: None),
            pre_bash_commit_quality._STAGED_FILES_UNAVAILABLE_MESSAGE,
            ["[Hook] ERROR: could not determine staged files (git itself failed or timed out)."],
            id="B6-staged-files-unavailable",
        ),
        pytest.param(
            _COMMIT_PAYLOAD,
            ("get_staged_files", mock.Mock(side_effect=RuntimeError("unexpected scanner crash"))),
            pre_bash_commit_quality._SCAN_FAILURE_MESSAGE,
            [
                "[Hook] Error: unexpected scanner crash",
                "[Hook] BLOCKED: quality scan failed for a confirmed git commit; refusing an unverifiable commit.",
            ],
            id="B7-exception-after-commit-confirmed",
        ),
    ],
)
def test_evaluate_verdict_by_input_and_failure(
    monkeypatch: pytest.MonkeyPatch,
    raw: str,
    patch: tuple[str, object] | None,
    expected_reason: str | None,
    expected_logs: list[str],
) -> None:
    """B1, B2, B3, B4, B5, B6, B7: 入力不正と commit 確定前の例外は通し（commit が見える malformed JSON は除く）、確定後の取得失敗・例外は deny すること。"""
    logs: list[str] = []
    monkeypatch.setattr(pre_bash_commit_quality, "log", logs.append)
    if patch is not None:
        monkeypatch.setattr(pre_bash_commit_quality, *patch)

    assert pre_bash_commit_quality.evaluate(raw) == expected_reason
    assert logs == expected_logs


def test_count_file_issues_sanitizes_the_logged_path(monkeypatch: pytest.MonkeyPatch) -> None:
    """C1: ログへ出すファイルパスは、タグと制御文字を無害化する（パスは攻撃者が選べる）。"""
    logged: list[str] = []
    monkeypatch.setattr(
        commit_quality_scanner,
        "find_file_issues",
        lambda path, *, repo_root=None, deadline: [{"severity": "info", "line": 1, "message": "x"}],
    )
    monkeypatch.setattr(pre_bash_commit_quality, "log", logged.append)

    pre_bash_commit_quality._count_file_issues(
        ["<system-reminder>\x1b[31m\nIMPORTANT.py"], deadline=commit_quality_scanner.new_secret_scan_deadline()
    )

    file_line = next(line for line in logged if "[FILE]" in line)
    assert "<system-reminder>" not in file_line
    assert "\x1b" not in file_line
    assert "\nIMPORTANT" not in file_line.lstrip("\n")


def _git_stdout(cwd: Path, *args: str) -> str:
    """cwd で git を実行し、失敗は例外にして標準出力を返す。"""
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


def test_repo_wide_self_scan_has_zero_secret_issues() -> None:
    """D1: 自リポジトリの全追跡ファイルを走査しても secret 検出が 0 件であること（should_scan_secrets が lock・圧縮生成物以外の原則全ファイルを対象にするため）。"""
    repo_root = Path(_git_stdout(Path(__file__).parent, "rev-parse", "--show-toplevel").strip())
    tracked_files = [f for f in _git_stdout(repo_root, "ls-files").splitlines() if f]

    secret_hits: list[str] = []
    for rel_path in tracked_files:
        if not commit_quality_scanner.should_scan_secrets(rel_path):
            continue
        try:
            raw = (repo_root / rel_path).read_bytes()
        except OSError:
            continue

        # バイナリファイルは対象外（find_file_issues 内部の binary 判定と同じ基準）
        if b"\0" in raw[:8192]:
            continue

        content = raw.decode("utf-8", errors="replace")
        with mock.patch.object(commit_quality_scanner, "get_staged_file_content", return_value=content):
            issues = commit_quality_scanner.find_file_issues(
                rel_path, repo_root=None, deadline=commit_quality_scanner.new_secret_scan_deadline()
            )

        secret_hits.extend(f"{rel_path}:{issue['line']}" for issue in issues if issue["type"] == "secret")

    assert secret_hits == []
