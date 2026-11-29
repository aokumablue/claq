# デシジョンテーブル
#
# A. 関数: claq.ci.harness_audit.normalize_scope
# | ID | scope        | 期待値          | 備考 |
# |----|--------------|-----------------|------|
# | A1 | None         | "repo"          |      |
# | A2 | 大文字の有効値 | 小文字化した値 |      |
# | A3 | 未知の値     | ValueError      |      |
#
# B. 関数: claq.ci.harness_audit.parse_args（_option_value / _apply_arg）
# | ID  | argv                                  | 期待値                                   | 備考                         |
# |-----|---------------------------------------|------------------------------------------|------------------------------|
# | B1  | 空                                    | scope=repo / format=text / root=cwd      |                              |
# | B2  | 位置引数の後に --scope                 | 後に書いた値で上書き                     |                              |
# | B3  | `--x=V` と `--x V` の混在              | 両形式の値を読み、root は cwd 基準で解決 |                              |
# | B4  | --help / -h                           | help=True、他の値も読む                  |                              |
# | B5  | 値を取るフラグが末尾で値なし           | ValueError（requires a non-empty value） | 既定へ黙って落とさない       |
# | B6  | `--x=` の空値                          | ValueError（requires a non-empty value） |                              |
# | B7  | 値が `-` 始まり（次のフラグを食う形）   | ValueError（requires a non-empty value） | `--root --help` を root にしない |
# | B8  | --format が text/json 以外             | ValueError（Invalid format）             |                              |
# | B9  | 未知のフラグ                           | ValueError（Unknown argument）           |                              |
# | B10 | 位置引数が未知の scope                 | ValueError（Invalid scope）              |                              |
#
# C. 関数: claq.ci.harness_audit.get_consumer_checks（_hosting_layout / _declares_package_test_script）
# | ID | ホスティング | 置いたファイル                     | 期待値                                                     | 備考                       |
# |----|--------------|------------------------------------|------------------------------------------------------------|----------------------------|
# | C1 | 不明（None） | なし                               | ci の path は両方の置き場所、ラベルは「判定できず」、不合格 |                            |
# | C2 | 不明（None） | GitHub か GitLab のどちらかの CI   | consumer-ci-workflow 合格                                  | 不明時はどちらでも満たす   |
# | C3 | github       | .github/workflows/*.yml            | path=.github/workflows/、ラベル GitHub、合格               |                            |
# | C4 | gitlab       | .gitlab-ci.yml                     | path=.gitlab-ci.yml、ラベル GitLab、合格                   |                            |
# | C5 | 不明（None） | 各チェックの根拠ファイル 1 つ       | そのチェックだけが合格する                                 | test-suite / eval は軸ファイル |
# | C6 | 不明（None） | package.json が object でない・scripts.test が文字列でない | consumer-test-suite 不合格               |                            |
#
# D. 関数: claq.ci.harness_audit.assemble_report / build_report
# | ID | 入力                                   | 期待値                                                   | 備考 |
# |----|----------------------------------------|----------------------------------------------------------|------|
# | D1 | 空の root（consumer）                   | 0/25 点・9 件、top_actions は配点の高い不合格から        |      |
# | D2 | 不合格 4 件以上と高配点の合格           | top_actions は不合格の配点降順 3 件、合格は出さない      |      |
# | D3 | scope=hooks                            | scopes に hooks を含むチェックだけを採点する             |      |
# | D4 | consumer / repo の全チェック定義        | カテゴリは CATEGORIES、スコープは VALID_SCOPES に載る    |      |
#
# E. 関数: claq.ci.harness_audit.summarize_category_scores
# | ID | カテゴリのチェック | 期待値                                  | 備考 |
# |----|--------------------|-----------------------------------------|------|
# | E1 | 一部合格           | 獲得点・配点・四捨五入した 10 点換算     |      |
# | E2 | 全部合格           | normalized_score=10                     |      |
# | E3 | 1 件も無い         | 0 / 0 / 0（0 除算しない）                |      |
#
# F. 関数: claq.ci.harness_audit.run / print_text / main
# | ID | 入力                          | 期待値                                         | 備考                 |
# |----|-------------------------------|------------------------------------------------|----------------------|
# | F1 | --help                        | 使い方を出して 0                               |                      |
# | F2 | json・全合格                  | レポートを JSON で出して 0                     |                      |
# | F3 | json・不合格あり              | レポートを JSON で出して 1                     |                      |
# | F4 | text・全合格                  | 見出しに点数、Top 3 Actions を出さず 0         |                      |
# | F5 | text・不合格あり              | 見出しに点数、Top 3 Actions を出して 1         |                      |
# | F6 | 引数エラー                    | stderr に Error 行、1                          |                      |
# | F7 | build が ValueError           | stderr に Error 行、1                          |                      |
# | F8 | build が git の時間切れ       | stderr に Error 行、1（トレースバックにしない） | SUBPROCESS_FAILURES |
# | F9 | `python -m` 起動              | main の戻り値で終了                            |                      |
#
# G. 関数: claq.ci.harness_audit_utils.file_has_content / safe_read
# | ID | 対象                | file_has_content | safe_read | 備考                      |
# |----|---------------------|------------------|-----------|---------------------------|
# | G1 | 中身のあるファイル  | True             | 本文      |                           |
# | G2 | 空白だけのファイル  | False            | 本文      | 0 バイト相当は不合格      |
# | G3 | 存在しない          | False            | ""        |                           |
# | G4 | ディレクトリ        | False            | ""        |                           |
# | G5 | UTF-8 でない        | False            | ""        |                           |
#
# H. 関数: claq.ci.harness_audit_utils.count_files / has_file_with_extension（_walk_dir / _list_dir）
# | ID | ツリー                                 | 期待値                                         | 備考                     |
# |----|----------------------------------------|------------------------------------------------|--------------------------|
# | H1 | 入れ子を含む拡張子一致                 | 再帰して数える、has は True                    |                          |
# | H2 | extension=None                         | 全ファイルを数える                             |                          |
# | H3 | 拡張子の候補のどれかに一致 / どれにも不一致 | True / False                              |                          |
# | H4 | ディレクトリが無い                     | 0 / False                                      | _list_dir が OSError を握る |
# | H5 | ベンダーディレクトリ配下               | 数えない                                       | _VENDOR_DIR_NAMES        |
# | H6 | ディレクトリへのシンボリックリンク     | 辿らず 1 エントリとして数える                  | follow_symlinks=False    |
#
# I. 関数: claq.ci.harness_audit_utils.has_python_tests
# | ID | ツリー                              | minimum | 期待値 | 備考                   |
# |----|-------------------------------------|---------|--------|------------------------|
# | I1 | root が無い                         | 1       | False  |                        |
# | I2 | テスト命名でない .py だけ           | 1       | False  |                        |
# | I3 | test_*.py / *_test.py               | 1       | True   |                        |
# | I4 | ベンダー配下の test_*.py            | 1       | False  |                        |
# | I5 | 件数が minimum ちょうど / 1 件不足  | 2, 3    | True / False | 1 件で打ち切らない |
# | I6 | 読めないディレクトリ                | 1       | False（例外を出さない） |       |
#
# J. 関数: claq.ci.harness_audit_utils.has_plugin_install
# | ID | 置き場所                                  | 期待値 | 備考                    |
# |----|-------------------------------------------|--------|-------------------------|
# | J1 | root 直下の .claude 平置き                | True   |                         |
# | J2 | root 直下の平置き・HOME が空              | True   | ホームを解決できなくても root は見る |
# | J3 | ホームのマーケットプレイス cache          | True   |                         |
# | J4 | root 直下の Copilot 平置き                | True   |                         |
# | J5 | どこにも無い                              | False  |                         |

"""ハーネス監査（consumer モード）の CLI・レポート組み立てと、走査・検出ヘルパーのテスト。

採点述語ごとの合否の対は `test_harness_audit_score_pairs.py`（軸ファイル）が持つ。
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from claq.ci import harness_audit
from claq.ci.harness_audit_utils import make_check
from claq_dev import harness_repo_checks

from ._support import _exit_code_as_main, _write_files
from ._support import _isolate_home as _isolate_home


def _consumer_checks(root: Path, service: str | None = None) -> dict[str, dict[str, Any]]:
    """consumer モードのチェックを id → チェックの辞書で返す。"""
    return {check["id"]: check for check in harness_audit.get_consumer_checks(root, service)}


def _passing_ids(root: Path) -> set[str]:
    """ホスティング不明として採点したとき合格する consumer チェックの id を返す。"""
    return {check_id for check_id, check in _consumer_checks(root).items() if check["pass"]}


def test_normalize_scope_defaults_lowercases_and_rejects_unknown() -> None:
    """A1, A2, A3: None は repo、大文字は小文字化し、未知の scope はエラーにする。"""
    assert harness_audit.normalize_scope(None) == "repo"
    assert harness_audit.normalize_scope("Hooks") == "hooks"
    with pytest.raises(ValueError, match="Invalid scope"):
        harness_audit.normalize_scope("bad")


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        ([], {}),
        (["hooks", "--format=json", "--scope", "skills"], {"scope": "skills", "format": "json"}),
        (["--scope=skills", "--format=json", "--root", "sub"], {"scope": "skills", "format": "json", "root": "sub"}),
        (["--help", "--format", "json", "--root=sub"], {"help": True, "format": "json", "root": "sub"}),
        (["-h"], {"help": True}),
    ],
    ids=["B1-defaults", "B2-positional-then-flag", "B3-equals-and-space", "B4-help", "B4-short-help"],
)
def test_parse_args_accepts_values(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, argv: list[str], expected: dict[str, object]
) -> None:
    """B1, B2, B3, B4: 値の 2 形式・位置引数・ヘルプを解釈し、未指定は既定値になる（root は cwd 基準で解決）。"""
    monkeypatch.chdir(tmp_path)
    defaults = {"scope": "repo", "format": "text", "help": False}

    assert harness_audit.parse_args(argv) == {
        **defaults,
        **expected,
        "root": tmp_path.resolve() / str(expected.get("root", ".")),
    }


@pytest.mark.parametrize(
    ("argv", "match"),
    [
        (["--format"], "--format requires a non-empty value"),
        (["--root"], "--root requires a non-empty value"),
        (["--scope"], "--scope requires a non-empty value"),
        (["--root="], "--root requires a non-empty value"),
        (["--root", "--help"], "--root requires a non-empty value"),
        (["--scope", "--format"], "--scope requires a non-empty value"),
        (["--format", "--help"], "--format requires a non-empty value"),
        (["--format=xml"], "Invalid format"),
        (["--bogus"], "Unknown argument: --bogus"),
        (["nope"], "Invalid scope: nope"),
    ],
    ids=[
        "B5-format-missing", "B5-root-missing", "B5-scope-missing", "B6-root-empty",
        "B7-root-eats-help", "B7-scope-eats-format", "B7-format-eats-help",
        "B8-format-invalid", "B9-unknown-flag", "B10-positional-scope-invalid",
    ],
)
def test_parse_args_rejects_invalid_arguments(argv: list[str], match: str) -> None:
    """B5, B6, B7, B8, B9, B10: 値なし・空値・後続フラグを値として食う形・不正値・未知フラグ・未知 scope はエラーにする。

    値なしを既定へ落とすと ``--scope`` は黙って repo になり、``--root --help`` は
    ``root=<cwd>/--help`` かつ ``help=False`` になって存在しない root を監査する。
    """
    with pytest.raises(ValueError, match=match):
        harness_audit.parse_args(argv)


def test_consumer_ci_check_with_unknown_hosting_names_both_locations(tmp_path: Path) -> None:
    """C1: ホスティング不明で CI が無ければ、両方の置き場所と「判定できず」のラベルを示して不合格にする。"""
    check = _consumer_checks(tmp_path)["consumer-ci-workflow"]

    assert check["path"] == ".github/workflows/ / .gitlab-ci.yml"
    assert "判定できず" in check["description"]
    assert check["pass"] is False


@pytest.mark.parametrize(
    "files",
    [{".github/workflows/ci.yml": "name: ci\n"}, {".gitlab-ci.yml": "build:\n  script: echo\n"}],
    ids=["C2-github-file", "C2-gitlab-file"],
)
def test_consumer_ci_check_with_unknown_hosting_accepts_either_location(tmp_path: Path, files: dict[str, str]) -> None:
    """C2: ホスティング不明なら、GitHub と GitLab のどちらの置き場所の CI でも合格にする。"""
    _write_files(tmp_path, files)

    assert _consumer_checks(tmp_path)["consumer-ci-workflow"]["pass"] is True


@pytest.mark.parametrize(
    ("service", "files", "ci_path", "label"),
    [
        ("github", {".github/workflows/ci.yml": "name: ci\n"}, ".github/workflows/", "GitHub"),
        ("gitlab", {".gitlab-ci.yml": "build:\n  script: echo build\n"}, ".gitlab-ci.yml", "GitLab"),
    ],
    ids=["C3-github", "C4-gitlab"],
)
def test_build_report_uses_git_hosting_service_for_consumer_checks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, service: str, files: dict[str, str], ci_path: str, label: str
) -> None:
    """C3, C4: 判定したホスティングの CI 設定の置き場所とラベルでチェックし、そこに CI があれば合格にする。"""
    monkeypatch.setattr(harness_audit, "detect_git_hosting_service", lambda *_args, **_kwargs: service)
    _write_files(tmp_path, files)

    checks = {check["id"]: check for check in harness_audit.build_report("repo", root_dir=tmp_path)["checks"]}

    assert checks["consumer-ci-workflow"]["path"] == ci_path
    assert checks["consumer-ci-workflow"]["description"] == f"プロジェクトが {label} CI 設定をチェックインしている"
    assert checks["consumer-ci-workflow"]["pass"] is True


@pytest.mark.parametrize(
    ("files", "check_id"),
    [
        ({".claude/plugins/claq/plugin.json": "{}"}, "consumer-plugin-install"),
        ({".claude/agents/a.md": "x\n"}, "consumer-project-overrides"),
        ({".claude/skills/s/SKILL.md": "x\n"}, "consumer-project-overrides"),
        ({".claude/commands/c.md": "x\n"}, "consumer-project-overrides"),
        ({".claude/hooks.json": "{}"}, "consumer-project-overrides"),
        ({"AGENTS.md": "x\n"}, "consumer-instructions"),
        ({"CLAUDE.md": "x\n"}, "consumer-instructions"),
        ({".claude/CLAUDE.md": "x\n"}, "consumer-instructions"),
        ({".mcp.json": "{}"}, "consumer-project-config"),
        ({".claude/settings.local.json": "{}"}, "consumer-project-config"),
        ({".claude/memory.md": "x\n"}, "consumer-memory-notes"),
        ({"docs/adr/a.md": "x\n"}, "consumer-memory-notes"),
        ({".gitignore": ".env\n"}, "consumer-secret-hygiene"),
    ],
    ids=lambda value: value if isinstance(value, str) else "C5-" + next(iter(value)),
)
def test_consumer_check_passes_on_its_own_evidence_file(tmp_path: Path, files: dict[str, str], check_id: str) -> None:
    """C5: 各 consumer チェックは自分の根拠ファイル 1 つで合格し、他のチェックは不合格のまま。"""
    _write_files(tmp_path, files)

    assert _passing_ids(tmp_path) == {check_id}


def test_consumer_project_settings_json_satisfies_overrides_and_config(tmp_path: Path) -> None:
    """C5: .claude/settings.json はオーバーライドと MCP・Claude 設定の両方の根拠になる。"""
    _write_files(tmp_path, {".claude/settings.json": "{}"})

    assert _passing_ids(tmp_path) == {"consumer-project-overrides", "consumer-project-config"}


@pytest.mark.parametrize(
    "package_json",
    ["[1, 2]", json.dumps({"scripts": ["test"]}), json.dumps({"scripts": {"test": 1}})],
    ids=["C6-not-object", "C6-scripts-not-dict", "C6-test-not-str"],
)
def test_consumer_test_suite_rejects_malformed_package_test_script(tmp_path: Path, package_json: str) -> None:
    """C6: package.json が object でない・scripts が辞書でない・scripts.test が文字列でないなら、テスト入口とみなさない。"""
    _write_files(tmp_path, {"package.json": package_json})

    assert _consumer_checks(tmp_path)["consumer-test-suite"]["pass"] is False


def test_build_report_scores_empty_root_in_consumer_mode(tmp_path: Path) -> None:
    """D1: 空の root は 0 点になり、配点の高い不合格から top_actions に並ぶ。"""
    report = harness_audit.build_report("repo", root_dir=tmp_path)

    assert report["target_mode"] == "consumer"
    assert (report["overall_score"], report["max_score"], len(report["checks"])) == (0, 25, 9)
    assert report["categories"]["Tool Coverage"]["max_points"] == 7
    assert [action["path"] for action in report["top_actions"]] == ["~/.claude/plugins/", "tests/", ".claude/"]


def test_build_report_top_actions_pick_highest_failing_points(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """D2: top_actions は不合格のうち配点の高い順に 3 件で、合格した高配点や 4 番手以降は出さない。"""
    rows = [
        ("Tool Coverage", 1, False),
        ("Quality Gates", 5, True),
        ("Security Guardrails", 4, False),
        ("Eval Coverage", 2, False),
        ("Cost Efficiency", 3, False),
        ("Memory Persistence", 1, False),
    ]
    checks = [
        make_check(
            check_id=f"c{index}", category=category, points=value, scopes=["repo"],
            path=f"p{index}", description="", passed=passed, fix=f"fix{index}",
        )
        for index, (category, value, passed) in enumerate(rows)
    ]
    monkeypatch.setattr(harness_audit, "get_consumer_checks", lambda *_args: checks)

    report = harness_audit.build_report("repo", root_dir=tmp_path)

    assert [(action["path"], action["category"], action["points"]) for action in report["top_actions"]] == [
        ("p2", "Security Guardrails", 4),
        ("p4", "Cost Efficiency", 3),
        ("p3", "Eval Coverage", 2),
    ]
    assert (report["overall_score"], report["max_score"]) == (5, 16)


def test_build_report_filters_checks_by_scope(tmp_path: Path) -> None:
    """D3: scope を指定すると、scopes にその値を含むチェックだけを採点する。"""
    report = harness_audit.build_report("hooks", root_dir=tmp_path)

    assert report["scope"] == "hooks"
    assert {check["id"] for check in report["checks"]} == {"consumer-project-overrides", "consumer-project-config"}
    assert report["max_score"] == 5


@pytest.mark.parametrize(
    "get_checks",
    [
        lambda root: harness_audit.get_consumer_checks(root, None),
        harness_repo_checks.get_repo_checks,
    ],
    ids=["D4-consumer", "D4-repo"],
)
def test_check_categories_and_scopes_are_declared(get_checks: Callable[[Path], list[dict[str, Any]]], tmp_path: Path) -> None:
    """D4: 全チェックのカテゴリが CATEGORIES に、スコープが VALID_SCOPES に載る。

    カテゴリ集計が取りこぼさず合計が overall_score と一致する前提と、スコープの綴り違い（``"skill"``）で
    その項目が黙って採点から消えないことの両方を固定する。
    """
    checks = get_checks(tmp_path)
    assert {check["category"] for check in checks} <= set(harness_audit.CATEGORIES)
    assert {scope for check in checks for scope in check["scopes"]} <= harness_audit.VALID_SCOPES


_CHECKS_WITH_FAILURE = [
    {"category": "Tool Coverage", "points": 2, "pass": True},
    {"category": "Tool Coverage", "points": 2, "pass": False},
    {"category": "Security Guardrails", "points": 3, "pass": True},
]


def _report(checks: list[dict[str, object]], top_actions: list[dict[str, str]]) -> dict[str, object]:
    """main・print_text が読むキーだけを持つ監査レポートを返す。"""
    return {
        "scope": "repo",
        "target_mode": "repo",
        "overall_score": sum(check["points"] for check in checks if check["pass"]),
        "max_score": sum(check["points"] for check in checks),
        "root_dir": "/tmp/root",
        "categories": harness_audit.summarize_category_scores(checks),
        "checks": checks,
        "top_actions": top_actions,
    }


_FAILING = _report(_CHECKS_WITH_FAILURE, [{"category": "Tool Coverage", "action": "fix", "path": "x"}])
_PASSING = _report([{"category": "Tool Coverage", "points": 2, "pass": True}], [])


def test_summarize_category_scores_separates_points_and_normalized_score() -> None:
    """E1, E2, E3: カテゴリごとに獲得点・配点・10 点満点の正規化値を分けて返し、チェックの無いカテゴリは 0 にする。"""
    scores = harness_audit.summarize_category_scores(_CHECKS_WITH_FAILURE)

    assert scores["Tool Coverage"] == {"earned_points": 2, "max_points": 4, "normalized_score": 5}
    assert scores["Security Guardrails"] == {"earned_points": 3, "max_points": 3, "normalized_score": 10}
    assert scores["Cost Efficiency"] == {"earned_points": 0, "max_points": 0, "normalized_score": 0}


def test_main_help_prints_usage_and_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    """F1: `--help` は使い方を出して 0 を返す。"""
    assert harness_audit.main(["--help"]) == 0
    assert "Usage" in capsys.readouterr().out


@pytest.mark.parametrize(("report", "code"), [(_PASSING, 0), (_FAILING, 1)], ids=["F2-passing", "F3-failing"])
def test_main_prints_json_and_exits_nonzero_on_failing_check(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], report: dict[str, object], code: int
) -> None:
    """F2, F3: `--format=json` はレポートをそのまま JSON で出し、不合格が 1 件でもあれば 1 を返す。"""
    monkeypatch.setattr(harness_audit, "build_report", lambda *_args, **_kwargs: report)

    assert harness_audit.main(["--scope", "repo", "--format=json"]) == code
    assert json.loads(capsys.readouterr().out) == report


@pytest.mark.parametrize(
    ("report", "code", "header", "has_actions"),
    [(_PASSING, 0, "2/2", False), (_FAILING, 1, "5/7", True)],
    ids=["F4-passing", "F5-failing"],
)
def test_main_text_lists_top_actions_only_when_failing(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    report: dict[str, object],
    code: int,
    header: str,
    has_actions: bool,
) -> None:
    """F4, F5: テキスト出力は見出しに点数を出し、不合格があるときだけ Top 3 Actions を並べる。"""
    monkeypatch.setattr(harness_audit, "build_report", lambda *_args, **_kwargs: report)

    assert harness_audit.main(["--scope", "repo"]) == code
    output = capsys.readouterr().out
    assert f"Harness Audit (repo, repo): {header}" in output
    assert ("Top 3 Actions:" in output) is has_actions


def _raise(error: BaseException) -> Callable[..., None]:
    """呼ばれると ``error`` を送出する build_report の代役を返す。"""

    def _build(*_args: object, **_kwargs: object) -> None:
        """常に ``error`` を送出する。"""
        raise error

    return _build


@pytest.mark.parametrize(
    ("argv", "error", "message"),
    [
        (["--bogus"], None, "Error: Unknown argument: --bogus"),
        (["--scope", "repo"], ValueError("boom"), "Error: boom"),
        (["--scope", "repo"], subprocess.TimeoutExpired(["git", "remote"], 5), "Error: Command"),
    ],
    ids=["F6-bad-argument", "F7-build-value-error", "F8-git-timeout"],
)
def test_main_reports_errors_on_stderr_and_returns_one(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    error: BaseException | None,
    message: str,
) -> None:
    """F6, F7, F8: 引数エラー・レポート組み立ての失敗・git の時間切れは、トレースバックでなく Error 行を出して 1 を返す。"""
    if error is not None:
        monkeypatch.setattr(harness_audit, "build_report", _raise(error))

    assert harness_audit.main(argv) == 1
    assert message in capsys.readouterr().err


def test_main_entrypoint_exits_with_audit_result(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """F9: `python -m` 起動は main の戻り値で終了し、不合格のあるプロジェクトでは 1 になる。"""
    monkeypatch.setattr(sys, "argv", ["harness_audit.py", "--scope", "repo", "--format=json", "--root", str(tmp_path)])

    assert _exit_code_as_main("claq.ci.harness_audit") == 1


@pytest.mark.parametrize(
    ("relative", "has_content", "text"),
    [
        ("dir/a.js", True, "a\n"),
        ("blank.txt", False, "   \n"),
        ("missing.txt", False, ""),
        ("dir", False, ""),
        ("binary.bin", False, ""),
    ],
    ids=["G1-content", "G2-blank", "G3-missing", "G4-directory", "G5-not-utf8"],
)
def test_file_has_content_and_safe_read(tmp_path: Path, relative: str, has_content: bool, text: str) -> None:
    """G1, G2, G3, G4, G5: 空白以外の中身があるファイルだけを「ある」とし、読めないものは空文字として読む。"""
    _write_files(tmp_path, {"dir/a.js": "a\n", "blank.txt": "   \n"})
    (tmp_path / "binary.bin").write_bytes(b"\xff\xfe\x00\x01")

    assert harness_audit.file_has_content(tmp_path, relative) is has_content
    assert harness_audit.safe_read(tmp_path, relative) == text


def test_count_files_and_extension_lookup(tmp_path: Path) -> None:
    """H1, H2, H3, H4, H5: 入れ子まで数え、None は全件、候補のどれかに一致すれば真、無いディレクトリとベンダー配下は数えない。"""
    _write_files(
        tmp_path,
        {"dir/a.js": "a\n", "dir/b.txt": "b\n", "dir/nested/c.js": "c\n", "dir/node_modules/d.js": "d\n"},
    )

    assert harness_audit.count_files(tmp_path, "dir", ".js") == 2
    assert harness_audit.count_files(tmp_path, "dir", None) == 3
    assert harness_audit.has_file_with_extension(tmp_path, "dir", [".txt", ".js"])
    assert not harness_audit.has_file_with_extension(tmp_path, "dir", [".py"])
    assert harness_audit.count_files(tmp_path, "missing", ".js") == 0
    assert not harness_audit.has_file_with_extension(tmp_path, "missing", [".js"])


def test_count_files_does_not_follow_directory_symlinks(tmp_path: Path) -> None:
    """H6: ディレクトリへのシンボリックリンクは辿らず、1 エントリとして数える。"""
    _write_files(tmp_path, {"real/a.js": "a\n", "real/b.js": "b\n"})
    (tmp_path / "dir").mkdir()
    (tmp_path / "dir" / "link").symlink_to(tmp_path / "real", target_is_directory=True)

    assert harness_audit.count_files(tmp_path, "dir", None) == 1


@pytest.mark.parametrize(
    ("files", "minimum", "expected"),
    [
        ([], 1, False),
        (["src/app.py"], 1, False),
        (["src/app.py", "src/test_app.py"], 1, True),
        (["pkg/app_test.py"], 1, True),
        ([".venv/lib/site-packages/dateutil/test_parser.py"], 1, False),
        (["pkg/test_mod0.py", "pkg/test_mod1.py"], 2, True),
        (["pkg/test_mod0.py", "pkg/test_mod1.py"], 3, False),
    ],
    ids=["I1-missing-root", "I2-plain-py", "I3-test-prefix", "I3-test-suffix", "I4-vendor", "I5-two-of-2", "I5-two-of-3"],
)
def test_has_python_tests(tmp_path: Path, files: list[str], minimum: int, expected: bool) -> None:
    """I1, I2, I3, I4, I5: `test_*.py` / `*_test.py` を依存ツリーの外で数え、`minimum` 件に届いたときだけ True を返す。

    「1 件で打ち切る」挙動が残ると、閾値 3 を要求する `consumer-eval-coverage` が 1 件で通る。
    """
    root = tmp_path / "root"
    _write_files(root, dict.fromkeys(files, "def test_x(): pass\n"))

    assert harness_audit.has_python_tests(root, minimum=minimum) is expected


def test_has_python_tests_skips_unreadable_directories(tmp_path: Path) -> None:
    """I6: 読めないディレクトリはスキップし、例外を送出しない。"""
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    blocked.chmod(0o000)
    try:
        assert harness_audit.has_python_tests(tmp_path, minimum=1) is False
    finally:
        blocked.chmod(0o700)


_FLAT = ".claude/plugins/claq/.claude-plugin/plugin.json"
_CACHE = "home/.claude/plugins/cache/claq/claq/{}/.claude-plugin/plugin.json"
_COPILOT = ".copilot/installed-plugins/claq/claq/plugin.json"


@pytest.mark.parametrize(
    ("home", "manifests", "expected"),
    [
        ("home", [_FLAT], True),
        ("", [_FLAT], True),
        ("home", [_CACHE.format(v) for v in ("0.9.9", "1.0")], True),
        ("home", [_COPILOT], True),
        ("home", [], False),
    ],
    ids=["J1-root-flat", "J2-root-flat-without-home", "J3-home-marketplace-cache", "J4-copilot-flat", "J5-none"],
)
def test_has_plugin_install(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, home: str, manifests: list[str], expected: bool
) -> None:
    """J1, J2, J3, J4, J5: root 直下の平置き（HOME が空でも）・ホームのマーケットプレイス配置・Copilot 配置を見つける。"""
    monkeypatch.setenv("HOME", str(tmp_path / home) if home else "")
    _write_files(tmp_path, dict.fromkeys(manifests, "{}"))

    assert harness_audit.has_plugin_install(tmp_path) is expected
