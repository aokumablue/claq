# デシジョンテーブル
#
# A. 関数: claq.hooks.commit_quality_scanner.get_staged_file_content
# | ID | git show の結果                         | 期待値                       | 備考                                       |
# |----|-----------------------------------------|------------------------------|--------------------------------------------|
# | A1 | 起動できない（不在・実行権限なし）      | None                         |                                            |
# | A2 | 非 0 終了                               | None                         | 0 件と区別する                             |
# | A3 | 成功（テキスト・NUL 入り・不正 UTF-8）  | 復号した文字列               | バイナリでも None にしない（ADR）          |
# | A4 | 実 git: `0:` で始まる名前               | その名前の blob              | stage 番号を常に前置する                   |
#
# B. 関数: claq.hooks.commit_quality_scanner.get_worktree_file_content
# | ID | パス                                                | 期待値             | 備考                                  |
# |----|-----------------------------------------------------|--------------------|---------------------------------------|
# | B1 | 親が repo 外（絶対パス・`..`・symlink の中間ディレクトリ） | None        | repo 外の秘密を読まない               |
# | B2 | 末尾要素が symlink（ファイル・ディレクトリ・壊れた先・repo 外） | link 先文字列 | git が blob に保存する文字列        |
# | B3 | 通常ファイル                                        | 復号した内容       |                                       |
# | B4 | 存在しない                                          | None               | OSError                               |
#
# C. 関数: claq.hooks.commit_quality_scanner._decode_scan_text
# | ID | 先頭                                   | 本体の strict 復号 | 期待値                         | 備考                              |
# |----|----------------------------------------|--------------------|--------------------------------|-----------------------------------|
# | C1 | UTF-16/32 の BOM なし（UTF-8 の BOM を含む） | -            | UTF-8 の復号だけ               | BOM なしの UTF-16 は推定しない    |
# | C2 | UTF-16/32 の BOM                       | 成功・本文あり     | UTF-8 の復号＋改行＋本文       |                                   |
# | C3 | UTF-16/32 の BOM                       | 成功・本文なし     | UTF-8 の復号だけ               |                                   |
# | C4 | UTF-16/32 の BOM                       | 失敗               | UTF-8 の復号だけ               | 孤立サロゲート・奇数長・範囲外    |
# | C5 | FF FE 00 00                            | 成功               | UTF-32LE として復号            | UTF-16LE より先に判定             |
#
# D. 関数: claq.hooks.commit_quality_scanner.should_lint_file / should_scan_secrets
# | ID | パス                                        | lint  | secret | 備考                         |
# |----|---------------------------------------------|-------|--------|------------------------------|
# | D1 | lint 対象の拡張子                           | True  | -      |                              |
# | D2 | lint 対象外の拡張子                         | False | -      |                              |
# | D3 | パッケージマネージャのロックファイル        | -     | False  | 各ファイル名・サブディレクトリ |
# | D4 | `*.min.js` / `*.min.css`                    | -     | False  |                              |
# | D5 | それ以外（tests/ 配下・拡張子なしを含む）   | -     | True   |                              |
#
# E. クラス: claq.hooks.commit_quality_scanner._ScanBudget（_scan_secret_issues・_scan_lint_issues の予算確認）
# | ID | 入力                                       | deadline | 期待値                          | 備考                                |
# |----|--------------------------------------------|----------|---------------------------------|-------------------------------------|
# | E1 | secret: 短い 1 行                          | 過ぎた   | SecretScanBudgetExceeded        | 初回の check は必ず時刻を読む       |
# | E2 | secret: 改行の無い巨大 1 行                | 過ぎた   | SecretScanBudgetExceeded        | 行数ではなくバイト数で数える        |
# | E3 | lint: 改行の無い巨大 1 行                  | 過ぎた   | SecretScanBudgetExceeded        | lint も同じ予算に載る               |
# | E4 | 閾値を何度も跨ぐ 1 行                      | 余裕     | 時刻を複数回読む                |                                     |
# | E5 | 閾値に満たない入力を 2 回                  | 余裕     | 呼び出しごとに 1 回読む         | 積算をファイル間で持ち越さない      |
#
# F. 関数: claq.hooks.commit_quality_scanner._scan_secret_issues（パターン）
# | ID | 行                                                         | 期待する検出                 | 備考                                    |
# |----|------------------------------------------------------------|------------------------------|-----------------------------------------|
# | F1 | 秘密鍵ブロックのヘッダ（鍵種別ごと）                       | private key                  |                                         |
# | F2 | ssh.com 形式・PuTTY の鍵ファイル                           | 専用の名前                   | 5 ハイフンの交替では拾えない形          |
# | F3 | ベンダの鍵（OpenAI・Anthropic・GitHub・Slack・Google・AWS）| ベンダ名                     | Anthropic 形は OpenAI 形と二重計上しない |
# | F4 | JWT（区切りの直後）                                        | JWT                          |                                         |
# | F5 | 認証情報の代入（クォート付き・env/ini 形・行頭キーの YAML 形） | credential assignment   | 鍵と同じ行なら両方                      |
# | F6 | 公開物のヘッダ・散文・通常のコード代入・プレースホルダ・語中の prefix | なし             | 可用性を壊さない                        |
# | F7 | JWT: `eyJ` の反復・base64url 文字に続く `eyJ`              | なし（線形時間）             | lookbehind と所有的量指定子             |
#
# G. 関数: claq.hooks.commit_quality_scanner._scan_lint_issues
# | ID | ファイル | 行                                                       | 期待する検出         | 備考                         |
# |----|----------|----------------------------------------------------------|----------------------|------------------------------|
# | G1 | JS / TS  | ログ出力呼び出し・デバッガ文（コメント行でない）         | warning・error       |                              |
# | G2 | JS / TS  | コメント行・プロパティ・引用符の中の語                   | なし                 | 文ではない                   |
# | G3 | 任意     | `# nosec` を含む行                                       | lint なし            | secret は抑制しない（表 H）  |
# | G4 | JS 以外  | ログ出力呼び出し・デバッガの語                           | なし                 | 言語の構文ではない           |
# | G5 | 任意     | issue 参照の無い TODO/FIXME コメント                     | info                 | 参照があれば検出しない       |
# | G6 | 任意     | 200 文字を超える TODO の抜粋                             | 200 文字＋省略記号   | 不信データの長さを抑える     |
#
# H. 関数: claq.hooks.commit_quality_scanner.find_file_issues
# | ID  | 内容・パス                                           | 期待値                                         | 備考                                  |
# |-----|------------------------------------------------------|------------------------------------------------|---------------------------------------|
# | H1  | 内容を取得できない                                   | scan_error（error）                            | 「問題なし」にしない                  |
# | H2  | lint・secret の双方が対象外                          | []                                             | ロックファイル                        |
# | H3  | lint だけ対象（圧縮生成物）                          | lint の検出だけ                                |                                       |
# | H4  | secret だけ対象（lint 非対象の拡張子）               | secret の検出だけ                              |                                       |
# | H5  | lint と secret の両方の検出が混在                    | 行順の検出                                     |                                       |
# | H6  | `# nosec` の行の secret                              | secret を検出                                  | 抑制は lint だけ                      |
# | H7  | 1MiB を跨ぐ大きさ                                    | 前後どちらの secret も検出                     | サイズで打ち切らない                  |
# | H8  | バイナリ（先頭に NUL）                               | lint なし・抽出文字列の secret（行番号 0）     | ADR: バイナリで secret 検査を止めない |
# | H9  | 印字可能な secret を含まない真のバイナリ             | []                                             |                                       |
# | H10 | BOM 付き UTF-16/32 の本文（INDEX・作業ツリー）       | 本文の secret を抽出文字列として検出           | 行頭アンカーは 2 行目以降にも効く     |
# | H11 | lint 側で予算を使い切る                              | scan_error（lint scan）1 件・secret scan なし  |                                       |
# | H12 | 足した BOM 本文の走査中に予算を使い切る              | scan_error（secret scan）                      | 予算は 1 本を共有                     |
# | H13 | secret scan が想定外の例外                           | lint の結果＋scan_error（パスと型名）          |                                       |
# | H14 | 検査器のソース・このテストファイル自身               | secret なし・issue なし                        | 自己一致の回帰防止                    |
#
# I. 関数: claq.hooks.commit_quality_scanner._extract_printable_runs
# | ID | 内容                                     | 期待値                     | 備考                                |
# |----|------------------------------------------|----------------------------|-------------------------------------|
# | I1 | 制御文字で区切られた短い断片と長い連続   | 4 文字以上の連続だけ       |                                     |
# | I2 | 改行を含む連続                           | 行ごとに分ける             | 行頭アンカー付きのパターンのため    |

"""claq.hooks.commit_quality_scanner のテスト（内容の取得・BOM の復号・走査対象・実時間予算・secret パターン・lint・find_file_issues）。

このファイル自身を走査して issue 0 件を確かめるテストがあるため、TODO のパターンを含む行には `# nosec` を
付け、鍵・ヘッダ・JWT の形の文字列は実行時に連結して組み立てる。完成形を literal で書くと
`test_repo_wide_self_scan_has_zero_secret_issues` も赤くなる。
"""

from __future__ import annotations

import re
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from unittest import mock

import pytest

from claq.hooks import commit_quality_scanner

from ._support import _API_KEY_LINE, _SECRET_LINE, _git, _init_git_repo

_OVER_1MIB = "x" * (1024 * 1024 + 1)
# 改行の無い 1MB 級の 1 行。行数は 1 なので「行数」基準では走査開始前の 1 回しか予算確認が起きない。
_HUGE_LINE = "a" * (1024 * 1024)
_PEM_DELIMITER = "-" * 5
_SSH_COM_DELIMITER = "-" * 4
_PPK_HEADER_PREFIX = "PuTTY-User-Key-File"
_BOM_UTF8 = b"\xef\xbb\xbf"
_BOM_UTF16_LE = b"\xff\xfe"
_BOM_UTF32_LE = b"\xff\xfe\x00\x00"
# BOM 名 → (BOM, 本文のコーデック)
_BOMS = {
    "utf16le": (_BOM_UTF16_LE, "utf-16-le"),
    "utf16be": (b"\xfe\xff", "utf-16-be"),
    "utf32le": (_BOM_UTF32_LE, "utf-32-le"),
    "utf32be": (b"\x00\x00\xfe\xff", "utf-32-be"),
}
_KEY = "sk-" + "ant-" + "api03-" + "H" * 40
# 行頭アンカーの付いた YAML 形の認証情報を 3 行目に置いた複数行の本文。
_MULTILINE = "name: demo\r\nport: 8080\r\napi_key: v" + "x" * 11 + "\r\n"
# strict 復号に失敗する BOM 付き本文（孤立サロゲート・奇数長・範囲外の符号位置）。
_UNDECODABLE = {
    "lone-surrogate": _BOM_UTF16_LE + "\ud800".encode("utf-16-le", errors="surrogatepass"),
    "odd-length": b"\xfe\xff" + b"\x00",
    "out-of-range": _BOM_UTF32_LE + b"\xff\xff\xff\xff",
}
_PLAIN = ("# header\n" + _KEY + "\n").encode()


def _issues(file_path: str, content: str | None, monkeypatch: pytest.MonkeyPatch, deadline: float | None = None) -> list[dict]:
    """INDEX の内容を ``content`` に差し替えて ``find_file_issues`` を呼ぶ（deadline 省略時は満額の予算）。"""
    monkeypatch.setattr(commit_quality_scanner, "get_staged_file_content", lambda path: content)
    if deadline is None:
        deadline = commit_quality_scanner.new_secret_scan_deadline()
    return commit_quality_scanner.find_file_issues(file_path, repo_root=None, deadline=deadline)


def _summary(issues: list[dict]) -> list[tuple[str, int, str]]:
    """issue を (種別, 行, severity) の列にする。"""
    return [(issue["type"], issue["line"], issue["severity"]) for issue in issues]


def _scan_line(line: str) -> list[tuple[str, int, str, str]]:
    """``line`` を前後の無害な行に挟んで secret を走査し、(type, line, severity, message) の一覧を返す。"""
    issues = commit_quality_scanner._scan_secret_issues(
        ["prefix", line, "suffix"], deadline=commit_quality_scanner.new_secret_scan_deadline(), report_lines=True
    )
    return [(issue["type"], issue["line"], issue["severity"], issue["message"]) for issue in issues]


def _lint(lines: list[str], *, javascript: bool) -> list[tuple[str, int, str]]:
    """``lines`` を満額の予算で lint し、(種別, 行, severity) の列を返す。"""
    deadline = commit_quality_scanner.new_secret_scan_deadline()
    return _summary(commit_quality_scanner._scan_lint_issues(lines, deadline=deadline, javascript=javascript))


def _secret_in_binary(name: str) -> list[tuple[str, int, str, str]]:
    """印字可能連続から検出した secret 1 件の期待値（行番号は報告しない）を返す。"""
    return [("secret", 0, "error", f"Potential {name} exposed in extracted binary content")]


@pytest.mark.parametrize("error", [FileNotFoundError("missing"), PermissionError("denied")], ids=["A1-missing", "A1-not-executable"])
def test_get_staged_file_content_returns_none_when_git_cannot_start(monkeypatch: pytest.MonkeyPatch, error: OSError) -> None:
    """A1: git を起動できない（不在・実行権限なし）ときは None（検査不能）を返す。"""
    monkeypatch.setattr(commit_quality_scanner.subprocess, "run", mock.Mock(side_effect=error))

    assert commit_quality_scanner.get_staged_file_content("src/app.js") is None


@pytest.mark.parametrize(
    ("returncode", "stdout", "expected"),
    [
        pytest.param(1, b"", None, id="A2-git-fails"),
        pytest.param(0, b"file content", "file content", id="A3-text"),
        # 取得層で None にすると NUL 1 個で secret 検査を回避できる抜け道になる。
        pytest.param(0, b"PNG\x00\x01\x02fake image bytes", "PNG\x00\x01\x02fake image bytes", id="A3-binary-not-filtered"),
        pytest.param(0, b"valid text \xff\xfe invalid bytes", "valid text �� invalid bytes", id="A3-invalid-utf8-replaced"),
    ],
)
def test_get_staged_file_content(monkeypatch: pytest.MonkeyPatch, returncode: int, stdout: bytes, expected: str | None) -> None:
    """A2, A3: `git show` の bytes 出力を復号して返し、git の失敗は None にする。"""

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess:
        """`git show :0:<path>` だけを受け付け、指定の終了コードと bytes を返す。"""
        assert command == ["git", "show", ":0:src/app.js"]
        return subprocess.CompletedProcess(command, returncode, stdout=stdout, stderr=b"")

    monkeypatch.setattr(commit_quality_scanner.subprocess, "run", fake_run)

    assert commit_quality_scanner.get_staged_file_content("src/app.js") == expected


def test_staged_content_of_stage_prefixed_name_is_read_from_that_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A4: 実 git で、`0:README.md` を「stage 0 の README.md」と読み違えず、その名前の blob を読む。"""
    repo = _init_git_repo(tmp_path / "repo", {"README.md": "readme\n"})
    (repo / "0:README.md").write_text(_SECRET_LINE, encoding="utf-8")
    _git(repo, "add", "0:README.md")
    monkeypatch.chdir(repo)

    assert commit_quality_scanner.get_staged_file_content("0:README.md") == _SECRET_LINE
    assert commit_quality_scanner.get_staged_file_content("README.md") == "readme\n"


@pytest.fixture
def worktree(tmp_path: Path) -> Path:
    """実ファイル・各種 symlink を置いた repo を返す。repo の隣に secret 入りのファイルとディレクトリを置く。"""
    repo = tmp_path / "repo"
    (repo / "sub").mkdir(parents=True)
    (tmp_path / "outside_dir").mkdir()
    for path in (tmp_path / "outside_secret.txt", tmp_path / "outside_dir" / "app.py", repo / "real.txt"):
        path.write_text(_SECRET_LINE, encoding="utf-8")
    (repo / "app.py").write_text("value = 1\n", encoding="utf-8")
    links = {
        "linked_subdir": tmp_path / "outside_dir",
        "link_file.py": "real.txt",
        "link_dir.py": "sub",
        "link_broken.py": "nowhere",
        "link_outside.py": tmp_path / "outside_secret.txt",
    }
    for name, target in links.items():
        (repo / name).symlink_to(target)
    return repo


# `{outside}` は repo の隣に置いた outside_secret.txt の絶対パス（tmp_path ごとに変わるため実行時に埋める）。
@pytest.mark.parametrize(
    ("file_path", "expected"),
    [
        # 絶対パスは pathlib の仕様上 repo_root が無視される。
        pytest.param("{outside}", None, id="B1-absolute-path"),
        pytest.param("../outside_secret.txt", None, id="B1-dotdot-traversal"),
        pytest.param("linked_subdir/app.py", None, id="B1-symlinked-intermediate-dir"),
        pytest.param("link_file.py", "real.txt", id="B2-symlink-to-file"),
        pytest.param("link_dir.py", "sub", id="B2-symlink-to-dir"),
        pytest.param("link_broken.py", "nowhere", id="B2-broken-symlink"),
        pytest.param("link_outside.py", "{outside}", id="B2-symlink-outside-repo"),
        pytest.param("app.py", "value = 1\n", id="B3-regular-file"),
        pytest.param("missing.py", None, id="B4-missing"),
    ],
)
def test_get_worktree_file_content(worktree: Path, file_path: str, expected: str | None) -> None:
    """B1, B2, B3, B4: 作業ツリーの実ファイルは内容、symlink は link 先文字列を返し、読めない・repo 外は None にする。"""
    outside = str(worktree.parent / "outside_secret.txt")

    content = commit_quality_scanner.get_worktree_file_content(worktree, file_path.format(outside=outside))

    assert content == (None if expected is None else expected.format(outside=outside))


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param(_PLAIN, id="C1-plain-utf8"),
        pytest.param(_BOM_UTF8 + _PLAIN, id="C1-utf8-bom"),
        pytest.param(_KEY.encode("utf-16-le"), id="C1-utf16-without-bom"),
        *[pytest.param(bom, id=f"C3-bom-only-{name}") for name, (bom, _codec) in _BOMS.items()],
        *[pytest.param(raw, id=f"C4-undecodable-{name}") for name, raw in _UNDECODABLE.items()],
    ],
)
def test_decode_adds_nothing_without_decodable_bom_body(raw: bytes) -> None:
    """C1, C3, C4: BOM が無い・足す本文が無い・strict 復号できない入力では、復号結果が UTF-8 の復号と一致する。"""
    assert commit_quality_scanner._decode_scan_text(raw) == raw.decode("utf-8", errors="replace")


@pytest.mark.parametrize(("name", "bom_codec"), _BOMS.items(), ids=[f"C2-{name}" for name in _BOMS])
def test_decode_appends_bom_body(name: str, bom_codec: tuple[bytes, str]) -> None:
    """C2: BOM 付きで strict 復号できた本文は、UTF-8 の復号結果の後ろに改行で区切って足す。"""
    bom, codec = bom_codec
    raw = bom + "abcd".encode(codec)

    assert commit_quality_scanner._decode_scan_text(raw) == raw.decode("utf-8", errors="replace") + "\nabcd"


def test_utf32le_bom_is_not_mistaken_for_utf16le() -> None:
    """C5: FF FE 00 00 は UTF-16LE の BOM より先に UTF-32LE として判定する（誤判定すると本文の先頭に U+0000 が残る）。"""
    raw = _BOM_UTF32_LE + "abcd".encode("utf-32-le")

    assert commit_quality_scanner._decode_scan_text(raw).endswith("\nabcd")


@pytest.mark.parametrize(
    ("file_path", "expected"),
    [
        pytest.param("src/app.py", True, id="D1-python"),
        pytest.param("src/app.mts", True, id="D1-typescript-module"),
        pytest.param("src/app.txt", False, id="D2-text"),
    ],
)
def test_should_lint_file(file_path: str, expected: bool) -> None:
    """D1, D2: lint 対象の拡張子だけを lint する。"""
    assert commit_quality_scanner.should_lint_file(file_path) is expected


@pytest.mark.parametrize(
    ("file_path", "expected"),
    [
        *[
            pytest.param(name, False, id=f"D3-{name}")
            for name in ["package-lock.json", "yarn.lock", "pnpm-lock.yaml", "Cargo.lock", "poetry.lock", "uv.lock", "Pipfile.lock", "vendor/package-lock.json"]
        ],
        pytest.param("dist/bundle.min.js", False, id="D4-min-js"),
        pytest.param("static/app.min.css", False, id="D4-min-css"),
        *[
            pytest.param(name, True, id=f"D5-{name}")
            for name in [".env", "config.json", "app.yaml", "deploy.sh", "Dockerfile", "src/app.txt", "tests/fixtures/secret.env"]
        ],
    ],
)
def test_should_scan_secrets(file_path: str, expected: bool) -> None:
    """D3, D4, D5: secret スキャン対象はロックファイルと圧縮生成物を除く全ファイル（tests/ 配下も除外しない）。"""
    assert commit_quality_scanner.should_scan_secrets(file_path) is expected


@pytest.mark.parametrize(
    "scan",
    [
        pytest.param(lambda: commit_quality_scanner._scan_secret_issues(["line one"], deadline=0.0, report_lines=True), id="E1-secret-short-line"),
        pytest.param(lambda: commit_quality_scanner._scan_secret_issues([_HUGE_LINE], deadline=0.0, report_lines=True), id="E2-secret-huge-line"),
        pytest.param(lambda: commit_quality_scanner._scan_lint_issues([_HUGE_LINE], deadline=0.0, javascript=True), id="E3-lint-huge-line"),
    ],
)
def test_scanner_raises_when_deadline_passed(monkeypatch: pytest.MonkeyPatch, scan: Callable[[], object]) -> None:
    """E1, E2, E3: 渡された deadline を過ぎていれば、行数 1 の入力でも secret・lint の各 scanner が予算超過を送出する。"""
    monkeypatch.setattr(commit_quality_scanner, "_monotonic", lambda: 1_000.0)

    with pytest.raises(commit_quality_scanner.SecretScanBudgetExceeded):
        scan()


class TestScanBudgetAccumulatorScope:
    """`_ScanBudget` の積算はインスタンス単位、deadline だけが共有であること。

    実時間の上界を与えているのは積算間隔ではなく共有 deadline の方で、時刻を進めない clock で「何回読まれたか」
    だけを数えて固定する。
    """

    @staticmethod
    def _count_clock_reads(monkeypatch: pytest.MonkeyPatch, lines: list[str]) -> int:
        """deadline に余裕がある状態で secret を走査し、`_monotonic()` の呼び出し回数を返す。"""
        reads = 0

        def clock() -> float:
            """呼び出し回数を数え、常に時刻 0 を返す。"""
            nonlocal reads
            reads += 1
            return 0.0

        monkeypatch.setattr(commit_quality_scanner, "_monotonic", clock)
        commit_quality_scanner._scan_secret_issues(lines, deadline=1_000.0, report_lines=True)
        return reads

    def test_large_input_samples_clock_repeatedly(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """E4: 改行の無い 1 行でも、閾値を跨ぐたびに時刻を読む（「行数」基準との差）。"""
        huge_single_line = "a" * (4 * commit_quality_scanner._SCAN_BUDGET_CHECK_BYTES)

        assert self._count_clock_reads(monkeypatch, [huge_single_line]) > 1

    def test_every_call_re_arms_the_initial_check(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """E5: 閾値に満たない入力では開始時の 1 回だけ時刻を読み、呼び出しごとにその 1 回が入る（積算を持ち越すと 2 回目のファイルが超過を検知できない）。"""
        small = ["short line"] * 50

        assert (self._count_clock_reads(monkeypatch, small), self._count_clock_reads(monkeypatch, small)) == (1, 1)


@pytest.mark.parametrize(
    ("line", "names"),
    [
        *[
            pytest.param(f"  {_PEM_DELIMITER}BEGIN {kind}{_PEM_DELIMITER}", ["private key"], id=f"F1-{kind}")
            for kind in [
                "RSA PRIVATE KEY",
                "DSA PRIVATE KEY",
                "EC PRIVATE KEY",
                "OPENSSH PRIVATE KEY",
                "ENCRYPTED PRIVATE KEY",
                "PRIVATE KEY",
                "PGP PRIVATE KEY BLOCK",
                "SSH2 PRIVATE KEY",
                "SSH2 ENCRYPTED PRIVATE KEY",
            ]
        ],
        pytest.param(f"{_SSH_COM_DELIMITER} BEGIN SSH2 PRIVATE KEY {_SSH_COM_DELIMITER}", ["SSH2 private key"], id="F2-ssh-com"),
        pytest.param(f"{_SSH_COM_DELIMITER} BEGIN SSH2 ENCRYPTED PRIVATE KEY {_SSH_COM_DELIMITER}", ["SSH2 private key"], id="F2-ssh-com-encrypted"),
        pytest.param(f"{_PPK_HEADER_PREFIX}-2: ssh-rsa", ["PuTTY private key"], id="F2-putty-v2"),
        pytest.param(f"{_PPK_HEADER_PREFIX}-3: ssh-ed25519", ["PuTTY private key"], id="F2-putty-v3"),
        pytest.param("sk-" + "proj-" + "A" * 40, ["OpenAI API key"], id="F3-openai"),
        pytest.param("sk-" + "ant-" + "B" * 40, ["Anthropic API key"], id="F3-anthropic"),
        pytest.param(_KEY, ["Anthropic API key"], id="F3-anthropic-api03"),
        pytest.param("gho_" + "C" * 36, ["GitHub PAT"], id="F3-github-pat"),
        pytest.param("github" + "_pat_" + "D" * 60, ["GitHub fine-grained PAT"], id="F3-github-fine-grained"),
        pytest.param("xox" + "b-1234567890-" + "E" * 24, ["Slack token"], id="F3-slack"),
        pytest.param("AIza" + "F" * 35, ["Google API key"], id="F3-google"),
        pytest.param("ASIA" + "G" * 16, ["AWS Access Key"], id="F3-aws-session"),
        pytest.param("aws_access_key_id = " + "AKIA" + "IOSFODNN7EXAMPLE", ["AWS Access Key"], id="F3-aws-after-delimiter"),
        pytest.param("eyJ" + "abc.def.ghi", ["JWT"], id="F4-jwt"),
        pytest.param("Authorization: Bearer " + "eyJ" + "hbGciOiJSUzI1NiJ9." + "eyJ" + "zdWIiOiIxIn0.sig", ["JWT"], id="F4-bearer"),
        pytest.param('token = "' + "eyJ" + 'a.b.c"', ["JWT", "credential assignment"], id="F5-quoted-jwt"),
        pytest.param("OPENAI" + "_API_KEY=" + "sk-" + "proj-" + "A" * 40, ["OpenAI API key", "credential assignment"], id="F5-env-with-vendor-key"),
        pytest.param("API" + "_KEY=abcdef123456", ["credential assignment"], id="F5-env"),
        pytest.param("  api" + "_key: abcdef123456", ["credential assignment"], id="F5-yaml"),
        pytest.param("password" + "=hunter2hunter2", ["credential assignment"], id="F5-ini"),
        # 記号を含む値でも、先頭が変数参照・プレースホルダの記号でなければ検出する。
        pytest.param("pass" + 'word = "hunter2$<{%"', ["credential assignment"], id="F5-quoted-with-symbols"),
    ],
)
def test_scan_secret_issues_detects_secret_line(line: str, names: list[str]) -> None:
    """F1, F2, F3, F4, F5: 秘密鍵ヘッダ・ベンダ形式・JWT・認証情報の代入は、その行の error の secret として各パターン 1 件ずつ検出する。"""
    assert _scan_line(line) == [("secret", 2, "error", f"Potential {name} exposed at line 2") for name in names]


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(f"{_PEM_DELIMITER}BEGIN CERTIFICATE{_PEM_DELIMITER}", id="F6-certificate"),
        pytest.param(f"{_PPK_HEADER_PREFIX} という形式がある", id="F6-putty-prose"),
        pytest.param(f"{_PEM_DELIMITER}BEGIN PUBLIC KEY{_PEM_DELIMITER}", id="F6-public-key"),
        pytest.param("BEGIN PRIVATE KEY という表記について説明する", id="F6-private-key-prose"),
        pytest.param(f"{_PEM_DELIMITER}BEGIN RSA PRIVATE KEY----", id="F6-short-delimiter"),
        # クォートを単純に任意化すると通常の Python 行まで拾い、commit をブロックするフックとしては可用性が壊れる。
        pytest.param("token = segment[index]", id="F6-code-assignment"),
        pytest.param("        token: 検査対象のトークン。", id="F6-docstring"),
        pytest.param('outside_secret = tmp_path / "outside_secret.txt"', id="F6-variable-name"),
        pytest.param("const apiKey = JSON.parse(secret.SecretString).key;", id="F6-js-code"),
        pytest.param('"token=" + "value"', id="F6-string-concatenation"),
        pytest.param("      POSTGRES_PASSWORD" + ': "${DB_PASSWORD}"', id="F6-variable-reference"),
        pytest.param("password" + " = '$DB_PASSWORD'", id="F6-shell-variable"),
        pytest.param("api_key" + ': "<your-key-here>"', id="F6-placeholder"),
        pytest.param("token" + ': "{{secrets.TOKEN}}"', id="F6-template"),
        pytest.param("secret" + ' = "%(secret)s"', id="F6-format-placeholder"),
        pytest.param("name: task-" + "queue-processing-worker", id="F6-prefix-inside-word"),
        pytest.param("TASK-" + "1234-ABCD-EFGH-IJKL-MNOP", id="F6-uppercase-prefix-inside-word"),
        pytest.param("License: Asterisk-" + "linking-protocols-exception", id="F6-license"),
        pytest.param("fantasia" + "GameEngineConfig = {}", id="F6-google-prefix-inside-identifier"),
        pytest.param("class Aphasia" + "AssessmentResultView:", id="F6-aws-prefix-inside-identifier"),
    ],
)
def test_scan_secret_issues_ignores_non_secret_line(line: str) -> None:
    """F6: 秘密鍵でないヘッダ・散文・通常のコード代入・プレースホルダ・語の途中のベンダ prefix では発火しない。"""
    assert _scan_line(line) == []


class TestJwtPatternIsLinear:
    """JWT パターンが入力長に対して線形であること。

    `eyJ[a-zA-Z0-9_-]+\\.` のような形は `eyJeyJeyJ…` に対して二次オーダーになる（24,000 文字で 0.50s。
    1MiB へ外挿すると hook timeout 30 秒を桁で超える）。
    """

    @staticmethod
    def _jwt_pattern() -> str:
        """`_SECRET_PATTERNS` から JWT パターンを引く。"""
        return next(pattern for pattern, name in commit_quality_scanner._SECRET_PATTERNS if name == "JWT")

    def test_adversarial_repeat_returns_quickly(self) -> None:
        """F7: `eyJ` の反復（最悪ケース）が上限時間内に一致なしで返る。"""
        started = time.monotonic()
        match = re.search(self._jwt_pattern(), "eyJ" * 400_000, re.IGNORECASE)
        elapsed = time.monotonic() - started

        assert match is None
        assert elapsed < 2.0, f"JWT pattern took {elapsed:.3f}s (二次オーダーへ回帰した疑い)"

    def test_jwt_embedded_in_longer_token_run_is_not_matched(self) -> None:
        """F7: base64url 文字に続く `eyJ` は一致しない（線形化の lookbehind の代償。実物は区切りの直後に現れる）。"""
        assert re.search(self._jwt_pattern(), "abc" + "eyJ" + "hbGci.x.y", re.IGNORECASE) is None


@pytest.mark.parametrize(
    ("lines", "javascript", "expected"),
    [
        pytest.param(['console.log("hi")', "if (ready) debugger;"], True, [("console.log", 1, "warning"), ("debugger", 2, "error")], id="G1-statements"),  # nosec
        pytest.param(
            [
                "  'no-debugger': process.env.NODE_ENV === 'production' ? 'warn' : 'off',",  # nosec
                "  esbuild: { drop: ['console', 'debugger'] },",  # nosec
                "await chrome.debugger.attach({ tabId }, '1.3');",  # nosec
                "const flags = { debugger: true };",  # nosec
                " * Attach the debugger before running the tests.",  # nosec
                "/* debugger */",  # nosec
                "/* console.log('x') */",  # nosec
                "// console.log('commented')",  # nosec
            ],
            True,
            [],
            id="G2-non-statement-words",
        ),
        pytest.param(['console.log("debug")  # nosec', "debugger  # nosec"], True, [], id="G3-nosec"),
        pytest.param(['"""Attach the debugger first."""', "# useful under a debugger", 'log = "console.log"'], False, [], id="G4-python-words"),  # nosec
        pytest.param(["let debugger = 1; /* console.log */"], False, [], id="G4-rust-words"),  # nosec
        pytest.param(["// TODO: clean this up", "// TODO: #123 tracked", "# FIXME: see issue 4"], False, [("todo", 1, "info")], id="G5-todo"),  # nosec
    ],
)
def test_scan_lint_issues(lines: list[str], javascript: bool, expected: list[tuple[str, int, str]]) -> None:
    """G1, G2, G3, G4, G5: JS / TS の文だけをログ出力呼び出し・デバッガ文として拾い、issue 参照の無い TODO は言語を問わず拾う。

    ESLint のルール名・バンドラの除去指定（引用符の中の語）・Chrome 拡張の API とオブジェクトのキー・コメント行の語は文ではなく、
    拾うと設定ファイルの commit を止める。Python・Rust ではコメント・docstring・識別子の語にすぎない。
    """
    assert _lint(lines, javascript=javascript) == expected


def test_scan_lint_issues_truncates_long_todo_excerpt() -> None:
    """G6: TODO の抜粋は不信データなので 200 文字で切り詰め、省略記号を付ける。"""
    line = "# " + "TO" + "DO: " + "x" * 300
    deadline = commit_quality_scanner.new_secret_scan_deadline()

    (issue,) = commit_quality_scanner._scan_lint_issues([line], deadline=deadline, javascript=False)

    assert issue["message"].endswith('"' + "x" * 200 + '…"')


@pytest.mark.parametrize(
    ("file_path", "content", "expected"),
    [
        pytest.param("src/app.js", None, [("scan_error", 0, "error")], id="H1-content-unavailable"),
        pytest.param("package-lock.json", _API_KEY_LINE, [], id="H2-lock-file"),
        pytest.param("dist/app.min.js", 'console.log("hi")\n' + _API_KEY_LINE, [("console.log", 1, "warning")], id="H3-minified-js"),  # nosec
        pytest.param(".env", "API_" + "KEY" + '="hunter2secret"\nconsole.log("hi")', [("secret", 1, "error")], id="H4-non-lint-extension"),  # nosec
        pytest.param(
            "src/app.js",
            "\n".join(['console.log("hi")', "debugger", "// TODO: clean this up", "const " + "api" + "_key" + ' = "abc";']),  # nosec
            [("console.log", 1, "warning"), ("debugger", 2, "error"), ("todo", 3, "info"), ("secret", 4, "error")],  # nosec
            id="H5-lint-and-secret-mix",
        ),
        pytest.param("src/app.py", "api" + "_key" + ' = "hunter2secret"  # nosec', [("secret", 1, "error")], id="H6-nosec-does-not-hide-secret"),
        pytest.param(
            "src/app.js",
            _OVER_1MIB + "\n" + 'console.log("hi")' + "\n" + _API_KEY_LINE,  # nosec
            [("console.log", 2, "warning"), ("secret", 3, "error")],  # nosec
            id="H7-secret-past-1mib",
        ),
        pytest.param("src/app.js", _API_KEY_LINE + "\n" + _OVER_1MIB, [("secret", 1, "error")], id="H7-secret-before-1mib-padding"),
        pytest.param("weird.js", "\0binary preamble\n" + 'console.log("hi")\n' + _API_KEY_LINE, [("secret", 0, "error")], id="H8-binary"),  # nosec
        pytest.param("logo.png", "\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x01\x00\x00\x00\x01\x00\x08\x06", [], id="H9-real-binary"),
    ],
)
def test_find_file_issues_by_path_and_content(
    monkeypatch: pytest.MonkeyPatch, file_path: str, content: str | None, expected: list[tuple[str, int, str]]
) -> None:
    """H1, H2, H3, H4, H5, H6, H7, H8, H9: パスと内容ごとに、lint と secret の issue が (種別, 行, severity) の完全一致で出る。

    内容を取得できないファイルは「問題なし」にせず scan_error にする。バイナリ判定（先頭に NUL）は lint だけを抑制し、
    印字可能文字列を抽出して secret を検査する（docs/adr/shell-analysis-boundary.md）。
    """
    assert _summary(_issues(file_path, content, monkeypatch)) == expected


def test_binary_secret_is_reported_without_line_number(monkeypatch: pytest.MonkeyPatch) -> None:
    """H8: バイナリから抽出した文字列の secret は行に対応しないため、行番号ではなく抽出文字列と表示する。"""
    (issue,) = _issues("weird.bin", "\0" + _API_KEY_LINE, monkeypatch)

    assert "extracted binary content" in issue["message"]


@pytest.fixture(params=["staged", "worktree"])
def scan(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Callable[..., list[dict]]:
    """INDEX 側と作業ツリー側（commit -a）の各経路で bytes を ``notes.txt`` として走査する関数を返す。"""

    def _scan(raw: bytes, deadline: float | None = None) -> list[dict]:
        """``raw`` を走査し ``find_file_issues`` の結果を返す（deadline 省略時は満額の予算）。"""
        if deadline is None:
            deadline = commit_quality_scanner.new_secret_scan_deadline()
        if request.param == "worktree":
            (tmp_path / "notes.txt").write_bytes(raw)
            return commit_quality_scanner.find_file_issues("notes.txt", repo_root=tmp_path, deadline=deadline)
        monkeypatch.setattr(
            commit_quality_scanner.subprocess,
            "run",
            lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 0, stdout=raw, stderr=b""),
        )
        return commit_quality_scanner.find_file_issues("notes.txt", repo_root=None, deadline=deadline)

    return _scan


_AT_LINE_2 = [("secret", 2, "error", "Potential Anthropic API key exposed at line 2")]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        *[pytest.param(bom + _KEY.encode(codec), _secret_in_binary("Anthropic API key"), id=f"H10-key-{name}") for name, (bom, codec) in _BOMS.items()],
        # 複数行でも行ごとに分けて走査し、`^\s*...: value$` 形のパターンが 3 行目で効く。
        *[
            pytest.param(bom + _MULTILINE.encode(codec), _secret_in_binary("credential assignment"), id=f"H10-multiline-{name}")
            for name, (bom, codec) in _BOMS.items()
        ],
        *[pytest.param(bom, [], id=f"H10-bom-only-{name}") for name, (bom, _codec) in _BOMS.items()],
        # strict 復号に失敗したら追加走査をせず、UTF-8 側の結果だけで検出する（例外にならない）。
        *[
            pytest.param(bad + b"\n" + _KEY.encode(), _secret_in_binary("Anthropic API key"), id=f"H10-undecodable-{name}")
            for name, bad in _UNDECODABLE.items()
        ],
        pytest.param(_KEY.encode("utf-16-le"), [], id="H10-utf16-without-bom"),
        pytest.param(_PLAIN, _AT_LINE_2, id="H10-plain-utf8"),
        pytest.param(_BOM_UTF8 + _PLAIN, _AT_LINE_2, id="H10-utf8-bom"),
    ],
)
def test_bom_body_is_scanned(scan: Callable[..., list[dict]], raw: bytes, expected: list[tuple[str, int, str, str]]) -> None:
    """H10, I2: INDEX 側・作業ツリー側とも、BOM の種類と本文ごとに期待どおりの issue だけが出る（BOM なしの UTF-16 は推定しない）。

    BOM 付き UTF-16 は UTF-8 として復号すると NUL 混じりになり、印字可能連続の抽出で 1 文字ずつに割れる。BOM がある場合だけ
    追加で復号した本文を走査対象に足す。
    """
    assert [(i["type"], i["line"], i["severity"], i["message"]) for i in scan(raw)] == expected


@pytest.mark.parametrize("content", ["some text", _HUGE_LINE, _API_KEY_LINE], ids=["H11-short", "H11-huge-single-line", "H11-secret-bearing"])
def test_lint_budget_exhaustion_is_scan_error_and_skips_secret_scan(monkeypatch: pytest.MonkeyPatch, content: str) -> None:
    """H11: lint 側の予算超過は fail-closed の scan_error（error）1 件で返し、secret scan は回さない。

    予算はフック 1 回で共有の 1 本なので、lint 側で尽きた状態で続行してもホスト側 timeout を踏むだけ。
    """
    monkeypatch.setattr(commit_quality_scanner, "_monotonic", lambda: 1_000.0)
    secret_scan = mock.Mock(return_value=[])
    monkeypatch.setattr(commit_quality_scanner, "_scan_secret_issues", secret_scan)

    issues = _issues("src/app.js", content, monkeypatch, deadline=0.0)

    secret_scan.assert_not_called()
    assert [(issue["type"], issue["severity"]) for issue in issues] == [("scan_error", "error")]
    assert "lint scan" in issues[0]["message"]
    assert "SecretScanBudgetExceeded" in issues[0]["message"]


def test_budget_covers_appended_body(scan: Callable[..., list[dict]], monkeypatch: pytest.MonkeyPatch) -> None:
    """H12: 足した BOM 本文の走査中に予算を超えると scan_error（error、fail-closed）になる。

    UTF-8 側（NUL 混じり）からは 4 文字以上の連続が取れず、走査単位は足した本文だけになる。
    時計は最初の 1 回だけ予算内の時刻を返し、以降は超過した時刻を返す。
    """
    ticks = iter([0.0])
    monkeypatch.setattr(commit_quality_scanner, "_monotonic", lambda: next(ticks, 1_000.0))

    issues = scan(_BOM_UTF16_LE + ("a" * (1024 * 1024)).encode("utf-16-le"), deadline=10.0)

    assert [(i["type"], i["severity"]) for i in issues] == [("scan_error", "error")]
    assert "SecretScanBudgetExceeded" in issues[0]["message"]


def test_secret_scan_exception_is_scan_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """H13: secret scanner の例外を握り潰さず、lint の結果を残したまま scan_error（パスと例外型名入り）として報告する。"""
    monkeypatch.setattr(commit_quality_scanner, "_scan_secret_issues", mock.Mock(side_effect=RuntimeError("boom")))

    issues = _issues("src/app.js", 'console.log("hi")', monkeypatch)  # nosec

    assert [(issue["type"], issue["severity"]) for issue in issues] == [("console.log", "warning"), ("scan_error", "error")]  # nosec
    assert "src/app.js" in issues[1]["message"]
    assert "RuntimeError" in issues[1]["message"]


def test_find_file_issues_self_check(monkeypatch: pytest.MonkeyPatch) -> None:
    """H14: 検査器のソースは secret 0 件、このテストファイル自身は issue 0 件（nosec が secret を隠していない・fixture が自己一致しない）。"""
    source_path = Path(commit_quality_scanner.__file__)
    this_file = Path(__file__)

    source_issues = _issues(str(source_path), source_path.read_text(encoding="utf-8"), monkeypatch)

    assert [issue for issue in source_issues if issue["type"] == "secret"] == []
    assert _issues(str(this_file), this_file.read_text(encoding="utf-8"), monkeypatch) == []


def test_extract_printable_runs_splits_on_control_characters() -> None:
    """I1: 制御文字で区切られた短すぎる断片は走査単位に含めない。"""
    assert commit_quality_scanner._extract_printable_runs("ab\x00longer-run\x01cd") == ["longer-run"]
