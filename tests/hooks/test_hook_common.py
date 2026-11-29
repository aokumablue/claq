# デシジョンテーブル
#
# A. 関数: claq.hooks.hook_common.scan_memo / memoized_in_scan
# | ID | with の状態              | 呼び出し                         | 期待値                               | 備考                                   |
# |----|--------------------------|----------------------------------|--------------------------------------|----------------------------------------|
# | A1 | with の外・with を出た後 | 同じ引数を 2 回                  | 毎回計算する                         | _scan_memo is None の分岐              |
# | A2 | with の中                | 同じ引数を 2 回・kwargs 違い     | 引数（kwargs を含む）ごとに 1 回だけ | 1 回の判定の中だけ使い回す             |
# | A3 | with の中                | 関数が例外を送る                 | 置き場に残さず毎回呼び直す           |                                        |
# | A4 | with の本体が例外で抜ける | -                               | 置き場を捨てる（None に戻る）        | finally で次の判定へ持ち越さない       |
#
# B. 関数: claq.hooks.hook_common.resolve_repo_root
# | ID | git rev-parse の結果                 | 期待値          | 備考                                 |
# |----|--------------------------------------|-----------------|--------------------------------------|
# | B1 | returncode != 0                      | None            |                                      |
# | B2 | returncode 0・出力が空               | None            |                                      |
# | B3 | TimeoutExpired / 実行ファイル無し・実行不可 | None     | SUBPROCESS_FAILURES は非ブロッキング |
# | B4 | returncode 0・パスを出力             | Path（2 回目も git を起動しない） | lru_cache                 |
#
# C. 関数: claq.hooks.hook_common.normalize_protected_name
# | ID | 入力                                   | 期待値                         | 備考                                         |
# |----|----------------------------------------|--------------------------------|----------------------------------------------|
# | C1 | 大小の混じった basename                | casefold した basename         | APFS / NTFS は大小を区別しない               |
# | C2 | / または \ 区切りのパス                | 末尾要素だけ                   | basename_any_separator                       |
# | C3 | .exe・末尾ドット・代替データストリーム | そのまま（落とさない）         | 保護対象は設定ファイル。回避形は畳まない     |
#
# D. 関数: claq.hooks.shell_tokens.normalize_executable_name
# | ID | 入力                     | 期待値                 | 備考                         |
# |----|--------------------------|------------------------|------------------------------|
# | D1 | 大小の混じった名前       | casefold した名前      |                              |
# | D2 | 末尾 .exe（大小問わず）  | .exe を除いた名前      |                              |
# | D3 | / または \ 区切りのパス  | 末尾要素だけ           | クォート付き Windows パス    |
# | D4 | 空文字列・cmdlet 名      | そのまま casefold      |                              |
#
# E. 関数: claq.hooks.hook_common.is_git_executable_token
# | ID | 入力                                   | 期待値 | 備考                               |
# |----|----------------------------------------|--------|------------------------------------|
# | E1 | 正規化すると git になるトークン        | True   | 表記ゆれは D 表の正規化に委ねる    |
# | E2 | git 以外（gitk・代入・.git・git/ 等）  | False  |                                    |
#
# F. 関数: claq.hooks.hook_common.write_command_name
# | ID | 入力                                 | 期待値                 | 備考                                   |
# |----|--------------------------------------|------------------------|----------------------------------------|
# | F1 | PowerShell / cmd の書込みコマンド名  | 対応する POSIX 名      | WINDOWS_WRITE_COMMAND_ALIASES に当たる |
# | F2 | 表に無い名前                         | 正規化した名前のまま   |                                        |
#
# G. 関数: claq.hooks.hook_common.short_option_flags
# | ID | トークン                           | 期待値                           | 備考                        |
# |----|------------------------------------|----------------------------------|-----------------------------|
# | G1 | 値を必ず取る文字を含む（-am / -mAdd） | その文字までをフラグとする    | GIT_VALUE_SHORT_OPTIONS     |
# | G2 | 値が省略可能な文字を含む（-uno）   | その文字までをフラグとする       | GIT_OPTIONAL_VALUE_SHORT_OPTIONS |
# | G3 | 値を取る文字を含まない（-v / -an） | - を除いた全体                   |                             |
#
# H. 関数: claq.hooks.hook_common.is_inplace_edit_flag
# | ID | トークン                                   | 期待値 | 備考                               |
# |----|--------------------------------------------|--------|------------------------------------|
# | H1 | - で始まらない・単独の -                   | False  |                                    |
# | H2 | 長形式で名前部分が in-place                | True   | --in-place=.bak も名前部分で見る   |
# | H3 | 長形式で名前部分が in-place 以外           | False  | 短縮形（--in-pl）は回避形で対象外  |
# | H4 | 短形式で i を含む                          | True   | 結合位置を問わない                 |
# | H5 | 短形式で i を含まない                      | False  |                                    |
#
# I. 関数: claq.hooks.hook_common._expand_leading_tilde
# | ID | 入力                     | 期待値                 | 備考                           |
# |----|--------------------------|------------------------|--------------------------------|
# | I1 | ~ だけ                   | ホーム                 |                                |
# | I2 | ~/ で始まる              | ホーム配下             |                                |
# | I3 | ~ で始まらない・~user    | そのまま               | ~user は標準ライブラリに API 無し |
#
# J. 関数: claq.hooks.hook_common.resolve_effective_target
# | ID | 入力                                 | 期待値                 | 備考                                     |
# |----|--------------------------------------|------------------------|------------------------------------------|
# | J1 | 相対パス（存在しないものを含む）     | cwd 基準の絶対パス     | strict=False                             |
# | J2 | symlink                              | 実体のパス             | basename だけだと symlink 経由が抜ける   |
# | J3 | 先頭が ~/                            | ホーム基準のパス       |                                          |
# | J4 | 単独サロゲート（ValueError）         | None                   | 貫通すると保護フックが exit 1 で落ちる   |
# | J5 | resolve が OSError / RuntimeError    | None                   | 壊れた・循環した symlink                 |
#
# K. 関数: claq.hooks.hook_common.match_path_segments（match_folded_path_window を含む）
# | ID | パス                                 | 候補                  | 期待値                       | 備考                                |
# |----|--------------------------------------|-----------------------|------------------------------|-------------------------------------|
# | K1 | 連続した要素が大小違いで一致         | (".git", "hooks")     | 畳む前の候補の綴り           | .GIT/HOOKS は同じ場所を指す         |
# | K2 | 候補の * の位置に任意の 1 要素       | (".git", "worktrees", "*", "config") | 候補の綴り（* のまま） |                                 |
# | K3 | 要素が飛び飛び・候補より短い         | (".git", "hooks")     | None                         |                                     |
# | K4 | 実体へ解決できない                   | (".git", "hooks")     | 生パスの要素で判定する       | resolve_effective_target が None    |
#
# L. 関数: claq.hooks.hook_common.effective_basename
# | ID | 解決結果                 | 期待値                     | 備考                               |
# |----|--------------------------|----------------------------|------------------------------------|
# | L1 | 実体へ解決できた         | 実体の basename            | symlink 経由の書込みを実体で判定   |
# | L2 | 解決できない（None）     | 生パスの basename          | deny に倒すと正当な編集を巻き込む  |
#
# M. 関数: claq.hooks.hook_common.emit_block_output（_flush_or_discard を含む）
# | ID | stdout                 | stderr                 | 期待値                                            | 備考                                         |
# |----|------------------------|------------------------|---------------------------------------------------|----------------------------------------------|
# | M1 | flush できる           | flush できる           | deny JSON と理由を書き、fd は付け替えず 2 を返す  |                                              |
# | M2 | 読み手が居ない         | flush できる           | stdout の fd を devnull へ付け替え、2 を返す      | ADR: 終了時 flush の 120 で deny が反転する  |
# | M3 | flush できる           | 読み手が居ない         | stderr の fd を devnull へ付け替え、2 を返す      |                                              |
# | M4 | 読み手が居ず fileno 無し | flush できる         | 付け替えずに 2 を返す                             | 付け替えの失敗も握る                         |
# | M5 | None（fd が閉じて起動）| None                   | 例外なく 2 を返す                                 | 書込みの失敗も握る                           |

"""hook_common のメモ化・リポジトリルート解決・保護対象名と実行名の正規化・パス照合・deny 出力のテスト。"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest import mock

import pytest

from claq.hooks import hook_common, shell_tokens


def test_memoized_in_scan_reuses_results_only_inside_scan_memo() -> None:
    """A1, A2: with の中では引数ごとに 1 回だけ計算し、with の外と with を出た後は毎回計算する。"""
    calls: list[tuple[object, ...]] = []

    @hook_common.memoized_in_scan
    def probe(value: str, *, flag: bool = False) -> str:
        """呼ばれた引数を記録して返す。"""
        calls.append((value, flag))
        return f"{value}:{flag}"

    assert [probe("a"), probe("a")] == ["a:False", "a:False"]
    assert len(calls) == 2

    with hook_common.scan_memo():
        assert [probe("a"), probe("a"), probe("a", flag=True), probe("b")] == ["a:False", "a:False", "a:True", "b:False"]
    assert calls[2:] == [("a", False), ("a", True), ("b", False)]

    probe("a")
    assert len(calls) == 6


def test_memoized_in_scan_does_not_reuse_exceptions() -> None:
    """A3: 例外は置き場に残さず、次の呼び出しでも計算し直して同じ例外を送る。"""
    calls: list[str] = []

    @hook_common.memoized_in_scan
    def failing(value: str) -> str:
        """呼ばれた引数を記録して例外を送る。"""
        calls.append(value)
        raise OSError(value)

    with hook_common.scan_memo():
        for _ in range(2):
            with pytest.raises(OSError, match="x"):
                failing("x")
    assert calls == ["x", "x"]


def test_scan_memo_discards_results_when_body_raises() -> None:
    """A4: with の本体が例外で抜けても置き場を捨てる（次の判定へ持ち越さない）。"""
    with pytest.raises(RuntimeError), hook_common.scan_memo():
        raise RuntimeError("boom")
    assert hook_common._scan_memo is None


@pytest.mark.parametrize(
    ("outcome", "expected"),
    [
        pytest.param(subprocess.CompletedProcess([], 128, stdout=b"", stderr=b"fatal"), None, id="B1-git-fails"),
        pytest.param(subprocess.CompletedProcess([], 0, stdout=b"", stderr=b""), None, id="B2-empty-output"),
        pytest.param(subprocess.TimeoutExpired(cmd="git", timeout=5), None, id="B3-timeout"),
        pytest.param(FileNotFoundError("no git"), None, id="B3-git-missing"),
        pytest.param(PermissionError("not executable"), None, id="B3-git-not-executable"),
        pytest.param(subprocess.CompletedProcess([], 0, stdout=b"/repo/root\n", stderr=b""), Path("/repo/root"), id="B4-success"),
    ],
)
def test_resolve_repo_root(monkeypatch: pytest.MonkeyPatch, outcome: object, expected: Path | None) -> None:
    """B1, B2, B3, B4: git rev-parse の結果ごとの解決値を返し、同一プロセス内では git を 1 回しか起動しない（lru_cache）。"""
    fake_run = mock.Mock(side_effect=[outcome])
    monkeypatch.setattr(hook_common.subprocess, "run", fake_run)
    hook_common.resolve_repo_root.cache_clear()
    try:
        assert [hook_common.resolve_repo_root(), hook_common.resolve_repo_root()] == [expected, expected]
    finally:
        hook_common.resolve_repo_root.cache_clear()
    assert fake_run.call_count == 1


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        pytest.param("Ruff.toml", "ruff.toml", id="C1-capitalized"),
        pytest.param("RUFF.TOML", "ruff.toml", id="C1-upper"),
        pytest.param(".GIT", ".git", id="C1-dot-upper"),
        pytest.param("sub/dir/PyProject.toml", "pyproject.toml", id="C2-slash"),
        pytest.param(r"sub\dir\Package.json", "package.json", id="C2-backslash"),
        pytest.param("ruff.toml.exe", "ruff.toml.exe", id="C3-exe-kept"),
        pytest.param("ruff.toml.", "ruff.toml.", id="C3-trailing-dot-kept"),
        pytest.param("ruff.toml:x", "ruff.toml:x", id="C3-ads-kept"),
    ],
)
def test_normalize_protected_name(path: str, expected: str) -> None:
    """C1, C2, C3: basename を大小無視へ畳み、`.exe` や Win32 の名前正規化を突く綴りは落とさない。"""
    assert hook_common.normalize_protected_name(path) == expected


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        pytest.param("CP", "cp", id="D1-upper"),
        pytest.param("Rm", "rm", id="D1-mixed"),
        pytest.param("cp.exe", "cp", id="D2-exe"),
        pytest.param("RM.EXE", "rm", id="D2-upper-exe"),
        pytest.param("/usr/bin/rm", "rm", id="D3-posix-path"),
        pytest.param(r"C:\bin\rm.exe", "rm", id="D3-windows-path"),
        pytest.param("Remove-Item", "remove-item", id="D4-cmdlet"),
        pytest.param("", "", id="D4-empty"),
    ],
)
def test_normalize_executable_name(token: str, expected: str) -> None:
    """D1, D2, D3, D4: 実行トークンを basename・大小無視・`.exe` 除去へ畳む（兄弟フックの実行名照合が同じ規則からずれない）。"""
    assert shell_tokens.normalize_executable_name(token) == expected


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        pytest.param("git", True, id="E1-bare"),
        pytest.param("/usr/bin/git", True, id="E1-path"),
        pytest.param(r"C:\Program Files\Git\bin\GIT.EXE", True, id="E1-windows-exe"),
        pytest.param("gitk", False, id="E2-gitk"),
        pytest.param("GIT_DIR=.git", False, id="E2-assignment"),
        pytest.param(".git", False, id="E2-dot-git"),
        pytest.param("git/", False, id="E2-trailing-slash"),
        pytest.param("git commit --no-verify", False, id="E2-whole-command"),
    ],
)
def test_is_git_executable_token(token: str, expected: bool) -> None:
    """E1, E2: 正規化した名前が git のトークンだけを git 起動とみなす。"""
    assert hook_common.is_git_executable_token(token) is expected


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        pytest.param("Copy-Item", "cp", id="F1-cmdlet"),
        pytest.param("DEL.exe", "rm", id="F1-cmd-builtin"),
        pytest.param("ni", "tee", id="F1-alias"),
        pytest.param("/bin/CP", "cp", id="F2-posix"),
        pytest.param("git", "git", id="F2-unrelated"),
    ],
)
def test_write_command_name(token: str, expected: str) -> None:
    """F1, F2: PowerShell / cmd の書込みコマンドは POSIX 名へ写し、それ以外は正規化した名前のまま返す。"""
    assert hook_common.write_command_name(token) == expected


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        pytest.param("-am", "am", id="G1-cluster-ends-with-value"),
        pytest.param("-mAdd", "m", id="G1-joined-value"),
        pytest.param("-Cmain", "C", id="G1-global-dir"),
        pytest.param("-uno", "u", id="G2-optional-value"),
        pytest.param("-v", "v", id="G3-single"),
        pytest.param("-an", "an", id="G3-cluster"),
    ],
)
def test_short_option_flags(token: str, expected: str) -> None:
    """G1, G2, G3: 値を取る短形式が現れたらその文字まで、現れなければ全体をフラグとして返す。"""
    assert hook_common.short_option_flags(token) == expected


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        pytest.param("", False, id="H1-empty"),
        pytest.param("s/a/b/", False, id="H1-expression"),
        pytest.param("ruff.toml", False, id="H1-file"),
        pytest.param("-", False, id="H1-single-dash"),
        pytest.param("--in-place", True, id="H2-long"),
        pytest.param("--in-place=.bak", True, id="H2-long-with-suffix"),
        pytest.param("--in-pl", False, id="H3-abbreviated"),
        pytest.param("--i", False, id="H3-short-name"),
        pytest.param("--expression", False, id="H3-other-long"),
        pytest.param("--include", False, id="H3-other-long-with-i"),
        pytest.param("--", False, id="H3-separator"),
        pytest.param("--=x", False, id="H3-empty-name"),
        pytest.param("-i", True, id="H4-bare"),
        pytest.param("-i.bak", True, id="H4-suffix"),
        pytest.param("-0pi", True, id="H4-cluster-end"),
        pytest.param("-ni", True, id="H4-cluster"),
        pytest.param("-n", False, id="H5-other"),
        pytest.param("-E", False, id="H5-upper"),
    ],
)
def test_is_inplace_edit_flag(token: str, expected: bool) -> None:
    """H1, H2, H3, H4, H5: in-place 編集フラグを短形式と長形式で判定する（兄弟フックで語彙が割れると `sed --in-place … && git commit -am x` が不発）。"""
    assert hook_common.is_inplace_edit_flag(token) is expected


@pytest.mark.parametrize(
    ("raw_path", "expected"),
    [
        pytest.param("~", "{home}", id="I1-bare-tilde"),
        pytest.param("~/.claq/logs/x", "{home}/.claq/logs/x", id="I2-tilde-slash"),
        pytest.param("plugins/claq/pyproject.toml", "plugins/claq/pyproject.toml", id="I3-no-tilde"),
        pytest.param("~otheruser/x", "~otheruser/x", id="I3-other-user"),
    ],
)
def test_expand_leading_tilde(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, raw_path: str, expected: str) -> None:
    """I1, I2, I3: 先頭の `~` / `~/` だけをホーム（`{home}`）へ展開する。"""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CLAQ_HOME", raising=False)

    assert hook_common._expand_leading_tilde(raw_path) == expected.format(home=tmp_path)


@pytest.fixture
def _repo_with_alias(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """cwd と HOME を tmp_path にし、``pyproject.toml`` と ``alias-file -> pyproject.toml`` を置く。"""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CLAQ_HOME", raising=False)
    (tmp_path / "pyproject.toml").write_text("", encoding="utf-8")
    (tmp_path / "alias-file").symlink_to(tmp_path / "pyproject.toml")
    return tmp_path


@pytest.mark.parametrize(
    ("raw_path", "expected"),
    [
        pytest.param("pyproject.toml", "pyproject.toml", id="J1-relative"),
        pytest.param("does-not-exist.toml", "does-not-exist.toml", id="J1-nonexistent"),
        pytest.param("alias-file", "pyproject.toml", id="J2-symlink"),
        pytest.param("~/.claq/logs/bg-1.log", ".claq/logs/bg-1.log", id="J3-leading-tilde"),
        pytest.param("\ud800x", None, id="J4-lone-surrogate"),
    ],
)
def test_resolve_effective_target(_repo_with_alias: Path, raw_path: str, expected: str | None) -> None:
    """J1, J2, J3, J4: cwd（HOME も同じ）基準で解決して symlink を辿った実体を返し、解決できない入力は None を返す。"""
    resolved = hook_common.resolve_effective_target(raw_path)

    assert resolved == (None if expected is None else (_repo_with_alias / expected).resolve())


@pytest.mark.parametrize("error", [OSError("elooped"), RuntimeError("symlink loop")], ids=["J5-os-error", "J5-runtime-error"])
def test_resolve_effective_target_returns_none_when_resolve_raises(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    """J5: 壊れた・循環した symlink 等で解決できないときは、クラッシュせず None を返す。"""
    monkeypatch.setattr(Path, "resolve", mock.Mock(side_effect=error))

    assert hook_common.resolve_effective_target("whatever") is None


_HOOKS_SEGMENTS = ((".git", "hooks"),)
_WORKTREE_CONFIG_SEGMENTS = ((".git", "worktrees", "*", "config"),)


@pytest.mark.parametrize(
    ("file_path", "candidates", "expected"),
    [
        pytest.param("/repo/.GIT/HOOKS/pre-commit", _HOOKS_SEGMENTS, ".git/hooks", id="K1-case-folded"),
        pytest.param("/repo/.git/worktrees/wt/config", _WORKTREE_CONFIG_SEGMENTS, ".git/worktrees/*/config", id="K2-wildcard"),
        pytest.param("/repo/.git/info/hooks", _HOOKS_SEGMENTS, None, id="K3-not-contiguous"),
        pytest.param("/repo/.git", _HOOKS_SEGMENTS, None, id="K3-shorter-than-candidate"),
    ],
)
def test_match_path_segments(file_path: str, candidates: tuple[tuple[str, ...], ...], expected: str | None) -> None:
    """K1, K2, K3: 連続した要素が候補に大小無視で一致したら候補の綴りを返し、`*` は任意の 1 要素に一致する。"""
    assert hook_common.match_path_segments(file_path, candidates) == expected


def test_match_path_segments_falls_back_to_raw_parts(monkeypatch: pytest.MonkeyPatch) -> None:
    """K4: 実体へ解決できないパスは生パスの要素で照合する。"""
    monkeypatch.setattr(hook_common, "resolve_effective_target", lambda _path: None)

    assert hook_common.match_path_segments("sub/.git/hooks/x", _HOOKS_SEGMENTS) == ".git/hooks"


def test_effective_basename_follows_symlink(_repo_with_alias: Path) -> None:
    """L1: 実体へ解決できたら実体の basename を返す。"""
    assert hook_common.effective_basename("alias-file") == "pyproject.toml"


def test_effective_basename_falls_back_when_target_is_unresolvable(monkeypatch: pytest.MonkeyPatch) -> None:
    """L2: resolve_effective_target が None を返す場合、raw path の basename にフォールバックする。"""
    monkeypatch.setattr(hook_common, "resolve_effective_target", lambda _path: None)

    assert hook_common.effective_basename("sub/.ruff.toml") == ".ruff.toml"


class _FakeOs:
    """`hook_common` が参照する os の差し替え。devnull の open・dup2・close を記録だけする。

    本物の ``os.dup2`` を呼ぶと pytest の fd 捕捉が壊れるため、`hook_common` の参照だけを差し替える。
    """

    devnull = "/dev/null"
    O_WRONLY = 1

    def __init__(self) -> None:
        """呼び出しの記録を空で始める。"""
        self.calls: list[tuple[object, ...]] = []

    def open(self, path: str, flags: int) -> int:
        """devnull を開いたことを記録し、固定の fd を返す。"""
        self.calls.append(("open", path, flags))
        return 99

    def dup2(self, fd: int, fd2: int) -> None:
        """fd の付け替えを記録する。"""
        self.calls.append(("dup2", fd, fd2))

    def close(self, fd: int) -> None:
        """fd を閉じたことを記録する。"""
        self.calls.append(("close", fd))


class _Stream:
    """flush の成否と fileno の有無を選べる出力ストリーム。"""

    def __init__(self, fd: int, *, broken: bool, has_fileno: bool = True) -> None:
        """fd・flush が失敗するか・fileno を持つかを決める。"""
        self.fd = fd
        self.broken = broken
        self.has_fileno = has_fileno
        self.written: list[str] = []

    def write(self, text: str) -> int:
        """バッファへ溜める（パイプへの書込みと同じく、ここでは失敗しない）。"""
        self.written.append(text)
        return len(text)

    def flush(self) -> None:
        """読み手の居ないパイプなら BrokenPipeError を送る。"""
        if self.broken:
            raise BrokenPipeError("pipe")

    def fileno(self) -> int:
        """fd を返す。持たないストリームは io.UnsupportedOperation 相当の OSError を送る。"""
        if not self.has_fileno:
            raise OSError("fileno")
        return self.fd


def _devnull_swap(fd: int) -> list[tuple[object, ...]]:
    """fd を devnull へ付け替えるときの `_FakeOs` の呼び出し列を返す。"""
    return [("open", "/dev/null", 1), ("dup2", 99, fd), ("close", 99)]


@pytest.mark.parametrize(
    ("stdout", "stderr", "expected_calls"),
    [
        pytest.param(_Stream(1, broken=False), _Stream(2, broken=False), [], id="M1-both-readable"),
        pytest.param(_Stream(1, broken=True), _Stream(2, broken=False), _devnull_swap(1), id="M2-stdout-reader-gone"),
        pytest.param(_Stream(1, broken=False), _Stream(2, broken=True), _devnull_swap(2), id="M3-stderr-reader-gone"),
        pytest.param(_Stream(1, broken=True, has_fileno=False), _Stream(2, broken=False), [], id="M4-no-fileno"),
        pytest.param(None, None, [], id="M5-closed-at-startup"),
    ],
)
def test_emit_block_output_discards_unflushable_output(
    monkeypatch: pytest.MonkeyPatch, stdout: _Stream | None, stderr: _Stream | None, expected_calls: list[tuple]
) -> None:
    """M1, M2, M3, M4, M5: deny JSON と理由を書き、flush できない出力は fd を devnull へ付け替えて捨て、常に 2 を返す。

    パイプへの書込みはバッファに溜まり、読み手が居ないことは終了時の flush で初めて失敗になる。Python は
    そこで終了コードを 120 に書き換え、PreToolUse では non-blocking error ＝ ツール実行へ反転する。
    """
    fake_os = _FakeOs()
    monkeypatch.setattr(hook_common, "os", fake_os)
    monkeypatch.setattr(hook_common.sys, "stdout", stdout)
    monkeypatch.setattr(hook_common.sys, "stderr", stderr)

    assert hook_common.emit_block_output("[Hook] BLOCKED: test") == 2
    assert fake_os.calls == expected_calls
    if stdout is not None:
        assert json.loads("".join(stdout.written))["permissionDecisionReason"] == "[Hook] BLOCKED: test"
        assert stderr.written == ["[Hook] BLOCKED: test\n"]
