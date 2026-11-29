# デシジョンテーブル
#
# A. 関数: claq.lib.env_pointer.ancestor_pointers_supported
# | ID | os.setsid | 期待値 | 備考                                  |
# |----|-----------|--------|---------------------------------------|
# | A1 | ある      | True   | POSIX                                 |
# | A2 | 無い      | False  | Windows（ps の -o 書式・PID 空間が違う） |
#
# B. 関数: claq.lib.env_pointer.write_env_pointer（_write_env_pointer_unsafe を含む）
# | ID  | 条件                                         | 期待値                                                     | 備考                                          |
# |-----|----------------------------------------------|------------------------------------------------------------|-----------------------------------------------|
# | B1  | 通常                                         | roots/<ppid> に root と lstart の 2 行、env.sh にテンプレート、ディレクトリは 0700 | ポインタはデータ（shell 代入にしない） |
# | B2  | 祖先ポインタ方式が成立しない OS              | ps を呼ばず env.sh だけ書く                                |                                               |
# | B3  | 実際の祖先チェーン                           | 直接 PPID を必ず書き、_MAX_ANCESTOR_DEPTH を超えない       |                                               |
# | B4  | 2 段のチェーン                               | 全 PID に正しい内容を書く（深さの定数は 2）                | ADR plugin-root-resolution: 専有の 2 段だけ   |
# | B5  | 2 回目の呼び出し（同じ root・別の root）     | 最後の root で上書き                                       | 同一 host のアップグレードだけ                |
# | B6  | root に LF・CR・NUL                          | 書かず警告、既存のポインタを壊さない                       |                                               |
# | B7  | env-template.sh が無い                       | 例外を出さず env.sh を作らない                             |                                               |
# | B8  | ディレクトリ作成・一時ファイル作成が失敗     | 例外を出さず stderr に JSON 警告を 1 回だけ                |                                               |
# | B9  | 書いた PID が全部不在に見え猶予も切れている  | 書いたばかりのポインタを GC が消さない                     | keep_pids                                     |
# | B10 | 2 回目の呼び出しでテンプレートが同じ         | env.sh を書き直さない（inode・mtime 据え置き）             | 全ツール呼び出しの fsync を省く               |
# | B11 | 2 回目の呼び出しでテンプレートが変わった     | env.sh を書き直す                                          |                                               |
#
# C. 関数: claq.lib.env_pointer._warn_once
# | ID | 警告済み | stderr.write | 期待値                | 備考 |
# |----|----------|--------------|-----------------------|------|
# | C1 | いいえ   | 成功         | JSON 警告を 1 行書く  |      |
# | C2 | いいえ   | OSError      | 例外を出さない        |      |
# | C3 | はい     | -            | 何も書かない          |      |
#
# D. 関数: claq.lib.env_pointer._state_home
# | ID | HOME   | Path.home()  | 期待値                                 | 備考                         |
# |----|--------|--------------|----------------------------------------|------------------------------|
# | D1 | 設定   | -            | HOME（CLAQ_HOME は見ない）             | md の bootstrap が $HOME 固定 |
# | D2 | 未設定 | 成功         | Path.home()                            |                              |
# | D3 | 未設定 | RuntimeError | write_env_pointer は cwd に書かず警告  |                              |
#
# E. 関数: claq.lib.env_pointer._atomic_write_text
# | ID | 条件                                      | 期待値                                                  | 備考                       |
# |----|-------------------------------------------|---------------------------------------------------------|----------------------------|
# | E1 | 成功                                      | `<name>.tmp.<random>` 経由で公開し tmp を残さない       | 数字だけの名前にしない     |
# | E2 | os.replace が失敗（tmp の削除失敗も）     | 元の OSError、tmp を消す（削除失敗は握る）              |                            |
# | E3 | fdopen が失敗（close 失敗も）             | 元の OSError、fd を閉じ tmp を残さない                  |                            |
# | E4 | 予測可能な `<name>.tmp.<pid>` が既にある  | 触らず別名で書く                                        | symlink の罠・古い実ファイル |
# | E5 | 同じ target へ並行に書く                  | 完全なレコードの 1 つだけが残る                         |                            |
#
# F. 関数: claq.lib.env_pointer._write_text_if_changed
# | ID | 既存ファイル                      | 期待値                 | 備考                                |
# |----|-----------------------------------|------------------------|-------------------------------------|
# | F1 | 無い・内容違い・非 UTF-8          | 書く（True）           | バイト比較で ValueError を出さない  |
# | F2 | 内容一致                          | 書かない（False）      |                                     |
# | F3 | 読めない                          | 書く（True）           |                                     |
# | F4 | 内容一致の symlink                | 実体ファイルへ書き直す | os.replace の自己修復を保つ         |
#
# G. 関数: claq.lib.env_pointer._resolve_ancestor_chain（_ps_parent_and_lstart を含む）
# | ID  | ps の結果                                  | 期待値                                   | 備考                          |
# |-----|--------------------------------------------|------------------------------------------|-------------------------------|
# | G1  | 実 ps                                      | 先頭が (os.getppid(), 空でない lstart)   |                               |
# | G2  | 起動できない・タイムアウト                 | []                                       | fail-open                     |
# | G3  | 非 0 終了                                  | []                                       |                               |
# | G4  | 祖先が続き親が 1 に達する                  | そこまでのチェーン                       | 親が 0/1 で打ち切る           |
# | G5  | 祖先が _MAX_ANCESTOR_DEPTH より深い        | 深さで打ち切る                           |                               |
# | G6  | 直接 PPID が表に無い                       | []                                       |                               |
# | G7  | 途中の親が表に無い                         | 照会できた段まで                         |                               |
# | G8  | ppid が整数でない・lstart が無い           | その段で打ち切る                         |                               |
# | G9  | 締め切りを使い切った                       | 以降の段を照会しない                     | 全段で締め切り 1 本を共有     |
# | G10 | ソース                                     | subprocess.run 直呼びが無い              | run_text で UTF-8 デコード    |
#
# H. 関数: claq.lib.env_pointer._write_ancestor_pointer
# | ID | 既存のポインタ               | 期待値                                  | 備考                    |
# |----|------------------------------|-----------------------------------------|-------------------------|
# | H1 | 無い・root か lstart が違う  | 最後に書いた 2 行になる                 | 衝突検知はしない        |
# | H2 | 同じ内容                     | 書き直さず mtime だけ進める             | GC の鮮度判定           |
# | H3 | 書き込みが失敗               | OSError をそのまま                      |                         |
#
# I. 関数: claq.lib.env_pointer._maybe_run_gc
# | ID | stamp                         | 期待値                         | 備考                    |
# |----|-------------------------------|--------------------------------|-------------------------|
# | I1 | 無い                          | GC を走らせ stamp を作る       |                         |
# | I2 | throttle 間隔より新しい       | 何もしない                     |                         |
# | I3 | throttle 間隔より古い         | GC を走らせる                  |                         |
# | I4 | stat が FileNotFoundError     | 初回とみなし GC を走らせる     |                         |
# | I5 | touch が失敗                  | GC を走らせず OSError を伝える | 呼び出し元が 1 回警告する |
#
# J. 関数: claq.lib.env_pointer._pid_is_alive
# | ID | pid / os.kill の結果  | 期待値 | 備考                                 |
# |----|-----------------------|--------|--------------------------------------|
# | J1 | 自プロセス            | True   |                                      |
# | J2 | 0 以下                | False  | pid=0 は自プロセスグループへ飛ぶ     |
# | J3 | 終了済み              | False  | ProcessLookupError                   |
# | J4 | PermissionError       | True   | 存在は確からしい                     |
# | J5 | その他の OSError      | False  |                                      |
# | J6 | OverflowError         | False  | C の int に収まらない PID            |
#
# K. 関数: claq.lib.env_pointer._gc_roots（_root_cutoff を含む）
# | ID | エントリ名                              | 生存 | mtime                  | keep_pids | 期待値   | 備考                              |
# |----|-----------------------------------------|------|------------------------|-----------|----------|-----------------------------------|
# | K1 | 数字でない（Unicode 数字・巨大数・旧形式） | -  | 猶予超                 | いいえ    | 消す     | int() で落ちない                  |
# | K2 | 数字でない（rename 直前の一時ファイル） | -    | 新しい                 | いいえ    | 残す     | 別 writer の rename と競合しない  |
# | K3 | 生存 PID                                | はい | 新しい                 | いいえ    | 残す     |                                   |
# | K4 | 生存 PID                                | はい | _MAX_ROOT_AGE 超       | いいえ    | 消す     | PID 再利用とみなす                |
# | K5 | 不在 PID                                | いいえ | 猶予内               | いいえ    | 残す     | 書き込み直後の短命プロセス        |
# | K6 | 不在 PID                                | いいえ | 猶予超               | いいえ    | 消す     |                                   |
# | K7 | 不在 PID                                | いいえ | 猶予超               | はい      | 残す     | 同じ呼び出しで書いたポインタ      |
# | K8 | 削除対象で unlink が失敗                | -    | -                      | -         | 例外なしで残る |                             |
# | K9 | ディレクトリが無い                      | -    | -                      | -         | 何もしない |                                 |
#
# L. 関数: claq.lib.env_pointer._gc_stale_temp_files
# | ID | エントリ                                 | 期待値                 | 備考                   |
# |----|------------------------------------------|------------------------|------------------------|
# | L1 | 猶予超の env.sh.tmp.*・新しい tmp・他の名前 | 猶予超の tmp だけ消す | 他の state は古くても残す |
# | L2 | env.sh.tmp.* の stat が失敗              | 無視して残す           |                        |
# | L3 | ディレクトリが無い                       | 何もしない             |                        |
#
# M. 軸: env-template.sh の resolver（実 shell で source する）
# | ID  | ポインタの状態                                          | 期待値                       | 備考                                         |
# |-----|---------------------------------------------------------|------------------------------|----------------------------------------------|
# | M1  | 直接 PPID に有効なポインタ                              | 解決して claq_run が動く     |                                              |
# | M2  | 直接 PPID に無く、1 段上に有効なポインタ                | 解決する                     |                                              |
# | M3  | 直接 PPID の lstart が食い違う                          | 飛ばして祖先で解決           | PID 再利用                                   |
# | M4  | 直接 PPID のポインタが空                                | 飛ばして祖先で解決           |                                              |
# | M5  | root に $・空白・引用符・backtick                       | 展開せず解決                 |                                              |
# | M6  | 3 段上にしか無い                                        | 127                          | walk 上限 2 段。推測しない                   |
# | M7  | 祖先でない 2 つの生存プロセスの root が対立             | 127                          | ADR plugin-root-resolution: 推測 fallback を持たない |
# | M8  | writer の locale が C でない                            | 解決する                     | 両側で LC_ALL=C                              |
# | M9  | 自 PID のポインタが無い・空・shell コード・NUL 入り      | 127、内容を実行しない        | ポインタはデータとして read する             |
# | M10 | ポインタが symlink                                      | 通常ファイルと同じく読む     | 同一 UID の書き手は区別できない              |
# | M11 | write_env_pointer が書いた env.sh                       | そのまま解決する             | 統合                                         |
# | M12 | 解決後の呼び出し元シェル                                | 内部変数が残らない           |                                              |
# | M13 | GC が不在 PID のポインタを消した後                      | 127                          |                                              |

"""claq.lib.env_pointer のテスト。

``write_env_pointer`` の Python 側ロジック（祖先チェーンの解決・原子的書き込み・内容が同じ場合の
書き込み省略・失敗時の握り潰しと警告・state dir の解決）、古いポインタ・一時ファイルの回収（GC）、
生成された ``env.sh`` を実際に shell で source して祖先 walk・``lstart`` 一致判定・PID 再利用の拒否・
全滅時の 127・悪意あるポインタ内容が実行されないことを検証する（``env-template.sh`` は shell
ファイルのため ``--cov`` の対象外であり、テキスト assert だけでは分岐が検証されない）。
共有する補助と HOME 隔離の autouse フィクスチャは ``_support.py`` に置く。
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import pytest

from claq.lib import env_pointer as mod
from claq.lib.constants import BASE_DIR_NAME

from ._support import _ENV_TEMPLATE, _failing, _make_plugin_root, _raise, _write_env_pointer_for
from ._support import _isolate_home as _isolate_home


@pytest.fixture(autouse=True)
def _reset_warned(monkeypatch: pytest.MonkeyPatch) -> None:
    """プロセス 1 回きりの警告フラグを各テストの開始時に未警告へ戻す。"""
    monkeypatch.setattr(mod, "_warned_this_process", False)


def _pointer_file(home: Path) -> Path:
    """直接 PPID のポインタファイルの場所を返す。"""
    return home / BASE_DIR_NAME / "roots" / str(os.getppid())


def _pid_entries(roots_dir: Path) -> set[str]:
    """``roots/`` のうち PID 名のエントリ名を返す。"""
    return {path.name for path in roots_dir.iterdir() if path.name.isdigit()}


def _single_warning(err: str) -> dict[str, object]:
    """stderr がちょうど 1 行の JSON 警告であることを確かめ、その内容を返す。"""
    lines = [line for line in err.splitlines() if line]
    assert len(lines) == 1
    return json.loads(lines[0])


_PAST_GRACE = mod._DEAD_PID_GRACE_SECONDS + 60

_SOURCE_AND_RUN = '. "$HOME/.claq/env.sh" || exit 127\nclaq_run marker\n'

_NESTED_SOURCE_AND_RUN = 'sh -c \'. "$HOME/.claq/env.sh" || exit 127; claq_run marker\'\n'


def _age(path: Path, seconds: float) -> None:
    """``path`` の mtime を現在から ``seconds`` 秒前にする。"""
    old = time.time() - seconds
    os.utime(path, (old, old))


def _dead_pid() -> int:
    """終了済みの子プロセスの PID を返す。"""
    proc = subprocess.Popen(["true"])
    proc.wait()
    return proc.pid


@pytest.mark.parametrize(("has_setsid", "expected"), [(True, True), (False, False)], ids=["A1-posix", "A2-windows"])
def test_ancestor_pointers_supported(monkeypatch: pytest.MonkeyPatch, has_setsid: bool, expected: bool) -> None:
    """A1, A2: プラットフォーム名ではなく ``os.setsid`` の有無で祖先ポインタ方式の可否を返す。"""
    if has_setsid:
        monkeypatch.setattr(mod.os, "setsid", lambda: None, raising=False)
    else:
        monkeypatch.delattr(mod.os, "setsid", raising=False)

    assert mod.ancestor_pointers_supported() is expected


class TestWriteEnvPointer:
    """write_env_pointer の Python 側ロジックのテスト。"""

    def test_writes_roots_and_env_sh_as_plain_data(self, tmp_path: Path, _isolate_home: Path) -> None:
        """B1: roots/<ppid> は shell 代入形式ではなく root + lstart の 2 行のみであること。"""
        plugin_root = _make_plugin_root(tmp_path / "plugin")

        _write_env_pointer_for(plugin_root)

        claq_dir = _isolate_home / BASE_DIR_NAME
        pid_file = _pointer_file(_isolate_home)
        lines = pid_file.read_text(encoding="utf-8").split("\n")
        assert lines[0] == str(plugin_root)
        assert lines[1] != ""  # lstart が記録されている
        assert "CLAQ_ROOT" not in pid_file.read_text(encoding="utf-8")
        assert (claq_dir / "env.sh").read_text(encoding="utf-8") == _ENV_TEMPLATE.read_text(encoding="utf-8")
        assert oct(claq_dir.stat().st_mode)[-3:] == "700"
        assert oct((claq_dir / "roots").stat().st_mode)[-3:] == "700"

    def test_skips_ancestor_scan_where_pointers_cannot_resolve(
        self, tmp_path: Path, _isolate_home: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """B2: 祖先ポインタ方式が成立しない OS では `ps` を呼ばず、env.sh だけ書くこと。

        Windows には `ps` が無く、呼んでも空チェーンになるだけだが、全 hook 起動
        ごとの無駄な spawn になる。さらに MSYS/Cygwin 由来の `ps.exe` が PATH に
        あると別 PID 空間の値を拾い、無意味なポインタを書きうる。
        """
        called: list[int] = []
        monkeypatch.setattr(mod, "ancestor_pointers_supported", lambda: False)
        monkeypatch.setattr(mod, "_resolve_ancestor_chain", lambda: called.append(1) or [])

        _write_env_pointer_for(_make_plugin_root(tmp_path / "plugin"))

        claq_dir = _isolate_home / BASE_DIR_NAME
        assert called == []
        assert _pid_entries(claq_dir / "roots") == set()
        assert (claq_dir / "env.sh").is_file()

    def test_writes_ancestor_chain_not_just_direct_ppid(self, tmp_path: Path, _isolate_home: Path) -> None:
        """B3: 直接 PPID だけでなく祖先にも書く（実チェーンでの下限確認）。

        実測段数は環境依存（pytest プロセスの親が既に init/1 なら 1 段で打ち切られる）ので、
        実チェーンでは「直接 PPID が必ず書かれる」ことと「``_MAX_ANCESTOR_DEPTH`` を超えない」
        ことだけを見る。「2 段目も確かに書かれる」ことは合成チェーンを与える
        :meth:`test_writes_every_pid_in_the_resolved_ancestor_chain` が担う。
        """
        _write_env_pointer_for(_make_plugin_root(tmp_path / "plugin"))

        written = _pid_entries(_isolate_home / BASE_DIR_NAME / "roots")
        assert str(os.getppid()) in written
        assert len(written) <= mod._MAX_ANCESTOR_DEPTH

    def test_writes_every_pid_in_the_resolved_ancestor_chain(
        self, tmp_path: Path, _isolate_home: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """B4: 解決したチェーンの全要素が、正しい内容で ``roots/<pid>`` に書かれること。

        合成した 2 要素チェーンで、ファイル名の集合と各ファイルの中身まで見る（``chain[:1]``
        への退行も、同じ pid を 2 回書く実装も捕まえる）。探索段数の定数 ``_MAX_ANCESTOR_DEPTH``
        は 2 以上（直接 PPID だけでは足りないという仕様）であること。
        実チェーンの段数は環境依存で下限を表明できないため、定数側を固定して退行を止める。
        """
        chain = [(4242, "Mon Jan  1 00:00:00 2035"), (4243, "Tue Jan  2 00:00:00 2035")]
        monkeypatch.setattr(mod, "_resolve_ancestor_chain", lambda: list(chain))
        plugin_root = _make_plugin_root(tmp_path / "plugin")

        _write_env_pointer_for(plugin_root)

        roots_dir = _isolate_home / BASE_DIR_NAME / "roots"
        assert mod._MAX_ANCESTOR_DEPTH == 2
        assert _pid_entries(roots_dir) == {"4242", "4243"}
        for pid, lstart in chain:
            assert (roots_dir / str(pid)).read_text(encoding="utf-8") == f"{plugin_root}\n{lstart}\n"

    @pytest.mark.parametrize("second", ["first", "second"], ids=["B5-same-root", "B5-conflicting-root"])
    def test_repeated_call_overwrites_with_the_latest_root(
        self, tmp_path: Path, _isolate_home: Path, second: str
    ) -> None:
        """B5: 再度呼ぶとポインタは最後の root で上書きされる（同一 root は自己修復、別 root も poison しない）。

        writer が書く祖先 PID は host インスタンス専有（最大 2 段）で他 host と共有されないため、
        同一 PID に別の root が観測されるのは同一 host のアップグレードだけで、上書きが正しい。
        """
        _write_env_pointer_for(_make_plugin_root(tmp_path / "first"))
        _write_env_pointer_for(_make_plugin_root(tmp_path / second))

        assert _pointer_file(_isolate_home).read_text(encoding="utf-8").split("\n")[0] == str(tmp_path / second)

    @pytest.mark.parametrize("bad", ["\n", "\r", "\x00"], ids=["B6-lf", "B6-cr", "B6-nul"])
    def test_rejects_root_containing_newline(self, tmp_path: Path, _isolate_home: Path, bad: str) -> None:
        """B6: 改行・CR・NUL を含む root は書き込まれず、既存の有効ポインタも壊されない。"""
        _write_env_pointer_for(_make_plugin_root(tmp_path / "good"))
        pid_file = _pointer_file(_isolate_home)
        before = pid_file.read_text(encoding="utf-8")

        _write_env_pointer_for(Path(f"{tmp_path}/evil{bad}CLAQ_INJECTED=1"))  # 例外を送出しない（握り潰す）

        assert pid_file.read_text(encoding="utf-8") == before

    def test_swallows_missing_template(self, tmp_path: Path, _isolate_home: Path) -> None:
        """B7: env-template.sh が無くても例外を送出しない（hook を壊さない）。"""
        plugin_root = tmp_path / "plugin-without-template"
        plugin_root.mkdir()

        _write_env_pointer_for(plugin_root)

        assert not (_isolate_home / BASE_DIR_NAME / "env.sh").exists()

    @pytest.mark.parametrize(
        ("target", "name", "reason"),
        [
            pytest.param(mod, "make_private_dirs", "permission denied", id="B8-private-dir-unwritable"),
            pytest.param(tempfile, "mkstemp", "mkstemp failed", id="B8-mkstemp-oserror"),
        ],
    )
    def test_write_failure_warns_once_per_process(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        target: object,
        name: str,
        reason: str,
    ) -> None:
        """B8, C1: 書き込み失敗は例外を送出せず、stderr へ 1 回だけ JSON 警告を出す（無音の機能低下を防ぐ）。"""
        monkeypatch.setattr(target, name, _raise(OSError(reason)))
        plugin_root = _make_plugin_root(tmp_path / "plugin")

        _write_env_pointer_for(plugin_root)
        _write_env_pointer_for(plugin_root)

        payload = _single_warning(capsys.readouterr().err)
        assert payload["claqEnvPointerWriteFailed"] is True
        assert reason in str(payload["reason"])

    def test_just_written_pointers_survive_gc_even_if_pids_look_dead(
        self, tmp_path: Path, _isolate_home: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """B9: 祖先チェーン全体が使い捨てプロセスでも、同じ呼び出しで書いたポインタを GC が消さないこと。

        PID が全て不在かつ猶予切れの状況を強制し、``_gc_roots`` の ``keep_pids`` 除外が
        ``write_env_pointer`` 経由の統合シナリオで実際に効くことを確認する回帰テスト。
        """
        monkeypatch.setattr(mod, "_pid_is_alive", lambda _pid: False)
        monkeypatch.setattr(mod, "_DEAD_PID_GRACE_SECONDS", 0)
        plugin_root = _make_plugin_root(tmp_path / "plugin")

        _write_env_pointer_for(plugin_root)

        assert _pointer_file(_isolate_home).read_text(encoding="utf-8").split("\n")[0] == str(plugin_root)

    def test_second_write_env_pointer_call_does_not_touch_env_sh(self, tmp_path: Path, _isolate_home: Path) -> None:
        """B10: 2 回目以降の `write_env_pointer` は env.sh を書き直さない。

        PreToolUse は全ツール呼び出しで発火するため、内容が変わらない env.sh の書き直しは
        1 呼び出しあたり回避可能な fsync 1 本になる。inode と mtime が据え置きであることで
        「書いていない」ことを示す。
        """
        plugin_root = _make_plugin_root(tmp_path / "plugin")
        _write_env_pointer_for(plugin_root)
        env_sh = _isolate_home / BASE_DIR_NAME / mod._ENV_FILENAME
        before = env_sh.stat()
        os.utime(env_sh, (before.st_atime - 100, before.st_mtime - 100))
        stale = env_sh.stat()

        _write_env_pointer_for(plugin_root)

        after = env_sh.stat()
        assert (after.st_ino, after.st_mtime) == (stale.st_ino, stale.st_mtime)
        assert env_sh.read_text(encoding="utf-8") == _ENV_TEMPLATE.read_text(encoding="utf-8")

    def test_changed_template_is_written_on_the_next_call(self, tmp_path: Path, _isolate_home: Path) -> None:
        """B11: テンプレートが変われば（プラグイン更新）次の呼び出しで反映されること。"""
        plugin_root = _make_plugin_root(tmp_path / "plugin")
        _write_env_pointer_for(plugin_root)

        (plugin_root / "runtime" / "env-template.sh").write_text("# v2\n", encoding="utf-8")
        _write_env_pointer_for(plugin_root)

        assert (_isolate_home / BASE_DIR_NAME / mod._ENV_FILENAME).read_text(encoding="utf-8") == "# v2\n"

    def test_warn_once_swallows_stderr_write_failure(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """C2: stderr への書き込み自体が失敗しても例外を送出しない。"""

        class _BoomStderr:
            """write で OSError を送出する stderr。"""

            def write(self, _text: str) -> int:
                """書き込み失敗を模す。"""
                raise OSError("broken pipe")

        monkeypatch.setattr(mod.sys, "stderr", _BoomStderr())

        mod._warn_once("reason")

    def test_warn_once_is_noop_on_second_call(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """C3: 警告済みなら 2 回目以降の呼び出しでは何も書かない（早期 return の分岐）。"""
        monkeypatch.setattr(mod, "_warned_this_process", True)

        mod._warn_once("reason")

        assert capsys.readouterr().err == ""


class TestStateHome:
    """_state_home の解決順とフォールバック分岐のテスト。"""

    @pytest.mark.parametrize("claq_home", [None, "other"], ids=["D1-home-set", "D1-claq-home-ignored"])
    def test_uses_home_env_and_ignores_claq_home(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, claq_home: str | None
    ) -> None:
        """D1: HOME があればそれを使い、テスト隔離専用の CLAQ_HOME は state dir に影響しない。"""
        monkeypatch.setenv("HOME", str(tmp_path))
        if claq_home is not None:
            monkeypatch.setenv("CLAQ_HOME", str(tmp_path / claq_home))
        assert mod._state_home() == tmp_path

    def test_falls_back_to_path_home_when_unset(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """D2: HOME 未設定なら Path.home() を使う。"""
        monkeypatch.delenv("HOME", raising=False)
        monkeypatch.setattr(mod.Path, "home", classmethod(lambda _cls: tmp_path))
        assert mod._state_home() == tmp_path

    def test_write_warns_when_home_unresolvable(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """D3: HOME を決められないときは cwd へ書かず、警告して終わる（シェル側は $HOME しか読まない）。"""
        monkeypatch.delenv("HOME", raising=False)
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(mod.Path, "home", classmethod(_raise(RuntimeError("no home"))))

        _write_env_pointer_for(_make_plugin_root(tmp_path / "plugin"))

        assert not (tmp_path / BASE_DIR_NAME).exists()
        assert _single_warning(capsys.readouterr().err)["claqEnvPointerWriteFailed"] is True


class TestAtomicWrite:
    """_atomic_write_text の原子性・失敗時挙動のテスト。"""

    @pytest.fixture
    def target(self, tmp_path: Path) -> Path:
        """空の作業ディレクトリ内の書き込み先を返す。"""
        workdir = tmp_path / "workdir"
        workdir.mkdir()
        return workdir / "out.txt"

    def test_success_uses_random_tmp_name_and_leaves_nothing_behind(
        self, target: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """E1: 成功時は ``<name>.tmp.<random>``（PID 固定でも数字のみでもない）を経由し、tmp を残さない。"""
        seen: list[str] = []
        real_replace = os.replace

        def _capture(src: object, dst: object) -> None:
            """rename 元のファイル名を記録して本物の replace へ渡す。"""
            seen.append(Path(str(src)).name)
            real_replace(src, dst)

        monkeypatch.setattr(mod.os, "replace", _capture)

        mod._atomic_write_text(target, "content\n")

        assert target.read_text(encoding="utf-8") == "content\n"
        assert [p for p in target.parent.iterdir() if p != target] == []
        assert len(seen) == 1
        prefix = f"{target.name}.tmp."
        assert seen[0].startswith(prefix)
        suffix = seen[0][len(prefix) :]
        assert suffix
        assert suffix != str(os.getpid())
        assert not seen[0].isdigit()

    @pytest.mark.parametrize(("unlink_fails", "leftovers"), [(False, 0), (True, 1)], ids=["E2-unlink-ok", "E2-unlink-fails"])
    def test_replace_failure_raises_and_cleans_up_tmp(
        self, target: Path, monkeypatch: pytest.MonkeyPatch, unlink_fails: bool, leftovers: int
    ) -> None:
        """E2: rename 失敗は元の OSError を送出し、tmp を消す（その削除自体の失敗は握り潰す）。"""
        monkeypatch.setattr(mod.os, "replace", _raise(OSError("replace failed")))
        if unlink_fails:
            monkeypatch.setattr(Path, "unlink", _raise(OSError("unlink failed")))

        with pytest.raises(OSError, match="replace failed"):
            mod._atomic_write_text(target, "content\n")

        assert not target.exists()
        assert len(list(target.parent.iterdir())) == leftovers

    @pytest.mark.parametrize("close_fails", [False, True], ids=["E3-close-ok", "E3-close-fails"])
    def test_fdopen_failure_closes_fd_and_removes_tmp(
        self, target: Path, monkeypatch: pytest.MonkeyPatch, close_fails: bool
    ) -> None:
        """E3: fdopen が失敗したら mkstemp の fd を閉じて tmp を残さず、close 自体の失敗も元の OSError で返す。"""
        closed: list[int] = []
        real_close = os.close

        def _close(fd: int) -> None:
            """fd を記録して本物の close を呼び、指定時はその後に失敗を模す。"""
            closed.append(fd)
            real_close(fd)
            if close_fails:
                raise OSError("close failed")

        monkeypatch.setattr(mod.os, "fdopen", _raise(OSError("fdopen failed")))
        monkeypatch.setattr(mod.os, "close", _close)

        with pytest.raises(OSError, match="fdopen failed"):
            mod._atomic_write_text(target, "content\n")

        assert not target.exists()
        assert list(target.parent.iterdir()) == []
        assert closed

    @pytest.mark.parametrize("as_symlink", [True, False], ids=["E4-symlink-bait", "E4-stale-regular-file"])
    def test_precreated_pid_named_tmp_is_left_alone(self, target: Path, as_symlink: bool) -> None:
        """E4: 予測可能な ``<name>.tmp.<pid>`` が symlink でも stale な実ファイルでも、触らずに別名で書く。"""
        bait = target.parent / f"{target.name}.tmp.{os.getpid()}"
        if as_symlink:
            victim = target.parent / "victim.txt"
            victim.write_text("untouched\n", encoding="utf-8")
            bait.symlink_to(victim)
        else:
            bait.write_text("untouched\n", encoding="utf-8")

        mod._atomic_write_text(target, "new\n")

        assert target.read_text(encoding="utf-8") == "new\n"
        assert bait.read_text(encoding="utf-8") == "untouched\n"
        assert bait.is_symlink() is as_symlink

    def test_same_process_concurrent_writes_leave_complete_file(self, target: Path) -> None:
        """E5: barrier 同期した複数スレッドが同じ target を書いても完全なレコードだけが残る。"""
        payloads = [f"payload-{i:03d}\n" for i in range(8)]
        barrier = threading.Barrier(len(payloads), timeout=5)
        errors: list[BaseException] = []

        def _write(text: str) -> None:
            """全スレッドの到着を待ってから書く。"""
            try:
                barrier.wait()
                mod._atomic_write_text(target, text)
            except BaseException as exc:
                errors.append(exc)

        threads = [threading.Thread(target=_write, args=(payload,)) for payload in payloads]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=5)
            assert not thread.is_alive()
        assert errors == []
        assert target.read_text(encoding="utf-8") in payloads
        assert [path for path in target.parent.iterdir() if path != target] == []


class TestWriteTextIfChanged:
    """_write_text_if_changed の分岐のテスト。"""

    @pytest.mark.parametrize(
        "existing",
        [None, b"old\n", b"\xff\xfe not utf-8\n"],
        ids=["F1-missing", "F1-different-content", "F1-non-utf8-existing"],
    )
    def test_writes_when_content_differs(self, tmp_path: Path, existing: bytes | None) -> None:
        """F1: 未作成・内容違い・非 UTF-8 の既存ファイルはいずれも書く。

        非 UTF-8 を `read_text` で比較すると `UnicodeDecodeError`（`ValueError` 系）になり、
        `write_env_pointer` の `OSError` ハンドラを素通りしてフックごと落ちる。バイト比較であることを固定する。
        """
        target = tmp_path / "env.sh"
        if existing is not None:
            target.write_bytes(existing)

        assert mod._write_text_if_changed(target, "body\n") is True
        assert target.read_text(encoding="utf-8") == "body\n"

    def test_identical_content_skips_the_write(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """F2: 内容が一致していれば `_atomic_write_text` を呼ばない。

        「書いた結果が同じ」ではなく「書きに行っていない」ことを見る。前者は
        無条件書き込みでも成立するため、fsync を省いた証拠にならない。
        """
        target = tmp_path / "env.sh"
        target.write_text("body\n", encoding="utf-8")
        monkeypatch.setattr(mod, "_atomic_write_text", _raise(AssertionError("同一内容で書き込みが走った")))

        assert mod._write_text_if_changed(target, "body\n") is False

    def test_unreadable_file_falls_through_to_write(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """F3: 読み取りに失敗したら「一致していない」として書きに行く。"""
        target = tmp_path / "env.sh"
        target.write_text("body\n", encoding="utf-8")
        monkeypatch.setattr(Path, "read_bytes", _raise(OSError("unreadable")))

        assert mod._write_text_if_changed(target, "body\n") is True

    def test_symlink_with_identical_content_is_replaced(self, tmp_path: Path) -> None:
        """F4: 内容が一致していても symlink なら実体ファイルへ戻す。

        `os.replace` による書き込みには「`env.sh` が別の場所へ向けられていたら実体へ戻す」
        自己修復が付随する。内容一致だけで省くとこの性質が静かに失われるため、symlink は比較の前に除外する。
        """
        real = tmp_path / "elsewhere.sh"
        real.write_text("body\n", encoding="utf-8")
        target = tmp_path / "env.sh"
        target.symlink_to(real)

        assert mod._write_text_if_changed(target, "body\n") is True
        assert not target.is_symlink()
        assert target.read_text(encoding="utf-8") == "body\n"


class TestResolveAncestorChain:
    """_resolve_ancestor_chain の祖先探索ロジックのテスト。"""

    def test_real_chain_includes_own_ppid(self) -> None:
        """G1: モックなしの実行で、チェーンの先頭が os.getppid() と一致すること。"""
        chain = mod._resolve_ancestor_chain()
        assert chain
        assert chain[0][0] == os.getppid()
        assert chain[0][1] != ""

    @pytest.mark.parametrize(
        "exc",
        [FileNotFoundError("ps not found"), subprocess.TimeoutExpired(cmd="ps", timeout=5)],
        ids=["G2-ps-missing", "G2-ps-timeout"],
    )
    def test_empty_when_ps_cannot_run(self, monkeypatch: pytest.MonkeyPatch, exc: Exception) -> None:
        """G2: `ps` の起動失敗・タイムアウトは空チェーン（fail-open）。"""
        monkeypatch.setattr(subprocess, "run", _raise(exc))
        assert mod._resolve_ancestor_chain() == []

    @pytest.mark.parametrize(
        ("returncode", "table", "depth", "expected"),
        [
            pytest.param(1, "", 4, [], id="G3-ps-nonzero"),
            pytest.param(
                0,
                "{ppid} 5000 Thu Aug 20 10:00:00 2026\n5000 6000 Thu Aug 20 09:00:00 2026\n"
                "6000 7000 Thu Aug 20 08:00:00 2026\n7000 1 Thu Aug 20 07:00:00 2026\n1 0 Thu Aug 20 00:00:00 2026\n",
                4,
                [
                    ("{ppid}", "Thu Aug 20 10:00:00 2026"),
                    (5000, "Thu Aug 20 09:00:00 2026"),
                    (6000, "Thu Aug 20 08:00:00 2026"),
                    (7000, "Thu Aug 20 07:00:00 2026"),
                ],
                id="G4-walks-until-parent-is-init",
            ),
            pytest.param(
                0,
                "{ppid} 5000 t0\n5000 6000 t1\n6000 7000 t2\n7000 8000 t3\n8000 9000 t4\n",
                2,
                [("{ppid}", "t0"), (5000, "t1")],
                id="G5-stops-at-max-depth",
            ),
            pytest.param(0, "999999999 1 t0\n", 4, [], id="G6-own-ppid-missing"),
            # 親が表に居なければ（照会時に終了していた）そこで打ち切る。
            pytest.param(0, "{ppid} 5000 t0\n", 4, [("{ppid}", "t0")], id="G7-parent-missing"),
            # ppid が int でない行・フィールド不足の行は読めない段として打ち切る。
            pytest.param(0, "{ppid} notanint t0\n", 4, [], id="G8-non-int-ppid"),
            pytest.param(0, "{ppid} 5000\n", 4, [], id="G8-missing-lstart"),
        ],
    )
    def test_chain_from_process_table(
        self,
        monkeypatch: pytest.MonkeyPatch,
        returncode: int,
        table: str,
        depth: int,
        expected: list[tuple[int | str, str]],
    ) -> None:
        """G3, G4, G5, G6, G7, G8: 合成したプロセス表（``{ppid}`` は os.getppid()）を PID ごとに照会し、祖先チェーンと各 lstart を組むこと。"""
        own_ppid = os.getppid()
        rows = {
            line.split(None, 1)[0]: line.split(None, 1)[1]
            for line in table.replace("{ppid}", str(own_ppid)).splitlines()
        }

        def _ps(args: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
            """``ps -o ppid=,lstart= -p <pid>`` を合成表から答える（表に無い PID は非 0 終了）。"""
            row = rows.get(args[-1])
            if row is None:
                return subprocess.CompletedProcess(args, 1, "")
            return subprocess.CompletedProcess(args, returncode, row)

        monkeypatch.setattr(subprocess, "run", _ps)
        monkeypatch.setattr(mod, "_MAX_ANCESTOR_DEPTH", depth)

        chain = mod._resolve_ancestor_chain()

        assert chain == [(own_ppid if pid == "{ppid}" else pid, lstart) for pid, lstart in expected]

    def test_all_levels_share_one_deadline(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """G9: 全段の ``ps`` は締め切り 1 本を共有し、使い切った後の段は照会しない。"""
        clock = iter([0.0, 1.0, 5.0])
        timeouts: list[float] = []

        def _ps(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            """渡された timeout を記録し、親 5000 を答える。"""
            timeouts.append(kwargs["timeout"])
            return subprocess.CompletedProcess(args, 0, "5000 t0\n")

        monkeypatch.setattr(mod.time, "monotonic", lambda: next(clock))
        monkeypatch.setattr(subprocess, "run", _ps)
        monkeypatch.setattr(mod, "_MAX_ANCESTOR_DEPTH", 4)

        assert mod._resolve_ancestor_chain() == [(os.getppid(), "t0")]
        assert timeouts == [mod._PS_TIMEOUT_SECONDS - 1.0]


def test_ps_call_routes_through_run_text() -> None:
    """G10: `ps` 呼び出しが `subprocess.run` 直呼びになっていないこと。

    `text=True` だけで encoding を指定しないと locale 依存のデコードになり、
    `UnicodeDecodeError` が `except (OSError, SubprocessError)` を貫通して
    docstring の「例外は発生しません」が破れる。encoding 指定を集約した `run_text` を
    迂回する経路自体を残さない（残すと次の追加でまた迂回側が選ばれる）。
    """
    source = Path(mod.__file__).read_text(encoding="utf-8")

    assert "subprocess.run(" not in source


class TestWriteAncestorPointer:
    """_write_ancestor_pointer の分岐のテスト。"""

    @pytest.mark.parametrize(
        "writes",
        [
            [("/root/a", "lstart-a")],
            [("/root/a", "lstart-a"), ("/root/a", "lstart-a-updated")],
            [("/root/a", "lstart-a"), ("/root/b", "lstart-b")],
        ],
        ids=["H1-new-pointer", "H1-refresh-matching-root", "H1-conflicting-root-overwrites"],
    )
    def test_last_write_wins(self, tmp_path: Path, writes: list[tuple[str, str]]) -> None:
        """H1: 常に最後に書いた root と lstart の 2 行になる（衝突しても poison しない）。"""
        path = tmp_path / "42"
        for root, lstart in writes:
            mod._write_ancestor_pointer(path, root, lstart)
        root, lstart = writes[-1]
        assert path.read_text(encoding="utf-8") == f"{root}\n{lstart}\n"

    def test_unchanged_pointer_refreshes_mtime_without_rewriting(self, tmp_path: Path) -> None:
        """H2: 内容が同じなら書き直さず（inode が変わらない）、GC の鮮度判定に使う mtime だけ進める。"""
        path = tmp_path / "42"
        mod._write_ancestor_pointer(path, "/root/a", "lstart-a")
        os.utime(path, (0, 0))
        inode = path.stat().st_ino

        mod._write_ancestor_pointer(path, "/root/a", "lstart-a")

        assert (path.stat().st_ino, path.stat().st_mtime > 0) == (inode, True)

    def test_write_failure_propagates(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """H3: 書き込み失敗の OSError はそのまま呼び出し元へ伝わる。"""
        monkeypatch.setattr(mod, "_atomic_write_text", _raise(OSError("disk full")))

        with pytest.raises(OSError, match="disk full"):
            mod._write_ancestor_pointer(tmp_path / "42", "/root/a", "lstart-a")


class TestGcThrottle:
    """_maybe_run_gc の throttle 挙動のテスト。"""

    @pytest.fixture
    def gc_dirs(self, tmp_path: Path) -> tuple[Path, Path, Path, Path]:
        """GC が走れば消える古い legacy ポインタと env.sh tmp を置き、(claq_dir, roots_dir, legacy, tmp) を返す。"""
        claq_dir = tmp_path / "bc"
        roots_dir = claq_dir / "roots"
        roots_dir.mkdir(parents=True)
        legacy = roots_dir / "latest"
        legacy.write_text("/old\n", encoding="utf-8")
        stale_env_tmp = claq_dir / f"{mod._ENV_TMP_PREFIX}stalexxx"
        stale_env_tmp.write_text("orphan\n", encoding="utf-8")
        for path in (legacy, stale_env_tmp):
            _age(path, _PAST_GRACE)
        return claq_dir, roots_dir, legacy, stale_env_tmp

    @pytest.mark.parametrize(
        ("stamp_age", "runs"),
        [(None, True), (0, False), (mod._GC_THROTTLE_SECONDS + 60, True)],
        ids=["I1-stamp-absent", "I2-stamp-fresh", "I3-stamp-stale"],
    )
    def test_stamp_age_decides_whether_gc_runs(
        self, gc_dirs: tuple[Path, Path, Path, Path], stamp_age: float | None, runs: bool
    ) -> None:
        """I1, I2, I3: stamp が無いか throttle 間隔より古ければ GC を走らせて stamp を残し、新しければ何もしない。"""
        claq_dir, roots_dir, legacy, stale_env_tmp = gc_dirs
        stamp = claq_dir / mod._GC_STAMP_FILENAME
        if stamp_age is not None:
            stamp.touch()
            _age(stamp, stamp_age)

        mod._maybe_run_gc(claq_dir, roots_dir, keep_pids=frozenset())

        assert legacy.exists() is not runs
        assert stale_env_tmp.exists() is not runs
        assert stamp.exists()

    def test_stamp_stat_failure_is_treated_as_absent(self, gc_dirs: tuple[Path, Path, Path, Path]) -> None:
        """I4: stamp の stat が「無い」で失敗したら初回とみなして GC を走らせる。"""
        claq_dir, roots_dir, legacy, _tmp = gc_dirs

        with _failing("stat", lambda path: path.name == mod._GC_STAMP_FILENAME, FileNotFoundError(2, "no stamp")):
            mod._maybe_run_gc(claq_dir, roots_dir, keep_pids=frozenset())

        assert not legacy.exists()

    def test_stamp_touch_failure_skips_gc_and_propagates(
        self, gc_dirs: tuple[Path, Path, Path, Path], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """I5: stamp を書けなければ GC を走らせずに失敗を伝える（呼び出し元が 1 回警告する）。"""
        claq_dir, roots_dir, legacy, _tmp = gc_dirs
        monkeypatch.setattr(Path, "touch", _raise(OSError("boom")))

        with pytest.raises(OSError):
            mod._maybe_run_gc(claq_dir, roots_dir, keep_pids=frozenset())

        assert legacy.exists()


class TestPidIsAlive:
    """_pid_is_alive の判定分岐のテスト。"""

    @pytest.mark.parametrize(
        ("pid", "expected"), [(os.getpid(), True), (0, False), (-1, False)], ids=["J1-self", "J2-zero", "J2-negative"]
    )
    def test_pid_sign_and_self(self, pid: int, expected: bool) -> None:
        """J1, J2: 自プロセスは生存。pid=0 は自プロセスグループへのシグナルになるため 0 以下は常に False。"""
        assert mod._pid_is_alive(pid) is expected

    def test_dead_pid_is_not_alive(self) -> None:
        """J3: 終了済みの PID は生存していない。"""
        assert mod._pid_is_alive(_dead_pid()) is False

    @pytest.mark.parametrize(
        ("exc", "expected"),
        [(PermissionError, True), (OSError("unexpected"), False), (OverflowError, False)],
        ids=["J4-permission", "J5-other-oserror", "J6-overflow"],
    )
    def test_kill_error_decides_liveness(
        self, monkeypatch: pytest.MonkeyPatch, exc: BaseException | type[BaseException], expected: bool
    ) -> None:
        """J4, J5, J6: kill の PermissionError は存在すると見なし、その他の OSError と C の int に収まらない PID は不在と見なす。"""

        def _boom(_pid: int, _sig: int) -> None:
            """kill の失敗を模す。"""
            raise exc

        monkeypatch.setattr(mod.os, "kill", _boom)
        assert mod._pid_is_alive(12345) is expected


class TestGcRoots:
    """_gc_roots / _root_cutoff / _gc_stale_temp_files の削除判定のテスト。"""

    @pytest.mark.parametrize(
        ("name", "age", "keep", "survives"),
        [
            # Unicode の数字や C の int に収まらない数字の名前でも落ちない（落ちると保護フックが素通りになる）
            pytest.param("²", _PAST_GRACE, False, False, id="K1-unicode-digit-past-grace"),
            pytest.param("9" * 40, _PAST_GRACE, False, False, id="K1-huge-pid-past-grace"),
            # 旧形式は猶予後に削除する
            pytest.param("999999.sh", _PAST_GRACE, False, False, id="K1-legacy-pid-sh-past-grace"),
            pytest.param("latest", _PAST_GRACE, False, False, id="K1-legacy-latest-past-grace"),
            pytest.param("latest.sh", _PAST_GRACE, False, False, id="K1-legacy-latest-sh-past-grace"),
            # rename 直前の一時ファイル（mkstemp・旧 writer 残骸・env.sh tmp）を race で消さない
            pytest.param("env.sh.tmp.12345", 0, False, True, id="K2-fresh-env-sh-tmp"),
            pytest.param("555555.tmp.666666", 0, False, True, id="K2-fresh-legacy-writer-tmp"),
            pytest.param("555555.tmp.abcdefgh", 0, False, True, id="K2-fresh-mkstemp-tmp"),
            pytest.param("<self>", 0, False, True, id="K3-alive-fresh"),
            # 稼働中のホストは毎 hook で mtime を更新するため、古いままなのは PID 再利用と判断する
            pytest.param("<self>", mod._MAX_ROOT_AGE_SECONDS + 3600, False, False, id="K4-alive-past-max-age"),
            # 書き込み直後の短命プロセスは 1 サイクル猶予する
            pytest.param("<dead>", 0, False, True, id="K5-dead-within-grace"),
            pytest.param("<dead>", _PAST_GRACE, False, False, id="K6-dead-past-grace"),
            # 使い捨ての中間 shell に書いたばかりのポインタが同じ GC 呼び出しで自壊しない
            pytest.param("<dead>", _PAST_GRACE, True, True, id="K7-dead-past-grace-in-keep-pids"),
        ],
    )
    def test_gc_roots_decides_each_entry(
        self, tmp_path: Path, name: str, age: float, keep: bool, survives: bool
    ) -> None:
        """K1, K2, K3, K4, K5, K6, K7: roots/ の 1 エントリが名前（``<self>`` は自 PID・``<dead>`` は不在 PID）・経過時間・keep_pids で判定されること。"""
        name = {"<self>": str(os.getpid()), "<dead>": str(_dead_pid())}.get(name, name)
        roots_dir = tmp_path / "roots"
        roots_dir.mkdir()
        entry = roots_dir / name
        entry.write_text("/old\n", encoding="utf-8")
        _age(entry, age)

        mod._gc_roots(roots_dir, time.time(), keep_pids=frozenset({int(name)}) if keep else frozenset())

        assert entry.exists() is survives

    def test_entry_unlink_failure_is_ignored(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """K8: 削除対象エントリの unlink 失敗は例外にせず、エントリは残る。"""
        roots_dir = tmp_path / "roots"
        roots_dir.mkdir()
        entry = roots_dir / "424242"
        entry.write_text("/x\n", encoding="utf-8")
        _age(entry, _PAST_GRACE)
        monkeypatch.setattr(mod, "_pid_is_alive", lambda _pid: False)
        monkeypatch.setattr(Path, "unlink", _raise(OSError("boom")))

        mod._gc_roots(roots_dir, time.time(), keep_pids=frozenset())

        assert entry.exists()

    def test_missing_dir_is_noop(self, tmp_path: Path) -> None:
        """K9, L3: 列挙できないディレクトリでは roots GC も env.sh tmp GC も例外を送出しない。"""
        mod._gc_roots(tmp_path / "does-not-exist", time.time(), keep_pids=frozenset())
        mod._gc_stale_temp_files(tmp_path / "does-not-exist", time.time())

    def test_stale_temp_gc_removes_only_old_env_sh_tmp(self, tmp_path: Path) -> None:
        """L1: claq_dir 直下では猶予切れの env.sh.tmp.* だけを回収し、新鮮な tmp とプレフィックス不一致の state は残す。

        survivor（env.sh・mem.db・無関係ファイル）も stale tmp と同じ古い mtime にする。新鮮なまま残すと、
        プレフィックスを ``env.sh`` まで広げた実装でもこのテストは緑になる。
        """
        claq_dir = tmp_path / "bc"
        claq_dir.mkdir()
        fresh = claq_dir / f"{mod._ENV_TMP_PREFIX}freshxxx"
        fresh.write_text("in-flight\n", encoding="utf-8")
        stale = claq_dir / f"{mod._ENV_TMP_PREFIX}stalexxx"
        stale.write_text("orphan\n", encoding="utf-8")
        _age(stale, _PAST_GRACE)
        kept = {
            claq_dir / mod._ENV_FILENAME: "keep-env\n",
            claq_dir / "mem.db": "keep-db\n",
            claq_dir / "unrelated.txt": "keep-other\n",
        }
        for path, text in kept.items():
            path.write_text(text, encoding="utf-8")
            _age(path, _PAST_GRACE)

        mod._gc_stale_temp_files(claq_dir, time.time())

        assert fresh.exists()
        assert not stale.exists()
        assert {path: path.read_text(encoding="utf-8") for path in kept} == kept

    def test_env_sh_tmp_stat_failure_is_ignored(self, tmp_path: Path) -> None:
        """L2: env.sh.tmp.* の stat 失敗は無視する。"""
        claq_dir = tmp_path / "bc"
        claq_dir.mkdir()
        entry = claq_dir / f"{mod._ENV_TMP_PREFIX}statfail"
        entry.write_text("x\n", encoding="utf-8")
        # 古くしておき、stat の失敗だけが削除を止めていることにする（新しいファイルは失敗が無くても残る）
        _age(entry, _PAST_GRACE)

        with _failing("stat", lambda path: path == entry, OSError("boom")):
            mod._gc_stale_temp_files(claq_dir, time.time())

        assert entry.exists()


def _run_env_sh(home: Path, *, script: str = _SOURCE_AND_RUN) -> subprocess.CompletedProcess[str]:
    """clean shell（HOME と PATH だけの環境）で ``script`` を実行する。"""
    return subprocess.run(
        ["sh", "-c", script],
        capture_output=True,
        text=True,
        env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
    )


def _ps_lstart(pid: int, env: dict[str, str]) -> str:
    """``env`` のもとで ``ps -o lstart=`` が返す ``pid`` の起動時刻を返す（存在しない PID には空文字列）。"""
    result = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, env=env)
    return result.stdout.rstrip("\n")


def _lstart_for(pid: int) -> str:
    """``pid`` の現在の起動時刻を ``LC_ALL=C`` で取得する（writer 実装と同じロケール固定・非正規化）。"""
    return _ps_lstart(pid, {**os.environ, "LC_ALL": "C"})


def _write_pointer(roots_dir: Path, pid: int, root: Path) -> None:
    """``roots/<pid>`` へ ``root\\n<pid の実 lstart>\\n`` の 2 行フォーマットで書く。"""
    roots_dir.mkdir(parents=True, exist_ok=True)
    (roots_dir / str(pid)).write_text(f"{root}\n{_lstart_for(pid)}\n", encoding="utf-8")


def _assert_resolved(result: subprocess.CompletedProcess[str]) -> None:
    """resolver が root を解決して claq_run を実行できたことを確かめる。"""
    assert result.returncode == 0, result.stderr
    assert "ran:marker" in result.stdout


def _assert_unresolved(result: subprocess.CompletedProcess[str]) -> None:
    """resolver が推測せず 127 で止まったことを確かめる。"""
    assert result.returncode == 127
    assert "could not resolve the plugin root" in result.stderr


@pytest.fixture
def roots_dir(_isolate_home: Path) -> Path:
    """``~/.claq/env.sh`` にテンプレートを置き、``roots/`` の場所（未作成）を返す。"""
    claq_dir = _isolate_home / BASE_DIR_NAME
    claq_dir.mkdir(parents=True, exist_ok=True)
    (claq_dir / "env.sh").write_text(_ENV_TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
    return claq_dir / "roots"


class TestEnvShRealExecution:
    """生成された env.sh を実際に source し、tier の各分岐を実行検証する。

    ``sh -c`` で起動した子の $PPID はテストプロセス自身の PID になる。``os.getpid()`` に置いた
    ポインタは、直接起動なら直接 PPID、内側にもう 1 段 ``sh -c`` を挟めば祖先として読まれる。
    """

    @pytest.mark.parametrize(
        ("root_name", "script"),
        [
            pytest.param("pointer-root", _SOURCE_AND_RUN, id="M1-direct-ppid"),
            pytest.param("pointer-root", _NESTED_SOURCE_AND_RUN, id="M2-ancestor-when-direct-ppid-misses"),
            # 直接 PPID（中間 sh）に lstart が食い違うポインタ（PID 再利用）を書き、スキップさせる
            pytest.param(
                "pointer-root",
                'printf "not-a-real-root\\nintentionally-wrong-lstart\\n" > "$HOME/.claq/roots/$$"\n'
                + _NESTED_SOURCE_AND_RUN,
                id="M3-pid-reuse-at-direct-ppid-falls-through",
            ),
            # 直接 PPID の空ポインタは不正データとしてスキップし、walk を続ける（read 側の防御）
            pytest.param(
                "pointer-root",
                'printf "" > "$HOME/.claq/roots/$$"\n' + _NESTED_SOURCE_AND_RUN,
                id="M4-empty-direct-pointer-skipped",
            ),
            # $・空白・二重引用符・backtick を含む root がシェル展開されない
            pytest.param('plugin$var with space and "quote`tick', _SOURCE_AND_RUN, id="M5-special-characters-root"),
        ],
    )
    def test_resolves_from_test_process_pointer(
        self, tmp_path: Path, _isolate_home: Path, roots_dir: Path, root_name: str, script: str
    ) -> None:
        """M1, M2, M3, M4, M5: テストプロセスに置いた有効なポインタへ、直接または不正な直接 PPID を飛ばして解決すること。"""
        _write_pointer(roots_dir, os.getpid(), _make_plugin_root(tmp_path / root_name))

        _assert_resolved(_run_env_sh(_isolate_home, script=script))

    def test_ancestor_beyond_depth_limit_exits_127(self, tmp_path: Path, _isolate_home: Path, roots_dir: Path) -> None:
        """M6: 3 段祖先（walk 上限 2 段の外側）にしかポインタが無ければ、推測せず 127 にする。

        writer は host インスタンス専有の 2 段（bash tool の shell とその親）にしか書かない設計
        （共有祖先での衝突を構造的に起こさないため）。resolver の walk 上限も同じ 2 段である
        ことをここで固定する。深いネストの文字列エスケープを避けるため、各層を argv リストとして
        組み立て、``shlex.quote`` で 1 段ずつ包む。
        """
        # テストプロセス自身（inner から見て depth 2）にのみポインタを置く — walk 上限（depth 0/1）の外側
        _write_pointer(roots_dir, os.getpid(), _make_plugin_root(tmp_path / "pointer-root"))
        script_file = tmp_path / "depth3.sh"
        script_file.write_text(_SOURCE_AND_RUN, encoding="utf-8")

        # `; exit $?` を各層に付ける: 単一コマンドだけの `sh -c` は tail-call 最適化で自分自身を
        # exec 置換することがあり（実機で確認済み）、意図した 3 段ネストが 1〜2 段に潰れる。
        # 複数コマンドにして exec 置換を防ぎ、fork による本物の 3 段チェーンを作る。
        middle = ["sh", "-c", f"{shlex.join(['sh', str(script_file)])}; exit $?"]
        result = _run_env_sh(_isolate_home, script=f"{shlex.join(middle)}; exit $?")

        _assert_unresolved(result)

    def test_two_unrelated_alive_hosts_exit_127(self, tmp_path: Path, _isolate_home: Path, roots_dir: Path) -> None:
        """M7: 祖先ではない 2 つの実在プロセスの root が対立していても、当て推量せず 127 にする。

        root 値合意のような fallback で片方を静かに採用しない。
        """
        procs = [subprocess.Popen(["sleep", "5"]) for _ in range(2)]
        try:
            for proc, name in zip(procs, ("root-a", "root-b"), strict=True):
                _write_pointer(roots_dir, proc.pid, _make_plugin_root(tmp_path / name))

            _assert_unresolved(_run_env_sh(_isolate_home))
        finally:
            for proc in procs:
                proc.terminate()
                proc.wait()

    def test_resolves_when_writer_runs_under_non_c_locale(
        self, tmp_path: Path, _isolate_home: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """M8: writer の ambient locale が C でなくても、resolver（事実上 C ロケール）から解決できること。

        ``ps -o lstart=`` の出力はロケール依存（``LANG=ja_JP.UTF-8`` では ``木  8/20 ...``）。
        writer/resolver 双方が ``LC_ALL=C`` を明示するため一致する必要がある —— writer 側の
        ``LC_ALL`` 指定漏れという実機で踏んだ回帰を固定する。単に ``LANG`` を設定して成功を見る
        だけでは ``LC_ALL`` 注入を外した回帰を検知できないので、先に C 版と ja 版の
        ``ps -o lstart=`` が実際に異なることを確かめ、差分が無い環境ではスキップして偽の green を防ぐ。
        """
        ja_env = {**os.environ, "LANG": "ja_JP.UTF-8"}
        ja_env.pop("LC_ALL", None)
        if _lstart_for(os.getpid()) == _ps_lstart(os.getpid(), ja_env):
            pytest.skip("ja_JP.UTF-8 locale not available on this host; ps -o lstart= is locale-invariant here")

        monkeypatch.setenv("LANG", "ja_JP.UTF-8")
        monkeypatch.delenv("LC_ALL", raising=False)

        _write_env_pointer_for(_make_plugin_root(tmp_path / "plugin"))

        _assert_resolved(_run_env_sh(_isolate_home))  # env は HOME/PATH のみ（LANG 無し）

    @pytest.mark.parametrize(
        ("content", "message"),
        [
            pytest.param(None, True, id="M9-no-candidates"),
            pytest.param(b"", True, id="M9-empty-pointer"),
            # 1 行目が root、2 行目が lstart として読まれるだけで評価されず、lstart 不一致で 127
            pytest.param(b"printf ROOT_FILE_EXECUTED >&2\nCLAQ_ROOT=/x\n", True, id="M9-shell-code-in-pointer"),
            # writer は NUL を書かない。読み取りがどう切れても評価されないことが本質で、終了コードは問わない
            pytest.param(b"printf ROOT_FILE_EXECUTED >&2\x00/tmp/x\n", False, id="M9-embedded-nul"),
        ],
    )
    def test_invalid_self_pointer_is_never_executed(
        self, _isolate_home: Path, roots_dir: Path, content: bytes | None, message: bool
    ) -> None:
        """M9: 自 PID のポインタが無い・空・shell コード入りでは 127 にし、どの内容もコードとして実行しない。"""
        if content is not None:
            roots_dir.mkdir()
            (roots_dir / str(os.getpid())).write_bytes(content)

        result = _run_env_sh(_isolate_home)

        assert "ROOT_FILE_EXECUTED" not in result.stderr
        if message:
            _assert_unresolved(result)

    def test_symlink_pointer_is_read_like_a_regular_file(
        self, tmp_path: Path, _isolate_home: Path, roots_dir: Path
    ) -> None:
        """M10: symlink のポインタも通常ファイルと同じく読む（同一 UID の書き手は区別できないので、symlink の検査は置かない）。"""
        pointer_path = roots_dir / str(os.getpid())
        _write_pointer(roots_dir, os.getpid(), _make_plugin_root(tmp_path / "pointer-root"))
        assert _run_env_sh(_isolate_home).returncode == 0

        real_pointer = tmp_path / "real-pointer"
        real_pointer.write_text(pointer_path.read_text(encoding="utf-8"), encoding="utf-8")
        pointer_path.unlink()
        pointer_path.symlink_to(real_pointer)

        assert _run_env_sh(_isolate_home).returncode == 0

    def test_end_to_end_via_write_env_pointer(self, tmp_path: Path, _isolate_home: Path) -> None:
        """M11: write_env_pointer が書いた env.sh をそのまま source して解決できる（統合確認）。"""
        _write_env_pointer_for(_make_plugin_root(tmp_path / "plugin"))

        _assert_resolved(_run_env_sh(_isolate_home))

    def test_no_internal_variables_leak_into_caller_shell(
        self, tmp_path: Path, _isolate_home: Path, roots_dir: Path
    ) -> None:
        """M12: source 後、resolver 内部の一時変数（root path や lstart を保持しうるものを含む）が呼び出し元シェルに残らないこと。

        bootstrap 行は ``.`` で呼び出し元シェルに直接効くため、内部変数を unset し忘れると md 側の
        セッションを汚染する。
        """
        _write_pointer(roots_dir, os.getpid(), _make_plugin_root(tmp_path / "pointer-root"))
        leak_vars = (
            "_claq_env_root",
            "_claq_walk_pid",
            "_claq_walk_depth",
            "_claq_walk_parent",
            "_claq_walk_candidate_pid",
            "_claq_walk_pointer",
            "_claq_walk_root",
            "_claq_walk_recorded_lstart",
            "_claq_walk_actual_lstart",
        )
        printf_args = " ".join(f'"${{{name}:-U}}"' for name in leak_vars)
        printf_fmt = "[%s]" * len(leak_vars)

        result = _run_env_sh(_isolate_home, script=f"{_SOURCE_AND_RUN}printf 'leak={printf_fmt}\\n' {printf_args}\n")

        _assert_resolved(result)
        assert f"leak={'[U]' * len(leak_vars)}" in result.stdout

    def test_gc_removed_dead_pointer_then_resolver_exits_127(
        self, tmp_path: Path, _isolate_home: Path, roots_dir: Path
    ) -> None:
        """M13: GC が不在 PID のポインタを実際に消し、その結果を resolver が「候補ゼロ」の 127 として扱うこと。"""
        roots_dir.mkdir()
        dead_entry = roots_dir / str(_dead_pid())
        dead_entry.write_text(f"{tmp_path / 'stale-root'}\nsome-lstart\n", encoding="utf-8")
        _age(dead_entry, _PAST_GRACE)

        mod._gc_roots(roots_dir, time.time(), keep_pids=frozenset())
        assert not dead_entry.exists()

        _assert_unresolved(_run_env_sh(_isolate_home))
