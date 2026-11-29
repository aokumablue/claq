# デシジョンテーブル
#
# A. 関数: claq.lib.git_hosting._remote_host
# | ID | URL の形                                   | 期待値           | 備考                                   |
# |----|--------------------------------------------|------------------|----------------------------------------|
# | A1 | scheme://[user@]host[:port]/path           | host（小文字）   | IPv6 リテラル `[::1]` も 1 ホスト       |
# | A2 | scp 形式 [user@]host:path                  | host（小文字）   | scheme が無いので 2 本目のパターン      |
# | A3 | ローカルパス・相対パス・空                 | ""               | どちらのパターンにも合わない           |
#
# B. 関数: claq.lib.git_hosting.detect_git_hosting_service
# | ID | git 起動                  | returncode | ホスト部                  | 期待値         | 備考                                         |
# |----|---------------------------|------------|---------------------------|----------------|----------------------------------------------|
# | B1 | FileNotFoundError         | -          | -                         | None           | git が無い                                   |
# | B2 | 他の OSError・TimeoutExpired | -       | -                         | 例外をそのまま | 既定値で続けない                             |
# | B3 | 成功                      | 非 0       | -                         | None           | origin が無い                                |
# | B4 | 成功                      | 0          | gitlab を含む             | "gitlab"       | リポジトリ名に github を含んでもホストで判定 |
# | B5 | 成功                      | 0          | github を含む             | "github"       | リポジトリ名に gitlab を含んでもホストで判定 |
# | B6 | 成功                      | 0          | どちらでもない・取れない  | None           | bitbucket・ローカルパス                      |
# | B7 | 成功                      | 0          | -                         | cwd を `git -C` へ渡す |                                      |
# | B8 | 実 git・LC_ALL=C          | 0          | 非 ASCII を含む URL       | 例外なしで判定 | run_text の UTF-8 デコード                    |
# | B9 | -                         | -          | -                         | ソースに subprocess.run 直呼びが無い | run_text へ集約         |

"""Git hosting service ヘルパーのテスト。"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from claq.lib import git_hosting
from claq.lib.git_hosting import _remote_host, detect_git_hosting_service

from ._support import _raise


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://github.com/owner/repo.git", "github.com"),
        ("http://gitlab.example.com/g/r.git", "gitlab.example.com"),
        ("ssh://git@gitlab.example.com:2222/g/r.git", "gitlab.example.com"),
        ("https://user:pw@gitlab.example.com/g/r.git", "gitlab.example.com"),
        ("ssh://git@[::1]:22/g/r.git", "[::1]"),
        # scp 形式（scheme が無いので専用パターンが要る）
        ("git@gitlab.example.com:group/repo.git", "gitlab.example.com"),
        ("gitlab.example.com:group/repo.git", "gitlab.example.com"),
        # ホストを特定できない形
        ("/srv/git/gitlab/repo.git", ""),
        ("../relative/repo.git", ""),
        ("", ""),
    ],
    ids=["A1-https", "A1-http", "A1-ssh-port", "A1-userinfo", "A1-ipv6", "A2-scp-user", "A2-scp-bare",
         "A3-abs-path", "A3-rel-path", "A3-empty"],
)
def test_remote_host_is_extracted(url: str, expected: str) -> None:
    """A1, A2, A3: origin URL からホスト部だけを取り出し、取り出せない形は空文字にする。"""
    assert _remote_host(url) == expected


def test_detect_git_hosting_service_without_git_is_unknown(monkeypatch: pytest.MonkeyPatch) -> None:
    """B1: git が無ければ不明（None）を返す。"""
    monkeypatch.setattr(git_hosting, "run_text", _raise(FileNotFoundError("git")))
    assert detect_git_hosting_service(".") is None


@pytest.mark.parametrize(
    "error", [PermissionError("git"), subprocess.TimeoutExpired("git", 5)], ids=["B2-permission", "B2-timeout"]
)
def test_detect_git_hosting_service_propagates_other_failures(
    monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    """B2: 起動できない（git 不在以外）・時間切れは、既定値で続けずにそのまま伝える。"""
    monkeypatch.setattr(git_hosting, "run_text", _raise(error))
    with pytest.raises(type(error)):
        detect_git_hosting_service(".")


@pytest.mark.parametrize(
    ("stdout", "returncode", "expected"),
    [
        ("", 1, None),
        ("git@gitlab.com:group/repo.git", 0, "gitlab"),
        ("https://gitlab.example.com/group/repo.git", 0, "gitlab"),
        ("https://gitlab.com/acme/github-mirror.git\n", 0, "gitlab"),
        ("ssh://git@gitlab.example.com:2222/group/repo.git\n", 0, "gitlab"),
        ("git@github.com:owner/repo.git", 0, "github"),
        ("https://github.com/acme/gitlab-migration.git\n", 0, "github"),
        ("https://bitbucket.org/owner/repo.git", 0, None),
        ("/srv/git/gitlab/repo.git\n", 0, None),
    ],
    ids=["B3-git-failed", "B4-scp", "B4-https-self-hosted", "B4-repo-named-github", "B4-ssh-port",
         "B5-scp", "B5-repo-named-gitlab", "B6-unsupported-host", "B6-local-path"],
)
def test_detect_git_hosting_service_infers_from_remote_host(
    monkeypatch: pytest.MonkeyPatch, stdout: str, returncode: int, expected: str | None
) -> None:
    """B3, B4, B5, B6: origin URL のホスト部だけで推測し、git 失敗・未対応ホスト・ホスト無しは None。"""
    monkeypatch.setattr(
        git_hosting, "run_text", lambda cmd, **_kwargs: subprocess.CompletedProcess(cmd, returncode, stdout, "")
    )

    assert detect_git_hosting_service(".") == expected


def test_detect_git_hosting_service_accepts_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """B7: cwd を ``git -C`` へ渡して判定する。"""
    captured: list[list[str]] = []

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        """コマンドを記録して gitlab の URL を返す。"""
        captured.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "https://gitlab.com/x/y.git", "")

    monkeypatch.setattr(git_hosting, "run_text", fake_run)
    assert detect_git_hosting_service(cwd=tmp_path) == "gitlab"
    assert captured == [["git", "-C", str(tmp_path), "remote", "get-url", "origin"]]


def test_detect_git_hosting_service_survives_non_ascii_remote_url(tmp_path: Path) -> None:
    """B8: 非 ASCII を含む origin URL でも例外を出さないこと。

    `text=True` に encoding 指定が無いと locale 依存のデコードになり、
    `LC_ALL=C`（preferred encoding = US-ASCII）環境で `UnicodeDecodeError` が
    `except (OSError, SubprocessError)` を貫通して docstring の
    「例外は発生しません」が破れる。実測条件は `launcher.force_utf8_streams` の
    docstring が記録している `PYTHONUTF8=0 LC_ALL=C`。

    **子プロセスとして起動する必要がある。** `locale.getpreferredencoding()` は
    インタプリタ起動時に確定するため、実行中の pytest で `monkeypatch.setenv`
    しても再現せず、テストが素通りする（実測: 素通りした）。
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    # 日本語グループ名を持つ自前 GitLab の remote
    subprocess.run(
        ["git", "-C", str(repo), "remote", "add", "origin", "https://gitlab.example.com/開発/repo.git"],
        check=True,
        capture_output=True,
    )
    script = (
        "import codecs, locale, sys\n"
        "enc = locale.getpreferredencoding(False)\n"
        "assert codecs.lookup(enc).name == 'ascii', enc\n"
        "from claq.lib.git_hosting import detect_git_hosting_service\n"
        f"sys.stdout.write(detect_git_hosting_service(cwd={str(repo)!r}))\n"
    )
    env = {**os.environ, "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0", "LC_ALL": "C", "LANG": "C"}

    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, env=env, timeout=30)

    assert result.returncode == 0, result.stderr
    assert result.stdout == "gitlab"


def test_detect_git_hosting_service_routes_through_run_text() -> None:
    """B9: `subprocess.run` 直呼びへ戻っていないこと。

    encoding 指定を集約した `run_text` を迂回する経路を残すと、
    「どちらが正しい呼び方か」が分岐して次の追加でまた迂回側が選ばれる。
    """
    source = Path(git_hosting.__file__).read_text(encoding="utf-8")

    assert "subprocess.run(" not in source
