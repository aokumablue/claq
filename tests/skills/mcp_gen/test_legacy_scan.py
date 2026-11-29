# デシジョンテーブル
#
# A. 関数: smoke_static.legacy_api_hits
# | ID | 走査で出会うファイル                         | 期待値                                   | 備考                          |
# |----|----------------------------------------------|------------------------------------------|-------------------------------|
# | A1 | skip に渡したファイル（検査自身の 2 本）     | 見ない                                   | `path.resolve() in skipped`   |
# | A2 | SKIPPED_DIRS・`*.egg-info` の下              | 見ない                                   | `_walk_files`                 |
# | A3 | UTF-8 で読めない（バイナリ）                 | 黙って飛ばす                             | UnicodeDecodeError            |
# | A4 | 通常のファイルでない（FIFO・シンボリックリンク） | 開かず unscanned に「通常のファイルではない」 | `_read_lines` の S_ISREG      |
# | A5 | 読めない（権限なし）                         | unscanned に strerror                    | OSError                       |
# | A6 | 旧仕様の名前を含む行                         | hits に `パス:行番号: 行`（名前順）      | FORBIDDEN_PATTERN             |
# | A7 | 旧仕様の名前が無い                           | `([], [])`                               |                               |
#
# B. 関数: smoke_check.test_no_legacy_api
# | ID | legacy_api_hits の結果 | 期待値                                                         | 備考                 |
# |----|------------------------|----------------------------------------------------------------|----------------------|
# | B1 | unscanned が 2 件      | 自分のディレクトリを検査自身 2 本を除いて走査し、SmokeWarning を 1 件ずつ | 検査は落とさない     |
# | B2 | hits が 1 件以上       | 当たりを並べて AssertionError                                  | `assert not hits`    |
#
# C. 軸: 配布物 assets/ の全ファイル
# | ID | 対象                                  | 期待値                       | 備考                 |
# |----|---------------------------------------|------------------------------|----------------------|
# | C1 | assets/ 一式（検査自身の 2 本を除く） | 旧仕様の名前に 1 件も当たらない | パターンの正本で走査 |

"""旧仕様の API 名・機構の走査（smoke_static.py の legacy_api_hits と、smoke_check.py の test_no_legacy_api）のテスト。"""

from __future__ import annotations

import os
import types
from pathlib import Path
from typing import Any

import pytest

from ._support import _SKILL_DIR, _TEMPLATE


class TestLegacyApiScan:
    """旧仕様の API 名・機構の走査。"""

    def test_finds_hits_and_skips_outside_files(self, smoke_static: types.ModuleType, tmp_path: Path) -> None:
        """A1, A2, A3, A6: 生成先のファイルの当たりを返し、仮想環境・キャッシュ・バイナリ・検査自身（smoke_check.py と smoke_static.py）は見ない。"""
        legacy = "from mcp.server import Fast" + "MCP\n"
        (tmp_path / "server.py").write_text("print('ok')\n" + legacy, encoding="utf-8")
        (tmp_path / "README.md").write_text("ctx" + ".info(x)\n", encoding="utf-8")
        for skipped in (".venv", "venv", "__pycache__", "pkg.egg-info"):
            (tmp_path / skipped).mkdir()
            (tmp_path / skipped / "x.py").write_text(legacy, encoding="utf-8")
        (tmp_path / "blob.pyc").write_bytes(b"\xff\xfe" + legacy.encode())
        checkers = (tmp_path / "smoke_check.py", tmp_path / "smoke_static.py")
        for checker in checkers:
            checker.write_text(legacy, encoding="utf-8")
        assert smoke_static.legacy_api_hits(tmp_path, skip=checkers) == (
            ["README.md:1: ctx" + ".info(x)", "server.py:2: " + legacy.strip()],
            [],
        )

    @pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFO を作れない OS")
    def test_reports_files_it_did_not_scan(self, smoke_static: types.ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """A4, A5: 通常のファイルでない（FIFO・シンボリックリンク）・読めないファイルは、開かずに走査しなかったものとして返す。"""
        legacy = "Fast" + "MCP\n"
        (tmp_path / "server.py").write_text(legacy, encoding="utf-8")
        os.mkfifo(tmp_path / "pipe")
        (tmp_path / "link.py").symlink_to(tmp_path / "server.py")
        (tmp_path / "locked.txt").write_text(legacy, encoding="utf-8")
        original = Path.read_text

        def read_text(self: Path, *args: Any, **kwargs: Any) -> str:
            """locked.txt だけ、権限の無いファイルとして読めなくする。"""
            if self.name == "locked.txt":
                raise PermissionError(13, "Permission denied", str(self))
            return original(self, *args, **kwargs)

        monkeypatch.setattr(Path, "read_text", read_text)
        hits, unscanned = smoke_static.legacy_api_hits(tmp_path, skip=(tmp_path / "smoke_check.py",))
        assert hits == ["server.py:1: " + legacy.strip()]
        assert [entry.split(" ")[0] for entry in unscanned] == ["link.py", "locked.txt", "pipe"]
        assert "通常のファイルではない" in unscanned[0]
        assert "通常のファイルではない" in unscanned[2]
        assert "Permission denied" in unscanned[1]

    def test_clean_tree_has_no_hits(self, smoke_static: types.ModuleType, tmp_path: Path) -> None:
        """A7: 旧仕様の名前が無ければ、当たりも走査しなかったファイルも空を返す。"""
        (tmp_path / "server.py").write_text("from mcp.server import MCPServer\n", encoding="utf-8")
        assert smoke_static.legacy_api_hits(tmp_path, skip=(tmp_path / "smoke_check.py",)) == ([], [])

    def test_no_legacy_api_warns_unscanned(self, smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
        """B1: smoke_check.py のディレクトリを、検査自身の 2 ファイル（smoke_check.py と smoke_static.py）を除いて走査する。

        走査しなかったファイルは黙って飛ばさず、SmokeWarning で 1 件ずつ知らせる（検査は落とさない）。
        """
        scanned: list[tuple[Path, set[Path]]] = []

        def legacy_api_hits(root: Path, *, skip: Any) -> tuple[list[str], list[str]]:
            """走査の起点と除くファイルを記録し、走査しなかったファイルを 2 件返す。"""
            scanned.append((root, {Path(path).resolve() for path in skip}))
            return [], ["big.txt (1 MiB を超える)", "pipe (通常のファイルではない)"]

        monkeypatch.setattr(smoke_check.smoke_static, "legacy_api_hits", legacy_api_hits)
        with pytest.warns(smoke_check.SmokeWarning) as caught:
            smoke_check.test_no_legacy_api()
        assert [str(warning.message) for warning in caught] == [
            "旧仕様の名前を走査していません: big.txt (1 MiB を超える)",
            "旧仕様の名前を走査していません: pipe (通常のファイルではない)",
        ]
        own_files = {(_TEMPLATE / "smoke_check.py").resolve(), (_TEMPLATE / "smoke_static.py").resolve()}
        assert scanned == [(_TEMPLATE.resolve(), own_files)]


    def test_no_legacy_api_fails_on_hits(self, smoke_check: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
        """B2: 旧仕様の名前に当たった行があれば、その行を並べて落とす。"""
        hit = "server.py:3: from mcp.server import Fast" + "MCP"
        monkeypatch.setattr(smoke_check.smoke_static, "legacy_api_hits", lambda root, *, skip: ([hit], []))
        with pytest.raises(AssertionError, match="旧仕様の API 名・機構が残っています") as failed:
            smoke_check.test_no_legacy_api()
        assert hit in str(failed.value)


def test_assets_have_no_legacy_api(smoke_static: types.ModuleType) -> None:
    """C1: スケルトン一式が、smoke_static の旧仕様パターン（正本）に 1 件も当たらない（パターンを持つ検査自身の 2 ファイルは除く）。"""
    skip = (_TEMPLATE / "smoke_check.py", _TEMPLATE / "smoke_static.py")
    assert smoke_static.legacy_api_hits(_SKILL_DIR / "assets", skip=skip) == ([], [])
