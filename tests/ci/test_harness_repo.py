# デシジョンテーブル
#
# A. 関数: claq_dev.harness_repo.build_report / main
# | ID | 入力                                | 期待値                                                 | 備考 |
# |----|-------------------------------------|--------------------------------------------------------|------|
# | A1 | 最小構造だけの root（scope=repo）    | repo モードで 5/58 点・22 件、top_actions 先頭は hooks |      |
# | A2 | main --format json・不合格あり      | repo モードの JSON を出して 1                          |      |
# | A3 | `python -m` 起動                    | main の戻り値で終了                                    |      |
#
# B. 関数: claq_dev.harness_repo_checks._hook_command_argv
# | ID | command                                  | 期待値                 | 備考                         |
# |----|------------------------------------------|------------------------|------------------------------|
# | B1 | shlex で分割できない                     | None                   |                              |
# | B2 | wrapper だけで引数なし                   | None                   | トークン 2 未満              |
# | B3 | 先頭が wrapper でない（python3・別名）    | None                   | 裸の python3 は受けない      |
# | B4 | wrapper（裸・パス付き・Windows .cmd）+ 引数 | 引数列               |                              |
# | B5 | wrapper --bg + 引数                      | --bg を除いた引数列    | detach フラグは実体でない    |
#
# C. 関数: claq_dev.harness_repo_checks._event_has_matching_command（_iter_hook_commands）
# | ID | event_hooks                                     | 期待値 | 備考         |
# |----|-------------------------------------------------|--------|--------------|
# | C1 | 配列でない / 空配列                             | False  |              |
# | C2 | matcher・hooks・hook・command の型が崩れている  | False  | 飛ばして続行 |
# | C3 | wrapper 起動でない / 引数がパターンに一致しない | False  |              |
# | C4 | 起動引数がパターンに前方一致                    | True   |              |
#
# D. 関数: claq_dev.harness_repo_checks.always_on_description_chars
# | ID | surface                                      | 期待値                 | 備考                    |
# |----|----------------------------------------------|------------------------|-------------------------|
# | D1 | frontmatter が無い                           | 0                      |                         |
# | D2 | description が無い・文字列でない             | 0                      |                         |
# | D3 | description が文字列                         | 値の文字数             | 行ではなく値を数える    |
# | D4 | disable-model-invocation: true               | 0                      | 毎セッションのコストなし |
# | D5 | skills / commands / agents にまたがる        | 合計                   |                         |
#
# E. 関数: claq_dev.harness_repo_checks.get_repo_checks（存在で判定するチェック）
# | ID | 置いたファイル           | 期待値                       | 備考                         |
# |----|--------------------------|------------------------------|------------------------------|
# | E1 | 何も無い                 | 存在系チェックはすべて不合格 |                              |
# | E2 | チェックの根拠ファイル   | そのチェックが合格           | 品質系は開発リポジトリ直下を見る |
#
# F. 関数: claq_dev.harness_repo_checks._hook_modules_resolve（tool-hooks-manifest-consistent）
# | ID | hooks.json の claq.hooks 参照 | 期待値 | 備考                 |
# |----|-------------------------------|--------|----------------------|
# | F1 | 参照なし                      | False  | 個数 0 を合格にしない |
# | F2 | 参照先がすべて実在            | True   |                      |
# | F3 | 参照先の 1 つが無い           | False  |                      |
#
# G. 関数: claq_dev.harness_repo_checks._manifest_surfaces_resolve（tool-manifest-surface-consistent）
# | ID | plugin.json                              | 期待値 | 備考               |
# |----|------------------------------------------|--------|--------------------|
# | G1 | 無い・object でない                      | False  |                    |
# | G2 | surface の宣言が無い（文字列以外だけ）   | False  |                    |
# | G3 | 宣言したディレクトリがすべて実在         | True   | 文字列以外は無視   |
# | G4 | 宣言したディレクトリの 1 つが無い        | False  |                    |
#
# H. 関数: claq_dev.harness_repo_checks.has_oversized_surface（cost-no-oversized-surface）
# | ID | 定義ファイルの長さ        | 期待値     | 備考 |
# |----|---------------------------|------------|------|
# | H1 | すべて上限以内            | 合格       |      |
# | H2 | 1 件が上限（20000 文字）超 | 不合格     |      |

"""開発用の repo モード監査（``claq_dev.harness_repo`` / ``claq_dev.harness_repo_checks``）のテスト。

採点述語ごとの合否の対（予算・カバレッジゲート・実行前ガード・メモリのライフサイクル）は
`test_harness_audit_score_pairs.py`（軸ファイル）が持つ。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from claq_dev import harness_repo
from claq_dev.harness_repo_checks import (
    _event_has_matching_command,
    _hook_command_argv,
    always_on_description_chars,
    get_repo_checks,
)

from ._support import _exit_code_as_main, _write_files, _write_repo_markers
from ._support import _isolate_home as _isolate_home


def _plugin_root(tmp_path: Path) -> Path:
    """開発リポジトリ直下を ``tmp_path`` とするプラグインディレクトリを返す。"""
    return tmp_path / "plugins" / "claq"


def _check_pass(root: Path, check_id: str) -> bool:
    """repo モードのチェック 1 件の合否を返す。"""
    return next(check for check in get_repo_checks(root) if check["id"] == check_id)["pass"]


def test_build_report_scores_repo_markers(tmp_path: Path) -> None:
    """A1: プラグイン提供元の最小構造だけの root を repo モードで採点する。

    surface が 1 つも無い fixture では予算系 2 件（context-always-on-budget /
    cost-no-oversized-surface）が自明に通る。surface の欠落は tool-agent-count / tool-skill-count が見る。
    """
    root = _plugin_root(tmp_path)
    _write_repo_markers(root)
    (root / "commands").mkdir()

    report = harness_repo.build_report("repo", root)

    assert report["target_mode"] == "repo"
    assert (report["overall_score"], report["max_score"], len(report["checks"])) == (5, 58, 22)
    assert report["categories"]["Tool Coverage"]["max_points"] == 10
    assert report["top_actions"][0]["path"] == "hooks/hooks.json"


def test_main_prints_repo_report_as_json(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    """A2: ``--format json`` は repo モードのレポートを出し、不合格があれば 1 を返す。"""
    root = _plugin_root(tmp_path)
    _write_repo_markers(root)

    assert harness_repo.main(["--format", "json", "--root", str(root)]) == 1
    assert json.loads(capsys.readouterr().out)["target_mode"] == "repo"


def test_main_entrypoint_exits_with_audit_result(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A3: `python -m` 起動は main の戻り値で終了し、不合格のある repo では 1 になる。"""
    root = _plugin_root(tmp_path)
    _write_repo_markers(root)
    monkeypatch.setattr(sys, "argv", ["harness_repo.py", "--scope", "repo", "--format=json", "--root", str(root)])

    assert _exit_code_as_main("claq_dev.harness_repo") == 1


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ('"unterminated', None),
        ("claq-hook", None),
        ("python3 launcher.py a b", None),
        ("other-hook a b", None),
        ("claq-hook a b", ("a", "b")),
        ('"${ROOT}/runtime/claq-hook" a b', ("a", "b")),
        # Windows 側は cmd.exe が PATHEXT で解決する .cmd を直接書いた形式も受ける
        (r'"C:\\plug\\runtime\\claq-hook.cmd" a b', ("a", "b")),
        ("claq-hook --bg a b", ("a", "b")),
    ],
    ids=[
        "B1-bad-quote", "B2-no-args", "B3-python-launcher", "B3-other-wrapper",
        "B4-bare-wrapper", "B4-wrapper-path", "B4-windows-cmd", "B5-bg",
    ],
)
def test_hook_command_argv(command: str, expected: tuple[str, ...] | None) -> None:
    """B1, B2, B3, B4, B5: wrapper 起動のコマンドだけから起動後の引数列（--bg 除去済み）を取り出し、それ以外は None。"""
    assert _hook_command_argv(command) == expected


@pytest.mark.parametrize(
    ("event_hooks", "expected"),
    [
        ("not-a-list", False),
        ([], False),
        (["not-a-dict"], False),
        ([{"hooks": "not-a-list"}], False),
        ([{"hooks": ["not-a-dict"]}], False),
        ([{"hooks": [{"command": 123}]}], False),
        ([{"hooks": [{"command": "claq-hook"}]}], False),
        ([{"hooks": [{"command": "claq-hook claq.mem.cli other:action"}]}], False),
        ([{"hooks": ["not-a-dict", {"command": "claq-hook claq.mem.cli session:mem:setup"}]}], True),
    ],
    ids=[
        "C1-event-not-list", "C1-empty", "C2-matcher-not-dict", "C2-hooks-not-list", "C2-hook-not-dict",
        "C2-command-not-str", "C3-no-args", "C3-other-action", "C4-match-after-skipped",
    ],
)
def test_event_has_matching_command(event_hooks: object, expected: bool) -> None:
    """C1, C2, C3, C4: 型の崩れたエントリは飛ばし、起動引数がパターンに前方一致したときだけ True を返す。"""
    assert _event_has_matching_command(event_hooks, (("claq.mem.cli", "session:mem:setup"),)) is expected


@pytest.mark.parametrize(
    ("skill_md", "expected"),
    [
        ("# no frontmatter here\njust body\n", 0),
        ("---\nname: nokey\n---\n\n本文\n", 0),
        ("---\nname: a\ndescription: [x, y]\n---\n", 0),
        ("---\nname: a\ndescription: あいうえお\n---\n", 5),
        ("---\nname: a\ndescription: あいうえお\ndisable-model-invocation: true\n---\n", 0),
    ],
    ids=["D1-no-frontmatter", "D2-no-description", "D2-description-not-str", "D3-counted", "D4-slash-only"],
)
def test_always_on_description_chars(tmp_path: Path, skill_md: str, expected: int) -> None:
    """D1, D2, D3, D4: description の値を文字数で数え、無い・文字列でない・`disable-model-invocation: true` は数えない。"""
    _write_files(tmp_path, {"skills/a/SKILL.md": skill_md})

    assert always_on_description_chars(tmp_path) == expected


def test_always_on_description_chars_sums_every_surface(tmp_path: Path) -> None:
    """D5: skills / commands / agents の description を合計する。"""
    _write_files(
        tmp_path,
        {
            "skills/a/SKILL.md": "---\ndescription: ab\n---\n",
            "commands/c.md": "---\ndescription: cde\n---\n",
            "agents/g.md": "---\ndescription: f\n---\n",
        },
    )

    assert always_on_description_chars(tmp_path) == 6


#: 存在で判定する repo チェックと、合格させる根拠ファイル（plugins/claq 相対。`../../` は開発リポジトリ直下）。
_EXISTENCE_EVIDENCE: dict[str, dict[str, str]] = {
    "tool-hooks-config": {"hooks/hooks.json": "{}"},
    "tool-agent-count": {f"agents/a{index}.md": "x\n" for index in range(5)},
    "tool-skill-count": {"skills/s/SKILL.md": "x\n"},
    "context-model-route": {"commands/plan.md": "x\n"},
    "quality-test-runner": {"../../pyproject.toml": "[tool.pytest.ini_options]\ntestpaths = ['tests']\n"},
    "quality-ci-validations": {"../../tests/ci/test_validators.py": "validate_commands validate_agents\n"},
    "quality-hook-tests": {"../../tests/hooks/test_hook_edge_cases.py": "x\n"},
    "memory-session-hooks": {"src/claq/mem/cli.py": "x\n"},
    "memory-learning-skill": {"skills/learn/SKILL.md": "x\n"},
    "eval-skill": {"commands/harness.md": "x\n"},
    "eval-commands": {"commands/review.md": "x\n", "commands/plan.md": "x\n"},
    "security-review-skill": {"skills/secure/SKILL.md": "x\n"},
    "security-agent": {"agents/security-auditor.md": "x\n"},
    "security-scan-command": {"commands/review.md": "x\n"},
    "cost-model-route-command": {"commands/plan.md": "x\n"},
}


def test_existence_checks_fail_on_empty_root(tmp_path: Path) -> None:
    """E1: 何も無い root では、存在で判定する repo チェックがすべて不合格になる。"""
    root = _plugin_root(tmp_path)
    root.mkdir(parents=True)

    passing = {check["id"] for check in get_repo_checks(root) if check["pass"]}

    assert passing.isdisjoint(_EXISTENCE_EVIDENCE)


@pytest.mark.parametrize(
    ("check_id", "files"),
    list(_EXISTENCE_EVIDENCE.items()),
    ids=[f"E2-{check_id}" for check_id in _EXISTENCE_EVIDENCE],
)
def test_existence_check_passes_on_its_evidence(tmp_path: Path, check_id: str, files: dict[str, str]) -> None:
    """E2: 存在で判定する各 repo チェックは、自分の根拠ファイルを置くと合格する。"""
    root = _plugin_root(tmp_path)
    root.mkdir(parents=True)
    _write_files(root, files)

    assert _check_pass(root, check_id) is True


@pytest.mark.parametrize(
    ("hooks_json", "modules", "expected"),
    [
        ('{"hooks": {}}', [], False),
        ('{"command": "claq-hook claq.hooks.a claq.hooks.b"}', ["a", "b"], True),
        ('{"command": "claq-hook claq.hooks.a claq.hooks.b"}', ["a"], False),
    ],
    ids=["F1-no-reference", "F2-all-exist", "F3-one-missing"],
)
def test_hook_modules_must_resolve(tmp_path: Path, hooks_json: str, modules: list[str], expected: bool) -> None:
    """F1, F2, F3: hooks.json が参照する claq.hooks モジュールが 1 つ以上あり、すべて実在するときだけ合格する。"""
    root = _plugin_root(tmp_path)
    _write_files(root, {"hooks/hooks.json": hooks_json, **{f"src/claq/hooks/{name}.py": "x\n" for name in modules}})

    assert _check_pass(root, "tool-hooks-manifest-consistent") is expected


@pytest.mark.parametrize(
    ("manifest", "dirs", "expected"),
    [
        (None, [], False),
        ("[1]", [], False),
        (json.dumps({"skills": [1], "commands": None}), [], False),
        (json.dumps({"skills": ["./skills/", 1], "agents": ["./agents/"]}), ["skills", "agents"], True),
        (json.dumps({"skills": ["./skills/"], "agents": ["./agents/"]}), ["skills"], False),
    ],
    ids=["G1-missing", "G1-not-object", "G2-nothing-declared", "G3-all-exist", "G4-one-missing"],
)
def test_manifest_surfaces_must_resolve(tmp_path: Path, manifest: str | None, dirs: list[str], expected: bool) -> None:
    """G1, G2, G3, G4: plugin.json が文字列で宣言した surface ディレクトリが 1 つ以上あり、すべて実在するときだけ合格する。"""
    root = _plugin_root(tmp_path)
    root.mkdir(parents=True)
    if manifest is not None:
        _write_files(root, {".claude-plugin/plugin.json": manifest})
    for name in dirs:
        (root / name).mkdir()

    assert _check_pass(root, "tool-manifest-surface-consistent") is expected


@pytest.mark.parametrize(("length", "expected"), [(20000, True), (20001, False)], ids=["H1-at-limit", "H2-over-limit"])
def test_oversized_surface_fails_cost_check(tmp_path: Path, length: int, expected: bool) -> None:
    """H1, H2: 定義ファイルが 1 件でも 20000 文字を超えると cost-no-oversized-surface が不合格になる。"""
    root = _plugin_root(tmp_path)
    _write_files(root, {"commands/small.md": "x", "commands/big.md": "x" * length})

    assert _check_pass(root, "cost-no-oversized-surface") is expected
