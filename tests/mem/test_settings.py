# デシジョンテーブル
#
# A. 関数: claq.mem.settings._default_data_dir
# | ID | CLAQ_DATA_PATH | CLAQ_HOME | 期待値                        | 備考                         |
# |----|----------------|-----------|-------------------------------|------------------------------|
# | A1 | 非空           | 任意      | CLAQ_DATA_PATH のパス         | 呼び出し時に読む             |
# | A2 | 未設定         | 設定あり  | CLAQ_HOME/.claq               | 同一プロセスで A1 の後に変更 |
# | A3 | 空文字         | 設定あり  | CLAQ_HOME/.claq               | 空文字は未設定と同じに扱う   |
#
# B. クラス: claq.mem.settings.Settings
# | ID | 操作                         | 期待値                                         | 備考             |
# |----|------------------------------|------------------------------------------------|------------------|
# | B1 | 構築して導出パスを読む       | data_path / mem.db / logs を返し、何も作らない |                  |
# | B2 | 削除済みの設定・state API    | 属性が存在しない                               | 再導入を検知する |

"""settings のテスト。

Settings はハードコード既定値のみを持つランタイム設定であり、
永続化するランタイム状態を持たないことを検証する。
"""

from pathlib import Path

import pytest

from claq.lib.constants import BASE_DIR_NAME
from claq.mem import settings as settings_mod
from claq.mem.settings import Settings

#: 削除済みの設定項目と state 永続化 API。どれも再導入しない。
_REMOVED_ATTRIBUTES = (
    *("context_warm_tokens", "context_warm_days", "context_max_tokens"),  # warm 層と旧トークン上限
    *("sync", "team"),  # PostgreSQL チーム同期
    # チャンク・自動圧縮（死コード化のため削除済み）
    *("excluded_projects", "search_half_life_days", "chunk_max_length", "context_chunk_count"),
    *("context_hot_tokens", "context_hot_hours", "context_digest_tokens", "context_digest_count"),
    *("auto_compact_enabled", "auto_compact_interval_days", "last_compacted_at", "embedding_model"),
    *("save", "load", "state_path"),  # state ファイルの読み書き
)


#: autouse フィクスチャが差し替える前の実装。環境変数を読む本物の経路を検査するテストで戻す。
_REAL_DEFAULT_DATA_DIR = settings_mod._default_data_dir


@pytest.fixture(autouse=True)
def _patch_default_data_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """各テストで ~/.claq の代わりに一時ディレクトリを使う。"""
    monkeypatch.setattr(settings_mod, "_default_data_dir", lambda: tmp_path)


def test_default_data_dir_reads_env_at_call_time(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A1, A2: 呼び出しのたびに、CLAQ_DATA_PATH があればそれを、無ければ CLAQ_HOME 配下の .claq をデータディレクトリにする。

    利用者の環境の CLAQ_HOME / CLAQ_DATA_PATH に結果が左右されないよう、両方をテストの中で決める。
    """
    monkeypatch.setattr(settings_mod, "_default_data_dir", _REAL_DEFAULT_DATA_DIR)
    custom = tmp_path / "custom-data"
    monkeypatch.setenv("CLAQ_DATA_PATH", str(custom))
    assert settings_mod.Settings().data_path == custom

    monkeypatch.delenv("CLAQ_DATA_PATH")
    monkeypatch.setenv("CLAQ_HOME", str(tmp_path))
    assert settings_mod.Settings().data_path == tmp_path / BASE_DIR_NAME


def test_default_data_dir_treats_empty_data_path_as_unset(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A3: CLAQ_DATA_PATH が空文字なら未設定と同じに CLAQ_HOME 配下の .claq を使う（カレントディレクトリを DB の置き場にしない）。"""
    monkeypatch.setattr(settings_mod, "_default_data_dir", _REAL_DEFAULT_DATA_DIR)
    monkeypatch.setenv("CLAQ_DATA_PATH", "")
    monkeypatch.setenv("CLAQ_HOME", str(tmp_path))
    assert settings_mod.Settings().data_path == tmp_path / BASE_DIR_NAME


def test_defaults_and_derived_paths_without_touching_disk(tmp_path: Path) -> None:
    """B1: 既定値と導出パスを返し、構築してもファイルを 1 つも作らない。"""
    s = Settings()

    assert (s.data_path, s.db_path, s.log_dir) == (
        tmp_path,
        tmp_path / "mem.db",
        tmp_path / "logs",
    )
    assert list(tmp_path.iterdir()) == []


def test_removed_settings_and_state_api_stay_absent() -> None:
    """B2: 削除済みの設定項目・state 永続化 API が Settings に存在しない（インスタンス経由でクラス属性も見る）。"""
    s = Settings()
    for name in _REMOVED_ATTRIBUTES:
        assert not hasattr(s, name), name
