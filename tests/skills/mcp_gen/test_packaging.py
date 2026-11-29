# デシジョンテーブル
#
# A. 関数: smoke_static.local_modules（_imported_names・_local_entry・_sources を含む）
# | ID | server.py から辿る import                       | 期待値                         | 備考                              |
# |----|-------------------------------------------------|--------------------------------|-----------------------------------|
# | A1 | `import a.b` / `from a import x`                | 先頭の名前 a を辿る            | Import / ImportFrom               |
# | A2 | 関数の中の import                               | 辿る                           | ast.walk                          |
# | A3 | 相対 import                                     | 辿らない                       | `node.level == 0`                 |
# | A4 | `__init__.py` のあるパッケージ                  | 名前を返し、配下の全ファイルを辿る | `_local_entry` の 1 番目        |
# | A5 | `名前.py`                                       | `名前.py` を返す               | `_local_entry` の 2 番目          |
# | A6 | 名前空間パッケージ（ディレクトリだけ）          | 名前を返す                     | `_local_entry` の 3 番目          |
# | A7 | 生成先に無い名前（標準ライブラリ・依存）        | 無視                           | `_local_entry` が None            |
# | A8 | パッケージ配下の `__pycache__` の .py           | 辿らない                       | `_sources`                        |
# | A9 | どこからも import されないファイル              | 含めない                       |                                   |
#
# B. 関数: smoke_static.packaging_gaps
# | ID | only-include                                      | 期待値                       | 備考                     |
# |----|---------------------------------------------------|------------------------------|--------------------------|
# | B1 | 届くモジュールを全て列挙                          | `[]`                         |                          |
# | B2 | `./` 付き・末尾 `/` 付き、nspkg を欠く            | `["nspkg"]`                  | PurePosixPath で正規化   |
# | B3 | `"."`                                             | `[]`                         | 祖先のディレクトリが覆う |
# | B4 | パッケージの一部のファイルだけ                    | パッケージ名                 | 配下の全 .py を要求      |
# | B5 | パッケージの全ファイルを個別に列挙                | `[]`                         |                          |
# | B6 | 空の配列                                          | 全モジュールを名前順         |                          |
# | B7 | 書かれていない                                    | 直し方を添えた AssertionError | 文字列の配列でない      |
#
# C. 関数: smoke_check.test_packaging_includes_local_modules
# | ID | smoke_check.py の隣の pyproject.toml | 期待値                     | 備考 |
# |----|--------------------------------------|----------------------------|------|
# | C1 | 無い                                 | SKIP                       |      |
# | C2 | 足りない要素がある                   | 名指しで落とす             |      |
# | C3 | 足りている                           | 通る                       |      |
#
# D. 軸: スケルトンの pyproject.toml.template と SKILL.md の手順
# | ID | 対象                                   | 期待値                                                      | 備考 |
# |----|----------------------------------------|-------------------------------------------------------------|------|
# | D1 | 共通スケルトン                         | server.py から届くモジュールは全て only-include にある      |      |
# | D2 | 重ね合わせ                             | template に無い分は SKILL.md が足させる名前と一致           |      |
# | D3 | 重ね合わせた生成先                     | 足さなければ adapters.py と facade が不足、足せば不足なし   |      |
# | D4 | smoke 用の 3 モジュール                | 届かず、only-include にも SKILL.md の名前にも無い           |      |
# | D5 | 同梱するモジュールのサードパーティ import | 全て dependencies にある（template・重ね合わせ）          |      |

"""同梱するファイル（pyproject.toml の only-include）と、直接依存の宣言の検査のテスト。"""

from __future__ import annotations

import ast
import json
import re
import shutil
import sys
import tomllib
import types
import unittest
from pathlib import Path

import pytest

from ._support import _MINIMAL_SETTINGS, _OVERLAY, _SKILL_DIR, _TEMPLATE, _load_smoke_check

_TEMPLATE_PYPROJECT = (_TEMPLATE / "pyproject.toml.template").read_text(encoding="utf-8")


def _write(root: Path, files: dict[str, str]) -> Path:
    """root の下に、相対パス → 中身の対応でファイルを書き、root を返す。"""
    for name, content in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(content, encoding="utf-8")
    return root


def _pyproject(only_include: list[str] | None) -> str:
    """only-include（None なら書かない）だけを持つ pyproject.toml の中身を作る。"""
    wheel = "" if only_include is None else f"only-include = {json.dumps(only_include)}\n"
    return f'[project]\nname = "x"\n\n[tool.hatch.build.targets.wheel]\n{wheel}sources = ["."]\n'


class TestPackaging:
    """pyproject.toml の only-include が、server.py から届くローカルのモジュールを覆うかの検査。"""

    _TREE = {
        "server.py": "from __future__ import annotations\nimport json\nimport mcp.server\nfrom guard import x\nimport pkg.sub as sub\nimport nspkg\n",
        "guard.py": "def x() -> None:\n    import helper\n",
        "helper.py": "",
        "pkg/__init__.py": "from . import sub\n",
        "pkg/sub.py": "from other import y\n",
        "pkg/__pycache__/stale.py": "import ghost\n",
        "other.py": "",
        "ghost.py": "",
        "unused.py": "",
        "nspkg/mod.py": "",
        "smoke_check.py": "",
        "smoke_static.py": "",
    }

    def test_local_modules_follow_imports(self, smoke_static: types.ModuleType, tmp_path: Path) -> None:
        """A1, A2, A3, A4, A5, A6, A7, A8, A9: server.py から import をたどり、生成先のモジュール・パッケージ（配下も）を集め、外部・相対・__pycache__ は追わない。"""
        root = _write(tmp_path, self._TREE)
        assert smoke_static.local_modules(root) == {"server.py", "guard.py", "helper.py", "pkg", "other.py", "nspkg"}

    @pytest.mark.parametrize(
        ("only_include", "gaps"),
        [
            (["server.py", "guard.py", "helper.py", "pkg", "other.py", "nspkg"], []),
            (["./server.py", "guard.py", "./helper.py", "pkg/", "other.py"], ["nspkg"]),
            (["."], []),
            (["server.py", "guard.py", "helper.py", "pkg/__init__.py", "other.py", "nspkg/mod.py"], ["pkg"]),
            (["server.py", "guard.py", "helper.py", "pkg/__init__.py", "pkg/sub.py", "other.py", "nspkg"], []),
            ([], ["guard.py", "helper.py", "nspkg", "other.py", "pkg", "server.py"]),
        ],
        ids=["B1-all", "B2-normalized", "B3-root-dir", "B4-partial-package", "B5-package-files", "B6-empty"],
    )
    def test_packaging_gaps(self, smoke_static: types.ModuleType, tmp_path: Path, only_include: list[str], gaps: list[str]) -> None:
        """B1, B2, B3, B4, B5, B6: ./ と末尾の / を正規化し、ディレクトリの要素は配下を覆うものとして、足りない要素を名前順に返す。"""
        root = _write(tmp_path, {**self._TREE, "pyproject.toml": _pyproject(only_include)})
        assert smoke_static.packaging_gaps(root) == gaps

    def test_packaging_gaps_need_only_include(self, smoke_static: types.ModuleType, tmp_path: Path) -> None:
        """B7: only-include が無ければ同梱するファイルを確かめられないので、直し方を添えて落とす。"""
        root = _write(tmp_path, {**self._TREE, "pyproject.toml": _pyproject(None)})
        with pytest.raises(AssertionError, match="only-include") as missing:
            smoke_static.packaging_gaps(root)
        assert "guard.py" in str(missing.value)

    def test_check_skips_without_pyproject(self, smoke_check: types.ModuleType) -> None:
        """C1: smoke_check.py の隣に pyproject.toml が無ければ SKIP する（スケルトン自身は .template しか持たない）。"""
        with pytest.raises(unittest.SkipTest, match="pyproject.toml"):
            smoke_check.test_packaging_includes_local_modules()

    def test_check_uses_its_own_directory(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """C2, C3: 検査は smoke_check.py のディレクトリで閉包を測り、足りなければ名指しで落とす。"""
        root = _write(tmp_path, {**self._TREE, "pyproject.toml": _pyproject(["server.py", "guard.py", "helper.py", "pkg", "other.py"])})
        shutil.copyfile(_TEMPLATE / "smoke_check.py", root / "smoke_check.py")
        module = _load_smoke_check(monkeypatch, _MINIMAL_SETTINGS, root / "smoke_check.py")
        with pytest.raises(AssertionError, match=r"\['nspkg'\]"):
            module.test_packaging_includes_local_modules()
        (root / "pyproject.toml").write_text(_pyproject(["server.py", "guard.py", "helper.py", "pkg", "other.py", "nspkg"]), encoding="utf-8")
        module.test_packaging_includes_local_modules()


def _only_include(pyproject_text: str) -> list[str]:
    """pyproject.toml の中身から [tool.hatch.build.targets.wheel] の only-include を読む。"""
    return tomllib.loads(pyproject_text)["tool"]["hatch"]["build"]["targets"]["wheel"]["only-include"]


def _overlay_additions() -> list[str]:
    """SKILL.md の手順 2 から、重ね合わせたときに only-include に足す名前を書かれた順に抜き出す（正本は SKILL.md）。"""
    text = (_SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    sentence = re.search(r"重ね合わせたなら\s*`only-include`\s*に(.+?)を足す。", text, re.DOTALL)
    assert sentence, "SKILL.md の手順 2 に「重ね合わせたなら `only-include` に ... を足す。」がありません"
    names = re.findall(r'`"([^"`]+)"`', sentence.group(1))
    assert names, sentence.group(0)
    return names


def _merged_skeleton(destination: Path) -> Path:
    """destination に template を複製し、facade-overlay を上書きで重ねた生成先を作る（SKILL.md の手順 2 と同じ重ね方）。"""
    shutil.copytree(_TEMPLATE, destination, dirs_exist_ok=True)
    shutil.copytree(_OVERLAY, destination, dirs_exist_ok=True)
    return destination


class TestSkeletonPackaging:
    """スケルトンの pyproject.toml.template と SKILL.md の手順が、import の閉包を同梱する。"""

    def test_template_closure_is_included(self, smoke_static: types.ModuleType) -> None:
        """D1: 共通スケルトンの server.py から届くモジュールは、全て template の only-include にある。"""
        assert smoke_static.local_modules(_TEMPLATE) <= set(_only_include(_TEMPLATE_PYPROJECT))

    def test_overlay_adds_exactly_skill_names(self, smoke_static: types.ModuleType, tmp_path: Path) -> None:
        """D2: 重ね合わせの server.py から届くモジュールのうち template に無いものは、SKILL.md が足させる名前と一致する。"""
        root = _merged_skeleton(tmp_path / "dest")
        added = smoke_static.local_modules(root) - set(_only_include(_TEMPLATE_PYPROJECT))
        assert added == set(_overlay_additions())

    def test_merged_tree_gaps(self, smoke_static: types.ModuleType, tmp_path: Path) -> None:
        """D3: 重ね合わせた生成先で、SKILL.md の名前を足せば不足なし、足さなければ adapters.py と facade が足りない。"""
        root = _merged_skeleton(tmp_path / "dest")
        (root / "pyproject.toml").write_text(_TEMPLATE_PYPROJECT, encoding="utf-8")
        assert smoke_static.packaging_gaps(root) == ["adapters.py", "facade"]
        line = re.search(r"(?m)^only-include = .*$", _TEMPLATE_PYPROJECT)
        assert line, "pyproject.toml.template に only-include の行がありません"
        extended = json.dumps([*_only_include(_TEMPLATE_PYPROJECT), *_overlay_additions()])
        (root / "pyproject.toml").write_text(_TEMPLATE_PYPROJECT.replace(line.group(0), f"only-include = {extended}"), encoding="utf-8")
        assert smoke_static.packaging_gaps(root) == []

    def test_smoke_modules_are_not_shipped(self, smoke_static: types.ModuleType, tmp_path: Path) -> None:
        """D4: smoke 用のモジュールは、server.py から届かず、only-include にも SKILL.md が足させる名前にも無い（配布物に入れない）。"""
        smoke = {"smoke_check.py", "smoke_static.py", "smoke_config.py"}
        assert smoke <= {path.name for path in _TEMPLATE.iterdir()}
        reached = smoke_static.local_modules(_TEMPLATE) | smoke_static.local_modules(_merged_skeleton(tmp_path / "dest"))
        listed = set(_only_include(_TEMPLATE_PYPROJECT)) | set(_overlay_additions())
        assert (reached & smoke, listed & smoke) == (set(), set())


def _imported_roots(node: ast.AST) -> list[str]:
    """node が絶対 import の文なら、読み込む先頭の名前を返す（相対 import とそれ以外の節は空）。"""
    if isinstance(node, ast.Import):
        return [alias.name.split(".")[0] for alias in node.names]
    if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
        return [node.module.split(".")[0]]
    return []


def _third_party_imports(smoke_static: types.ModuleType, root: Path) -> set[str]:
    """生成先 root で同梱するモジュールが直接 import する、標準ライブラリでも生成先のものでもない先頭の名前を集める。"""
    shipped = smoke_static.local_modules(root)
    sources = [path for entry in shipped for path in ((root / entry).rglob("*.py") if (root / entry).is_dir() else [root / entry])]
    names = {
        name
        for source in sources
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8")))
        for name in _imported_roots(node)
    }
    return names - {Path(entry).stem for entry in shipped} - set(sys.stdlib_module_names) - {"__future__"}


@pytest.mark.parametrize("overlay", [False, True], ids=["D5-template", "D5-overlay"])
def test_dependencies_cover_direct_imports(smoke_static: types.ModuleType, tmp_path: Path, overlay: bool) -> None:
    """D5: 同梱するモジュールが直接 import するサードパーティは、全て pyproject.toml.template の dependencies にある。"""
    root = _merged_skeleton(tmp_path / "dest") if overlay else _TEMPLATE
    project = tomllib.loads(_TEMPLATE_PYPROJECT)["project"]
    declared = {re.split(r"[<>=!~;\[ ]", requirement, maxsplit=1)[0].lower() for requirement in project["dependencies"]}
    imported = {name.lower().replace("_", "-") for name in _third_party_imports(smoke_static, root)}
    assert imported == {"mcp", "mcp-types", "pydantic"}
    assert imported <= declared
