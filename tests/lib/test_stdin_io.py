# デシジョンテーブル
#
# A. 関数: claq.lib.stdin_io._stdin_is_absent
# | ID | sys.stdin | isatty()            | 期待値 | 備考                                         |
# |----|-----------|---------------------|--------|----------------------------------------------|
# | A1 | None      | -                   | True   | detach された子プロセス                      |
# | A2 | あり      | True                | True   | 人手による直接起動                           |
# | A3 | あり      | False               | False  | パイプ                                       |
# | A4 | あり      | OSError・ValueError | False  | 判定不能は読み取り側へ委ねる（fail-open 防止） |
#
# B. 関数: claq.lib.stdin_io._read_stdin_bytes
# | ID | fileno() | 受信済み | 次の事象                       | 期待値                                   | 備考                              |
# |----|----------|----------|--------------------------------|------------------------------------------|-----------------------------------|
# | B1 | 例外     | -        | -                              | StdinUnavailableError                    | 閉じた stdin                      |
# | B2 | 成功     | 0        | read 例外                      | StdinUnavailableError                    | Windows パイプと同型              |
# | B3 | 成功     | 0        | 最初のバイトが時間内に届かない | StdinUnavailableError（秒数を含む）      | STDIN_FIRST_BYTE_TIMEOUT          |
# | B4 | 成功     | 0→上限   | チャンクが続く                 | 要求量 min(CHUNK, 残り) で読み結合を返す | 上限に達したら止まる              |
# | B5 | 成功     | 1 以上   | EOF                            | 部分データ（警告なし）                   |                                   |
# | B6 | 成功     | 1 以上   | 書き手が止まる                 | 部分データ + stderr 警告                 | STDIN_READ_DEADLINE_SECONDS       |
# | B7 | 成功     | 1 以上   | read 例外                      | 部分データ（警告なし）                   | 壊れた JSON として後段が deny     |
# | B8 | 実 fd    | 0        | パイプにデータ                 | os.read で読む（read1 を使わない）       | BufferedReader のロックで abort しない |
#
# C. 関数: claq.lib.stdin_io.read_raw_stdin
# | ID | stdin      | 大きさ   | 期待値                           | 備考                         |
# |----|------------|----------|----------------------------------|------------------------------|
# | C1 | 無い（TTY）| -        | ""                               | 読まない                     |
# | C2 | 読めない   | -        | ""                               | 非保護経路は空で受ける       |
# | C3 | パイプ     | 上限以内 | 全文                             |                              |
# | C4 | パイプ     | 上限超   | 上限バイトで切り、壊れた文字は置換 |                            |
#
# D. 関数: claq.lib.stdin_io.read_raw_stdin_with_truncation
# | ID | stdin      | 大きさ   | 期待値                     | 備考                                  |
# |----|------------|----------|----------------------------|---------------------------------------|
# | D1 | 無い（TTY）| -        | ("", False)                |                                       |
# | D2 | 読めない   | -        | StdinUnavailableError      | 保護 hook が deny に倒す              |
# | D3 | パイプ     | 上限以内 | (全文, False)              |                                       |
# | D4 | パイプ     | 上限超   | (上限で切った文, True)     | MAX_STDIN_BYTES + 1 まで読んで判定    |
#
# E. 関数: claq.lib.stdin_io.stdin_unreadable_message / truncated_input_message
# | ID | 関数                     | 期待値                                         | 備考                 |
# |----|--------------------------|------------------------------------------------|----------------------|
# | E1 | stdin_unreadable_message | hook 名と理由を含む BLOCKED 文                 | 4 つの保護 hook 共通 |
# | E2 | truncated_input_message  | 上限バイト数・hook 名・対象を含む BLOCKED 文   |                      |
#
# F. 関数: claq.lib.stdin_io.parse_json_object
# | ID | raw                                      | 期待値 | 備考                                     |
# |----|------------------------------------------|--------|------------------------------------------|
# | F1 | dict の JSON                             | dict   |                                          |
# | F2 | dict 以外の JSON                         | None   |                                          |
# | F3 | 空・空白のみ・壊れた JSON                | None   |                                          |
# | F4 | 深いネスト・桁上限超の整数               | None   | RecursionError / ValueError も受ける     |

"""stdin_io の stdin 読み取りガード（TTY/タイムアウト/バイト上限）と JSON 化のテスト。"""

from __future__ import annotations

import os
import threading
import time
import types
from collections.abc import Callable

import pytest

from claq.lib import stdin_io

_FAKE_FDS: dict[int, _FakeStdin] = {}


class _FakeStdin:
    """os.read ごとに先頭チャンクを要求量まで返し、尽きた後は ``end`` に従う stdin（``buffer`` は自身）。

    本番の読み取りは ``os.read(fd, n)`` だけなので、``fileno()`` は負の擬似 fd を返し、`_route_fake_reads`
    がその fd の os.read をこのオブジェクトの ``read_chunk`` へ回す。``end`` は None なら EOF（b""）、
    ``"block"`` なら書き手が送り切らず閉じもしない状態として永久に待ち、例外なら送出する。isatty() の
    呼び出し回数と read の要求量を記録する。待ち続けるのは daemon のワーカースレッドなので、プロセス終了は妨げない。
    """

    def __init__(
        self,
        *chunks: bytes,
        tty: bool = False,
        isatty_error: Exception | None = None,
        end: Exception | str | None = None,
        fileno_error: Exception | None = None,
    ) -> None:
        """返すチャンク列・TTY 判定・尽きた後の振る舞い・fileno() の例外を受け取る。"""
        self.buffer = self
        self._chunks = list(chunks)
        self._tty = tty
        self._isatty_error = isatty_error
        self._end = end
        self._fileno_error = fileno_error
        self._fd = -1 - len(_FAKE_FDS)
        _FAKE_FDS[self._fd] = self
        self.isatty_calls = 0
        self.requested: list[int] = []

    def isatty(self) -> bool:
        """呼び出しを数え、指定の TTY 判定を返す（isatty_error があれば送出する）。"""
        self.isatty_calls += 1
        if self._isatty_error is not None:
            raise self._isatty_error
        return self._tty

    def fileno(self) -> int:
        """擬似 fd を返す（fileno_error があれば送出する）。"""
        if self._fileno_error is not None:
            raise self._fileno_error
        return self._fd

    def read_chunk(self, n: int) -> bytes:
        """先頭チャンクから最大 n バイトを返し、残りは次回へ回す（os.read は要求量を超えて返さない）。"""
        self.requested.append(n)
        if not self._chunks:
            if isinstance(self._end, Exception):
                raise self._end
            if self._end == "block":
                threading.Event().wait()
            return b""
        chunk = self._chunks.pop(0)
        if n < len(chunk):
            self._chunks.insert(0, chunk[n:])
            return chunk[:n]
        return chunk


@pytest.fixture(autouse=True)
def _route_fake_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    """擬似 fd への os.read を `_FakeStdin.read_chunk` へ回し、実 fd は本物の os.read へ委ねる。"""
    real_read = os.read
    monkeypatch.setattr(
        stdin_io.os, "read", lambda fd, n: _FAKE_FDS[fd].read_chunk(n) if fd in _FAKE_FDS else real_read(fd, n)
    )


@pytest.mark.parametrize(
    ("make_stdin", "expected"),
    [
        # detach された子プロセス等で sys.stdin が None の場合。
        pytest.param(lambda: None, True, id="A1-stdin-none"),
        pytest.param(lambda: _FakeStdin(tty=True), True, id="A2-tty"),
        pytest.param(lambda: _FakeStdin(), False, id="A3-pipe"),
        # isatty() の例外を「無い」と決めつけると、判定不能を素通りへ倒し Windows のパイプの fail-open を再生産する。
        pytest.param(lambda: _FakeStdin(isatty_error=OSError("bad fd")), False, id="A4-isatty-oserror"),
        pytest.param(lambda: _FakeStdin(isatty_error=ValueError("closed")), False, id="A4-isatty-valueerror"),
    ],
)
def test_stdin_is_absent(
    monkeypatch: pytest.MonkeyPatch, make_stdin: Callable[[], _FakeStdin | None], expected: bool
) -> None:
    """A1, A2, A3, A4: TTY と sys.stdin=None だけを payload なしとし、パイプと isatty() の例外は読み取り側の判断へ委ねること。

    select による readiness 判定は Windows のパイプで OSError になり「入力なし」に化けるため使わない。
    """
    stdin = make_stdin()
    monkeypatch.setattr(stdin_io.sys, "stdin", stdin)

    assert stdin_io._stdin_is_absent() is expected
    # pytest 既定の stdin も非 TTY なので、差し替えの到達は isatty() の呼び出し回数で固定する。
    assert stdin is None or stdin.isatty_calls == 1


@pytest.mark.parametrize(
    "stdin",
    [
        # Windows の通常パイプで select が OSError になる経路と同型。空へ正規化すると allow と deny が同じ exit 0 になる。
        # 閉じた stdin は fd を取れない。読めなかったものとして同じ扱いにする。
        pytest.param(_FakeStdin(fileno_error=ValueError("closed file")), id="B1-fileno-valueerror"),
        pytest.param(_FakeStdin(fileno_error=OSError("bad fd")), id="B1-fileno-oserror"),
        pytest.param(_FakeStdin(end=OSError("bad fd")), id="B2-read-oserror"),
        pytest.param(_FakeStdin(end=ValueError("closed file")), id="B2-read-valueerror"),
    ],
)
def test_read_failure_before_any_data_raises_unavailable(monkeypatch: pytest.MonkeyPatch, stdin: object) -> None:
    """B1, B2: fd を取れない・1 バイトも受け取らないうちの読み取り例外は「読めなかった」として StdinUnavailableError を送出すること。"""
    monkeypatch.setattr(stdin_io.sys, "stdin", stdin)

    with pytest.raises(stdin_io.StdinUnavailableError):
        stdin_io._read_stdin_bytes(10)


def test_unreadable_stdin_is_empty_for_raw_reader_and_raises_for_protection(monkeypatch: pytest.MonkeyPatch) -> None:
    """B3, C2, D2: 最初のバイトが届かない stdin は、非保護の読み口では空文字列、保護 hook の読み口では例外になること。

    非保護経路（launcher の `--bg` 中継・`mem context`）には「読めなかった」ときに採れる別の行動が無いため空で受け、
    保護 hook は `StdinUnavailableError` を捕捉して deny に倒す（docs/adr/hook-failure-direction.md）。
    ここで空文字列を返すと、保護 hook が payload を 1 バイトも読まないまま許可側へ抜ける。
    """
    default_timeout = stdin_io.STDIN_FIRST_BYTE_TIMEOUT
    monkeypatch.setattr(stdin_io, "STDIN_FIRST_BYTE_TIMEOUT", 0.05)
    started = time.perf_counter()

    monkeypatch.setattr(stdin_io.sys, "stdin", _FakeStdin(end="block"))
    assert stdin_io.read_raw_stdin() == ""
    monkeypatch.setattr(stdin_io.sys, "stdin", _FakeStdin(end="block"))
    with pytest.raises(stdin_io.StdinUnavailableError, match="0.05 秒以内"):
        stdin_io.read_raw_stdin_with_truncation()

    # 既定値（2 秒）のままなら待ち時間は必ずそれ以上になる。短縮値が使われたことを時間で固定する。
    assert time.perf_counter() - started < default_timeout


@pytest.mark.parametrize(
    ("chunks", "max_bytes", "expected", "requested"),
    [
        # 要求量は 4, 4, 残り 2。定数が使われなければ 10, 6, 2 になる。
        pytest.param([b"abcd", b"efgh", b"ij"], 10, b"abcdefghij", [4, 4, 2], id="B4-multi-chunk"),
        # 1 回目は min(4, 5)、2 回目は min(4, 5 - 2)。min を max と取り違えると 2 周目で max_bytes を超えて集める。
        pytest.param([b"ab", b"cdefghij"], 5, b"abcde", [4, 3], id="B4-request-capped-by-remaining"),
    ],
)
def test_read_stdin_bytes_requests_bounded_chunks(
    monkeypatch: pytest.MonkeyPatch, chunks: list[bytes], max_bytes: int, expected: bytes, requested: list[int]
) -> None:
    """B4: 各 os.read の要求量が `min(STDIN_CHUNK_BYTES, max_bytes - 受信済み)` を守り、チャンクを結合して返すこと。

    回帰防止: `.buffer.read(max_bytes)` 1 回きりの読み取りは、書き手が max_bytes に満たないまま接続も閉じないと
    無期限にブロックする。実装はブロッキング read をワーカースレッドへ隔離し、queue のタイムアウトで打ち切る。
    """
    monkeypatch.setattr(stdin_io, "STDIN_CHUNK_BYTES", 4)
    stdin = _FakeStdin(*chunks)
    monkeypatch.setattr(stdin_io.sys, "stdin", stdin)

    assert stdin_io._read_stdin_bytes(max_bytes) == expected
    assert stdin.requested == requested


@pytest.mark.parametrize(
    ("end", "warns"),
    [(None, False), ("block", True), (ValueError("I/O operation on closed file"), False)],
    ids=["B5-eof", "B6-writer-stalls", "B7-read-fails"],
)
def test_read_stdin_bytes_returns_partial_data_after_first_chunk(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    end: Exception | str | None,
    warns: bool,
) -> None:
    """B5, B6, B7: 1 チャンク受信後の EOF・書き手の停止・読み取り例外は、その部分データで打ち切ること（停止のときだけ警告する）。

    壊れた JSON として後段の `parse_json_object` が None を返し、保護 hook はそこで fail-closed に倒す。
    """
    default_deadline = stdin_io.STDIN_READ_DEADLINE_SECONDS
    monkeypatch.setattr(stdin_io, "STDIN_READ_DEADLINE_SECONDS", 0.05)
    monkeypatch.setattr(stdin_io.sys, "stdin", _FakeStdin(b"abc", end=end))
    started = time.perf_counter()

    assert stdin_io._read_stdin_bytes(10) == b"abc"
    # 既定値（3 秒）のままなら待ち時間は必ずそれ以上になる。短縮値が使われたことを時間で固定する。
    assert time.perf_counter() - started < default_deadline
    assert ("上限時間に達した" in capsys.readouterr().err) is warns


def test_real_fd_is_read_without_buffer_lock(monkeypatch: pytest.MonkeyPatch) -> None:
    """B8: 実 fd を持つ stdin は read1 ではなく os.read で読むこと。

    `BufferedReader.read1()` はロックを握ったままブロックし、書き手が止まったまま本スレッドが先へ進むと、
    終了時の stdin 後始末が `Fatal Python error: _enter_buffered_busy` で abort する（実測）。os.read は
    Python レベルのロックを握らない。
    """
    read_fd, write_fd = os.pipe()
    os.write(write_fd, b"payload")
    os.close(write_fd)
    # read1 を持たせないので、read1 の経路へ落ちれば AttributeError で失敗する。
    stdin = types.SimpleNamespace(buffer=types.SimpleNamespace(fileno=lambda: read_fd))
    monkeypatch.setattr(stdin_io.sys, "stdin", stdin)
    try:
        assert stdin_io._read_stdin_bytes(100) == b"payload"
    finally:
        os.close(read_fd)


@pytest.mark.parametrize(
    ("make_stdin", "max_bytes", "raw", "with_truncation"),
    [
        # TTY 接続（人手による直接起動）は読まずに payload なしとして扱う（例外にしない）。
        pytest.param(
            lambda: _FakeStdin(b"payload", tty=True), stdin_io.MAX_STDIN_BYTES, "", ("", False), id="C1-D1-tty"
        ),
        pytest.param(
            lambda: _FakeStdin(b"short"), stdin_io.MAX_STDIN_BYTES, "short", ("short", False), id="C3-D3-within-limit"
        ),
        pytest.param(lambda: _FakeStdin(b"a" * 20), 10, "a" * 10, ("a" * 10, True), id="C4-D4-over-limit"),
        # 10 バイト = 「あ」3 文字（9 バイト）+ 切断された 1 バイト（置換文字）。
        pytest.param(
            lambda: _FakeStdin(("あ" * 10).encode()), 10, "あああ�", ("あああ�", True), id="C4-D4-cut-multibyte"
        ),
    ],
)
def test_read_raw_stdin_and_with_truncation(
    monkeypatch: pytest.MonkeyPatch,
    make_stdin: Callable[[], object],
    max_bytes: int,
    raw: str,
    with_truncation: tuple[str, bool],
) -> None:
    """C1, C3, C4, D1, D3, D4: 2 つの読み口がバイト単位の上限で切り（保護 hook 用は切り捨ての有無も返す）、TTY は読まずに空にすること。"""
    monkeypatch.setattr(stdin_io, "MAX_STDIN_BYTES", max_bytes)
    monkeypatch.setattr(stdin_io.sys, "stdin", make_stdin())
    assert stdin_io.read_raw_stdin() == raw

    monkeypatch.setattr(stdin_io.sys, "stdin", make_stdin())
    assert stdin_io.read_raw_stdin_with_truncation() == with_truncation


def test_deny_messages_name_hook_and_reason() -> None:
    """E1, E2: 読み取り不能・切り捨ての deny 理由は hook 名と理由（上限バイト数・対象）を含む。"""
    unreadable = stdin_io.stdin_unreadable_message("block-no-verify", "timeout")
    truncated = stdin_io.truncated_input_message("block-no-verify", "bash command")

    assert unreadable.startswith("[Hook] BLOCKED: block-no-verify could not read its stdin payload (timeout).")
    assert truncated.startswith(f"[Hook] BLOCKED: input exceeded {stdin_io.MAX_STDIN_BYTES} bytes for block-no-verify.")
    assert "possibly-truncated bash command" in truncated


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('{"a": 1}', {"a": 1}),
        ("[1, 2, 3]", None),
        ("", None),
        ("   \n\t  ", None),
        ("{not-json", None),
        ("[" * 100_000, None),
        ('{"a": ' + "1" * 5000 + "}", None),
    ],
    ids=["F1-object", "F2-non-object", "F3-empty", "F3-whitespace-only", "F3-invalid-json", "F4-deep-nesting", "F4-huge-int"],
)
def test_parse_json_object(raw: str, expected: dict | None) -> None:
    """F1, F2, F3, F4: dict の JSON だけを返し、dict 以外・空・壊れた JSON・RecursionError / ValueError になる入力は None にすること。

    block_no_verify / config_protection は空入力で parse_json_object を呼ばずに早期 return するため、
    空・空白のみの経路はここで直接固定する。
    """
    assert stdin_io.parse_json_object(raw) == expected
