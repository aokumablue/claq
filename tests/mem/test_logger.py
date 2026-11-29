# デシジョンテーブル
#
# A. 関数: claq.mem.logger.get
# | ID | component | 期待値                          | 備考 |
# |----|-----------|---------------------------------|------|
# | A1 | 任意の名前 | claq.mem.<component> のロガー  |      |
#
# B. 関数: claq.mem.logger.setup（_file_handler を含む）
# | ID | log_dir と親          | 日次ログファイル      | 期待値                                     | 備考                                        |
# |----|-----------------------|-----------------------|--------------------------------------------|---------------------------------------------|
# | B1 | 任意                  | 任意                  | ファイルと stderr の 2 ハンドラ、INFO      |                                             |
# | B2 | どちらも無い          | 無い                  | 親と log_dir を 0700、ファイルを 0600 で作る | mkdir(parents) は親へ mode を適用しない     |
# | B3 | ある                  | ある（0600）          | 同じファイルを再利用する                   | O_EXCL の FileExistsError を握る            |
# | B4 | ある                  | ある（0644）          | chmod で 0600 に揃える                     | 競合で他方が作った場合も mode を揃える      |
#
# C. 軸: 出力先（_RedactingFormatter・_stderr_handler）
# | ID | レベル  | FILE_ONLY | メッセージ     | 期待値                         | 備考                         |
# |----|---------|-----------|----------------|--------------------------------|------------------------------|
# | C1 | INFO    | なし      | シークレット入り | ファイルに [REDACTED] で書く | redact を全記録に通す        |
# | C2 | ERROR   | あり      | 任意           | ファイルだけ、stderr に出ない  | 利用者向け 1 行の重複を防ぐ  |
# | C3 | ERROR   | なし      | 任意           | ファイルと stderr の両方       |                              |
# | C4 | INFO    | なし      | 任意           | ファイルだけ、stderr に出ない  | stderr は WARNING 以上       |

"""claq.mem.logger のテスト。"""

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

import claq.mem.logger as logger

from ._support import reset_mem_logger


@pytest.fixture(autouse=True)
def _reset_logger() -> Iterator[None]:
    """各テストの前後でロガーのハンドラを外す。"""
    reset_mem_logger()
    yield
    reset_mem_logger()


def _mem_root() -> logging.Logger:
    """claq.mem のルートロガーを返す。"""
    return logging.getLogger("claq.mem")


def _flushed_log_text(log_dir: Path) -> str:
    """全ハンドラを flush し、log_dir の日次ログファイルの中身を返す。"""
    for handler in _mem_root().handlers:
        handler.flush()
    return next(log_dir.glob("mem-*.log")).read_text()


def test_get_returns_child_logger() -> None:
    """A1: get はコンポーネント名を付けた claq.mem 配下のロガーを返す。"""
    log = logger.get("TEST")
    assert isinstance(log, logging.Logger)
    assert log.name == "claq.mem.TEST"


def test_setup_adds_two_handlers_at_info(tmp_path: Path) -> None:
    """B1: ファイル出力と stderr の 2 ハンドラを INFO で付ける。"""
    logger.setup(tmp_path)
    assert len(_mem_root().handlers) == 2
    assert _mem_root().level == logging.INFO


def test_setup_closes_dirs_and_reuses_log_file(tmp_path: Path) -> None:
    """B2, B3: ログ用ディレクトリと**その親**を 0700、日次ログファイルを 0600 で作り、再 setup では同じファイルを使う。

    `mkdir(parents=True)` は mode を親へ適用しない。ロガーは
    `_load_settings_or_raise()` の中でどの ``Database()`` よりも先に走るため、
    DB を開かずに終わる経路（``mem list --kind bogus``）では `~/.claq` を最初に
    作るのがロガーになる。そこで 0700 にしないと ``drwxr-xr-x``（0755）のまま残り、
    CLAUDE.md が定める「`~/.claq` の 0700」を割る。
    """
    root = tmp_path / "claq-root"
    logs = root / "logs"
    logger.setup(logs)
    existing = sorted(logs.glob("mem-*.log"))
    assert len(existing) == 1
    assert root.stat().st_mode & 0o777 == 0o700
    assert logs.stat().st_mode & 0o777 == 0o700
    assert existing[0].stat().st_mode & 0o777 == 0o600

    reset_mem_logger()
    logger.setup(logs)
    assert sorted(logs.glob("mem-*.log")) == existing
    assert existing[0].stat().st_mode & 0o777 == 0o600


def test_setup_tightens_existing_log_file_mode(tmp_path: Path) -> None:
    """B4: 既に 0644 で存在する日次ログファイルは作り直さず 0600 に揃える。"""
    logger.setup(tmp_path)
    log_file = next(tmp_path.glob("mem-*.log"))
    reset_mem_logger()
    log_file.chmod(0o644)

    logger.setup(tmp_path)

    assert sorted(tmp_path.glob("mem-*.log")) == [log_file]
    assert log_file.stat().st_mode & 0o777 == 0o600


def test_messages_are_written_to_file_with_secrets_redacted(tmp_path: Path) -> None:
    """C1: ログメッセージはファイルへ書かれ、シークレットは [REDACTED] に置換される。"""
    logger.setup(tmp_path)
    log = logger.get("TEST")
    log.info("test message 12345")
    log.info("token=" + "sk-ant-" + "api03-" + "A" * 90)
    content = _flushed_log_text(tmp_path)
    assert "test message 12345" in content
    assert "[REDACTED]" in content
    assert "sk-ant-api03-" not in content


def test_file_only_records_skip_stderr_but_reach_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """C2, C3: ``FILE_ONLY`` を付けた記録はファイルにだけ書かれ、付けない WARNING 以上は stderr にも出る。

    呼び出し側が利用者向けの 1 行を自分で stderr へ出す経路で、同じ失敗が 2 行にならないこと。
    """
    logger.setup(tmp_path)
    log = logger.get("TEST")
    log.error("file only failure", extra=logger.FILE_ONLY)
    log.error("shared failure")

    content = _flushed_log_text(tmp_path)
    stderr = capsys.readouterr().err
    assert "file only failure" in content
    assert "shared failure" in content
    assert "file only failure" not in stderr
    assert "shared failure" in stderr


def test_info_records_reach_file_but_not_stderr(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """C4: FILE_ONLY を付けない INFO はファイルにだけ書かれ、stderr には出ない（stderr は WARNING 以上）。"""
    logger.setup(tmp_path)
    logger.get("TEST").info("info only record")

    assert "info only record" in _flushed_log_text(tmp_path)
    assert "info only record" not in capsys.readouterr().err
