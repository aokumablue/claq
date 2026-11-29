# デシジョンテーブル
#
# A. 関数: claq.mem.repo_identity._run_git
# | ID | git の結果                     | 期待値                    | 備考                                         |
# |----|--------------------------------|---------------------------|----------------------------------------------|
# | A1 | git 不在（FileNotFoundError）  | None                      | リポジトリ外と同じく絶対パスで識別する       |
# | A2 | 非 0 終了（リポジトリ外）      | None                      |                                              |
# | A3 | 0 終了・空白だけの出力         | None                      |                                              |
# | A4 | 0 終了・出力あり               | strip した標準出力        |                                              |
# | A5 | タイムアウト                   | TimeoutExpired を伝える   | 識別が揺れて別の行が作られないよう続行しない |
#
# B. 関数: claq.mem.repo_identity.normalize_remote_url
# | ID  | 表記                                   | 期待値                                                  | 備考                              |
# |-----|----------------------------------------|---------------------------------------------------------|-----------------------------------|
# | B1  | None・空・空白だけ                     | None                                                    |                                   |
# | B2  | file://（scheme の大小文字は問わない） | 末尾 .git・スラッシュを落とした絶対パス                 |                                   |
# | B3  | file:/// で実体が空                    | None                                                    |                                   |
# | B4  | ssh / https / git scheme               | host 小文字化・userinfo・ポート・.git・末尾 / を落とす。パスの大小文字は保持 |              |
# | B5  | scheme でパスが空                      | host だけ                                               |                                   |
# | B6  | scheme で host もパスも空              | None                                                    |                                   |
# | B7  | scp 形式（最初の : が / より前）       | host/path（: 以降はパスなのでポートとみなさない）       |                                   |
# | B8  | ローカルパス（/ が : より前・相対）    | 末尾 .git・スラッシュを落とし先頭 / は残す              |                                   |
# | B9  | ローカルパスで実体が空（/ や /.git）   | None                                                    |                                   |
# | B10 | 前後に空白                             | 空白を無視して正規化                                    |                                   |
#
# C. 関数: claq.mem.repo_identity._strip_credentials
# | ID | 表記                           | 期待値                                  | 備考                                         |
# |----|--------------------------------|-----------------------------------------|----------------------------------------------|
# | C1 | scheme + userinfo              | userinfo を落とし scheme・パスは保持    | DB に token を残さない                       |
# | C2 | scheme・userinfo なし          | そのまま                                |                                              |
# | C3 | scp 形式（user 付き・なし）    | host:owner/repo                         |                                              |
# | C4 | ローカルパス・file://          | そのまま                                |                                              |
# | C5 | query / fragment を含む        | 先に現れた ? / # から後ろを捨てる       | ?access_token= は userinfo 除去だけでは残る  |
#
# D. 関数: claq.mem.repo_identity.slugify
# | ID | 名前                                 | 期待値                                      | 備考 |
# |----|--------------------------------------|---------------------------------------------|------|
# | D1 | 英数字に大文字・_・記号が混じる      | 小文字 kebab-case                           |      |
# | D2 | 前後がハイフン                       | 前後のハイフンを落とす                      |      |
# | D3 | 英数字を含まない・空                 | FALLBACK_SLUG                               |      |
# | D4 | MAX_SLUG_LENGTH 超                   | 切り詰め、切り口のハイフンも落とす          |      |
#
# E. 関数: claq.mem.repo_identity.base_slug
# | ID | identity_key                 | 期待値          | 備考                                   |
# |----|------------------------------|-----------------|----------------------------------------|
# | E1 | 正規化 remote                | 最終セグメント  |                                        |
# | E2 | POSIX パス                   | ディレクトリ名  |                                        |
# | E3 | / （最終セグメントが空）     | FALLBACK_SLUG   |                                        |
# | E4 | Windows パス（\ 区切り）    | ディレクトリ名  | 利用者名を含むパス全体をスラッグにしない |
#
# F. 関数: claq.mem.repo_identity.find_repo_root
# | ID | 起点                     | 期待値                      | 備考                          |
# |----|--------------------------|-----------------------------|-------------------------------|
# | F1 | リポジトリのサブディレクトリ | 本体のルート            | --git-common-dir の親         |
# | F2 | git worktree             | 本体のルート                |                               |
# | F3 | None（プロセスの cwd）   | cwd が属する本体のルート    |                               |
# | F4 | bare リポジトリ          | git dir 自身                | basename が .git でない       |
# | F5 | リポジトリ外             | 起点自身の絶対パス          | _run_git が None              |
#
# G. 関数: claq.mem.repo_identity.find_work_tree_root
# | ID | 起点                     | 期待値                    | 備考 |
# |----|--------------------------|---------------------------|------|
# | G1 | サブディレクトリ         | 作業ツリーのルート        |      |
# | G2 | git worktree             | worktree 自身             |      |
# | G3 | None（プロセスの cwd）   | cwd の作業ツリーのルート  |      |
# | G4 | リポジトリ外             | 起点自身の絶対パス        |      |
#
# H. 関数: claq.mem.repo_identity.detect_repo_identity（read_remote_url を含む）
# | ID | origin                       | 期待値                                                 | 備考                         |
# |----|------------------------------|--------------------------------------------------------|------------------------------|
# | H1 | scp 形式（git@）             | identity_key=正規化 remote、remote_url は userinfo 除去 |                              |
# | H2 | https + token                | 同上（token を残さない）                               |                              |
# | H3 | 無い                         | identity_key=repo root、remote_url=None                |                              |
# | H4 | 正規化して空になる           | 同上                                                   | 使えない remote を残さない   |
# | H5 | リポジトリ外                 | identity_key=root_path=cwd                             |                              |
#
# I. 関数: claq.mem.repo_identity.resolve_repo（allocate_repo_slug を含む）
# | ID | 既存 repos 行                                    | 期待値                                         | 備考                                     |
# |----|--------------------------------------------------|------------------------------------------------|------------------------------------------|
# | I1 | 無い                                             | 素のスラッグで登録                             |                                          |
# | I2 | 同じ identity_key（本体・worktree から）         | 同じ id・first_seen_at を返す                  |                                          |
# | I3 | 別 identity_key が同じスラッグを占有             | -2, -3 を付す                                  |                                          |
# | I4 | identity_key 不一致・root_path 一致              | 載せ替えて id を引き継ぎ、repo 知識が引ける     | remote の追加・変更・削除                |
# | I5 | identity_key・root_path とも不一致               | 別行のまま                                     | 無関係なリポジトリを巻き込まない         |
# | I6 | identity_key 一致の行と root_path 一致の行が両方 | identity_key 一致の id                         | UNIQUE(identity_key) 違反を到達不能にする |

"""claq.mem.repo_identity — 正体キー解決・スラッグ採番のテスト。"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from claq.mem import repo_identity
from claq.mem.database import Database
from claq.mem.repo_identity import (
    FALLBACK_SLUG,
    MAX_SLUG_LENGTH,
    RepoIdentity,
    base_slug,
    detect_repo_identity,
    find_repo_root,
    find_work_tree_root,
    normalize_remote_url,
    read_remote_url,
    resolve_repo,
    slugify,
)

from ._support import _make_knowledge, _raising, _repo_row
from ._support import db as db

# 鍵の形の文字列はコミット品質フックが止めるため実行時に組み立てる。
_GITHUB_PAT = "ghp_" + "abcdefghijklmnopqrstuvwxyz012345"


def _git(*args: str, cwd: Path) -> None:
    """テスト用リポジトリ操作として git を同期実行する（利用者の git 設定は conftest の autouse fixture が切り離す）。"""
    subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True, text=True, timeout=30)


def _make_repo(root: Path, remote: str | None = None) -> Path:
    """コミット 1 つを持つ git リポジトリを *root* に作る。"""
    root.mkdir(parents=True)
    _git("init", "-b", "main", cwd=root)
    _git("config", "user.email", "test@example.com", cwd=root)
    _git("config", "user.name", "test", cwd=root)
    _git("commit", "--allow-empty", "-m", "init", cwd=root)
    if remote is not None:
        _git("remote", "add", "origin", remote, cwd=root)
    return root


def _completed(stdout: str) -> Callable[..., subprocess.CompletedProcess[str]]:
    """終了コード 0 と *stdout* を返す run_text の代役を作る。"""
    return lambda cmd, **_kwargs: subprocess.CompletedProcess(cmd, 0, stdout=stdout, stderr="")


class TestRunGit:
    """git 実行ヘルパー。"""

    @pytest.mark.parametrize(
        ("run_text", "expected"),
        [
            (_raising(FileNotFoundError("git")), None),
            (None, None),
            (_completed("  \n"), None),
            (_completed("  /repo/.git \n"), "/repo/.git"),
        ],
        ids=["A1-git-missing", "A2-nonzero-exit-outside-repo", "A3-empty-stdout", "A4-stdout-stripped"],
    )
    def test_returns_stripped_stdout_or_none(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        run_text: Callable[..., object] | None,
        expected: str | None,
    ) -> None:
        """A1, A2, A3, A4: git 不在・非 0 終了（リポジトリ外）・空出力は None、成功時は strip した標準出力を返す。"""
        if run_text is not None:
            monkeypatch.setattr(repo_identity, "run_text", run_text)
        assert repo_identity._run_git(str(tmp_path), "rev-parse", "--git-common-dir") == expected

    def test_timeout_is_propagated(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """A5: git がタイムアウトしたら、絶対パスで続けずにそのまま伝える（同じリポジトリの識別が揺れないように）。"""
        timeout = subprocess.TimeoutExpired("git", repo_identity.GIT_TIMEOUT_SECONDS)
        monkeypatch.setattr(repo_identity, "run_text", _raising(timeout))
        with pytest.raises(subprocess.TimeoutExpired):
            find_repo_root(tmp_path)


class TestNormalizeRemoteUrl:
    """remote URL 正規化の表駆動テスト。"""

    @pytest.mark.parametrize(
        "raw",
        [
            None,
            "",
            "   ",
            "\n",
            "https://",
            "/",
            "/.git",
            "file:///",
        ],
        ids=[
            "B1-none",
            "B1-empty",
            "B1-spaces",
            "B1-newline",
            "B6-scheme-only",
            "B9-slash",
            "B9-dot-git",
            "B3-file-root",
        ],
    )
    def test_returns_none_for_unusable(self, raw: str | None) -> None:
        """B1, B3, B6, B9: 空・実体の無い remote は None になる。"""
        assert normalize_remote_url(raw) is None

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            # ssh (scp 形式)
            ("git@github.com:aokumablue/claq-dev.git", "github.com/aokumablue/claq-dev"),
            ("git@github.com:aokumablue/claq-dev", "github.com/aokumablue/claq-dev"),
            ("github.com:aokumablue/claq-dev.git", "github.com/aokumablue/claq-dev"),
            # scp 形式でスラッシュを含まないパス
            ("git@github.com:claq-dev.git", "github.com/claq-dev"),
            ("git@GitHub.COM:aokumablue/claq-dev.git", "github.com/aokumablue/claq-dev"),
            ("git@github.com:/aokumablue/claq-dev.git/", "github.com/aokumablue/claq-dev"),
            # ssh (scheme 形式・ポート付き)
            ("ssh://git@github.com/aokumablue/claq-dev.git", "github.com/aokumablue/claq-dev"),
            ("ssh://git@github.com:22/aokumablue/claq-dev.git", "github.com/aokumablue/claq-dev"),
            ("ssh://git@GitHub.com:2222/aokumablue/claq-dev", "github.com/aokumablue/claq-dev"),
            # https
            ("https://github.com/aokumablue/claq-dev.git", "github.com/aokumablue/claq-dev"),
            ("https://github.com/aokumablue/claq-dev", "github.com/aokumablue/claq-dev"),
            ("https://github.com/aokumablue/claq-dev/", "github.com/aokumablue/claq-dev"),
            ("https://github.com/aokumablue/claq-dev.GIT", "github.com/aokumablue/claq-dev"),
            ("HTTPS://GitHub.com/aokumablue/claq-dev.git", "github.com/aokumablue/claq-dev"),
            # 認証情報付き
            ("https://user:token@github.com/aokumablue/claq-dev.git", "github.com/aokumablue/claq-dev"),
            ("https://user@github.com:443/aokumablue/claq-dev/", "github.com/aokumablue/claq-dev"),
            # git プロトコル
            ("git://github.com/aokumablue/claq-dev.git", "github.com/aokumablue/claq-dev"),
            # パス部の大小文字は保持する
            ("https://github.com/AokumaBlue/Claq-Dev.git", "github.com/AokumaBlue/Claq-Dev"),
            # ホストのみ
            ("https://github.com/", "github.com"),
            # ローカルパス remote
            ("/srv/git/claq-dev.git", "/srv/git/claq-dev"),
            ("/srv/git/claq-dev/", "/srv/git/claq-dev"),
            ("/srv/git/claq-dev", "/srv/git/claq-dev"),
            ("file:///srv/git/claq-dev.git", "/srv/git/claq-dev"),
            ("FILE:///srv/git/claq-dev/", "/srv/git/claq-dev"),
            ("../sibling-repo", "../sibling-repo"),
            # 最初のスラッシュより後ろのコロンはホスト区切りではない
            ("/srv/git/my:repo.git", "/srv/git/my:repo"),
            # 前後空白は無視する
            ("  git@github.com:aokumablue/claq-dev.git\n", "github.com/aokumablue/claq-dev"),
        ],
        ids=[
            "B7-scp",
            "B7-scp-no-suffix",
            "B7-scp-no-user",
            "B7-scp-no-slash",
            "B7-scp-host-case",
            "B7-scp-slashes",
            "B4-ssh",
            "B4-ssh-port",
            "B4-ssh-port-host-case",
            "B4-https",
            "B4-https-no-suffix",
            "B4-https-trailing-slash",
            "B4-https-upper-suffix",
            "B4-https-scheme-case",
            "B4-https-credential",
            "B4-https-user-port",
            "B4-git-protocol",
            "B4-path-case-kept",
            "B5-host-only",
            "B8-local-suffix",
            "B8-local-trailing-slash",
            "B8-local-plain",
            "B2-file",
            "B2-file-scheme-case",
            "B8-relative",
            "B8-colon-after-slash",
            "B10-surrounding-space",
        ],
    )
    def test_normalizes(self, raw: str, expected: str) -> None:
        """B2, B4, B5, B7, B8, B10: 表の各表記が期待どおりの正体キーへ畳まれる（ssh / https / 素の https も同一キー）。"""
        assert normalize_remote_url(raw) == expected


class TestStripCredentials:
    """`_strip_credentials`（remote_url からの credential 除去）の表駆動テスト。

    userinfo に加えて query / fragment も落とすことを固定する。
    """

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            # https + credential（監査で確認された実害の再現）
            ("https://user:token@github.com/o/r.git", "https://github.com/o/r.git"),
            (f"https://user:{_GITHUB_PAT}@github.com/o/r", "https://github.com/o/r"),
            # https + credential なし（scheme あり、@ なし authority）
            ("https://github.com/o/r.git", "https://github.com/o/r.git"),
            # ssh scheme + userinfo
            ("ssh://git@github.com/o/r.git", "ssh://github.com/o/r.git"),
            ("ssh://git@github.com:22/o/r.git", "ssh://github.com:22/o/r.git"),
            # scp 形式（固定ユーザー名 git@ も一貫して除去する）
            ("git@github.com:o/r.git", "github.com:o/r.git"),
            ("github.com:o/r.git", "github.com:o/r.git"),
            # ローカルパス（@ を含まないためそのまま）
            ("/srv/git/repo.git", "/srv/git/repo.git"),
            ("file:///srv/git/repo.git", "file:///srv/git/repo.git"),
            # query / fragment 内の token（userinfo 除去だけでは残る）
            ("https://github.com/o/r?access_token=SECRET", "https://github.com/o/r"),
            ("https://user:token@github.com/o/r.git?private_token=SECRET", "https://github.com/o/r.git"),
            ("https://github.com/o/r#token=SECRET", "https://github.com/o/r"),
            # fragment が先に来る場合、その中の ? まで巻き込んで落とす
            ("https://github.com/o/r#frag?x=SECRET", "https://github.com/o/r"),
            ("git@github.com:o/r.git?token=SECRET", "github.com:o/r.git"),
            ("/srv/git/repo.git?token=SECRET", "/srv/git/repo.git"),
        ],
        ids=[
            "C1-https-credential",
            "C1-https-pat",
            "C2-https-plain",
            "C1-ssh-user",
            "C1-ssh-user-port",
            "C3-scp-user",
            "C3-scp-plain",
            "C4-local",
            "C4-file",
            "C5-query",
            "C5-userinfo-and-query",
            "C5-fragment",
            "C5-fragment-before-query",
            "C5-scp-query",
            "C5-local-query",
        ],
    )
    def test_strips_credentials(self, raw: str, expected: str) -> None:
        """C1, C2, C3, C4, C5: userinfo・query・fragment を除いた URL だけが DB へ残ること。"""
        assert repo_identity._strip_credentials(raw) == expected


class TestSlugify:
    """スラッグ化のテスト。"""

    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("claq-dev", "claq-dev"),
            ("Claq_Dev", "claq-dev"),
            ("my repo (v2)", "my-repo-v2"),
            ("---weird---", "weird"),
            ("日本語", FALLBACK_SLUG),
            ("", FALLBACK_SLUG),
            ("!!!", FALLBACK_SLUG),
            # 長すぎる名前は MAX_SLUG_LENGTH に切り詰め、切り詰め位置がハイフンでも末尾に残さない
            ("a" * 200, "a" * MAX_SLUG_LENGTH),
            ("a" * (MAX_SLUG_LENGTH - 1) + "-tail", "a" * (MAX_SLUG_LENGTH - 1)),
        ],
        ids=[
            "D1-kebab",
            "D1-upper-underscore",
            "D1-symbols",
            "D2-edge-hyphens",
            "D3-non-ascii",
            "D3-empty",
            "D3-symbols-only",
            "D4-truncate",
            "D4-truncate-trailing-hyphen",
        ],
    )
    def test_slugify(self, name: str, expected: str) -> None:
        """D1, D2, D3, D4: 英数字とハイフンだけの MAX_SLUG_LENGTH 以内の kebab-case になる。"""
        assert slugify(name) == expected

    @pytest.mark.parametrize(
        ("identity", "expected"),
        [
            (RepoIdentity("github.com/aokumablue/claq-dev", "/x/y", "git@github.com:a/b.git"), "claq-dev"),
            (RepoIdentity("/Users/x/dev/claq-dev", "/Users/x/dev/claq-dev", None), "claq-dev"),
            (RepoIdentity("/", "/", None), FALLBACK_SLUG),
            (RepoIdentity("C:\\Users\\x\\dev\\claq-dev", "C:\\Users\\x\\dev\\claq-dev", None), "claq-dev"),
        ],
        ids=["E1-remote", "E2-path", "E3-root-path", "E4-windows-path"],
    )
    def test_base_slug_uses_last_segment(self, identity: RepoIdentity, expected: str) -> None:
        """E1, E2, E3, E4: base_slug は identity_key の最終セグメントを使い、空なら FALLBACK_SLUG になる。

        Windows の repo root（`\\` 区切り）もディレクトリ名だけを使い、利用者名を含むパス全体をスラッグにしない。
        """
        assert base_slug(identity) == expected


class TestFindRepoRoot:
    """repo root 解決のテスト。"""

    def test_subdirectory_worktree_and_default_cwd_resolve_to_main_root(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """F1, F2, F3: サブディレクトリ・git worktree・cwd 省略（プロセスの作業ディレクトリ）のいずれも本体のルートになる。"""
        root = _make_repo(tmp_path / "main")
        nested = root / "a" / "b"
        nested.mkdir(parents=True)
        worktree = tmp_path / "wt"
        _git("worktree", "add", "-b", "feature", str(worktree), cwd=root)
        monkeypatch.chdir(nested)
        expected = os.path.realpath(root)
        assert [find_repo_root(nested), find_repo_root(worktree), find_repo_root(None)] == [expected] * 3

    def test_bare_repo_and_non_repo_resolve_to_themselves(self, tmp_path: Path) -> None:
        """F4, F5: bare リポジトリは git dir 自身を、git リポジトリでなければ cwd 自身の絶対パスを返す。"""
        bare = tmp_path / "bare.git"
        bare.mkdir()
        _git("init", "--bare", cwd=bare)
        plain = tmp_path / "plain"
        plain.mkdir()
        assert find_repo_root(bare) == os.path.realpath(bare)
        assert find_repo_root(plain) == os.path.realpath(plain)


class TestFindWorkTreeRoot:
    """find_work_tree_root: worktree は本体ではなく自身へ、リポジトリ外は cwd 自身へ解決する。"""

    def test_subdirectory_worktree_default_cwd_and_plain_directory(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """G1, G2, G3, G4: サブディレクトリは作業ツリーのルート、worktree は自身、cwd 省略はプロセスの作業ディレクトリ、git 外は自身になること。"""
        root = _make_repo(tmp_path / "main")
        nested = root / "pkg"
        nested.mkdir()
        worktree = tmp_path / "wt"
        _git("worktree", "add", "-b", "feature", str(worktree), cwd=root)
        plain = tmp_path / "plain"
        plain.mkdir()
        monkeypatch.chdir(nested)
        assert [find_work_tree_root(nested), find_work_tree_root(worktree), find_work_tree_root(None)] == [
            os.path.realpath(root),
            os.path.realpath(worktree),
            os.path.realpath(root),
        ]
        assert find_work_tree_root(plain) == os.path.realpath(plain)


class TestDetectRepoIdentity:
    """identity_key 確定のテスト。"""

    @pytest.mark.parametrize(
        ("remote", "identity_key", "remote_url"),
        [
            ("git@github.com:o/claq-dev.git", "github.com/o/claq-dev", "github.com:o/claq-dev.git"),
            (f"https://user:{_GITHUB_PAT}@github.com/o/r.git", "github.com/o/r", "https://github.com/o/r.git"),
            (None, None, None),
        ],
        ids=["H1-scp-userinfo", "H2-https-credential", "H3-no-origin"],
    )
    def test_identity_from_remote(
        self, tmp_path: Path, remote: str | None, identity_key: str | None, remote_url: str | None
    ) -> None:
        """H1, H2, H3: remote があれば正規化 remote が identity_key、userinfo を除いた URL が remote_url になる。

        remote（origin）が無ければ read_remote_url は None で、repo root の絶対パスが identity_key になる。
        """
        root = _make_repo(tmp_path / "main", remote=remote)
        real_root = os.path.realpath(root)
        assert read_remote_url(str(root)) == remote
        assert detect_repo_identity(root) == RepoIdentity(identity_key or real_root, real_root, remote_url)

    def test_drops_unusable_remote(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """H4: 正規化して空になる remote は台帳に残さずパス識別へ落とす。"""
        root = os.path.realpath(_make_repo(tmp_path / "main"))
        monkeypatch.setattr(repo_identity, "read_remote_url", lambda _root: "file:///")
        assert detect_repo_identity(root) == RepoIdentity(root, root, None)

    def test_non_repo_uses_cwd(self, tmp_path: Path) -> None:
        """H5: git リポジトリでなければ cwd の絶対パスで識別する。"""
        plain = tmp_path / "plain"
        plain.mkdir()
        real = os.path.realpath(plain)
        assert detect_repo_identity(plain) == RepoIdentity(real, real, None)


class TestResolveRepo:
    """DB を絡めたスラッグ採番と upsert のテスト。"""

    def test_registers_once_and_reresolves_from_main_and_worktree(self, tmp_path: Path, db: Database) -> None:
        """I1, I2: 初出は素のスラッグで登録し、再解決・worktree からの解決は同じ行（id・first_seen_at）を返す。"""
        root = _make_repo(tmp_path / "claq-dev", remote="git@github.com:aokumablue/claq-dev.git")
        worktree = tmp_path / "wt"
        _git("worktree", "add", "-b", "feature", str(worktree), cwd=root)
        first = resolve_repo(root, db)
        assert (first.id, first.identity_key, first.remote_url, first.root_path) == (
            "claq-dev",
            "github.com/aokumablue/claq-dev",
            "github.com:aokumablue/claq-dev.git",
            os.path.realpath(root),
        )
        for again in (resolve_repo(root, db), resolve_repo(worktree, db)):
            assert (again.id, again.identity_key, again.remote_url, again.root_path, again.first_seen_at) == (
                first.id,
                first.identity_key,
                first.remote_url,
                first.root_path,
                first.first_seen_at,
            )
        assert len(db.list_repos()) == 1

    @pytest.mark.parametrize("with_remote", [True, False], ids=["I3-remote", "I3-no-remote"])
    def test_same_directory_name_gets_suffix(self, tmp_path: Path, db: Database, with_remote: bool) -> None:
        """I3: 同名ディレクトリの別リポジトリは（remote 無しでもパス識別で）別行になり -2, -3 が付く。"""
        roots = [
            _make_repo(tmp_path / owner / "app", remote=f"git@github.com:{owner}/app.git" if with_remote else None)
            for owner in ("one", "two", "three")
        ]
        assert [resolve_repo(root, db).id for root in roots] == ["app", "app-2", "app-3"]
        assert len(db.list_repos()) == 3

    def test_adding_changing_and_removing_remote_keeps_repo_id_and_knowledge(
        self, tmp_path: Path, db: Database
    ) -> None:
        """I4: remote の追加・変更・削除で identity_key が変わっても id を引き継ぎ、知識が到達可能なままであること。

        引き継がないと、remote 無しで登録済みのリポジトリに ``git remote add origin``
        したとき identity_key が repo root パスから ``github.com/o/r`` へ変わり、
        別リポジトリ扱いで ``-2`` 付きの新 id を採番する。その結果、元の id
        配下の ``scope='repo'`` 知識が全件 SessionStart 注入から静かに消える
        （DB には残るが到達不能）。ホスティング移行（GitHub -> GitLab）や remote
        削除でも identity_key は変わるため、追加と同じ経路で救う必要がある。

        id 一致だけでは不十分なので、知識が実際に引けるところまで確認する。
        """
        root = _make_repo(tmp_path / "app")
        before = resolve_repo(root, db)
        db.upsert_knowledge(
            _make_knowledge(key="repo-card", scope="repo", repo_id=before.id, title="repo スコープの知識")
        )
        steps = [
            (("remote", "add", "origin", "git@github.com:owner/app.git"), "github.com/owner/app"),
            (("remote", "set-url", "origin", "git@gitlab.com:owner/app.git"), "gitlab.com/owner/app"),
            (("remote", "remove", "origin"), os.path.realpath(root)),
        ]
        for git_args, identity_key in steps:
            _git(*git_args, cwd=root)
            after = resolve_repo(root, db)
            assert (after.id, after.identity_key) == (before.id, identity_key)
            assert len(db.list_repos()) == 1
            # 到達可能性そのものを確認する（id 一致だけでは実害の解消を示せない）。
            reachable = db.list_knowledge(scope="repo", repo_id=after.id, status="active")
            assert [row.key for row in reachable] == ["repo-card"]

    def test_identity_migration_does_not_merge_distinct_repos(self, tmp_path: Path, db: Database) -> None:
        """I5: root_path が違うリポジトリは remote 追加後も別行のままであること。

        移行判定が root_path 一致に限定されており、無関係なリポジトリを
        巻き込まないことの固定。
        """
        first_root = _make_repo(tmp_path / "one" / "app")
        second_root = _make_repo(tmp_path / "two" / "app")
        first = resolve_repo(first_root, db)
        second = resolve_repo(second_root, db)

        _git("remote", "add", "origin", "git@github.com:one/app.git", cwd=first_root)
        migrated = resolve_repo(first_root, db)

        assert migrated.id == first.id
        assert resolve_repo(second_root, db).id == second.id
        assert len(db.list_repos()) == 2

    def test_existing_identity_key_wins_over_path_match(self, tmp_path: Path, db: Database) -> None:
        """I6: 目的の identity_key を持つ行があれば、そちらの id を返すこと。

        判定順（identity_key 一致を先に見る）の固定。逆順だと
        ``UNIQUE(identity_key)`` 違反へ到達しうる。
        """
        root = _make_repo(tmp_path / "app")
        path_row = resolve_repo(root, db)
        # 同じ root_path を持つ別行を、目的の identity_key で先に登録しておく。
        db.upsert_repo(_repo_row("preexisting", "github.com/owner/app", os.path.realpath(root)))

        _git("remote", "add", "origin", "git@github.com:owner/app.git", cwd=root)
        resolved = resolve_repo(root, db)

        assert resolved.id == "preexisting"
        assert resolved.id != path_row.id
        assert len(db.list_repos()) == 2
