# デシジョンテーブル
#
# A. 軸: 同梱テンプレートの契約
# | ID  | 対象                                         | 期待値                                                   | 備考 |
# |-----|----------------------------------------------|----------------------------------------------------------|------|
# | A1  | tokens.json と一緒に複製したテンプレート     | validate_site の違反 0 件                                |      |
# | A2  | check_site.py の読み込み                     | 配布ディレクトリに .pyc を残さない                       |      |
# | A3  | 手書きの 3 ファイル / tokens.css             | 生の色を持たない / 色を持つのは tokens.css だけ          |      |
# | A4  | REQUIRED_STYLE_VARS・REQUIRED_BREAKPOINTS    | shadcn の役割名・Tailwind の md / lg / xl                |      |
# | A5  | app.js                                       | localStorage を try/catch で包み、背面タブで入場を起こさない |  |
# | A6  | ナビ                                         | 全項目が実在する節への `<a href="#id">`、選択でサイドバーを閉じスクロールを奪わない | |
# | A7  | 一覧                                         | table[data-list] を持ち、検索欄を手書きせず app.js が結線 |     |
#
# B. 関数: check_site.validate_site（入口）
# | ID | サイト                                  | 期待値                                   | 備考                       |
# |----|-----------------------------------------|------------------------------------------|----------------------------|
# | B1 | 必須ファイルが欠ける                    | 「<名前> が無い」だけを返す              | 早期 return                |
# | B2 | data-page-kind="content"                | ダッシュボードの検査（表・原点 0）を飛ばす | `page_kind == "dashboard"` |
#
# C. 関数: check_site._validate_root_attrs
# | ID | html の属性                      | 期待値                   | 備考 |
# |----|----------------------------------|--------------------------|------|
# | C1 | lang が空                        | 「html[lang]」           |      |
# | C2 | data-theme が light/dark 以外    | 「data-theme」           |      |
# | C3 | data-base が未知                 | 「data-base」            |      |
# | C4 | data-page-kind が値域外          | 「data-page-kind」       |      |
#
# D. 関数: check_site._validate_page_skeleton
# | ID | 欠けるもの                    | 期待値                 | 備考 |
# |----|-------------------------------|------------------------|------|
# | D1 | viewport meta                 | 「viewport」           |      |
# | D2 | スキップリンク                | 「スキップリンク」     |      |
# | D3 | header・main・footer          | 「<tag> が無い」       |      |
#
# E. 関数: check_site._validate_theme_toggle
# | ID | テーマ切替ボタン               | 期待値             | 備考 |
# |----|--------------------------------|--------------------|------|
# | E1 | dark が欠ける                  | 「トグル」         |      |
# | E2 | type=button が無い             | 「type=button」    |      |
# | E3 | aria-pressed が無い            | 「aria-pressed」   |      |
#
# F. 関数: check_site._validate_stylesheets
# | ID | 読み込み順                   | 期待値                       | 備考 |
# |----|------------------------------|------------------------------|------|
# | F1 | styles.css → tokens.css      | 「順で読み込まれていない」   |      |
#
# G. 関数: check_site._validate_nav_links
# | ID | .nav-item                         | 期待値                 | 備考                        |
# |----|-----------------------------------|------------------------|-----------------------------|
# | G1 | `<button>`                        | 「<a href」            | `tag != "a"`                |
# | G2 | `#` で始まらない href             | 「<a href」            |                             |
# | G3 | 飛び先の id が文書に無い          | 飛び先を名指し         | `href[1:] not in ids`       |
# | G4 | 同じ飛び先が 2 つ                 | 「重複」               | `href in seen`              |
#
# H. 関数: check_site._validate_lists（_is_key_value_table を含む）
# | ID | 表・検索欄                                          | 期待値                       | 備考                         |
# |----|-----------------------------------------------------|------------------------------|------------------------------|
# | H1 | input[type=search] / role=search を手書き           | 「検索欄を手書き」           |                              |
# | H2 | 値が 2 列以上の表に data-list が無い                | 「data-list が無い」         |                              |
# | H3 | data-list の表に thead・tbody が無い                | 「<thead> と <tbody>」       |                              |
# | H4 | ヒートマップ・図の直下の表                          | 違反なし                     | heat / chart-data            |
# | H5 | 行見出し + 値 1 列の項目表                          | 違反なし                     | `_is_key_value_table`        |
# | H6 | 本体に行の無い表                                    | 項目表とみなさない           | `bool(rows)`                 |
#
# I. 関数: check_site._validate_data_presence
# | ID | 欠けるもの                        | 期待値             | 備考                 |
# |----|-----------------------------------|--------------------|----------------------|
# | I1 | 主要指標（.metric・data-metric）  | 「主要指標」       |                      |
# | I2 | SVG                               | 「チャート SVG」   |                      |
# | I3 | svg[role=img]                     | 「svg[role=img]」  | `elif`               |
# | I4 | `<desc>`                          | 「<desc>」         |                      |
# | I5 | data-origin="0"                   | 「原点 0」         |                      |
# | I6 | 表                                | 「表が無い」       |                      |
#
# J. 関数: check_site._validate_head_placement
# | ID | 状況                          | 期待値                         | 備考            |
# |----|-------------------------------|--------------------------------|-----------------|
# | J1 | app.js を body の末尾で読む   | 「白のちらつき」               | `_precedes_body` |
# | J2 | CSP の meta が無い            | 「Content-Security-Policy」    |                 |
# | J3 | CSP の meta が body にある    | 「Content-Security-Policy」    |                 |
#
# K. 関数: check_site._weak_csp_directives（_parse_csp・_allows_external_origin を含む）
# | ID | CSP                                      | 期待値                     | 備考                       |
# |----|------------------------------------------|----------------------------|----------------------------|
# | K1 | script-src に 'unsafe-inline' / `*`      | 「script-src」             | 値の完全一致               |
# | K2 | object-src が無い                        | 「object-src」             |                            |
# | K3 | base-uri が無い                          | 「base-uri」               |                            |
# | K4 | 外部のオリジンを許す                     | 「外部のオリジン」         | `:` を含む source          |
# | K5 | 空の指令（`;;`・末尾の `;`）と大文字の名前 | 読み飛ばし、名前は小文字   | `_parse_csp`               |
#
# L. 関数: check_site._validate_script_injection（_raw_start_tags・_is_javascript_url を含む）
# | ID | index.html に書いたもの                                       | 期待値                         | 備考                              |
# |----|---------------------------------------------------------------|--------------------------------|-----------------------------------|
# | L1 | イベント属性（大文字・区切りなし・引用の中の > や " など）    | 「イベント属性 on…」           | 生の開始タグを走査                |
# | L2 | SVG の title・desc・style の中のイベント属性                  | 「イベント属性 onerror」       | HTMLParser が報告しない場所       |
# | L3 | app.js 以外の script（インライン・外部・src の重複）          | 「app.js 以外の <script>」     |                                   |
# | L4 | 文字参照とタブを挟んだ javascript: の URL                     | 「javascript: の URL」         | タブ・改行・先頭の制御文字を除く  |
# | L5 | meta refresh                                                  | 「meta refresh」               |                                   |
# | L6 | HTML エスケープしたデータ・属性値の中の語・URL 属性以外の javascript: | 違反なし               | `_URL_ATTRIBUTES`                 |
#
# M. 関数: check_site._validate_inline_motion
# | ID | HTML に埋め込んだ動き                                                  | 期待値   | 備考                         |
# |----|------------------------------------------------------------------------|----------|------------------------------|
# | M1 | SVG の repeatCount / repeatDur="indefinite"（大小文字・無引用・空白）  | 違反     | LOOPING_SMIL_RE              |
# | M2 | style 属性・<style> の infinite（カスタムプロパティ・大文字を含む）    | 違反     | EMBEDDED_CSS_RE              |
# | M3 | コメントの外の宣言、文字列・url() の中の `/*` の後の宣言               | 違反     | CSS_TOKEN_RE                 |
# | M4 | 有限の回数・別の属性の語・INDEFINITE・名前に infinite・コメントの中    | 違反なし |                              |
#
# N. 関数: check_site._validate_required_css
# | ID | styles.css に無いもの              | 期待値                      | 備考 |
# |----|------------------------------------|-----------------------------|------|
# | N1 | 必須の役割変数                     | 「<変数> を使っていない」   |      |
# | N2 | 必須のブレークポイント             | 「<幅>px」                  |      |
# | N3 | minmax・clamp・:focus-visible      | 各機能の文言                |      |
#
# O. 関数: check_site._validate_reduced_motion
# | ID | モーション低減のブロック       | 期待値                           | 備考 |
# |----|--------------------------------|----------------------------------|------|
# | O1 | 無い                           | 「prefers-reduced-motion」       |      |
# | O2 | transition を止めない          | 「transition を止めていない」    |      |
# | O3 | animation を止めない           | 「animation を止めていない」     |      |
#
# P. 関数: check_site._validate_resting_state
# | ID | styles.css                                                  | 期待値                       | 備考                          |
# |----|-------------------------------------------------------------|------------------------------|-------------------------------|
# | P1 | animation の forwards（短縮形・fill-mode）                  | 「forwards」                 |                               |
# | P2 | @keyframes の外の opacity: 0                                | 「opacity: 0」               |                               |
# | P3 | [data-animate] の外の both / backwards                      | 「both/backwards」           |                               |
# | P4 | [data-animate] の下の both・@keyframes の中の opacity: 0    | 違反なし                     |                               |
# | P5 | セレクタが空白だけのブロック                                | 「(セレクタなし)」で報告     | `lines` が空                  |
# | P6 | 閉じていない @keyframes が 10 段                            | 1 秒未満で終わる             | 指数の後戻りをしない          |
#
# Q. 関数: check_site._validate_looping_animation（_has_looping_animation）
# | ID | styles.css への追記                                            | 期待値   | 備考                      |
# |----|----------------------------------------------------------------|----------|---------------------------|
# | Q1 | infinite（短縮形・iteration-count・大文字・コロン前の空白・カスタムプロパティ） | 違反 |                    |
# | Q2 | 文字列・url() の中の `/*` の後の infinite                      | 違反     | コメントと誤認しない      |
# | Q3 | 有限・名前に infinite を含む・コメントの中                     | 違反なし |                           |
#
# R. 関数: check_site._validate_fluid_width・_validate_font_size_floor
# | ID | styles.css への追記                          | 期待値                       | 備考                   |
# |----|----------------------------------------------|------------------------------|------------------------|
# | R1 | width: 1280px                                | 「固定幅」                   | 768 以上               |
# | R2 | max-width: 960px                             | 「広い画面を捨てている」     | 1600 未満              |
# | R3 | width: 320px・@media (max-width: 500px)      | 違反なし                     | 境界の外               |
# | R4 | font-size: 10px                              | 「12px 未満」                |                        |
# | R5 | font-size: 12px                              | 違反なし                     | 境界値                 |
#
# S. 関数: check_site._validate_authored_colors
# | ID | 手書きファイルの色                                    | 期待値           | 備考                  |
# |----|-------------------------------------------------------|------------------|-----------------------|
# | S1 | 生の hex                                              | 「生の hex」     |                       |
# | S2 | 色関数（oklch・rgb・hsl）                             | 「<関数>()」     |                       |
# | S3 | 名前付き色（ハイフン付きの色プロパティを含む）        | 「名前付き色」   |                       |
# | S4 | 幾何・合成のキーワード（butt・multiply）              | 違反なし         | NON_COLOR_KEYWORDS    |
# | S5 | var(--*) と color-mix の合成                          | 違反なし         |                       |
#
# T. 関数: check_site._validate_js
# | ID | app.js                                  | 期待値                               | 備考 |
# |----|-----------------------------------------|--------------------------------------|------|
# | T1 | 空                                      | 「app.js が空」                      |      |
# | T2 | 必須の語（localStorage など）が欠ける   | 「<語> を扱っていない」              |      |
# | T3 | light か dark の片方が無い              | 「light/dark を扱っていない」だけ    |      |
#
# U. 関数: check_site.main
# | ID | 引数とサイト                          | 期待値                                  | 備考                |
# |----|---------------------------------------|-----------------------------------------|---------------------|
# | U1 | --write-css                           | tokens.css を書き直し 0（コミット済みと一致） |               |
# | U2 | テンプレート / 違反あり               | 0 / 1                                   |                     |
# | U3 | tokens.json が無い                    | 原因を stderr に出して 2                | FileNotFoundError   |
# | U4 | 複製先で python3 から直接実行         | PASS と 0                               | `__main__`          |

"""html-gen テンプレート本体の契約（HTML・CSS・JS・手書きの色・CLI）の検査。

壊し方の表は、テンプレートの複製を 1 か所だけ書き換えてサイト全体を検査し、違反に出る語
（通る書き方なら違反 0 件）を確かめる。1 行が 1 つの書き換えに当たる。
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from ._support import (
    _CHECK_SITE,
    _TEMPLATE,
    CSS,
    HTML,
    JS,
    TOKENS_CSS,
    _append,
    _copy_site,
    _edit,
    _load,
    _violations,
    check_site,
)

_SMIL = '<animate attributeName="opacity" values="1;0.4;1" dur="2s" repeatCount="indefinite"/>'
_DOT = '<circle class="series-dot" style="--i: 1'
_STYLESHEETS = '<link rel="stylesheet" href="tokens.css">\n  <link rel="stylesheet" href="styles.css">'
_AURORA = '<th scope="row">Aurora 工業</th>'
_CSP = (
    '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'; script-src \'self\'; '
    "style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'none'\">"
)
_STRING_OR_URL_PREFIXES = (
    '.a::before { content: "/*"; }',
    ".a { background: url(/*x.png); }",
    ".a { background: url(img/*.png); }",
    '.a { background: url("data:image/svg+xml;utf8,<svg>/*</svg>"); }',
    'a[href*="/*"] { color: red; }',
    ".a::before { content: '/*'; }",
    ".a { background: URL(/*x.png); }",
)


def _edited(tmp_path: Path, filename: str, *replacements: tuple[str, str]) -> str:
    """テンプレートを複製して filename を書き換え、サイト全体の違反を 1 本の文字列で返す。"""
    return _edit(_copy_site(tmp_path), filename, *replacements)


def _html_case(row: str, name: str, needle: str, *replacements: tuple[str, str]) -> object:
    """index.html の書き換え 1 つと、違反に出る語の組を、行 ID 付きの param にする。"""
    return pytest.param(replacements, needle, id=f"{row}-{name}")


def test_template_passes_validator(tmp_path: Path) -> None:
    """A1: 同梱テンプレートを手順どおり tokens.json と一緒に複製すると、shadcn/ui 契約検査に合格する。"""
    assert check_site.validate_site(_copy_site(tmp_path)) == []


def test_loading_template_scripts_leaves_no_bytecode_in_the_shipped_assets() -> None:
    """A2: 同梱スクリプトの読み込みが配布ディレクトリに .pyc を落とさない。"""
    shutil.rmtree(_TEMPLATE / "__pycache__", ignore_errors=True)
    _load("html_gen_check_site", _CHECK_SITE)
    assert not (_TEMPLATE / "__pycache__").exists()


def test_generated_tokens_css_is_the_only_place_with_raw_color() -> None:
    """A3: 手書きの 3 ファイルは生の色を 1 つも持たない（色の正本は tokens.json）。"""
    for filename, text in (("index.html", HTML), ("styles.css", CSS), ("app.js", JS)):
        assert check_site.HEX_RE.findall(text) == [], filename
        assert [m.group(1) for m in check_site.COLOR_FUNCTION_RE.finditer(text)] == [], filename
    assert check_site.COLOR_FUNCTION_RE.search(TOKENS_CSS)


def test_required_style_vars_and_breakpoints_follow_shadcn_and_tailwind() -> None:
    """A4: 必須変数の一覧は shadcn/ui の役割名で、必須ブレークポイントは Tailwind の md / lg / xl である。"""
    assert {"--background", "--radius", "--font-sans"} <= set(check_site.REQUIRED_STYLE_VARS)
    assert not any(name.startswith("--md-sys") for name in check_site.REQUIRED_STYLE_VARS)
    assert check_site.REQUIRED_BREAKPOINTS == (768, 1024, 1280)


def test_app_script_guards_storage_and_hidden_tabs() -> None:
    """A5: localStorage が使えない環境でも落ちないよう try/catch で包み、背面タブでは入場アニメーションを起動しない（from の状態で固まるため）。"""
    assert JS.count("try {") >= 2
    assert "catch" in JS
    assert "visibilityState" in JS
    assert "visibilitychange" in JS


def test_template_nav_items_are_links_to_existing_sections() -> None:
    """A6: ナビは全項目が文書内の実在する節へ飛ぶ <a href> で、リンク選択で狭い画面のサイドバーを閉じ、閉じる操作がスクロール位置を戻さない。"""
    items = re.findall(r'<(\w+) class="nav-item"([^>]*)>', HTML)
    assert len(items) >= 3
    assert {tag for tag, _ in items} == {"a"}
    for _, attrs in items:
        href = re.search(r'href="#([^"]+)"', attrs)
        assert href is not None
        assert f'id="{href.group(1)}"' in HTML
    assert 'data-sidebar="close"' in JS
    assert "preventScroll: true" in JS
    assert ".pane [id] {\n  scroll-margin-block-start:" in CSS


def test_template_list_table_is_wired_for_search() -> None:
    """A7: テンプレートの一覧は data-list を持ち、検索欄は HTML に手書きされず、app.js が生成して結線する。"""
    assert "<table data-list>" in HTML
    assert 'type="search"' not in HTML
    assert "table[data-list]" in JS
    assert "bindList();" in JS
    assert 'normalize("NFKC")' in JS


def test_missing_files_are_reported_alone(tmp_path: Path) -> None:
    """B1: 必須ファイルが欠けたら、それだけを違反として返す。"""
    dest = _copy_site(tmp_path)
    (dest / "styles.css").unlink()
    assert check_site.validate_site(dest) == ["styles.css が無い"]


def test_content_page_skips_dashboard_structure(tmp_path: Path) -> None:
    """B2: content ページには指標や図を要求しない。"""
    dest = _copy_site(tmp_path)
    _edit(dest, "index.html", ('data-page-kind="dashboard"', 'data-page-kind="content"'))
    violations = _edit(dest, "index.html", ("<table", '<div class="t"'), ("</table>", "</div>"), ('data-origin="0"', ""))
    assert violations == ""


@pytest.mark.parametrize(
    ("replacements", "needle"),
    [
        _html_case("C1", "html-lang", "html[lang]", ('<html lang="ja"', '<html lang=""')),
        _html_case("C2", "theme-value", "data-theme", ('data-theme="light"', 'data-theme="auto"')),
        _html_case("C3", "unknown-base", "data-base", ('data-base="neutral"', 'data-base="mauve"')),
        _html_case("C4", "page-kind", "data-page-kind", ('data-page-kind="dashboard"', 'data-page-kind="blog"')),
    ],
)
def test_root_attribute_out_of_range_is_reported(tmp_path: Path, replacements: tuple[tuple[str, str], ...], needle: str) -> None:
    """C1, C2, C3, C4: html の lang・data-theme・data-base・data-page-kind が欠けるか値域の外なら、その属性を名指しする。"""
    assert needle in _edited(tmp_path, "index.html", *replacements)


@pytest.mark.parametrize(
    ("replacements", "needle"),
    [
        _html_case("D1", "viewport", "viewport", ('name="viewport"', 'name="vp"')),
        _html_case("D2", "skip-link", "スキップリンク", ('class="skip-link" href="#main"', 'class="x" href="#main2"')),
        *(_html_case("D3", tag, f"<{tag}> が無い", (f"<{tag} ", "<div "), (f"</{tag}>", "</div>")) for tag in ("header", "main", "footer")),
    ],
)
def test_page_skeleton_gap_is_reported(tmp_path: Path, replacements: tuple[tuple[str, str], ...], needle: str) -> None:
    """D1, D2, D3: viewport・スキップリンク・ランドマークが欠けると、欠けたものを名指しする。"""
    assert needle in _edited(tmp_path, "index.html", *replacements)


@pytest.mark.parametrize(
    ("replacements", "needle"),
    [
        _html_case("E1", "theme-toggle", "トグル", ('data-theme-value="dark"', "data-x")),
        _html_case("E2", "toggle-type", "type=button", ('type="button" data-theme-value', "data-theme-value")),
        _html_case("E3", "toggle-aria-pressed", "aria-pressed", ('aria-pressed="true"', "data-pressed")),
    ],
)
def test_theme_toggle_gap_is_reported(tmp_path: Path, replacements: tuple[tuple[str, str], ...], needle: str) -> None:
    """E1, E2, E3: ライト/ダークのトグルが揃わない・type=button が無い・aria-pressed が無いと報告する。"""
    assert needle in _edited(tmp_path, "index.html", *replacements)


def test_stylesheet_order_is_reported(tmp_path: Path) -> None:
    """F1: tokens.css → styles.css の順で読まないと、手書き側が上書きできないので報告する。"""
    reversed_order = '<link rel="stylesheet" href="styles.css">\n  <link rel="stylesheet" href="tokens.css">'
    assert "順で読み込まれていない" in _edited(tmp_path, "index.html", (_STYLESHEETS, reversed_order))


@pytest.mark.parametrize(
    ("replacements", "needle"),
    [
        _html_case("G1", "nav-button", "<a href", ('<a class="nav-item" href="#trend">', '<button class="nav-item" type="button">')),
        _html_case("G2", "nav-external-href", "<a href", ('href="#contracts"', 'href="/contracts"')),
        _html_case("G3", "nav-missing-target", "#missing", ('href="#contracts"', 'href="#missing"')),
        _html_case("G4", "nav-duplicate-target", "#trend が重複", ('href="#contracts"', 'href="#trend"')),
    ],
)
def test_broken_nav_item_is_reported(tmp_path: Path, replacements: tuple[tuple[str, str], ...], needle: str) -> None:
    """G1, G2, G3, G4: ナビの項目が <a href="#id"> でない・飛び先が文書に無い・同じ飛び先が重複すると報告する（押しても節へ移動しない）。"""
    assert needle in _edited(tmp_path, "index.html", *replacements)


@pytest.mark.parametrize(
    ("replacements", "needle"),
    [
        _html_case("H1", "search-input", "検索欄を手書き", ("<main", '<input type="search" aria-label="検索"><main')),
        _html_case("H1", "search-landmark", "検索欄を手書き", ("<main", '<div role="search"></div><main')),
        _html_case("H2", "list-without-data-list", "data-list が無い", ("<table data-list>", "<table>")),
        _html_case("H3", "list-without-head-body", "<thead> と <tbody>", ("<table data-list>", "<table data-list><tr><td>x</td><td>y</td></tr></table><table>")),
    ],
)
def test_broken_list_is_reported(tmp_path: Path, replacements: tuple[tuple[str, str], ...], needle: str) -> None:
    """H1, H2, H3: 手書きの検索欄・data-list の無い一覧・thead と tbody の無い data-list の表を報告する。"""
    assert needle in _edited(tmp_path, "index.html", *replacements)


@pytest.mark.parametrize(
    "html",
    [
        pytest.param(
            '<details class="chart-data"><table><thead></thead></table></details>'
            '<table class="heat"><tbody></tbody></table><table class="x heat"><tbody></tbody></table>',
            id="H4-heat-and-figure",
        ),
        pytest.param(
            '<table><tbody><tr><th scope="row">社名</th><td>Nimbus</td></tr><tr><th scope="row">設立</th><td>2020</td></tr></tbody></table>',
            id="H5-key-value",
        ),
    ],
)
def test_non_list_tables_need_no_data_list(html: str) -> None:
    """H4, H5: ヒートマップ表・図の直下の表・行見出し + 値 1 列の項目表（会社概要など）は data-list を要らない。"""
    assert check_site._validate_lists(html, []) == []


def test_table_without_body_rows_is_not_a_key_value_table() -> None:
    """H6: 本体に行の無い表は項目表とみなさない。"""
    assert check_site._is_key_value_table("<tbody></tbody>") is False


@pytest.mark.parametrize(
    ("replacements", "needle"),
    [
        _html_case("I1", "metric", "主要指標", ('data-metric="true"', "data-m"), ("card metric reveal", "card reveal")),
        _html_case("I2", "svg", "チャート SVG", ("<svg", "<div"), ("</svg>", "</div>")),
        _html_case("I3", "svg-role-img", "svg[role=img]", ('role="img"', 'role="presentation"')),
        _html_case("I4", "desc", "<desc>", ("<desc", "<p data-desc"), ("</desc>", "</p>")),
        _html_case("I5", "origin-zero", "原点 0", ('data-origin="0"', 'data-origin="1"')),
        _html_case("I6", "table", "表が無い", ("<table", '<div class="t"'), ("</table>", "</div>")),
    ],
)
def test_missing_dashboard_data_is_reported(tmp_path: Path, replacements: tuple[tuple[str, str], ...], needle: str) -> None:
    """I1, I2, I3, I4, I5, I6: ダッシュボードの指標・SVG・role=img・desc・原点 0・表が欠けると報告する。"""
    assert needle in _edited(tmp_path, "index.html", *replacements)


@pytest.mark.parametrize(
    ("replacements", "needle"),
    [
        _html_case("J1", "script-in-body", "白のちらつき", ('<script src="app.js" defer></script>', ""), ("</body>", '<script src="app.js"></script></body>')),
        _html_case("J2", "csp-missing", "Content-Security-Policy", (_CSP, "")),
        _html_case("J3", "csp-in-body", "Content-Security-Policy", (_CSP, ""), ("<body>\n", f"<body>\n  {_CSP}\n")),
    ],
)
def test_head_placement_is_reported(tmp_path: Path, replacements: tuple[tuple[str, str], ...], needle: str) -> None:
    """J1, J2, J3: app.js と CSP の meta は <head> に置く（body の app.js は白がちらつき、body の CSP はブラウザが無視する）。"""
    assert needle in _edited(tmp_path, "index.html", *replacements)


@pytest.mark.parametrize(
    ("replacements", "needle"),
    [
        _html_case("K1", "csp-inline-script", "script-src", ("script-src 'self';", "script-src 'self' 'unsafe-inline';")),
        _html_case("K1", "csp-wildcard-script", "script-src", ("script-src 'self';", "script-src *;")),
        _html_case("K2", "csp-no-object-src", "object-src", (" object-src 'none';", "")),
        _html_case("K3", "csp-no-base-uri", "base-uri", (" base-uri 'none';", "")),
        _html_case(
            "K4",
            "csp-external-origin",
            "外部のオリジン",
            ("style-src 'self' 'unsafe-inline';", "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com;"),
        ),
    ],
)
def test_weak_csp_is_reported(tmp_path: Path, replacements: tuple[tuple[str, str], ...], needle: str) -> None:
    """K1, K2, K3, K4: スクリプトは 'self' だけ、object と base は 'none'、外部オリジンは許さない。弱めた指令を名指しする。"""
    assert needle in _edited(tmp_path, "index.html", *replacements)


def test_csp_parser_skips_empty_directives() -> None:
    """K5: 末尾の `;` や `;;` が作る空の指令を読み飛ばし、残りの指令を小文字の名前と値の集合で返す。"""
    assert check_site._parse_csp("Default-Src 'self';; script-src 'self' data: ; ") == {
        "default-src": {"'self'"},
        "script-src": {"'self'", "data:"},
    }


@pytest.mark.parametrize(
    ("replacements", "needle"),
    [
        *(
            _html_case("L1", case, "イベント属性 " + handler, (_AURORA, f'<th scope="row">Aurora{payload}</th>'))
            for case, payload, handler in (
                ("xss-th-repro", "<img src=x onerror=alert(document.domain)>", "onerror"),
                ("xss-svg-slash", "<svg/onload=alert(1)>", "onload"),
                ("xss-uppercase", "<IMG SRC=x ONERROR=alert(1)>", "onerror"),
                ("xss-quoted-gt", "<img alt='>' src=x onerror=alert(1)>", "onerror"),
                ("xss-unquoted-quote", '<img title=a"b onerror=alert(1)>', "onerror"),
                ("xss-no-separator", '<img src="x"onerror=alert(1)>', "onerror"),
                ("xss-comment-quote", '<!--<a title="--><img src=x onerror=alert(1)>"', "onerror"),
            )
        ),
        _html_case("L2", "xss-hover-title", "イベント属性 onerror", ("<title>1月&#10;", "<title><img src=x onerror=alert(1)>1月&#10;")),
        _html_case("L2", "xss-desc", "イベント属性 onerror", ('<desc id="mrr-d">', '<desc id="mrr-d"><img src=x onerror=alert(1)>')),
        _html_case("L2", "xss-svg-style", "イベント属性 onerror", ('<desc id="mrr-d">', '<style><img src=x onerror=alert(1)></style><desc id="mrr-d">')),
        *(
            _html_case("L3", case, "app.js 以外の <script>", (_AURORA, f'<th scope="row">Aurora{payload}</th>'))
            for case, payload in (
                ("xss-inline-script", "<script>alert(document.domain)</script>"),
                ("xss-external-app-js", '<script src="https://evil.example/app.js"></script>'),
                ("xss-duplicate-src", '<script src="evil.js" src="app.js"></script>'),
            )
        ),
        _html_case("L4", "xss-javascript-url", "javascript: の URL", (_AURORA, '<th scope="row">Aurora<a href="&#106;ava&#x09;script:alert(1)">x</a></th>')),
        _html_case("L5", "xss-meta-refresh", "meta refresh", (_AURORA, '<th scope="row">Aurora<meta http-equiv="Refresh" content="0;url=https://evil.example"></th>')),
    ],
)
def test_injected_script_is_reported(tmp_path: Path, replacements: tuple[tuple[str, str], ...], needle: str) -> None:
    """L1, L2, L3, L4, L5: データ由来の文字列に紛れたスクリプト（イベント属性・app.js 以外の script・javascript: の URL・meta refresh）を、HTMLParser が中身を報告しない場所も含めて報告する。"""
    assert needle in _edited(tmp_path, "index.html", *replacements)


@pytest.mark.parametrize(
    "replacements",
    [
        pytest.param([(_AURORA, '<th scope="row">Aurora&lt;img src=x onerror=alert(document.domain)&gt;</th>')], id="L6-escaped-th"),
        pytest.param([("<title>1月&#10;", "<title>&lt;img src=x onerror=alert(1)&gt;1月&#10;")], id="L6-escaped-hover-title"),
        pytest.param([('title="Neutral"', 'title="onerror=alert(1) &quot;javascript:x"')], id="L6-data-in-attribute-value"),
        pytest.param([('title="Neutral"', 'title="JavaScript: 入門"')], id="L6-javascript-word-in-title"),
    ],
)
def test_escaped_data_passes(tmp_path: Path, replacements: list[tuple[str, str]]) -> None:
    """L6: HTML エスケープしたデータ由来の文字列・属性値の中の語・URL を取らない属性の javascript: は、スクリプト混入として報告されない。"""
    assert _edited(tmp_path, "index.html", *replacements) == ""


@pytest.mark.parametrize(
    ("replacements", "needle"),
    [
        _html_case("M1", "html-smil-loop", "止まらない動き", ('<desc id="mrr-d">', f'{_SMIL}<desc id="mrr-d">')),
        _html_case("M2", "html-style-loop", "止まらない動き", (_DOT, f"{_DOT}; animation: pulse 2s infinite")),
    ],
)
def test_looping_motion_in_the_template_html_is_reported(tmp_path: Path, replacements: tuple[tuple[str, str], ...], needle: str) -> None:
    """M1, M2: テンプレートの HTML に SVG の <animate> や style 属性で止まらない動きを書くと、サイト全体の検査で報告する。"""
    assert needle in _edited(tmp_path, "index.html", *replacements)


@pytest.mark.parametrize(
    "markup",
    [
        pytest.param("<animate repeatDur='indefinite'/>", id="M1-repeat-dur"),
        pytest.param("<animate repeatcount=indefinite />", id="M1-lowercase-unquoted"),
        pytest.param('<animate REPEATDUR="indefinite"/>', id="M1-uppercase-name"),
        pytest.param('<animate repeatDur=" indefinite "/>', id="M1-spaces-dur"),
        pytest.param("<animate repeatCount=' indefinite'/>", id="M1-spaces-count"),
        pytest.param("<style>.live { animation-iteration-count: infinite; }</style>", id="M2-style-element"),
        pytest.param('<i style="ANIMATION: pulse 2S INFINITE"></i>', id="M2-uppercase"),
        pytest.param('<i style="--animate-ping: ping 1s infinite"></i>', id="M2-custom-property-attr"),
        pytest.param("<style>:root { --animate-pulse: pulse 2s infinite; }</style>", id="M2-custom-property-element"),
        pytest.param('<i style="animation: spin 1s linear infinite"></i>', id="M2-spin"),
        pytest.param('<i style="--animate-spin: spin 1s linear infinite"></i>', id="M2-animate-spin"),
        pytest.param("<style>:root { --animate-spin: spin 1s linear INFINITE; }</style>", id="M2-infinite-uppercase"),
        pytest.param("<style>/* note */ .live { animation: pulse 2s infinite; }</style>", id="M3-after-comment"),
        pytest.param('<style>.a::before { content: "/*"; } .b { animation: x 1s infinite; }</style>', id="M3-after-string"),
        pytest.param("<style>.a { background: url(img/*.png); } .b { animation: x 1s infinite; }</style>", id="M3-after-url"),
        pytest.param("<style>.a { background: URL(/*x.png); } .b { animation: x 1s infinite; }</style>", id="M3-after-upper-url"),
        pytest.param('<i style="content: \'/*\'; animation: x 1s infinite"></i>', id="M3-after-single-quoted"),
    ],
)
def test_looping_motion_written_in_the_html_is_reported(markup: str) -> None:
    """M1, M2, M3: HTML に直接書いた止まらない動き（SMIL の indefinite・style 属性・<style> の infinite）は、大小文字・引用・空白・コメントや文字列の後でも報告する。"""
    assert check_site._validate_inline_motion(markup) != []


@pytest.mark.parametrize(
    "markup",
    [
        pytest.param('<animate repeatCount="3"/>', id="M4-finite-smil"),
        pytest.param('<i style="animation-iteration-count: 2"></i>', id="M4-finite-style"),
        pytest.param('<i style="animation: rise 1s" data-note="infinite"></i>', id="M4-other-attribute"),
        pytest.param('<i style="--gap: 4px; --n: 2"></i>', id="M4-custom-properties"),
        pytest.param('<animate REPEATDUR="INDEFINITE"/>', id="M4-uppercase-value"),
        pytest.param('<i style="animation: infinite-scroll 1s 2"></i>', id="M4-name-in-attr"),
        pytest.param("<style>.live { animation: infinite-scroll 1s 2; }</style>", id="M4-name-in-element"),
        pytest.param("<style>/* animation: x infinite */ .a { color: inherit; }</style>", id="M4-comment-element"),
        pytest.param('<i style="/* animation: x infinite */ color: inherit"></i>', id="M4-comment-attr"),
        pytest.param("<style>.a { color: inherit; } /* --animate-spin: spin 1s infinite;</style>", id="M4-unclosed-comment"),
    ],
)
def test_finite_motion_written_in_the_html_passes(markup: str) -> None:
    """M4: 有限の回数・別の属性の語・ブラウザが捨てる INDEFINITE・名前に infinite を含むだけ・コメントの中は報告しない。"""
    assert check_site._validate_inline_motion(markup) == []


@pytest.mark.parametrize(
    ("replacement", "needle"),
    [
        pytest.param(("var(--ring)", "currentColor"), "--ring", id="N1-role-variable"),
        pytest.param(("min-width: 1024px", "min-width: 1023px"), "1024px", id="N2-breakpoint"),
        pytest.param(("minmax(", "calc("), "minmax", id="N3-minmax"),
        pytest.param(("clamp(", "max("), "clamp", id="N3-clamp"),
        pytest.param((":focus-visible", ":focus-within"), "focus-visible", id="N3-focus-visible"),
        pytest.param(("@media (prefers-reduced-motion: reduce)", "@media (min-width: 1px)"), "prefers-reduced-motion", id="O1-reduced-motion-block"),
        pytest.param(("    transition: none !important;\n", ""), "transition を止めていない", id="O2-reduced-motion-transition"),
        pytest.param(("    animation: none !important;\n", ""), "animation を止めていない", id="O3-reduced-motion-animation"),
    ],
)
def test_missing_css_feature_is_reported(tmp_path: Path, replacement: tuple[str, str], needle: str) -> None:
    """N1, N2, N3, O1, O2, O3: styles.css から役割変数・ブレークポイント・流体の部品・フォーカス・モーション低減（animation と transition の両方）が欠けると報告する。"""
    assert needle in _edited(tmp_path, "styles.css", replacement)


@pytest.mark.parametrize(
    ("snippet", "needle"),
    [
        pytest.param("\n.x { animation: rise 1s forwards; }\n", "forwards", id="P1-forwards"),
        pytest.param("\n.x { animation-fill-mode: forwards; }\n", "forwards", id="P1-fill-mode-forwards"),
        pytest.param("\n.reveal { opacity: 0; }\n", "opacity: 0", id="P2-opacity-zero"),
        pytest.param("\n.x { animation: rise 300ms both; }\n", "both/backwards", id="P3-unscoped-both"),
        pytest.param("\n.x { animation-fill-mode: backwards; }\n", "both/backwards", id="P3-unscoped-backwards"),
    ],
)
def test_invisible_resting_state_is_reported(tmp_path: Path, snippet: str, needle: str) -> None:
    """P1, P2, P3: 静止状態を不可視にする書き方（forwards・@keyframes の外の opacity: 0・[data-animate] の外の both/backwards）を報告する（背面タブで from の状態に貼り付く）。"""
    assert needle in _append(_copy_site(tmp_path), "styles.css", snippet)


@pytest.mark.parametrize(
    "snippet",
    [
        pytest.param('\n[data-animate="in"] .x { animation: rise 300ms both; }\n', id="P4-scoped-both"),
        pytest.param("\n@keyframes slide {\n  from {\n    opacity: 0;\n  }\n}\n", id="P4-opacity-zero-in-keyframes"),
        pytest.param("\n@keyframes slide {\n  from { opacity: 0; }\n  \n  to { opacity: 1; }\n}\n", id="P4-blank-line-between-keyframe-blocks"),
    ],
)
def test_scoped_resting_state_passes(tmp_path: Path, snippet: str) -> None:
    """P4: [data-animate] の下の both（JS が画面内でだけ起動する）と @keyframes の中の opacity: 0 は通す。"""
    assert _append(_copy_site(tmp_path), "styles.css", snippet) == ""


def test_block_without_a_selector_is_reported_instead_of_crashing() -> None:
    """P5: セレクタが空白だけのブロックでも検査が落ちず、違反として報告する。"""
    assert ["(セレクタなし)" in violation for violation in check_site._validate_resting_state("\n{ animation: a 1s both; }")] == [True]


def test_unclosed_keyframes_do_not_stall_the_check() -> None:
    """P6: 閉じていない @keyframes で検査が止まらないこと（段数の指数で遅くなる形へ戻さない。10 段で 11 秒超だった）。"""
    css = "@keyframes a {\n" + "  from { opacity: 1; }\n  \n" * 10
    started = time.perf_counter()
    check_site._validate_resting_state(css)
    assert time.perf_counter() - started < 1.0


@pytest.mark.parametrize(
    "snippet",
    [
        pytest.param("\n.live { animation: pulse 2s ease-out infinite; }\n", id="Q1-infinite"),
        pytest.param("\n.live { animation-iteration-count: infinite; }\n", id="Q1-iteration-count"),
        pytest.param("\n.live { ANIMATION: pulse 2S INFINITE; }\n", id="Q1-uppercase"),
        pytest.param("\n.live { animation : pulse 2s infinite; }\n", id="Q1-space-before-colon"),
        pytest.param(
            "\n:root { --animate-ping: ping 1s cubic-bezier(0, 0, 0.2, 1) infinite; }\n.live { animation: var(--animate-ping); }\n",
            id="Q1-custom-property",
        ),
        pytest.param("\n.live { animation: spin 1s linear infinite; }\n", id="Q1-spin"),
        pytest.param("\n:root { --animate-spin: spin 1s linear infinite; }\n", id="Q1-animate-spin"),
        pytest.param("\n.live { animation-iteration-count: INFINITE; }\n", id="Q1-iteration-uppercase"),
        *(
            pytest.param(f"\n{prefix} .b {{ animation: x 1s infinite; }}\n", id=f"Q2-after-literal-{index}")
            for index, prefix in enumerate(_STRING_OR_URL_PREFIXES, 1)
        ),
    ],
)
def test_looping_css_animation_is_reported(tmp_path: Path, snippet: str) -> None:
    """Q1, Q2: styles.css の止まらない動き（WCAG 2.2 SC 2.2.2）を、大小文字・空白・Tailwind 既定のカスタムプロパティ経由でも、文字列や url() の中の /* の後でも報告する。"""
    assert "infinite" in _append(_copy_site(tmp_path), "styles.css", snippet)


@pytest.mark.parametrize(
    "snippet",
    [
        pytest.param("\n.live { animation-iteration-count: 2; }\n", id="Q3-finite-iteration"),
        pytest.param("\n:root { --pulse-count: 1; }\n", id="Q3-finite-custom-property"),
        pytest.param("\n.live { animation: infinite-scroll 1s 2; }\n", id="Q3-name-starts-with-infinite"),
        pytest.param("\n.live { animation: scroll-infinite 1s 2; }\n", id="Q3-name-ends-with-infinite"),
        pytest.param("\n/* animation: x infinite */ .a { color: inherit; }\n", id="Q3-in-comment"),
        pytest.param("\n.a { color: inherit; } /* --animate-spin: spin 1s infinite;\n   animation: x infinite */\n", id="Q3-in-multiline-comment"),
        pytest.param("\n.live { animation: pulse 1s 2; } /* animation: x infinite;\n", id="Q3-in-unclosed-comment"),
    ],
)
def test_finite_css_animation_passes(tmp_path: Path, snippet: str) -> None:
    """Q3: 有限の動き・名前に infinite を含むだけ・コメントの中（閉じていなければ末尾まで）は報告しない。"""
    assert _append(_copy_site(tmp_path), "styles.css", snippet) == ""


@pytest.mark.parametrize(
    ("snippet", "needle"),
    [
        pytest.param("\n.x { width: 1280px; }\n", "固定幅", id="R1-fixed-width"),
        pytest.param("\n.x { max-width: 960px; }\n", "広い画面を捨てている", id="R2-narrow-max-width"),
        pytest.param("\n.x { width: 320px; }\n", None, id="R3-small-fixed-width"),
        pytest.param("\n@media (max-width: 500px) { .x { gap: 4px; } }\n", None, id="R3-media-query-max-width"),
        pytest.param("\n.x { font-size: 10px; }\n", "12px 未満", id="R4-tiny-font"),
        pytest.param("\n.x { font-size: 12px; }\n", None, id="R5-font-12px"),
    ],
)
def test_fixed_width_and_tiny_font(tmp_path: Path, snippet: str, needle: str | None) -> None:
    """R1, R2, R3, R4, R5: 768px 以上の固定幅・1600px 未満の max-width・12px 未満の文字を報告し、境界の外は通す。"""
    violations = _append(_copy_site(tmp_path), "styles.css", snippet)
    assert violations == "" if needle is None else needle in violations


@pytest.mark.parametrize(
    ("snippet", "needle"),
    [
        pytest.param("\n.x { color: #ff0000; }\n", "生の hex", id="S1-hex"),
        pytest.param("\n.x { color: oklch(0.5 0.1 200); }\n", "oklch()", id="S2-oklch"),
        pytest.param("\n.x { color: rgb(0 0 0); }\n", "rgb()", id="S2-rgb"),
        pytest.param("\n.x { color: hsl(200 50% 50%); }\n", "hsl()", id="S2-hsl"),
        pytest.param("\n.x { background: teal; }\n", "名前付き色", id="S3-named-color"),
        pytest.param("\n.x { border-top-color: navy; }\n", "名前付き色", id="S3-hyphenated-color-property"),
    ],
)
def test_authored_color_is_reported(tmp_path: Path, snippet: str, needle: str) -> None:
    """S1, S2, S3: 手書きの色（hex・色関数・名前付き色。ハイフン付きの色プロパティも見る）を報告する。"""
    assert needle in _append(_copy_site(tmp_path), "styles.css", snippet)


def test_svg_geometry_keywords_are_not_treated_as_colors() -> None:
    """S4: stroke-linecap のような幾何プロパティを色と誤認しない。"""
    assert check_site._validate_authored_colors("path { stroke-linecap: butt; background-blend-mode: multiply; }") == []


def test_color_mix_with_role_variables_passes(tmp_path: Path) -> None:
    """S5: トークン経由の合成は正しい書き方として通す（文字色を透明と混ぜるのは別の契約で拒否する）。"""
    snippet = (
        "\n.x { background: color-mix(in oklab, var(--primary) 40%, transparent);"
        " color: color-mix(in oklab, var(--primary) 60%, var(--foreground)); }\n"
    )
    assert _append(_copy_site(tmp_path), "styles.css", snippet) == ""


def test_empty_app_script_is_reported(tmp_path: Path) -> None:
    """T1: 空の app.js は違反になる。"""
    dest = _copy_site(tmp_path)
    (dest / "app.js").write_text("", encoding="utf-8")
    assert "app.js が空" in _violations(dest)


@pytest.mark.parametrize(
    ("replacements", "needle"),
    [
        pytest.param([("localStorage", "sessionStorage")], "localStorage", id="T2-js-localstorage"),
        pytest.param([("prefers-reduced-motion", "prefers-color")], "prefers-reduced-motion", id="T2-js-reduced"),
        pytest.param([("aria-pressed", "data-pressed")], "aria-pressed", id="T2-js-aria-pressed"),
        pytest.param([("dataset.base", "dataset.palette"), ("data-base", "data-x")], "data-base", id="T2-js-data-base"),
    ],
)
def test_app_script_missing_term_is_reported(tmp_path: Path, replacements: list[tuple[str, str]], needle: str) -> None:
    """T2: app.js がテーマ・ベース・永続・低減設定の語を扱わなくなると報告する。"""
    assert needle in _edited(tmp_path, "app.js", *replacements)


@pytest.mark.parametrize("missing", ["light", "dark"], ids=["T3-light", "T3-dark"])
def test_app_script_must_handle_both_themes(missing: str) -> None:
    """T3: app.js がテーマ名の片方でも扱わなくなったら、light/dark を扱っていない違反として報告する。"""
    assert check_site._validate_js(JS.replace(missing, "x")) == ["app.js が light/dark を扱っていない"]


def test_write_css_matches_committed_tokens_css(tmp_path: Path) -> None:
    """U1: --write-css の出力はコミット済み tokens.css と一致する。"""
    dest = _copy_site(tmp_path)
    assert check_site.main(["--write-css", str(dest)]) == 0
    assert (dest / "tokens.css").read_text(encoding="utf-8") == TOKENS_CSS


def test_cli_exit_codes(tmp_path: Path) -> None:
    """U2: CLI はテンプレートで 0、違反があれば 1 を返す。"""
    broken = _copy_site(tmp_path)
    _edit(broken, "styles.css", ("var(--ring)", "currentColor"))
    assert [check_site.main([str(site)]) for site in (_copy_site(tmp_path, "ok"), broken)] == [0, 1]


@pytest.mark.parametrize("site", ["empty", "copied-without-tokens"], ids=["U3-empty-dir", "U3-no-tokens-json"])
def test_missing_tokens_json_is_usage_error(tmp_path: Path, capsys: pytest.CaptureFixture[str], site: str) -> None:
    """U3: サイトに tokens.json が無ければ探しに行かず、原因を stderr に出して 2 を返す。"""
    if site == "empty":
        dest = tmp_path / site
        dest.mkdir()
    else:
        dest = _copy_site(tmp_path)
        (dest / "tokens.json").unlink()
    assert check_site.main([str(dest)]) == 2
    assert "tokens.json" in capsys.readouterr().err


def test_cli_runs_as_a_subprocess(tmp_path: Path) -> None:
    """U4: スキルの手順どおり複製したサイトに python3 で直接叩いても PASS する。"""
    dest = _copy_site(tmp_path)
    result = subprocess.run([sys.executable, str(dest / "check_site.py"), str(dest)], capture_output=True, text=True, check=False)
    assert result.returncode == 0
    assert "PASS" in result.stdout
