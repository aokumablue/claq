# デシジョンテーブル
#
# A. 軸: テストが読む更新対象と version-up.sh の定義
# | ID | 対象                                   | 期待値     | 備考                          |
# |----|----------------------------------------|------------|-------------------------------|
# | A1 | _VERSION_FILES と埋め込み Python の paths | 完全一致 | 片側だけ増えると bump されない |
#
# B. 関数: scripts/version-up.sh の引数解析（シェル部）
# | ID | 引数                                     | 期待値                                   | 備考 |
# |----|------------------------------------------|------------------------------------------|------|
# | B1 | --help / -h                              | usage を stdout、0                       |      |
# | B2 | --version / --bump が末尾で値なし        | 「requires a value」、1                  |      |
# | B3 | `-` 始まりの未知の引数                   | 「unknown argument」、1                  |      |
# | B4 | 位置引数・`--` の後の引数                | 「unexpected argument」、1               |      |
# | B5 | --version と --bump の両方               | 「mutually exclusive」、1                |      |
# | B6 | どちらも無い                             | 「--version or --bump is required」、1   |      |
# | B7 | --version が X.Y.Z でない                | 「invalid version format」、1            |      |
# | B8 | --bump が major / minor / patch 以外     | 「invalid bump part」、1                 |      |
# | B9 | PATH に python3 が無い                   | 「python3 is required」、1               |      |
#
# C. 関数: scripts/version-up.sh の更新処理（埋め込み Python）と bump-*.sh
# | ID | 状態                                             | 期待値                                         | 備考                      |
# |----|--------------------------------------------------|------------------------------------------------|---------------------------|
# | C1 | 3 箇所が一致・--version X.Y.Z                    | 3 箇所を更新し「Updated version」、0           |                           |
# | C2 | bump-major / minor / patch.sh                    | 該当部を 1 進め下位を 0 にして 3 箇所を更新     |                           |
# | C3 | 3 箇所の版が事前に不一致                         | 「version mismatch before update」、更新しない |                           |
# | C4 | 更新対象ファイルが無い / 通常ファイルでない       | 「required file …」、1                         |                           |
# | C5 | pyproject の project.version が無い              | 「version field not found」、1                 |                           |
# | C6 | marketplace の plugins[0].version が無い         | 「version field missing」、1                   |                           |
# | C7 | --bump で現在の版が X.Y.Z でない                 | 「current version is not X.Y.Z」、1            |                           |
# | C8 | pyproject に `version = ` 行が 2 つ              | 「exactly one version field」、1               |                           |

"""version-up.sh と bump-*.sh のテスト。"""

from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import tomllib
from collections.abc import Callable
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO_ROOT / "scripts" / "version-up.sh"

# version-up.sh に埋め込まれた Python heredoc（`<<'PY'` … `PY`）の抽出パターン。
_PY_HEREDOC_RE = re.compile(r"(?m)^python3 - .*<<'PY'\n(.*?)\n^PY$", re.DOTALL)


def _relative_path(expr: ast.expr) -> Path:
    """``repo_root / "a" / "b"`` という ``/`` 連鎖の文字列リテラルを、repo_root 相対の Path へ組み立てる。"""
    parts: list[str] = []
    while isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Div):
        assert isinstance(expr.right, ast.Constant), "パス片が文字列リテラルではない"
        parts.append(expr.right.value)
        expr = expr.left
    assert isinstance(expr, ast.Name), "パスが repo_root 起点ではない"
    assert expr.id == "repo_root", "パスが repo_root 起点ではない"
    return Path(*reversed(parts))


def _assigns_paths(node: ast.AST) -> bool:
    """node が ``paths`` への代入文かを返す。"""
    return isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "paths" for t in node.targets)


def _extract_script_version_targets() -> frozenset[Path]:
    """version-up.sh の埋め込み Python の ``paths = {...}`` を ``ast`` で読み、更新対象の相対パスを返す。

    スクリプト本体を直接読むので、手で複製した ``_VERSION_FILES`` と定義がずれた瞬間に食い違いが露見する。
    """
    match = _PY_HEREDOC_RE.search(_SCRIPT.read_text(encoding="utf-8"))
    assert match is not None, "version-up.sh の Python heredoc を抽出できない"
    assignments = [node for node in ast.walk(ast.parse(match.group(1))) if _assigns_paths(node)]
    assert assignments, "version-up.sh に paths = {...} が見つからない"
    targets: set[Path] = set()
    for assignment in assignments:
        assert isinstance(assignment.value, ast.Dict), "paths が dict リテラルではない"
        targets.update(_relative_path(value) for value in assignment.value.values)
    return frozenset(targets)


# `_read_versions` がフォーマット別（toml / json / json 入れ子）に
# 読むため、順序と対応関係を持つタプルとして保持する。スクリプト側の定義との
# 一致は `test_version_files_match_script_targets` が機械的に強制する。
_VERSION_FILES = (
    Path("pyproject.toml"),
    Path("plugins/claq/.claude-plugin/plugin.json"),
    Path(".claude-plugin/marketplace.json"),
)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """version-up.sh・bump-*.sh と 3 つの更新対象だけを複製した最小リポジトリ。"""
    repo_root = tmp_path / "repo"
    bump_scripts = (Path(f"scripts/bump-{part}.sh") for part in ("major", "minor", "patch"))
    for rel in (Path("scripts/version-up.sh"), *bump_scripts, *_VERSION_FILES):
        (repo_root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(_REPO_ROOT / rel, repo_root / rel)
    return repo_root


def _run_script(repo_root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """指定したリポジトリで version-up.sh を実行する。"""
    return subprocess.run(
        ["bash", str(repo_root / "scripts" / "version-up.sh"), *args],
        cwd=repo_root,
        capture_output=True,
        check=False,
        text=True,
    )


def _read_versions(repo_root: Path) -> tuple[str, str, str]:
    """3つのバージョン値を _VERSION_FILES の順で読む。"""
    pyproject, plugin, marketplace = ((repo_root / rel).read_text(encoding="utf-8") for rel in _VERSION_FILES)
    return (
        tomllib.loads(pyproject)["project"]["version"],
        json.loads(plugin)["version"],
        json.loads(marketplace)["plugins"][0]["version"],
    )


def _next_patch(version: str) -> str:
    """パッチ番号を 1 つ進めた X.Y.Z を返す。"""
    major_minor, patch = version.rsplit(".", 1)
    return f"{major_minor}.{int(patch) + 1}"


def test_version_files_match_script_targets() -> None:
    """A1: テストの更新対象リストが version-up.sh の定義と完全一致すること。

    片側だけ増えると、増えた側のファイルが「一度も bump されない」まま緑で
    通り続ける。抽出器そのものが空を返して表明が空振りする事故を防ぐため、
    件数の下限も同時に確認する。
    """
    extracted = _extract_script_version_targets()
    assert len(extracted) >= 3, f"抽出結果が少なすぎる（抽出器の破損を疑う）: {extracted}"
    assert set(_VERSION_FILES) == extracted


@pytest.mark.parametrize(
    ("args", "ok", "message"),
    [
        (["--help"], True, "Usage: bash scripts/version-up.sh (--version X.Y.Z | --bump major|minor|patch)"),
        (["-h"], True, "Usage: bash scripts/version-up.sh"),
        (["--version"], False, "--version requires a value"),
        (["--bump"], False, "--bump requires a value"),
        (["--bogus"], False, "unknown argument: --bogus"),
        (["stray"], False, "unexpected argument: stray"),
        (["--bump", "patch", "--", "stray"], False, "unexpected argument: stray"),
        (["--bump", "patch", "--version", "9.9.9"], False, "--version and --bump are mutually exclusive"),
        ([], False, "--version or --bump is required"),
        (["--version", "{current}-beta"], False, "invalid version format"),
        (["--bump", "build"], False, "invalid bump part: build"),
    ],
    ids=[
        "B1-help", "B1-short-help", "B2-version-without-value", "B2-bump-without-value", "B3-unknown-flag",
        "B4-positional", "B4-after-double-dash", "B5-both-modes", "B6-no-mode", "B7-non-semver", "B8-unknown-bump-part",
    ],
)
def test_version_up_arguments_without_update(repo: Path, args: list[str], ok: bool, message: str) -> None:
    """B1, B2, B3, B4, B5, B6, B7, B8: --help は usage を stdout へ、不正な引数は拒否を stderr へ出し、どちらも版を変えない。"""
    current = _read_versions(repo)[0]

    result = _run_script(repo, *(arg.format(current=current) for arg in args))

    assert (result.returncode == 0) is ok, result.stderr
    assert message in (result.stdout if ok else result.stderr)
    assert _read_versions(repo) == (current,) * 3


def test_version_up_requires_python3(repo: Path, tmp_path: Path) -> None:
    """B9: PATH に python3 が無ければ、更新せず「python3 is required」で失敗する。"""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for tool in ("bash", "dirname"):
        located = shutil.which(tool)
        assert located is not None
        (bin_dir / tool).symlink_to(located)
    current = _read_versions(repo)[0]

    result = subprocess.run(
        [str(bin_dir / "bash"), str(repo / "scripts" / "version-up.sh"), "--bump", "patch"],
        capture_output=True,
        check=False,
        text=True,
        env={"PATH": str(bin_dir)},
    )

    assert result.returncode == 1
    assert "python3 is required" in result.stderr
    assert _read_versions(repo) == (current,) * 3


def test_bump_version_updates_all_targets(repo: Path) -> None:
    """C1: 3 箇所のバージョンを同時に更新できる。"""
    next_version = _next_patch(_read_versions(repo)[0])

    result = _run_script(repo, "--version", next_version)

    assert result.returncode == 0, result.stderr
    assert f"[version-up] Updated version to {next_version}" in result.stdout
    assert _read_versions(repo) == (next_version,) * 3


@pytest.mark.parametrize(
    ("part", "expected"),
    [("major", "{x}.0.0"), ("minor", "{major}.{y}.0"), ("patch", "{major}.{minor}.{z}")],
    ids=["C2-major", "C2-minor", "C2-patch"],
)
def test_bump_script_increments_the_named_part(repo: Path, part: str, expected: str) -> None:
    """C2: bump-<part>.sh は現在の版の該当部を 1 つ進め、下位を 0 に戻して 3 箇所を更新する。"""
    major, minor, patch = (int(n) for n in _read_versions(repo)[0].split("."))
    next_version = expected.format(major=major, minor=minor, x=major + 1, y=minor + 1, z=patch + 1)

    result = subprocess.run(
        ["bash", str(repo / "scripts" / f"bump-{part}.sh")], capture_output=True, check=False, text=True
    )

    assert result.returncode == 0, result.stderr
    assert _read_versions(repo) == (next_version,) * 3


def test_bump_version_rejects_preexisting_version_drift(repo: Path) -> None:
    """C3: 事前に version が不一致なら更新せず失敗する。"""
    current = _read_versions(repo)[0]
    plugin_json = repo / _VERSION_FILES[1]
    drifted = plugin_json.read_text(encoding="utf-8").replace(f'"{current}"', '"0.0.99"', 1)
    plugin_json.write_text(drifted, encoding="utf-8")

    result = _run_script(repo, "--version", _next_patch(current))

    assert result.returncode != 0
    assert "version mismatch before update" in result.stderr
    assert _read_versions(repo) == (current, "0.0.99", current)


def _replace_marketplace(repo_root: Path) -> None:
    """marketplace.json から plugins[0].version を消す。"""
    path = repo_root / _VERSION_FILES[2]
    data = json.loads(path.read_text(encoding="utf-8"))
    del data["plugins"][0]["version"]
    path.write_text(json.dumps(data), encoding="utf-8")


def _edit_pyproject(old: str, new: str) -> Callable[[Path], None]:
    """pyproject.toml の ``old`` を最初の 1 箇所だけ ``new`` に置き換える変更を返す。"""

    def _edit(repo_root: Path) -> None:
        """repo_root の pyproject.toml を書き換える。"""
        path = repo_root / _VERSION_FILES[0]
        path.write_text(path.read_text(encoding="utf-8").replace(old, new, 1), encoding="utf-8")

    return _edit


def _set_all_versions(version: str) -> Callable[[Path], None]:
    """3 箇所の版を ``version`` に揃える変更を返す。"""

    def _edit(repo_root: Path) -> None:
        """repo_root の 3 箇所の版を書き換える。"""
        current = _read_versions(repo_root)[0]
        for rel in _VERSION_FILES:
            path = repo_root / rel
            path.write_text(path.read_text(encoding="utf-8").replace(f'"{current}"', f'"{version}"'), encoding="utf-8")

    return _edit


def _remove_plugin_json(repo_root: Path) -> None:
    """plugin.json を消す。"""
    (repo_root / _VERSION_FILES[1]).unlink()


def _plugin_json_as_directory(repo_root: Path) -> None:
    """plugin.json を同名のディレクトリに置き換える。"""
    path = repo_root / _VERSION_FILES[1]
    path.unlink()
    path.mkdir()


@pytest.mark.parametrize(
    ("mutate", "args", "message"),
    [
        (_remove_plugin_json, ["--bump", "patch"], "required file not found"),
        (_plugin_json_as_directory, ["--bump", "patch"], "required file is not a regular file"),
        (_edit_pyproject('version = "', 'release = "'), ["--bump", "patch"], "version field not found"),
        (_replace_marketplace, ["--bump", "patch"], "version field missing from one of the version sources"),
        (_set_all_versions("1.0"), ["--bump", "patch"], "current version is not X.Y.Z: 1.0"),
        (_edit_pyproject("[project]", '[tool.other]\nversion = "x"\n\n[project]'), ["--version", "9.9.9"], "exactly one version field"),
    ],
    ids=[
        "C4-file-missing", "C4-not-regular-file", "C5-pyproject-without-version", "C6-marketplace-without-version",
        "C7-current-not-semver", "C8-two-version-lines",
    ],
)
def test_version_up_rejects_broken_sources(
    repo: Path, mutate: Callable[[Path], None], args: list[str], message: str
) -> None:
    """C4, C5, C6, C7, C8: 更新対象の欠落・版の欠落・X.Y.Z でない現在版・版の行が 2 つあるときは、書き込まず失敗する。"""
    mutate(repo)
    before = {rel: (repo / rel).read_bytes() for rel in _VERSION_FILES if (repo / rel).is_file()}

    result = _run_script(repo, *args)

    assert result.returncode == 1
    assert message in result.stderr
    assert {rel: (repo / rel).read_bytes() for rel in before} == before
