# デシジョンテーブル
#
# A. 関数: claq.hooks.pre_bash_commit_quality.main
# | ID | stdin の読み取り                 | evaluate の結果 | 期待値                                 | 備考                         |
# |----|----------------------------------|-----------------|----------------------------------------|------------------------------|
# | A1 | StdinUnavailableError            | -               | exit 2・読み取り不能の deny            | 判定材料が無いので fail-closed |
# | A2 | 切り捨てあり                     | -               | exit 2・切り捨ての deny                |                              |
# | A3 | 正常                             | 理由あり        | exit 2・deny JSON と stderr            |                              |
# | A4 | 正常                             | None            | exit 0・無出力                         |                              |
#
# B. 関数: claq.hooks.pre_bash_commit_quality.evaluate
# | ID | 入力                                                       | 期待値                        | 備考                                   |
# |----|------------------------------------------------------------|-------------------------------|----------------------------------------|
# | B1 | JSON object として読めない                                 | 表 C の結果                   |                                        |
# | B2 | どれかの候補が走査予算を超える                             | 走査予算の deny               | 全候補を走査する前に判定               |
# | B3 | commit を含まない                                          | None                          |                                        |
# | B4 | 複数のコンテナキーに commit が散る                         | 複数 commit の deny           | 実行順を確定できない                   |
# | B5 | commit 前の変更がどれかの方言の読みで見える                | 複合コマンドの deny           | 先頭以外のコンテナキーも走査する       |
# | B6 | commit が別の index を指しうる                             | 表 F の deny                  |                                        |
# | B7 | 上のどれにも当たらない commit                              | 表 H の結果                   |                                        |
# | B8 | commit と確定する前に例外                                  | None                          | 確定前は非ブロッキング                 |
#
# C. 関数: claq.hooks.pre_bash_commit_quality._malformed_input_reason
# | ID | 読めなかった生文字列           | 期待値                | 備考                               |
# |----|--------------------------------|-----------------------|------------------------------------|
# | C1 | 空・空白だけ                   | None                  |                                    |
# | C2 | `git commit` に一致する        | malformed の deny     | 検査の迂回を許さない               |
# | C3 | `git commit` に一致しない      | None                  | matcher は Bash 全体なので通す     |
#
# D. 関数: claq.hooks.pre_bash_commit_quality._detect_group_commits
# | ID | グループ                                                         | 期待する commit       | 備考                              |
# |----|------------------------------------------------------------------|-----------------------|-----------------------------------|
# | D1 | argv で結合候補が検出し、要素側の検出が 1 件以下                 | 結合候補 1 件         | 二重計上しない                    |
# | D2 | argv で要素側の検出が 2 件以上                                   | 要素ごと（複数）      | 別々の commit                     |
# | D3 | argv で結合候補が検出しない                                      | 要素側の検出          | `-c` の内側・文字列の配列         |
# | D4 | commit を含まない                                                | なし                  |                                   |
# | D5 | 1 候補の判定が例外（コンテナ単位・グループ内）                   | 残りの候補の検出      | 1 候補の失敗で他を捨てない        |
#
# E. 関数: claq.hooks.pre_bash_commit_quality._detect_git_commit
# | ID | commit が見える読み方 | 期待値                          | 備考                                   |
# |----|-----------------------|---------------------------------|----------------------------------------|
# | E1 | POSIX 読み            | (元の文字列, 引数)              |                                        |
# | E2 | Windows 読みだけ      | (`\` を `/` にした文字列, 引数) | ADR: 品質ゲートだけが素通りしない      |
# | E3 | どちらでも見えない    | None                            |                                        |
#
# F. 関数: claq.hooks.pre_bash_commit_quality._commit_target_risk
# | ID  | 位置                       | トークン                                                       | 期待値   | 備考                                    |
# |-----|----------------------------|----------------------------------------------------------------|----------|-----------------------------------------|
# | F1  | commit セグメントの前置    | `-C` / `--git-dir[=]` / `--work-tree[=]`                       | deny     |                                         |
# | F2  | commit セグメントの前置    | GIT_DIR / GIT_WORK_TREE / GIT_INDEX_FILE の代入（`+=` を含む） | deny     | wrapper の後ろも                        |
# | F3  | commit セグメントの前置    | `core.worktree`（大小無視）・GIT_CONFIG* の代入                | deny     | `-c` / `--config-env`                   |
# | F4  | commit セグメントの前置    | wrapper の `--chdir` / `-D`                                    | deny     |                                         |
# | F5  | commit より前のセグメント  | cd 系の名前（位置・大小を問わない）                            | deny     | 全トークン走査（`echo cd` も deny）     |
# | F6  | commit より前のセグメント  | 環境変数名（export / read / printf -v / PowerShell）・core.worktree | deny |                                         |
# | F7  | `sh -c` の 1 段            | シェル起動より前の代入・内側の cd                              | deny     |                                         |
# | F8  | どこにも無い               | 通常の commit・`-c user.name`・commit 自身の `-C`・引用文・commit 後の cd | None |                                 |
# | F9  | commit セグメントを特定できない（生文字列だけが検出） | cd なし                             | None     |                                         |
# | F10 | commit セグメントを特定できない（生文字列だけが検出） | cd あり                             | deny     |                                         |
#
# G. 関数: claq.hooks.pre_bash_commit_quality.get_staged_files / _head_exists / get_unstaged_modified_files
# | ID | git の結果                                            | 期待値                     | 備考                                   |
# |----|-------------------------------------------------------|----------------------------|----------------------------------------|
# | G1 | diff 成功（ASCII・非 ASCII・不正バイト）              | 非空行のリスト             | UTF-8・不正バイトは置換（C ロケール）  |
# | G2 | diff が非 0 終了                                      | None                       | 0 件と区別する                         |
# | G3 | git を起動できない（OSError 系）                      | None（HEAD 判定も None）   |                                        |
# | G4 | 未ステージ: diff HEAD 成功                            | リスト                     |                                        |
# | G5 | 未ステージ: diff 失敗・HEAD 不在（rev-parse 1）       | []                         | 初回コミットは正常系                   |
# | G6 | 未ステージ: diff 失敗・HEAD あり                      | None                       | fail-closed                            |
# | G7 | 未ステージ: diff 失敗・HEAD 判定も失敗                | None                       |                                        |
# | G8 | 実 git: symlink → 通常ファイルの typechange           | 両方の列挙に載る           | diff-filter に T を含む                |
#
# H. 関数: claq.hooks.pre_bash_commit_quality._evaluate_confirmed_commit（_partition_commit_all_files・_collect_worktree_issues・_finalize_result を含む）
# | ID  | 状態                                                            | 期待値                          | 備考                                     |
# |-----|-----------------------------------------------------------------|---------------------------------|------------------------------------------|
# | H1  | staged の取得が失敗                                             | staged 取得不能の deny          |                                          |
# | H2  | `-a` で作業ツリーの列挙が失敗                                   | 作業ツリー列挙不能の deny       |                                          |
# | H3  | 対象ファイルが 0 件                                             | None・「No staged files」       | `--amend --no-edit` の正常系             |
# | H4  | `-a` なし                                                       | staged を INDEX から検査        | 未ステージは列挙しない                   |
# | H5  | `-a` あり                                                       | 未ステージは作業ツリーから検査  | 重なりは作業ツリー優先                   |
# | H6  | lint・secret 双方の対象外（lock ファイル）を含む                | 対象外は検査しない              | lint 非対象でも secret は検査            |
# | H7  | `-a` の作業ツリー対象があるのに repo root を解決できない        | repo root 不能の deny           | INDEX 側は検査済み                       |
# | H8  | error が 1 件以上                                               | error 件数入りの deny           | `--amend` でも省略しない                 |
# | H9  | warning だけ（コミットメッセージの指摘を含む）                  | None・警告をログ                |                                          |
# | H10 | 問題 0 件                                                       | None                            |                                          |
# | H11 | 実時間予算を使い切る                                            | 後続の全ファイルが scan_error   | 予算は起動ごとに 1 本（INDEX・作業ツリー共有） |
# | H12 | 想定外の例外                                                    | 検査失敗の deny                 | 確定後は fail-closed                     |
# | H13 | 実 git: commit 種別が読む側（作業ツリー／INDEX）に secret       | deny                            |                                          |
# | H14 | 実 git: symlink を通常ファイルへ置き換えて secret を入れる      | deny                            |                                          |
# | H15 | 実 git: 通常ファイルを symlink（各種の先）へ置き換える          | None                            | link 先文字列を読む                      |

"""claq.hooks.pre_bash_commit_quality のテスト（main の fail-open/fail-closed 境界・commit の検出と数え方・対象 index・検査するファイルの範囲）。"""

from __future__ import annotations

import itertools
import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from unittest import mock

import pytest

from claq.hooks import commit_quality_scanner, commit_risk
from claq.hooks import pre_bash_commit_quality as pbcq
from claq.lib.stdin_io import StdinUnavailableError

from ._support import (
    _SECRET_LINE,
    _bash,
    _evaluate_in_repo,
    _git,
    _init_git_repo,
    _spy_commit_message_validation,
)

_DASH_A = "git commit -am 'feat(core): add'"
_PLAIN = "git commit -m 'feat(core): add'"
_DUMMY_ROOT = Path("/dummy/repo")
_SECRET_ISSUE = {"type": "secret", "severity": "error", "message": "hardcoded secret detected", "line": 1}
_WARNING_ISSUE = {"type": "console.log", "severity": "warning", "message": "console.log found", "line": 1}
#: 未ステージ変更の取得が呼ばれないはずの commit（`-a` なし）を表す印。
_NOT_CALLED = object()


def _evaluate(command: str) -> str | None:
    """``tool_input.command`` に ``command`` を載せた payload で ``evaluate`` を呼ぶ。"""
    return pbcq.evaluate(json.dumps({"tool_input": {"command": command}}))


def _stub_commit(
    monkeypatch: pytest.MonkeyPatch,
    command: str,
    staged: list[str] | None,
    unstaged: list[str] | None | object = _NOT_CALLED,
    repo_root: Path | None = _DUMMY_ROOT,
) -> list[str]:
    """``command`` を受け取り staged / unstaged を列挙して ``repo_root`` を解決する状態にし、ログの記録を返す。

    ``unstaged`` を省くと、未ステージ変更の取得は呼ばれた時点で失敗する（`-a` の無い commit 用）。None は列挙の失敗を表す。
    """
    logs: list[str] = []
    monkeypatch.setattr(pbcq, "log", logs.append)
    monkeypatch.setattr(pbcq, "parse_json_object", lambda raw: {"tool_input": {"command": command}})
    monkeypatch.setattr(pbcq, "get_staged_files", lambda: staged)

    def _unstaged() -> list[str] | None:
        """``unstaged`` を返す。省かれていれば呼ばれたこと自体を失敗にする。"""
        assert unstaged is not _NOT_CALLED, "should not be called"
        return unstaged

    monkeypatch.setattr(pbcq, "get_unstaged_modified_files", _unstaged)
    monkeypatch.setattr(pbcq, "resolve_repo_root", lambda: repo_root)
    return logs


def _record_scans(monkeypatch: pytest.MonkeyPatch, issues: list[dict]) -> list[tuple[str, Path | None]]:
    """``find_file_issues`` を、検査したパスと読み取り元（作業ツリーなら repo_root）を記録して ``issues`` を返す偽物に替える。"""
    seen: list[tuple[str, Path | None]] = []

    def _fake_find_file_issues(path: str, *, repo_root: Path | None = None, deadline: float) -> list[dict]:
        """検査したパスと読み取り元を記録し、``issues`` を返す。"""
        seen.append((path, repo_root))
        return issues

    monkeypatch.setattr(commit_quality_scanner, "find_file_issues", _fake_find_file_issues)
    return seen


def _run_git_stub(monkeypatch: pytest.MonkeyPatch, results: dict[tuple[str, ...], subprocess.CompletedProcess]) -> None:
    """``subprocess.run`` を、argv の先頭 3 語で ``results`` から結果を引く偽物に替える。"""
    monkeypatch.setattr(subprocess, "run", lambda argv, *args, **kwargs: results[tuple(argv[:3])])


def _completed(returncode: int, stdout: str = "") -> subprocess.CompletedProcess:
    """終了コードと標準出力だけを持つ ``CompletedProcess`` を作る。"""
    return subprocess.CompletedProcess([], returncode, stdout=stdout, stderr="")


@pytest.mark.parametrize(
    ("read", "expected_reason"),
    [
        pytest.param(
            mock.Mock(side_effect=StdinUnavailableError("pipe read failed")),
            pbcq.stdin_unreadable_message("pre:bash-commit-quality", StdinUnavailableError("pipe read failed")),
            id="A1-stdin-unavailable",
        ),
        pytest.param(lambda: ("{not-even-json", True), pbcq._TRUNCATED_INPUT_MESSAGE, id="A2-truncated"),
        pytest.param(lambda: ("not-json but has git commit in it", False), pbcq._MALFORMED_COMMIT_MESSAGE, id="A3-deny"),
        pytest.param(lambda: (json.dumps({"tool_input": {"command": "git status"}}), False), None, id="A4-non-commit"),
    ],
)
def test_main_exit_code_and_output(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    read: Callable[[], tuple[str, bool]],
    expected_reason: str | None,
) -> None:
    """A1, A2, A3, A4: deny は exit 2 と理由入りの deny JSON・stderr を出し、通すときは無出力の exit 0 を返す。"""
    monkeypatch.setattr(pbcq, "read_raw_stdin_with_truncation", read)

    rc = pbcq.main()
    captured = capsys.readouterr()

    if expected_reason is None:
        assert (rc, captured.out, captured.err) == (0, "", "")
    else:
        assert rc == 2
        assert json.loads(captured.out) == {"permissionDecision": "deny", "permissionDecisionReason": expected_reason}
        assert expected_reason in captured.err


def test_evaluate_blocks_oversized_candidate_before_scanning(monkeypatch: pytest.MonkeyPatch) -> None:
    """B2: グループ内のどれかの候補が走査予算を超えれば、commit の判定に入る前に block する。"""
    monkeypatch.setattr(pbcq, "command_exceeds_scan_budget", lambda command: command == "big")
    detect = mock.Mock()
    monkeypatch.setattr(pbcq, "_detect_group_commits", detect)

    assert pbcq.evaluate(json.dumps(_bash(["git", "big"]))) == pbcq._SCAN_BUDGET_MESSAGE
    detect.assert_not_called()


@pytest.mark.parametrize(
    ("payload", "expected_reason"),
    [
        pytest.param({"tool_input": {"command": "git status"}}, None, id="B3-non-commit"),
        pytest.param(
            {"tool_name": "Bash", "tool_input": {"command": "git commit -m ok"}, "tool_args": {"command": "git add . && git commit -m x"}},
            commit_risk.MULTIPLE_COMMITS_MESSAGE,
            id="B4-passing-commit-first-key",
        ),
        pytest.param({"tool_input": {"command": "git add . && git commit -m x"}}, commit_risk._MUTATION_BEFORE_COMMIT_MESSAGE, id="B5-single-container"),
        pytest.param(
            {"tool_name": "Bash", "tool_input": {"command": "echo safe"}, "toolArgs": {"command": "git add . && git commit -m x"}},
            commit_risk._MUTATION_BEFORE_COMMIT_MESSAGE,
            id="B5-harmless-first-key",
        ),
    ],
)
def test_evaluate_reads_every_container_key(payload: dict, expected_reason: str | None) -> None:
    """B3, B4, B5: 全コンテナキーの `git commit` を集めて判定する（先勝ちで 1 キーだけ見ると、無害なキーを先に置くだけで素通りする）。"""
    assert pbcq.evaluate(json.dumps(payload)) == expected_reason


def test_evaluate_denies_mutation_visible_only_in_the_windows_reading(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """B5: commit 前の index 変更は、commit を検出した読みだけでなくどの方言の読みでも数える。"""
    monkeypatch.chdir(_init_git_repo(tmp_path / "repo", {"README.md": "x\n"}))

    assert _evaluate("C:\\Git\\git.exe add x; git commit -m 'feat(core): add'") == commit_risk._MUTATION_BEFORE_COMMIT_MESSAGE


def test_evaluate_passes_through_on_failure_before_commit_is_confirmed(monkeypatch: pytest.MonkeyPatch) -> None:
    """B8: commit と確定する前の例外は記録して通す（確定後の fail-closed とは区別する）。"""
    logs: list[str] = []
    monkeypatch.setattr(pbcq, "log", logs.append)
    monkeypatch.setattr(pbcq, "iter_bash_command_groups", mock.Mock(side_effect=RuntimeError("walk exploded")))

    assert _evaluate("git commit -m x") is None
    assert any("walk exploded" in message for message in logs)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        pytest.param("  \n", None, id="C1-blank"),
        pytest.param("not-json but has git commit in it", pbcq._MALFORMED_COMMIT_MESSAGE, id="C2-raw-commit"),
        pytest.param("not-json at all", None, id="C3-not-a-commit"),
    ],
)
def test_malformed_input(raw: str, expected: str | None) -> None:
    """C1, C2, C3, B1: JSON として読めない入力は、生文字列に `git commit` が見えるときだけ deny する。"""
    assert pbcq.evaluate(raw) == expected


class TestArgvGroupCommitCounting:
    """argv 配列は 1 本のコマンドとして数え、要素と結合の二重計上で誤拒否しない。"""

    @staticmethod
    def _run(command: object, monkeypatch: pytest.MonkeyPatch) -> tuple[str | None, list[list[str]]]:
        """品質スキャンを stub に差し替えて ``evaluate`` を実行し、スキャンに渡った commit 引数を返す。"""
        scanned: list[list[str]] = []
        monkeypatch.setattr(pbcq, "_evaluate_confirmed_commit", scanned.append)
        return pbcq.evaluate(json.dumps(_bash(command))), scanned

    @pytest.mark.parametrize(
        ("command", "expected_reason", "expected_scanned"),
        [
            pytest.param(
                ["git", "commit", "-m", "fix: git commit handling"],
                None,
                ["git commit -m 'fix: git commit handling'"],
                id="D1-message-mentions-git-commit",
            ),
            pytest.param(
                [["git", "commit", "-m", "a"], ["git", "commit", "-m", "b"]],
                commit_risk.MULTIPLE_COMMITS_MESSAGE,
                [],
                id="D2-two-nested-argv",
            ),
            pytest.param(["git commit -m a", "git commit -m b"], commit_risk.MULTIPLE_COMMITS_MESSAGE, [], id="D2-two-flat-strings"),
            pytest.param(["bash", "-lc", "git commit -m 'bad'"], None, ["git commit -m 'bad'"], id="D3-shell-dash-c"),
            pytest.param(["git commit -m a", "echo done"], None, ["git commit -m a"], id="D3-one-flat-string"),
            pytest.param(["git", "status", "--short"], None, [], id="D4-non-commit"),
        ],
    )
    def test_argv_group_commit_count(
        self, monkeypatch: pytest.MonkeyPatch, command: list, expected_reason: str | None, expected_scanned: list[str]
    ) -> None:
        """D1, D2, D3, D4: argv 配列の commit を 1 本ずつ数え、1 本なら品質スキャンへ渡し、複数なら deny する。"""
        result, scanned = self._run(command, monkeypatch)

        assert result == expected_reason
        assert scanned == [commit_risk.parse_git_commit_command(each)[1] for each in expected_scanned]

    def test_failing_candidate_in_argv_group_does_not_drop_the_others(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """D5: グループ内 1 候補の判定失敗で、残りの候補の commit 検出を捨てない。"""
        real = pbcq._detect_git_commit

        def _flaky(command: str) -> tuple[str, list[str]] | None:
            """``boom`` だけ判定に失敗し、それ以外は本物の検出に任せる。"""
            if command == "boom":
                raise RuntimeError("tokenize exploded")
            return real(command)

        monkeypatch.setattr(pbcq, "_detect_git_commit", _flaky)

        assert self._run(["boom", "git commit -m a"], monkeypatch) == (None, [["-m", "a"]])


def test_failing_container_does_not_drop_the_other_containers(monkeypatch: pytest.MonkeyPatch) -> None:
    """D5: 1 コンテナの判定失敗で残りのコンテナを捨てない。"""
    calls: list[str] = []

    def _flaky(command: str) -> tuple[bool, list[str]]:
        """呼び出しを記録し、``boom`` だけ判定に失敗する。"""
        calls.append(command)
        if command == "boom":
            raise RuntimeError("tokenize exploded")
        return (False, [])

    monkeypatch.setattr(pbcq, "parse_git_commit_command", _flaky)

    assert pbcq.evaluate(json.dumps({"tool_input": {"command": "boom"}, "tool_args": {"command": "echo ok"}})) is None
    assert calls == ["boom", "echo ok"]


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        pytest.param("git commit -m x", ("git commit -m x", ["-m", "x"]), id="E1-posix-reading"),
        pytest.param("C:\\Git\\bin\\git.exe commit -m x", ("C:/Git/bin/git.exe commit -m x", ["-m", "x"]), id="E2-windows-reading"),
        pytest.param("git status", None, id="E3-not-a-commit"),
    ],
)
def test_detect_git_commit_reads_both_dialects(command: str, expected: tuple[str, list[str]] | None) -> None:
    """E1, E2, E3: POSIX 読みで見えなければ Windows 読みでも `git commit` を探し、検出した読み方と引数を返す。"""
    assert pbcq._detect_git_commit(command) == expected


class TestCommitAgainstAnotherIndex:
    """フックが走査する index と別の index を commit する形を deny する。

    走査はフック起動時の cwd の index に対して行う。cwd に staged が無ければ、別の index の commit は
    未検査のまま exit 0 で通る。
    """

    @pytest.fixture(autouse=True)
    def _nothing_staged_in_cwd(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """cwd の index には staged が無い状態にする（素通りの再現条件）。"""
        monkeypatch.setattr(pbcq, "get_staged_files", lambda: [])

    @pytest.mark.parametrize(
        "command",
        [
            pytest.param("git -C ../other commit -m x", id="F1-dash-c"),
            pytest.param("git --git-dir=../other/.git commit -m x", id="F1-git-dir-equals"),
            pytest.param("git --git-dir ../other/.git commit -m x", id="F1-git-dir"),
            pytest.param("git --work-tree=../other commit -am x", id="F1-work-tree-equals"),
            pytest.param("git --work-tree ../other commit -m x", id="F1-work-tree"),
            pytest.param("GIT_DIR=../other/.git git commit -m x", id="F2-git-dir"),
            pytest.param("GIT_WORK_TREE=../other git commit -am x", id="F2-git-work-tree"),
            pytest.param("GIT_INDEX_FILE=/tmp/idx git commit -m x", id="F2-git-index-file"),
            pytest.param("env GIT_INDEX_FILE=/tmp/idx git commit -m x", id="F2-after-wrapper"),
            pytest.param("GIT_INDEX_FILE+=/tmp/idx git commit -m x", id="F2-append-assignment"),
            pytest.param("git -c core.worktree=../other commit -am x", id="F3-config-option"),
            pytest.param("git -c CORE.WorkTree=../other commit -am x", id="F3-config-option-mixed-case"),
            pytest.param("git --config-env=core.worktree=WT commit -am x", id="F3-config-env"),
            pytest.param("GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.worktree GIT_CONFIG_VALUE_0=../other git commit -am x", id="F3-config-count"),
            pytest.param("GIT_CONFIG_PARAMETERS=x git commit -am x", id="F3-config-parameters"),
            pytest.param("env --chdir=../other git commit -m x", id="F4-chdir-equals"),
            pytest.param("env --chdir ../other git commit -m x", id="F4-chdir"),
            pytest.param("sudo -D ../other git commit -m x", id="F4-sudo-dash-d"),
            pytest.param("cd ../other && git commit -m x", id="F5-cd-and"),
            pytest.param("cd ../other; git commit -m x", id="F5-cd-semicolon"),
            pytest.param("pushd ../other && git commit -m x", id="F5-pushd"),
            pytest.param("(cd ../other && git commit -m x)", id="F5-subshell"),
            pytest.param("CD ../other && git commit -m x", id="F5-uppercase"),
            pytest.param("{ cd ../other; git commit -m x; }", id="F5-group"),
            pytest.param("if cd ../other; then git commit -m x; fi", id="F5-if"),
            pytest.param("builtin cd ../other; git commit -m x", id="F5-builtin"),
            pytest.param("export GIT_DIR=../other/.git; git commit -m x", id="F6-export-assignment"),
            pytest.param("read GIT_DIR <<< ../other/.git; export GIT_DIR; git commit -m x", id="F6-read-and-export-name"),
            pytest.param("printf -v GIT_INDEX_FILE /tmp/idx; git commit -m x", id="F6-printf-v"),
            pytest.param("$env:GIT_DIR='../other/.git'; git commit -m x", id="F6-powershell"),
            pytest.param("git config core.worktree ../other && git commit -am x", id="F6-git-config"),
            pytest.param("GIT_INDEX_FILE=/tmp/i bash -c 'git commit -m x'", id="F7-assignment-before-shell"),
            pytest.param("bash -c 'cd ../other && git commit -am x'", id="F7-cd-inside"),
        ],
    )
    def test_commit_against_another_index_is_denied(self, command: str) -> None:
        """F1, F2, F3, F4, F5, F6, F7, B6: 別の index / 作業ツリーを commit しうる形は、cwd に staged が無くても deny する。"""
        result = _evaluate(command)

        assert result == pbcq._COMMIT_TARGET_UNVERIFIABLE_MESSAGE
        assert "separate tool call" in result

    @pytest.mark.parametrize(
        "command",
        [
            pytest.param("git commit -m x", id="F8-plain"),
            pytest.param("git -c user.name=x commit -m x", id="F8-ordinary-config"),
            pytest.param("git commit -C HEAD --amend", id="F8-commit-reuse-message"),
            pytest.param("git commit -m 'cd into GIT_DIR=x'", id="F8-quoted-words"),
            pytest.param("git commit -m x && cd ..", id="F8-cd-after-commit"),
            pytest.param("bash -c \"git commit -m 'docs: explain core.worktree'\"", id="F8-message-inside-shell"),
        ],
    )
    def test_commit_against_cwd_index_is_scanned(self, command: str) -> None:
        """F8: cwd の index を commit する形は走査へ進む（ここでは staged 無しで通る）。"""
        assert _evaluate(command) is None


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        pytest.param("echo $'\\''; echo x-git commit", None, id="F9-without-directory-change"),
        pytest.param("cd ../other; echo $'\\''; echo x-git commit", pbcq._COMMIT_TARGET_UNVERIFIABLE_MESSAGE, id="F10-with-directory-change"),
    ],
)
def test_unparsable_commit_is_denied_only_with_directory_change(command: str, expected: str | None) -> None:
    """F9, F10: commit セグメントを特定できない（生文字列だけが commit を検出した）入力は、cd があれば deny し、無ければ走査へ進む。"""
    assert pbcq._commit_target_risk(command) == expected


@pytest.mark.parametrize(
    ("returncode", "raw", "expected"),
    [
        pytest.param(0, b"src/app.py\nsrc/tool.ts\n", ["src/app.py", "src/tool.ts"], id="G1-ascii"),
        pytest.param(0, "src/設定ファイル.py\nsrc/plain.py\n".encode(), ["src/設定ファイル.py", "src/plain.py"], id="G1-non-ascii"),
        pytest.param(0, b"src/\xff\xfe-broken.py\nsrc/plain.py\n", ["src/\ufffd\ufffd-broken.py", "src/plain.py"], id="G1-undecodable-bytes"),
        pytest.param(1, b"", None, id="G2-git-fails"),
    ],
)
def test_staged_file_names_are_decoded_as_utf8_under_c_locale(
    monkeypatch: pytest.MonkeyPatch, returncode: int, raw: bytes, expected: list[str] | None
) -> None:
    """G1, G2: US-ASCII ロケールでも `git diff` の出力を UTF-8（不正バイトは置換）で復号し、git の失敗は None にする。

    locale 依存の復号では `UnicodeDecodeError` が except を貫通してフックが落ち、commit が無検査で通る。置換した
    ファイル名の 1 件はスキャンから外れるが、残りは検査できる。
    """
    monkeypatch.setenv("LC_ALL", "C")
    monkeypatch.setenv("LANG", "C")

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess:
        """`git diff` だけを受け付け、呼び出し側が渡した encoding / errors で ``raw`` を復号して返す。"""
        assert command == ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMRT"]
        assert (kwargs["encoding"], kwargs["errors"]) == ("utf-8", "replace")
        return subprocess.CompletedProcess(command, returncode, stdout=raw.decode("utf-8", "replace"), stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    assert pbcq.get_staged_files() == expected


@pytest.mark.parametrize(
    "error",
    [PermissionError("git is not executable"), OSError("exec format error"), FileNotFoundError("missing")],
    ids=["G3-permission-error", "G3-exec-format-error", "G3-git-missing"],
)
def test_git_that_cannot_start_is_unavailable(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    """G3: git を起動できない OSError 系は、staged・HEAD 判定・未ステージのいずれも None（検査不能）にする。"""
    monkeypatch.setattr(subprocess, "run", mock.Mock(side_effect=error))

    assert (pbcq.get_staged_files(), pbcq._head_exists(), pbcq.get_unstaged_modified_files()) == (None, None, None)


@pytest.mark.parametrize(
    ("diff", "rev_parse", "expected"),
    [
        pytest.param(_completed(0, "src/a.py\nsrc/b.py\n"), None, ["src/a.py", "src/b.py"], id="G4-diff-succeeds"),
        pytest.param(_completed(128), _completed(1), [], id="G5-head-absent"),
        pytest.param(_completed(128), _completed(0, "abc123\n"), None, id="G6-head-present"),
        pytest.param(_completed(128), _completed(128), None, id="G7-head-check-fails"),
    ],
)
def test_get_unstaged_modified_files(
    monkeypatch: pytest.MonkeyPatch,
    diff: subprocess.CompletedProcess,
    rev_parse: subprocess.CompletedProcess | None,
    expected: list[str] | None,
) -> None:
    """G4, G5, G6, G7: `git diff HEAD` が成功すれば一覧を、失敗すれば HEAD の有無で空リスト（初回コミット）と None（検査不能）を分ける。"""
    _run_git_stub(monkeypatch, {("git", "diff", "HEAD"): diff, ("git", "rev-parse", "--verify"): rev_parse})

    assert pbcq.get_unstaged_modified_files() == expected


def _replace_committed_symlink_with_file(tmp_path: Path, content: str) -> Path:
    """a.py を symlink にしてコミットした後、作業ツリーで ``content`` の通常ファイルへ置き換えた repo を返す。"""
    repo = _init_git_repo(tmp_path / "repo", {"a.py": "x = 1\n", "real.txt": "hi\n", "sub/f.txt": "f\n"})
    (repo / "a.py").unlink()
    (repo / "a.py").symlink_to("real.txt")
    _git(repo, "add", "a.py")
    _git(repo, "commit", "-qm", "link")
    (repo / "a.py").unlink()
    (repo / "a.py").write_text(content, encoding="utf-8")
    return repo


def test_staged_and_unstaged_listings_include_typechange(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """G8: symlink -> 通常ファイルの typechange が staged / unstaged の両列挙に載る（`--diff-filter` に T が無いと secret スキャンを素通りする）。"""
    repo = _replace_committed_symlink_with_file(tmp_path, "y = 2\n")
    monkeypatch.chdir(repo)

    assert pbcq.get_unstaged_modified_files() == ["a.py"]
    _git(repo, "add", "a.py")
    assert pbcq.get_staged_files() == ["a.py"]


@pytest.mark.parametrize(
    ("command", "staged", "unstaged", "expected_reason", "expected_log"),
    [
        pytest.param(_PLAIN, None, _NOT_CALLED, pbcq._STAGED_FILES_UNAVAILABLE_MESSAGE, "could not determine staged files", id="H1-staged-unavailable"),
        pytest.param(_DASH_A, ["a.py"], None, pbcq._WORKTREE_FILES_UNAVAILABLE_MESSAGE, "could not enumerate worktree", id="H2-worktree-unavailable"),
        pytest.param("git   commit  --amend --no-edit", [], _NOT_CALLED, None, "No staged files found", id="H3-nothing-staged"),
    ],
)
def test_evaluate_stops_before_scanning(
    monkeypatch: pytest.MonkeyPatch,
    command: str,
    staged: list[str] | None,
    unstaged: list[str] | None | object,
    expected_reason: str | None,
    expected_log: str,
) -> None:
    """H1, H2, H3: 対象ファイルを決められなければ deny し、0 件なら検査せずに通す（連続空白の `--amend` も commit と読む）。"""
    logs = _stub_commit(monkeypatch, command, staged, unstaged)
    seen = _record_scans(monkeypatch, [])

    assert pbcq.evaluate("payload") == expected_reason
    assert seen == []
    assert any(expected_log in message for message in logs)


@pytest.mark.parametrize(
    ("command", "staged", "unstaged", "expected_seen"),
    [
        pytest.param(_PLAIN, ["src/staged.py"], _NOT_CALLED, [("src/staged.py", None)], id="H4-without-dash-a"),
        pytest.param(
            _DASH_A,
            ["src/staged.py", "src/both.py"],
            ["src/unstaged.py", "src/both.py"],
            [("src/staged.py", None), ("src/both.py", _DUMMY_ROOT), ("src/unstaged.py", _DUMMY_ROOT)],
            id="H5-dash-a",
        ),
        pytest.param(_PLAIN, [".env", "package-lock.json"], _NOT_CALLED, [(".env", None)], id="H6-scan-targets"),
    ],
)
def test_evaluate_scans_the_files_the_commit_includes(
    monkeypatch: pytest.MonkeyPatch,
    command: str,
    staged: list[str],
    unstaged: list[str] | object,
    expected_seen: list[tuple[str, Path | None]],
) -> None:
    """H4, H5, H6, H10, B7: commit が含む走査対象だけを INDEX 側・作業ツリー側の正しい読み取り元で検査し、問題 0 件なら通す。"""
    logs = _stub_commit(monkeypatch, command, staged, unstaged)
    seen = _record_scans(monkeypatch, [])
    validated = _spy_commit_message_validation(monkeypatch)

    assert pbcq.evaluate("payload") is None
    assert seen == expected_seen
    assert validated == [commit_risk.parse_git_commit_command(command)[1]]
    assert any("All checks passed" in message for message in logs)


@pytest.mark.parametrize(
    ("command", "repo_root", "issues", "expected_reason", "expected_log"),
    [
        pytest.param(_DASH_A, None, [], pbcq._REPO_ROOT_UNAVAILABLE_MESSAGE, "could not resolve repo root", id="H7-dash-a-without-repo-root"),
        pytest.param(
            "git commit --amend -m 'feat(core): add'",
            _DUMMY_ROOT,
            [_SECRET_ISSUE],
            "[Hook] BLOCKED: 1 error(s) found in staged files. Fix them before committing.",
            "Line 1: hardcoded secret detected",
            id="H8-amend-with-error",
        ),
    ],
)
def test_evaluate_denies_after_scanning_staged_files(
    monkeypatch: pytest.MonkeyPatch,
    command: str,
    repo_root: Path | None,
    issues: list[dict],
    expected_reason: str,
    expected_log: str,
) -> None:
    """H7, H8: staged 側を検査したうえで、作業ツリー側の検査不能や error の検出を理由に deny する（amend も検査を省かない）。"""
    logs = _stub_commit(monkeypatch, command, ["src/staged.py"], ["src/unstaged.py"], repo_root)
    seen = _record_scans(monkeypatch, issues)

    assert pbcq.evaluate("payload") == expected_reason
    assert seen == [("src/staged.py", None)]
    assert any(expected_log in message for message in logs)


def test_evaluate_allows_warnings_and_logs_message_issues(monkeypatch: pytest.MonkeyPatch) -> None:
    """H9: warning だけなら通し、ファイルの警告とコミットメッセージの指摘を警告として集計・ログする。"""
    logs = _stub_commit(monkeypatch, "git commit -m 'Bad subject.'", ["src/app.js"])
    _record_scans(monkeypatch, [_WARNING_ISSUE])

    assert pbcq.evaluate("payload") is None
    assert any("Commit Message Issues" in message for message in logs)
    assert any("3 issue(s) found (0 error(s), 3 warning(s), 0 info)" in message for message in logs)
    assert any("commit is allowed" in message for message in logs)


@pytest.mark.parametrize(
    ("command", "staged", "unstaged"),
    [
        # 予算がファイル単位だと 1 ファイル 9 秒 × 5 ファイルで累積 45 秒でも超過が 0 件になる。
        pytest.param(_PLAIN, [f"src/app{index}.js" for index in range(1, 6)], _NOT_CALLED, id="H11-index-files"),
        # `-a` では集計が INDEX 用と作業ツリー用の 2 回呼ばれるため、そこで deadline を作ると予算が 2 本になる。
        pytest.param(_DASH_A, ["src/staged1.js", "src/staged2.js"], ["src/unstaged.js"], id="H11-dash-a-index-and-worktree"),
    ],
)
def test_evaluate_shares_one_secret_scan_budget(
    monkeypatch: pytest.MonkeyPatch, command: str, staged: list[str], unstaged: list[str] | object
) -> None:
    """H11: 実時間予算はフック 1 回の起動で 1 本を共有し、使い切った後のファイルは全て scan_error で deny する。

    1 ファイルの時刻取得は lint / secret の 2 回。予算 10 秒は 1 件目の secret scan（累積 18 秒）で尽き、
    以降のファイルは lint scan が同じ 1 本の予算を見て即 scan_error になる。
    """
    logs = _stub_commit(monkeypatch, command, staged, unstaged)
    clock = itertools.count(0.0, 9.0)
    monkeypatch.setattr(commit_quality_scanner, "_monotonic", lambda: next(clock))
    monkeypatch.setattr(commit_quality_scanner, "get_staged_file_content", lambda path: "some text")
    monkeypatch.setattr(commit_quality_scanner, "get_worktree_file_content", lambda repo_root, path: "some text")
    _spy_commit_message_validation(monkeypatch)

    result = pbcq.evaluate("payload")

    files = staged + (unstaged if isinstance(unstaged, list) else [])
    assert result is not None
    assert [path for path in files if any(path in m and "SecretScanBudgetExceeded" in m for m in logs)] == files


def test_evaluate_blocks_when_the_confirmed_scan_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """H12: commit と確定した後の想定外の例外は、検査未完了のまま通さず deny する。"""
    _stub_commit(monkeypatch, _PLAIN, [])
    monkeypatch.setattr(pbcq, "get_staged_files", mock.Mock(side_effect=RuntimeError("index exploded")))

    assert pbcq.evaluate("payload") == pbcq._SCAN_FAILURE_MESSAGE


@pytest.mark.parametrize(
    ("command", "stage_then_clean_worktree"),
    [
        # `-a` は未ステージの作業ツリー変更を読む（INDEX を読んで検出できなかった実欠陥の回帰防止）。
        pytest.param("git commit -am 'feat(core): update'", False, id="H13-dash-a-reads-worktree"),
        # `-a` の無い commit はステージ後に作業ツリーから secret を消しても INDEX を読んで検出する。
        pytest.param("git commit -m 'feat(core): update'", True, id="H13-without-dash-a-reads-index"),
    ],
)
def test_evaluate_detects_secret_from_the_source_the_commit_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: str, stage_then_clean_worktree: bool
) -> None:
    """H13: 実 git で、commit 種別が読む側（作業ツリーか INDEX か）に入れた secret を検出して止める。"""
    repo = _init_git_repo(tmp_path / "repo", {"app.py": "value = 'clean'\n"})
    (repo / "app.py").write_text("value = 'clean'\n" + _SECRET_LINE, encoding="utf-8")
    if stage_then_clean_worktree:
        _git(repo, "add", "app.py")
        (repo / "app.py").write_text("value = 'clean'\n", encoding="utf-8")

    assert _evaluate_in_repo(command, repo, monkeypatch) is not None


@pytest.mark.parametrize("command", ["git commit -m x", "git commit -a -m x"], ids=["H14-index", "H14-dash-a"])
def test_secret_hidden_behind_symlink_to_file_typechange_is_blocked(command: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """H14: symlink を通常ファイルへ置き換えて secret を入れる commit は止める。"""
    repo = _replace_committed_symlink_with_file(tmp_path, _SECRET_LINE)
    _git(repo, "add", "a.py")

    assert _evaluate_in_repo(command, repo, monkeypatch) is not None


@pytest.mark.parametrize("command", ["git commit -m x", "git commit -a -m x"], ids=["index", "dash-a"])
@pytest.mark.parametrize("kind", ["file", "dir", "broken", "outside"], ids=lambda kind: f"H15-{kind}")
def test_regular_file_to_symlink_typechange_is_not_blocked(kind: str, command: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """H15: 通常ファイルを symlink（ファイル・ディレクトリ・壊れた先・repo 外）へ置き換えた正当な commit は通す（link 先文字列を読む）。"""
    repo = _init_git_repo(tmp_path / "repo", {"a.py": "x = 1\n", "real.txt": "hi\n", "sub/f.txt": "f\n"})
    targets = {"file": "real.txt", "dir": "sub", "broken": "nowhere", "outside": str(tmp_path / "outside.txt")}
    (repo / "a.py").unlink()
    (repo / "a.py").symlink_to(targets[kind])
    _git(repo, "add", "a.py")

    assert _evaluate_in_repo(command, repo, monkeypatch) is None
