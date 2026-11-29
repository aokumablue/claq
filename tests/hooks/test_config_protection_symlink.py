# デシジョンテーブル
#
# A. 軸: symlink 経由の書込み先 × Edit/Write（claq.hooks.config_protection.main）
# | ID | 書込み先                       | symlink の実体            | 期待値 | 備考                                             |
# |----|--------------------------------|---------------------------|--------|--------------------------------------------------|
# | A1 | symlink                        | 保護 basename（.ruff.toml） | exit 2 | 実体の basename で判定する                     |
# | A2 | symlink                        | 保護対象でない            | exit 0 |                                                  |
# | A3 | 壊れた symlink                 | 存在しない                | exit 0 | 解決不能は生パスの basename へ倒し、落ちない     |
# | A4 | 保護 basename を直接指定       | -                         | exit 2 | symlink を介さない基本形の回帰防止               |
#
# B. 軸: symlink 経由の書込み先 × Bash（claq.hooks.bash_config_protection.find_protected_write）
# | ID | 書込みの形           | symlink の実体                  | 期待値                 | 備考                                   |
# |----|----------------------|---------------------------------|------------------------|----------------------------------------|
# | B1 | リダイレクト・tee    | 保護 basename（.ruff.toml）     | 実体の basename を返す |                                        |
# | B2 | リダイレクト         | 保護対象でない                  | None                   |                                        |
# | B3 | リダイレクト         | リポジトリ外の保護 basename     | None                   | repo スコープの契約（ADR: 解決できたリポジトリ外は allow） |
# | B4 | リダイレクト         | 存在しない（壊れた symlink）    | None                   |                                        |

"""config_protection / bash_config_protection の symlink 経由バイパス回帰テスト。

`alias -> pyproject.toml` のような symlink 経由の書込みは、raw path の
basename（``alias``）だけを見る判定をすり抜ける。
両モジュールが `hook_common.resolve_effective_target` で実体 path を解決
してから basename 判定することを、Edit/Write（`config_protection`）と
Bash 直接書込み（`bash_config_protection`）の両経路で確認する（横断軸のファイル）。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from claq.hooks import bash_config_protection

from ._support import _repo_scope as _repo_scope
from ._support import _run, _write


def _link(tmp_path: Path, link: str, target: str, *, target_exists: bool = True) -> None:
    """repo ルート（tmp_path）に ``link -> target`` を作る。target_exists が偽なら壊れた symlink にする。"""
    if target_exists:
        (tmp_path / target).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / target).write_text("", encoding="utf-8")
    (tmp_path / link).symlink_to(tmp_path / target)


@pytest.mark.parametrize(
    ("file_path", "target", "target_exists", "expected"),
    [
        pytest.param("alias-file", ".ruff.toml", True, 2, id="A1-symlink-to-protected"),
        pytest.param("alias-safe", "README.md", True, 0, id="A2-symlink-to-unprotected"),
        # 壊れた symlink は解決不能として raw basename にフォールバックし、クラッシュしない。
        pytest.param("broken-link", "does-not-exist", False, 0, id="A3-broken-symlink"),
        # symlink を介さない直接 path 指定は deny する（回帰防止）。
        pytest.param(".ruff.toml", None, False, 2, id="A4-direct-protected-path"),
    ],
)
def test_write_through_symlink(
    file_path: str,
    target: str | None,
    target_exists: bool,
    expected: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A1, A2, A3, A4: Edit/Write 経路は symlink の実体 basename で保護判定する。"""
    if target is not None:
        _link(tmp_path, file_path, target, target_exists=target_exists)

    assert _run("config_protection", _write(file_path), monkeypatch) == expected


@pytest.mark.parametrize(
    ("command", "link", "target", "target_exists", "expected"),
    [
        pytest.param("printf x > alias-file", "alias-file", ".ruff.toml", True, ".ruff.toml", id="B1-redirect"),
        pytest.param("tee alias-tee <<< 'x'", "alias-tee", ".ruff.toml", True, ".ruff.toml", id="B1-tee"),
        pytest.param("printf x > alias-safe", "alias-safe", "notes.txt", True, None, id="B2-unprotected-target"),
        # repo スコープの契約を維持: 解決後 target がリポジトリ外なら allow。
        pytest.param(
            "printf x > alias-outside",
            "alias-outside",
            "../outside-repo-root-fixture/.ruff.toml",
            True,
            None,
            id="B3-target-outside-repo-root",
        ),
        pytest.param("printf x > broken-link", "broken-link", "does-not-exist", False, None, id="B4-broken-symlink"),
    ],
)
def test_bash_write_through_symlink(
    command: str, link: str, target: str, target_exists: bool, expected: str | None, tmp_path: Path
) -> None:
    """B1, B2, B3, B4: Bash 直接書込み経路も symlink の実体で保護判定し、実体の basename を返す。"""
    _link(tmp_path, link, target, target_exists=target_exists)

    assert bash_config_protection.find_protected_write(command) == expected
