"""Bash 経由の重要な設定ファイル直接書き換えを保護します。

トリガー: pre:bash
入力: bashコマンドを含むJSON
出力: 保護対象ファイルへの書き込みが検出された場合は host 非依存の合併出力でブロック
終了: 0 (許可) または 2 (ブロック)

`config_protection` は Edit/Write/MultiEdit 系 matcher にしか登録されておらず、
`printf x > pyproject.toml` のような Bash 経由の直接書き換えを検査しない。本モジュールは
同じ保護対象定義（`config_protection` から import する、大小無視で畳んだ basename 集合と
ディレクトリ単位の `protected_path_segment`）を Bash コマンド文字列に適用する。畳んだ側を
import するのは、Write を deny する綴りと Bash を deny する綴りを必ず一致させるため。

`config_protection` を Bash matcher に相乗りさせない理由:
    `config_protection.main()` の fail 姿勢（malformed JSON deny / truncated deny）は
    「matcher が書込み系ツールに限定されている」ことを根拠に較正されている。最も広い
    Bash matcher に入れると、設定ファイルと無関係な malformed/truncated の Bash 呼び出しまで
    deny して可用性が壊れるため、独立した hooks.json エントリとして判定ロジックだけを分ける。

判定方式:
    データ heredoc の本文を落としてから（docs/adr/shell-analysis-boundary.md）トークン化して
    セグメントに分け、保護対象（basename 一致、または `.git/hooks/` のような保護 path 配下・
    保護 path 自身）が**実行位置のコマンドの書き込み先トークンとして現れた場合のみ** deny する:
        - `>` / `>>` / `&>` / `>|` リダイレクト先
        - `tee` と PowerShell の書き込み系 cmdlet の出力先引数
        - `sed` / `perl` / `ruby` の in-place 編集の対象引数（フラグ語彙は
          `hook_common.is_inplace_edit_flag`）
        - `ed`/`red`/`ex`/`sponge`（`hook_common.ALWAYS_MUTATING_EDIT_EXECUTABLES`）の引数
        - `touch` の引数、削除・移動・権限変更コマンドの引数
        - `cp`/`mv`/`install` の最終引数、`ln` の最終引数、`dd of=<path>`
    git config（``.git/config``・``.git/config.worktree``・``.git/worktrees/*/config``、および
    ホーム側の ``~/.gitconfig`` / ``$XDG_CONFIG_HOME/git/config``）は `config_protection` では置換後の
    全文の前後比較で判定するが、Bash の書込み本文は解釈できないため、書き込み先位置に現れた時点で
    内容を問わず deny する（``git config <key> <value>`` は書き込み先トークンを持たないので影響を
    受けない）。ホーム側の設定はリポジトリ外の固定位置なので repo スコープ判定の前に deny する。
    書き込み先ヒットがあった場合のみリポジトリルートを解決し、書き込み先を cwd 基準で
    解決して**そのルート配下にある場合のみ** deny する（basename だけで判定すると別
    リポジトリの同名ファイルを誤検出する）。**リポジトリルートが決定できない場合は allow**。

    repo スコープ判定はシェル展開を経ていない生トークンに対して行うため、書き込み先に
    未展開の変数が含まれる場合（``printf x > $TMP/pyproject.toml``）は実際の書き込み先が
    リポジトリ外でも deny になる。変数を含むパスを「解決不能だから allow」に倒すと
    ``X=. ; printf y > $X/pyproject.toml`` が確実なバイパスになるため、この誤検出は意図した
    姿勢である。
    JSON が壊れている場合だけ、生テキストに保護対象 basename と書き込み指示が両方見えると
    きに deny する（repo スコープ判定・保護 path 判定は適用されない）。

非目標: `python -c`/`eval`/任意スクリプト経由の間接書き込み、`$(...)`・変数展開・
    パイプ越しの間接書き込み、シェルエイリアス・ラッパースクリプト経由の呼び出し。
    うっかり書き換えの抑止であって敵対的回避への防壁ではない（docs/adr/shell-analysis-boundary.md）。
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from claq.hooks.config_protection import (
    CONDITIONALLY_PROTECTED_FILES,
    GIT_CONFIG_DISPLAY_NAMES,
    PROTECTED_FILES,
    blocked_message_for_file,
    protected_path_display_name,
    protected_path_segment,
    repo_git_config_path,
)
from claq.hooks.git_config_text import (
    GLOBAL_GITCONFIG_DISPLAY_NAME,
    GLOBAL_GITCONFIG_NAME,
    global_git_config_path,
)
from claq.hooks.heredoc import strip_data_heredoc_bodies
from claq.hooks.hook_common import (
    ALWAYS_MUTATING_EDIT_EXECUTABLES,
    DIRECTORY_CHANGE_COMMANDS,
    INPLACE_EDIT_EXECUTABLES,
    WINDOWS_WRITE_COMMAND_ALIASES,
    WRAPPER_CHDIR_LONG_OPTION,
    WRAPPER_CHDIR_OPTION_RE,
    WRAPPER_CHDIR_SHORT_OPTIONS,
    basename,
    effective_basename,
    emit_block_output,
    fold_path_parts,
    is_inplace_edit_flag,
    is_path_prefix,
    match_path_segments,
    memoized_in_scan,
    normalize_protected_name,
    resolve_effective_target,
    resolve_repo_root,
    scan_memo,
    write_command_name,
)
from claq.hooks.host_guard_targets import HOST_SETTINGS_DISPLAY_NAMES, find_host_guard_match
from claq.hooks.shell_tokens import (
    ENV_ASSIGNMENT_RE,
    WRITE_REDIRECT_OPERATORS,
    command_dialect_variants,
    command_exceeds_scan_budget,
    extract_shell_wrapper_call,
    normalize_executable_name,
    scan_budget_message,
    split_segments,
    tokenize,
)
from claq.lib.constants import BASE_DIR_NAME, LOG_DIR_NAME
from claq.lib.harness import (
    extract_raw_tool_name,
    is_known_tool_outside,
    iter_bash_commands,
)
from claq.lib.stdin_io import (
    StdinUnavailableError,
    parse_json_object,
    read_raw_stdin_with_truncation,
    stdin_unreadable_message,
    truncated_input_message,
)

# matcher（hooks.json）の綴りがズレても、本体側で対象外ツールを早期 return する多重防御。
_BASH_TOOL_NAMES = frozenset({"bash"})

# 以下の書込みコマンド名は POSIX 名だけを持つ。PowerShell / cmd の名前は `write_command_name` が
# `WINDOWS_WRITE_COMMAND_ALIASES` で POSIX 名へ写してから照合する。

# 末尾引数が書き込み先になるコマンド。`ln` は `-f` の有無で区別しない。保護対象がまだ無い状態での
# `ln -s weak.toml ruff.toml` も、その名前を読む処理をリンク先の内容へ差し替える実質的な書き込みである。
_LAST_ARG_WRITE_COMMANDS = frozenset({"cp", "mv", "install", "ln"})

# ファイルを消す／空にするコマンド群。リンタ設定を消せばルールごと無効化できるため、
# 上書きと同じ強さの弱体化として扱う。`mv` は移動元も対象にする（実質削除）。`cp` の
# 複製元は元ファイルが残るため対象にしない。
_REMOVE_COMMANDS = frozenset({"rm", "unlink", "shred", "truncate", "mv"})

# 中身を変えずに検査を無効化できるコマンド群（`chmod -x .git/hooks/pre-commit` /
# `chmod 000 .eslintrc.json`）。モード文字列とパスを区別せず、保護対象に一致した
# トークンがあれば deny する（誤検出 > 誤通過）。
_MODE_COMMANDS = frozenset({"chmod", "chown", "chgrp", "chflags"})

# 非オプション引数がすべて書き込み先になるコマンド。
_TEE_COMMANDS = frozenset({"tee"})

# ``of=<path>`` の値が書き込み先になるコマンド（`_dd_of_args`）。
_DD_COMMANDS = frozenset({"dd"})

# 保護対象の名前を空で新規作成するだけで検査を無効化できる（多くの linter は設定
# ファイルを見つけた時点で上位ディレクトリの探索を打ち切る）。値を取るオプション
# （``touch -r ruff.toml app.py``）の値も候補に混じるが、BSD / GNU / busybox で割れる
# arity 表を持つより誤検出側を選ぶ。``New-Item`` は `tee` へ写す（`WINDOWS_WRITE_COMMAND_ALIASES`）。
_TOUCH_COMMANDS = frozenset({"touch"})

# 実行位置の特定（`_command_index`）で、コマンド名より前に来うるシェルの予約語・グループ化と `builtin`。
# ``{ cd x; …}`` / ``if cd x; then …`` / ``builtin cd x`` の ``cd`` を見落とすと、cwd 基準の解決を
# 信用したまま相対パスの書込み先を判定してしまう。``then rm ruff.toml`` / ``do tee ruff.toml`` の
# 書込みコマンドも同じ位置にあるため、書込み先の抽出と cd の判定が同じ読み飛ばしを使う。
_LEADING_SHELL_KEYWORDS = frozenset({"{", "(", "!", "if", "then", "elif", "else", "while", "until", "do", "builtin"})

_ALL_PROTECTED_BASENAMES = PROTECTED_FILES | CONDITIONALLY_PROTECTED_FILES

# ~/.claq/logs/ 配下（bg 失敗ログ）をディレクトリ構造で保護する。`detach.recent_bg_failure_notice`
# がログ末尾行を次回 SessionStart のコンテキストへ注入するため、自由な追記はプロンプト
# 注入の永続化経路になる。保護の範囲を「Bash からの直接追記の拒否」に限るため、
# `config_protection` の保護 path（Edit/Write にも効く）へは足さず本モジュールに閉じる。
_HOME_LOG_PATH_SEGMENTS = ((BASE_DIR_NAME, LOG_DIR_NAME),)

# 未展開のまま ``~/.gitconfig`` 等を指せる、書込み先トークン先頭の ``$HOME`` / ``$XDG_CONFIG_HOME``（``{}`` 付き可）。
_HOME_VARIABLE_PREFIX_RE = re.compile(r"^\$(?:\{HOME\}|HOME)(?=/|$)")
_XDG_VARIABLE_PREFIX_RE = re.compile(r"^\$(?:\{XDG_CONFIG_HOME\}|XDG_CONFIG_HOME)(?=/|$)")


def _expand_config_home_variables(token: str) -> str:
    """書込み先トークン先頭の ``$HOME`` / ``$XDG_CONFIG_HOME`` を展開する。

    ``$HOME`` はチルダに揃える。``$XDG_CONFIG_HOME`` は設定時だけ値へ展開する。

    Args:
        token: 検査対象の生トークン。

    Returns:
        先頭の変数を展開したトークン。変数で始まらなければそのまま。
    """
    token = _HOME_VARIABLE_PREFIX_RE.sub("~", token)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    return _XDG_VARIABLE_PREFIX_RE.sub(lambda _match: xdg, token) if xdg else token


def _find_home_log_directory_match(token: str) -> str | None:
    """トークンが ``~/.claq/logs/`` のディレクトリ構造に一致するか、そのディレクトリ自身を指すかを判定する。

    symlink を解決し、畳んだ名前で構造的に一致を見る（`match_path_segments`）。
    ``~/.claq/logs/`` はどのリポジトリでも同じ固定位置を指すため、呼び出し側は
    repo スコープ判定を適用せず即座に deny する。

    解決先が実際に home 配下かまでは検証しない。解決できないトークンや `cd` を挟んだ
    相対パスでは構造一致でしか判定できないため、リポジトリ内に偶然 ``.claq/logs`` が
    あると deny しうるが、悪用経路にならない誤検出側の広さなので許容する。

    Args:
        token: 検査対象の生トークン（パスの可能性がある）。``~`` は
            `resolve_effective_target` が内部で展開する。

    Returns:
        一致すれば ``"~/.claq/logs"``。該当しなければ None。
    """
    segments = match_path_segments(token, _HOME_LOG_PATH_SEGMENTS)
    return None if segments is None else "~/" + segments


# malformed JSON fallback で「破壊的操作の指示」とみなす部分文字列。トークン化経路と
# 同じ削除・権限変更・作成・リンク系の verb を含め、JSON の壊れ方だけで判定が変わら
# ないようにする。`ed` / `ex` / `red` は部分一致で ``used`` 等の通常の語に一致し、
# 指標としての情報量が消えるため入れない。
_RAW_TEXT_RISK_INDICATORS = (
    (">", "tee", "-i")
    + tuple(
        sorted(
            _REMOVE_COMMANDS
            | {alias for alias, name in WINDOWS_WRITE_COMMAND_ALIASES.items() if name in _REMOVE_COMMANDS}
        )
    )
    + tuple(sorted(_MODE_COMMANDS))
    + tuple(sorted(_TOUCH_COMMANDS))
    + ("ln",)
)

# `_command_index` が読み飛ばす実行 wrapper。``tee pyproject.toml``（deny）と
# ``echo tee pyproject.toml``（allow）を分けるには実行位置の特定が要り、名前集合が
# 原理的に不可避になる。`block_no_verify` の全トークン走査との非対称は意図的で、
# 未知の wrapper の取りこぼしは承知のうえの境界である
# （docs/adr/shell-analysis-boundary.md）。
_COMMAND_POSITION_WRAPPERS = frozenset(
    {
        "env",
        "command",
        "sudo",
        "doas",
        "nohup",
        "nice",
        "ionice",
        "setsid",
        "stdbuf",
        "xargs",
        "time",
        "timeout",
        "chrt",
        "taskset",
    }
)

# wrapper 自身が値を取るオプション（`env -u NAME` / `sudo -u user`、作業ディレクトリ指定の
# `env -C dir` / `env --chdir dir` / `sudo -D dir`）。値をコマンド名と取り違えない。
_WRAPPER_VALUE_SHORT_OPTIONS = frozenset({"-u", *WRAPPER_CHDIR_SHORT_OPTIONS, WRAPPER_CHDIR_LONG_OPTION})

# wrapper がコマンド名より前に取る positional 引数（``timeout 5 rm`` の秒数、
# ``chrt 99 rm`` の優先度、``taskset 0x3 rm`` のマスク）。いずれも数字で始まり、実行
# ファイル名が数字で始まることはまず無いので、wrapper を 1 つ以上通過したあとに限り
# 読み飛ばす。
_WRAPPER_POSITIONAL_VALUE_RE = re.compile(r"^[0-9]")


def _command_index(segment: list[str]) -> int | None:
    """セグメント内で実際に実行される executable トークンの index を返す。

    先頭のシェル予約語（`_LEADING_SHELL_KEYWORDS`）を読み飛ばした後、
    連続する literal 環境変数代入（``NAME=value``）と `_COMMAND_POSITION_WRAPPERS`
    の実行 wrapper（値を取る wrapper 自身のオプションは値ごと）を消費し、最初にそれ以外の
    形になったトークンの index を返す。wrapper 通過後に限り、数字で始まる非オプション語を
    wrapper の positional 値として読み飛ばす（``5foo ruff.toml`` の実行位置はずらさない）。
    未知の wrapper オプションは 1 トークンだけ読み飛ばす。

    Args:
        segment: 区切りトークンを含まない 1 セグメント分のトークン列。

    Returns:
        実行 executable の index。segment が空、または全トークンが代入/
        wrapper/オプションで実行対象が特定できない場合は None。
    """
    index = 0
    while index < len(segment) and segment[index] in _LEADING_SHELL_KEYWORDS:
        index += 1
    seen_wrapper = False
    while index < len(segment):
        token = segment[index]
        if ENV_ASSIGNMENT_RE.match(token):
            index += 1
            continue
        if normalize_executable_name(token) in _COMMAND_POSITION_WRAPPERS:
            seen_wrapper = True
            index += 1
            continue
        if token in _WRAPPER_VALUE_SHORT_OPTIONS:
            index += 2
            continue
        if token.startswith("-"):
            index += 1
            continue
        if seen_wrapper and _WRAPPER_POSITIONAL_VALUE_RE.match(token):
            index += 1
            continue
        return index
    return None


@memoized_in_scan
def _protected_target(token: str) -> str | None:
    """トークンが `config_protection` の保護対象なら、その表示名を返す。

    basename 集合と保護 path（`protected_path_segment`）の両系統を見る。basename だけだと
    ``.git/hooks/`` 配下への Bash 経由の書込みが、Write/Edit なら deny されるのに素通りする。
    basename は symlink を解決した実体から取る（``alias -> pyproject.toml`` を通さない）。
    解決できなければ raw token の basename を使う。

    Args:
        token: 検査対象のトークン（パスの可能性がある）。

    Returns:
        保護対象の表示名。basename 一致ならそのファイル名、保護 path 一致なら
        `protected_path_display_name` の表示名（例 ``.git/hooks/``）、内容次第で保護するファイルの
        path 一致なら ``.git/config``。該当しなければ None。
    """
    name = effective_basename(token)
    # 判定は畳んだ名前で行い、表示名は観測した綴りのままにする（`Path.resolve()` は
    # APFS / NTFS で綴りを実体の大小へ直さず、``rm Ruff.toml`` が素通りするため）。
    if normalize_protected_name(name) in _ALL_PROTECTED_BASENAMES:
        return name
    segment = protected_path_segment(token)
    if segment is not None:
        return protected_path_display_name(segment)
    # ``.git/config`` は Edit/Write なら内容の兆候で判定するが、Bash の書込みは内容を解釈
    # できない（``printf … >> .git/config`` の本文は別のトークンで、素通りの余地が残る）ため、
    # 書込み先位置に現れた時点で deny する。
    return repo_git_config_path(token)


def _non_option_args(args: list[str]) -> list[str]:
    """引数トークン列から `-` 始まりのオプションを除いたものを返す。

    Args:
        args: 実行位置のコマンド名より後ろの引数トークン列。

    Returns:
        オプションでない引数トークンのリスト。
    """
    return [token for token in args if not token.startswith("-")]


def _last_non_option_arg(args: list[str]) -> list[str]:
    """最終の非オプション引数（`cp a b dest` の `dest`、`ln` のリンク名）を返す。

    Args:
        args: 実行位置のコマンド名より後ろの引数トークン列。

    Returns:
        最終の非オプション引数を高々 1 件含むリスト。
    """
    return _non_option_args(args)[-1:]


def _inplace_edit_args(args: list[str]) -> list[str]:
    """in-place フラグがあれば、編集対象になりうる引数をすべて返す。

    スクリプト引数（``s/a/b/``）も含めて返すが、保護対象かどうかは呼び出し側が
    `_protected_target` で判定するため誤検出にはならない。

    Args:
        args: 実行位置のコマンド名より後ろの引数トークン列。

    Returns:
        in-place フラグがあれば全引数、無ければ空リスト。
    """
    return args if any(is_inplace_edit_flag(token) for token in args) else []


def _dd_of_args(args: list[str]) -> list[str]:
    """`dd of=<path>` の書き込み先をすべて返す。

    Args:
        args: 実行位置のコマンド名より後ろの引数トークン列。

    Returns:
        `of=` プレフィックスを除いた書き込み先パス文字列のリスト。
    """
    return [token[len("of=") :] for token in args if token.startswith("of=")]


def _redirect_targets(segment: list[str]) -> list[str]:
    """セグメント内の `>` 系リダイレクト先トークンをすべて返す。

    Args:
        segment: 区切りトークンを含まない 1 セグメント分のトークン列。

    Returns:
        リダイレクト先の生トークン（パス文字列）のリスト。
    """
    return [
        segment[index + 1]
        for index, token in enumerate(segment)
        if token in WRITE_REDIRECT_OPERATORS and index + 1 < len(segment)
    ]


# 実行位置のコマンド名ごとの書き込み先候補の取り出し方。取り出し方が同じ集合は 1 行にまとめる。
# 2 行に当たる名前は ``mv`` だけで、末尾引数の行が先なので、行の順が候補の順序
# （＝最初に一致した保護対象の表示名）を決める。名前は `_command_index` が求めた
# 実行位置だけで照合し、``echo tee pyproject.toml`` のような非実行位置の言及は見ない。
_EXECUTED_COMMAND_TARGET_RULES = (
    (INPLACE_EDIT_EXECUTABLES, _inplace_edit_args),
    (_LAST_ARG_WRITE_COMMANDS, _last_non_option_arg),
    (
        _TEE_COMMANDS | ALWAYS_MUTATING_EDIT_EXECUTABLES | _TOUCH_COMMANDS | _REMOVE_COMMANDS | _MODE_COMMANDS,
        _non_option_args,
    ),
    (_DD_COMMANDS, _dd_of_args),
)


def _write_target_tokens_in_segment(segment: list[str]) -> list[str]:
    """セグメント内の書き込み先候補トークンを**すべて**返す。

    先勝ちで 1 件だけ返すと、repo 外の囮を先頭に置くだけで後続の保護対象
    書き込みが検査から外れる（``rm -f /tmp/ruff.toml ruff.toml``）。保護対象かどうかと
    repo スコープ内かどうかの判定は呼び出し側が候補ごとに行う。

    Args:
        segment: 区切りトークンを含まない 1 セグメント分のトークン列。

    Returns:
        書き込み先候補の生トークン（パス文字列）のリスト。
    """
    targets = _redirect_targets(segment)
    index = _command_index(segment)
    if index is None:
        return targets
    name = write_command_name(segment[index])
    args = segment[index + 1 :]
    for names, pick in _EXECUTED_COMMAND_TARGET_RULES:
        if name in names:
            targets += pick(args)
    return targets


def _changes_working_directory(segment: list[str]) -> bool:
    """セグメントがカレントディレクトリを移動するコマンドかを判定する。

    Args:
        segment: 区切りトークンを含まない 1 セグメント分のトークン列。

    Returns:
        実行位置のコマンド（`_command_index`）が `DIRECTORY_CHANGE_COMMANDS` に属するか、その前の
        wrapper が作業ディレクトリを指定する（`WRAPPER_CHDIR_OPTION_RE`）なら True。
    """
    index = _command_index(segment)
    # 実行位置が無ければ（`segment[:None]`）全トークンが wrapper 側の前置になる。
    if any(WRAPPER_CHDIR_OPTION_RE.match(token) for token in segment[:index]):
        return True
    return index is not None and normalize_executable_name(segment[index]) in DIRECTORY_CHANGE_COMMANDS


def _within_repo_root(resolved: Path, repo_root: Path) -> bool:
    """解決済みの書き込み先が `repo_root` 配下にあるかを判定する。

    Args:
        resolved: `resolve_effective_target` が返した、cwd 基準・symlink 解決済みの実体 path。
        repo_root: `resolve_repo_root` が返したリポジトリルート。

    Returns:
        `repo_root` 配下にあれば True。配下外、または `repo_root` の解決に失敗したら False。
    """
    try:
        root_parts = _folded_repo_root(repo_root)
    except (OSError, RuntimeError):
        return False
    return is_path_prefix(root_parts, fold_path_parts(resolved.parts))


@memoized_in_scan
def _folded_repo_root(repo_root: Path) -> tuple[str, ...]:
    """`repo_root` の実体パスを畳んだ要素列を返す。

    保護名に当たった書込み先ごとに realpath を引き直さないよう、`scan_memo` の間は 1 回だけ解決する
    （1 回の判定の間はファイルシステムを変えない）。例外は使い回さないので、失敗は呼び出しごとに同じく送られる。

    Args:
        repo_root: `resolve_repo_root` が返したリポジトリルート。

    Returns:
        symlink を解決して畳んだ要素列。

    Raises:
        OSError: 解決に失敗した場合。
        RuntimeError: symlink が循環している場合。
    """
    return fold_path_parts(repo_root.resolve().parts)


@memoized_in_scan
def find_protected_write(command: str, *, _outer_scope_certain: bool | None = None) -> str | None:
    """コマンド文字列内に保護対象への書き込みがあればその表示名を返す。

    保護対象ヒットがあった場合のみリポジトリルートを解決し、書き込み先がその配下に
    ある場合のみ deny する。ルートが決定できない場合は allow。ただし保護名に一致した
    トークン自体が解決できない場合（単独サロゲート・symlink ループ等）は、リポジトリ外と
    示せないため deny する。

    コマンドが `cd` 等でカレントディレクトリを移動する場合は、cwd 基準の相対パス解決が
    実行時の位置とずれるため、保護対象のヒットをそのまま deny する
    （``cd plugins && printf x > ../ruff.toml`` を通さない。docs/adr/shell-analysis-boundary.md）。

    既知シェルの ``-c`` へ渡された文字列コマンドへは 1 段だけ再帰する（`block_no_verify`
    と同じ。2 段以上のネストは非目標）。内側は外側の ``cd`` の後で実行されるため、外側が
    cwd を動かしていれば内側の判定でも cwd 基準の解決を信用しない。

    Args:
        command: 検査対象のシェルコマンド文字列。
        _outer_scope_certain: 内部再帰用。外側のコマンドが cwd 基準の解決を信用できるかを渡す。
            None は最上位の呼び出しで、内側へ 1 段だけ再帰する。値があれば再帰済みで、これ以上再帰しない。

    Returns:
        `_protected_target` / `find_host_guard_match` の表示名（`_blocked_message` が文言を選ぶ鍵）、
        または ``~/.claq/logs``。該当しなければ None。
    """
    # heredoc のデータ本文は方言展開の前に 1 回だけ落とす（`block_no_verify` と同じ順序に
    # しないと、同じ入力でも hook によって解析対象が変わる）。
    stripped = strip_data_heredoc_bodies(command)
    for variant in command_dialect_variants(stripped):
        found = _find_protected_write_in_dialect(variant, _outer_scope_certain=_outer_scope_certain)
        if found is not None:
            return found
    return None


def _protected_write_hit(token: str, *, scope_certain: bool) -> str | None:
    """書き込み先トークン 1 つが deny すべき保護対象なら、その表示名を返す。

    ``~/.claq/logs/``・ホーム側の git 設定・`find_host_guard_match`（``hooks/hooks.json``・実行中の
    plugin の ``runtime/`` と ``src/claq/``・ホスト設定）への一致は repo スコープ判定より前で、無条件に deny する。
    保護名に一致したトークンの解決に失敗した場合も repo スコープ判定に進めないため deny する。

    Args:
        token: 書き込み先候補の生トークン。
        scope_certain: コマンドが `cd` 系を含まず、cwd 基準の解決を信用できるなら True。

    Returns:
        保護対象の表示名。該当しなければ None。
    """
    # 空の引数はパスとして開けない（BSD sed の ``-i ''``）。cwd に解決すると保護位置の祖先一致で誤 deny する。
    if not token:
        return None
    home_log_hit = _find_home_log_directory_match(token)
    if home_log_hit is not None:
        return home_log_hit
    # ホーム側の設定はリポジトリ外の固定位置。repo スコープ判定に掛けると allow になる。
    global_config_hit = global_git_config_path(_expand_config_home_variables(token))
    if global_config_hit is not None:
        return global_config_hit
    host_guard_hit = find_host_guard_match(token, scope_certain=scope_certain)
    if host_guard_hit is not None:
        return host_guard_hit
    # ``cd ~ && printf x >> .gitconfig``: `cd` を含むコマンドは basename で見る。
    if not scope_certain and normalize_protected_name(basename(token)) == GLOBAL_GITCONFIG_NAME:
        return GLOBAL_GITCONFIG_DISPLAY_NAME
    found = _protected_target(token)
    if found is None:
        return None
    if not scope_certain:
        return found
    resolved = resolve_effective_target(token)
    if resolved is None:
        # 保護名に一致したトークンが解決できない（単独サロゲート・symlink ループ等）。
        # 書込み先がリポジトリ外だと示せない以上、入力側が任意に作れる解決不能で
        # 保護を外せないよう deny する（docs/adr/hook-failure-direction.md）。
        return found
    repo_root = resolve_repo_root()
    if repo_root is None:
        # 「決定不能なら allow」はこの書込み先 1 つについての判断。呼び出し側は残りの書込み先候補と
        # `sh -c` 再帰の検査を続ける（そこまで捨てると allow が広がる）。
        return None
    return found if _within_repo_root(resolved, repo_root) else None


def _find_protected_write_in_dialect(command: str, *, _outer_scope_certain: bool | None) -> str | None:
    """1 つのシェル方言の読み方で保護対象書き込みを探す。

    Args:
        command: `command_dialect_variants` が返した 1 通りの読み方
            （heredoc のデータ本文は呼び出し元で除去済み）。
        _outer_scope_certain: 外側のコマンドが cwd 基準の解決を信用できるか（`find_protected_write` 参照）。

    Returns:
        保護対象の表示名。該当しなければ None。
    """
    segments = split_segments(tokenize(command))
    scope_certain = _outer_scope_certain is not False and not any(
        _changes_working_directory(segment) for segment in segments
    )
    for segment in segments:
        for token in _write_target_tokens_in_segment(segment):
            found = _protected_write_hit(token, scope_certain=scope_certain)
            if found is not None:
                return found
        if _outer_scope_certain is not None:
            continue
        wrapper = extract_shell_wrapper_call(segment)
        if wrapper is None:
            continue
        found = find_protected_write(wrapper.command, _outer_scope_certain=scope_certain)
        if found is not None:
            return found
    return None


def _raw_text_write_risk(raw_input: str) -> bool:
    """JSON が壊れている場合の fallback: 生テキストに保護対象 basename と書き込み指示が両方見えるかを判定する。

    「壊れているというだけで deny」にはせず、保護対象ファイル名と破壊的操作の指示の
    両方が生文字列上に見える場合のみ deny する。保護 path（``.git/hooks/``）はここでは
    見ない。JSON が壊れるのはハーネス側の事故で agent が制御できるチャネルではなく、
    この縮退経路の攻撃面は無視できるため。

    Args:
        raw_input: フックへ渡された生の入力文字列。

    Returns:
        保護対象ファイル名と書き込み指示の両方が見えれば True。
    """
    # 指標には PowerShell の長形式 cmdlet（`Remove-Item`）が入るため、トークン化経路の
    # 名前比較と同じ casefold で大小を無視する。`_ALL_PROTECTED_BASENAMES` は既に畳み済み。
    lowered = raw_input.casefold()
    return any(indicator in lowered for indicator in _RAW_TEXT_RISK_INDICATORS) and any(
        name in lowered for name in _ALL_PROTECTED_BASENAMES
    )


_SCAN_BUDGET_MESSAGE = scan_budget_message("pre:bash-config-protection", "command")

_TRUNCATED_INPUT_MESSAGE = truncated_input_message(
    "pre:bash-config-protection", "bash command for protected config writes"
)

_MALFORMED_INPUT_MESSAGE = (
    "[Hook] BLOCKED: hook input could not be parsed as JSON, but the raw command "
    "text appears to write to a protected configuration file. Refusing to allow an "
    "unverifiable write through."
)


def _blocked_home_log_message(display_name: str) -> str:
    """``~/.claq/logs/`` への Bash 経由の書込みブロック時の理由メッセージを生成する。

    `blocked_message_for_file` はリンタ設定向けの文言で、ログディレクトリの保護理由
    （プロンプト注入の永続化経路を塞ぐこと）に合わないため専用の文言を持つ。

    Args:
        display_name: ブロックされたパスの表示名。

    Returns:
        ブロック理由の文字列。
    """
    return (
        f"[Hook] BLOCKED: Writing to {display_name} via Bash is not allowed. "
        "This directory's content is read back into every future session's "
        "context, so free-form writes here are a prompt-injection persistence "
        "vector. If this write is genuinely necessary, ask the user to make it — "
        "do not disable the protection hook yourself."
    )


def _blocked_git_config_message(display_name: str) -> str:
    """``.git/config`` への Bash 経由の書込みブロック時の理由メッセージを生成する。

    `blocked_message_for_file` は linter 設定向けの文言で、``.git/config`` の保護理由
    （``core.hooksPath`` 等でフックを無効化できること）に合わないため専用の文言を持つ。

    Args:
        display_name: ブロックされたパスの表示名。

    Returns:
        ブロック理由の文字列。
    """
    return (
        f"[Hook] BLOCKED: Writing to {display_name} via Bash is not allowed. "
        "The file can disable git hooks (core.hooksPath, include.path, alias) and the "
        "written content cannot be inspected here. Change ordinary settings with "
        "`git config <key> <value>` instead. If this write is genuinely necessary, ask the "
        "user to make it — do not disable the protection hook yourself."
    )


def _blocked_conditional_file_message(display_name: str) -> str:
    """内容次第で保護するファイル（``pyproject.toml`` 等）への Bash 経由の書込みブロック時の理由メッセージを生成する。

    `blocked_message_for_file` は linter 設定を弱める変更向けの文言で、版上げ・依存追加のような
    正当な変更まで「利用者に頼め」と読ませ、package-upgrade / loop-dev を止めてしまう。Edit/Write は
    書込み内容を検査して正当な変更を通すため、その経路を案内する。止める範囲は Write 側の BLOCK
    文面と同じ語で書く（「弱める変更だけ」と書くと、案内どおり Write にしてテスト節で止められる）。

    Args:
        display_name: ブロックされたファイルの表示名。

    Returns:
        ブロック理由の文字列。
    """
    return (
        f"[Hook] BLOCKED: Writing to {display_name} via Bash is not allowed, because the "
        "hook cannot inspect what a shell command writes. Use the Edit or Write tool instead: "
        "it inspects the new content and allows ordinary changes such as version bumps and "
        "dependency edits, blocking only changes that touch a lint/format/test/coverage section "
        "or key, or hook settings (ask the user to make those)."
    )


def _blocked_host_settings_message(display_name: str) -> str:
    """ホスト設定（``.claude/settings.json`` 等）への Bash 経由の書込みブロック時の理由メッセージを生成する。

    フック制御の文言（「変更は不可、利用者に頼め」）だと、Write なら通る permissions・model 等の
    変更までエージェントが諦める。Edit/Write は変更前後の全文を比べて保護対象の設定だけを止めるため、
    その経路を案内し、止める範囲は Write 側の BLOCK 文面と同じ語で書く。

    Args:
        display_name: ブロックされたファイルの表示名。

    Returns:
        ブロック理由の文字列。
    """
    return (
        f"[Hook] BLOCKED: Writing to {display_name} via Bash is not allowed, because the "
        "hook cannot inspect what a shell command writes. Use the Edit or Write tool instead: "
        "it compares the whole file before and after, allows other settings (model, permissions, "
        "other env entries), and blocks only a setting that can disable the protection hooks "
        "(hooks, enabledPlugins/disabledPlugins, disableAllHooks, env CLAQ_PYTHON/PATH/PYTHONPATH/PYTHONHOME) "
        "(ask the user to make those)."
    )


def _blocked_message(found: str) -> str:
    """保護対象の表示名に対応するブロック理由を選ぶ。

    Args:
        found: `find_protected_write` が返した表示名。

    Returns:
        ブロック理由の文字列。
    """
    if found in GIT_CONFIG_DISPLAY_NAMES:
        return _blocked_git_config_message(found)
    if found.startswith("~/"):
        return _blocked_home_log_message(found)
    if found in HOST_SETTINGS_DISPLAY_NAMES:
        return _blocked_host_settings_message(found)
    if normalize_protected_name(found) in CONDITIONALLY_PROTECTED_FILES:
        return _blocked_conditional_file_message(found)
    return blocked_message_for_file(found)


def main() -> int:
    """Bash コマンドによる保護対象設定ファイルへの直接書き込みを検知してブロックする。

    Returns:
        終了コード（0: 許可、2: ブロック）
    """
    try:
        raw, truncated = read_raw_stdin_with_truncation()
    except StdinUnavailableError as exc:
        return emit_block_output(stdin_unreadable_message("pre:bash-config-protection", exc))
    if truncated:
        return emit_block_output(_TRUNCATED_INPUT_MESSAGE)

    if not raw:
        return 0

    payload = parse_json_object(raw)
    if payload is None:
        return emit_block_output(_MALFORMED_INPUT_MESSAGE) if _raw_text_write_risk(raw) else 0

    tool_name = extract_raw_tool_name(payload)
    # 既知の「シェルではないツール」だけを skip する。ツール名を特定
    # できない payload を対象外へ倒すと保護が丸ごと無効になる。
    if is_known_tool_outside(tool_name, _BASH_TOOL_NAMES):
        return 0

    # コンテナキーは 1 つも取りこぼさず走査する。先勝ちで 1 キーだけ見ると、無害な側だけを
    # 検査して後続キーの保護対象書き込みを素通りさせる。
    commands = list(iter_bash_commands(payload))
    # 検査予算（バイト数）を超える入力は走査せず止める（`MAX_COMMAND_BYTES` のコメント）。
    # argv 配列の要素の走査が積み上がらないよう、全候補を走査する前に検査する（上限内の要素 40 個で 6.79 秒）。
    if any(command_exceeds_scan_budget(command) for command in commands):
        return emit_block_output(_SCAN_BUDGET_MESSAGE)
    with scan_memo():
        for command in commands:
            found = find_protected_write(command)
            if found:
                return emit_block_output(_blocked_message(found))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
