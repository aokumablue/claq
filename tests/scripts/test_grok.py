# デシジョンテーブル
#
# A. 関数: plugins/claq/scripts/grok.sh
# | ID | ~/.grok の状態                                      | 期待値                                            | 備考                             |
# |----|-----------------------------------------------------|---------------------------------------------------|----------------------------------|
# | A1 | launcher.py を含む claq-* が 1 つ                   | symlink を張り「linked ->」、0。再実行しても同じ  |                                  |
# | A2 | claq-* が無い                                       | 「no installed claq-* found」、非 0、link を作らない | exit 0 だと成功と区別できない   |
# | A3 | claq-* はあるが launcher.py を含まない              | A2 と同じ                                         | 候補から外す                     |
# | A4 | 候補が複数                                          | mtime 最新へ張る                                  | grok_plugin_root と同じ選択規則  |
# | A5 | ~/.grok/plugins/claq が空でない実ディレクトリ       | 「could not link」、非 0、触らない                |                                  |
# | A6 | ~/.grok/plugins がファイル（link 作成が OSError）   | 「could not link …: <理由>」、非 0                |                                  |

"""grok.sh のテスト。"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO_ROOT / "plugins" / "claq" / "scripts" / "grok.sh"


def _run_script(home: Path) -> subprocess.CompletedProcess[str]:
    """``sh grok.sh`` を偽 ``$HOME`` で実行する。"""
    env = {key: value for key, value in os.environ.items() if key != "CLAUDE_PLUGIN_ROOT"}
    return subprocess.run(["sh", str(_SCRIPT)], capture_output=True, text=True, env={**env, "HOME": str(home)})


def _make_installed_plugin(home: Path, name: str) -> Path:
    """``home/.grok/installed-plugins/<name>`` に実ソース一式付きツリーを作る。

    grok.sh は ``src/claq/launcher.py`` の実在を見て ``PYTHONPATH`` を組み立てるため、
    import 可能な実体が要る。リポジトリの実 src を symlink して賄う（重複コピーはしない）。
    """
    root = home / ".grok" / "installed-plugins" / name
    root.mkdir(parents=True)
    (root / "src").symlink_to(_REPO_ROOT / "plugins" / "claq" / "src", target_is_directory=True)
    return root


def test_links_installed_plugin_and_rerun_is_idempotent(tmp_path: Path) -> None:
    """A1: installed-plugins/claq-* があれば symlink を張って linked -> を出し、再実行してもエラーにならない。"""
    target = _make_installed_plugin(tmp_path, "claq-abc123")
    link = tmp_path / ".grok" / "plugins" / "claq"

    for _ in range(2):
        result = _run_script(tmp_path)

        assert result.returncode == 0, result.stderr
        assert "linked ->" in result.stdout
        assert link.is_symlink()
        assert link.resolve() == target.resolve()


def test_no_installed_plugin_exits_nonzero_without_link(tmp_path: Path) -> None:
    """A2: installed-plugins が無ければ symlink を作らず非 0 で終わる（exit 0 だと呼び出し側が成功と区別できない）。"""
    result = _run_script(tmp_path)

    assert "no installed claq-* found" in result.stderr
    assert result.returncode != 0
    assert not (tmp_path / ".grok" / "plugins" / "claq").exists()


def test_install_without_launcher_is_not_a_candidate(tmp_path: Path) -> None:
    """A3: launcher.py を含まない claq-* は候補にせず、未導入と同じく非 0 で終わる。"""
    (tmp_path / ".grok" / "installed-plugins" / "claq-broken").mkdir(parents=True)

    result = _run_script(tmp_path)

    assert result.returncode != 0
    assert "no installed claq-* found" in result.stderr
    assert not (tmp_path / ".grok" / "plugins" / "claq").exists()


def test_picks_newest_install_like_the_python_resolver(tmp_path: Path) -> None:
    """A4: 複数インストールが同居する場合、辞書順の先頭・末尾ではなく mtime 最新を選ぶこと。

    シェル側が glob の端を採ると、実行される bootstrap コードと symlink の張り先が別バージョンになりうる。
    """
    installs = {name: _make_installed_plugin(tmp_path, name) for name in ("claq-aaa111", "claq-mmm555", "claq-zzz999")}
    # mtime 最新を辞書順の中央に置く。
    for name, mtime in (("claq-aaa111", 1_700_000_000), ("claq-zzz999", 1_750_000_000), ("claq-mmm555", 1_800_000_000)):
        os.utime(installs[name], (mtime, mtime))

    result = _run_script(tmp_path)

    assert result.returncode == 0, result.stderr
    assert (tmp_path / ".grok" / "plugins" / "claq").resolve() == installs["claq-mmm555"].resolve()


def test_refuses_to_replace_a_non_empty_directory(tmp_path: Path) -> None:
    """A5: リンク位置に空でない実ディレクトリがあれば触らず、「could not link」で非 0 を返す。"""
    _make_installed_plugin(tmp_path, "claq-abc123")
    occupied = tmp_path / ".grok" / "plugins" / "claq"
    occupied.mkdir(parents=True)
    (occupied / "keep.txt").write_text("x", encoding="utf-8")

    result = _run_script(tmp_path)

    assert result.returncode != 0
    assert "could not link ~/.grok/plugins/claq" in result.stderr
    assert (occupied / "keep.txt").is_file()


def test_reports_os_error_when_link_cannot_be_created(tmp_path: Path) -> None:
    """A6: リンクの親を作れない（~/.grok/plugins がファイル）なら、理由付きで「could not link」を出し非 0 を返す。"""
    _make_installed_plugin(tmp_path, "claq-abc123")
    (tmp_path / ".grok" / "plugins").write_text("not a directory", encoding="utf-8")

    result = _run_script(tmp_path)

    assert result.returncode != 0
    assert "could not link ~/.grok/plugins/claq: " in result.stderr
