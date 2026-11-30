---
name: html-gen
description: shadcn/ui のデザイントークンで、モダンな Web サイト／ダッシュボードを新規作成する。「shadcn でサイトを」「モダンな HTML ダッシュボードを作って」等で発火。既存サイトの単発修正は /bugfix。
user-invocable: true
---

# shadcn/ui の Web サイト

## 原則: 色はテンプレートから複製し、記憶で書かない

- 配色は `assets/template/tokens.css` に生成済みで、その正本は `references/tokens.json`（shadcn/ui レジストリの逐語コピー）
- Tailwind 既定色・`#0d1117`・`#2563eb` の類を 1 つでも手書きすると検査で落ちる

| 避ける | 代わりに |
|---|---|
| hex や `oklch()` を手で書く | `var(--primary)` / `var(--chart-N)` を使う |
| ゼロから HTML を書く | `assets/template/` を複製して中身を差し替える |
| `tokens.css` を手で直す | `tokens.json` を直して `--write-css` で再生成する |
| React や Tailwind CLI を足す | 素の CSS のまま（ビルド工程を成果物に入れない） |

設計原則・レイアウト・コンポーネント・チャートの作法は `references/design.md`。
チャート種別ごとの骨格と寸法は `references/chart-forms.md`。

## 手順

止まって聞くのは手順1 の要件確認だけ。
それ以外では、次の手順を予告して終わる要約・続けてよいかの伺い・作業を止めない判断事項の列挙・区切りや長さを理由にした報告で応答を終えず、手順4 の検証が通るまで続ける。

### 1. 要件を確定する

埋まらない項目があれば先に聞く。

- サイト名 / 何を見せるか（指標・内訳・時系列・分布）
- ベースカラー: `neutral`（既定）/ `zinc` / `slate` / `stone` / `gray`
- ページ種別: `dashboard`（既定）か `content`（記事・紹介。指標や図を必須にしない）
- 実データかサンプルか

### 2. テンプレートを複製する

テンプレートはスキル起動時に提示されるベースディレクトリの `assets/template/` にある。
提示が無いときは、次が返す plugin root の `skills/html-gen/assets/template/` を使う（失敗したら止めて報告する）。

```bash
. "$HOME/.claq/env.sh" && claq_plugin_root
```

複製先は完全なリテラル絶対パスで書く。

```bash
mkdir -p /abs/path/to/dest
cp /abs/skill/html-gen/assets/template/index.html /abs/path/to/dest/index.html
cp /abs/skill/html-gen/assets/template/styles.css /abs/path/to/dest/styles.css
cp /abs/skill/html-gen/assets/template/tokens.css /abs/path/to/dest/tokens.css
cp /abs/skill/html-gen/assets/template/app.js /abs/path/to/dest/app.js
cp /abs/skill/html-gen/assets/template/check_site.py /abs/path/to/dest/check_site.py
cp -R /abs/skill/html-gen/assets/template/fonts /abs/path/to/dest/fonts
cp /abs/skill/html-gen/assets/template/e2e_contrast.js /abs/path/to/dest/e2e_contrast.js
cp /abs/skill/html-gen/references/tokens.json /abs/path/to/dest/tokens.json
```

`fonts/` は Geist / Geist Mono の可変フォントとライセンス（`Geist-Variable.woff2`・`GeistMono-Variable.woff2`・`OFL.txt`）をまとめて複製する。

- 日本語の字形は同梱せず OS の書体で表示する（利用者の決定）
- `fonts/OFL.txt` は woff2 と一緒に置く（SIL OFL 1.1 の再配布条件。無いと `check_site.py` が落とす）

### 3. 中身を差し替える

差し替える:

- タイトル・指標の名前と数値
- チャートのデータと `<desc>`
- 表・ナビゲーション項目
- `html[data-base]`（手順1で選んだベースカラー）・`html[data-page-kind]`

差し替えるときの注意:

- データ由来の文字列は、書く場所（表のセル・SVG の title/desc・軸ラベル・凡例・属性値）を問わず HTML エスケープする
- フォント・画像・スクリプトは外部から読まず同梱する（CSP が外部オリジンを許さない）
- Web フォントは手順2 で複製した `fonts/` のものを `styles.css` が読む

触らない:

- `tokens.css`（生成物）・`app.js`・`button[data-theme-value="light"|"dark"]`
- `<head>` の `app.js` 読み込み位置（body 末尾へ移すと初回に白がちらつく）
- `.chart-scroll` ラッパ・`@media (prefers-reduced-motion: reduce)` ブロック
- `svg[role="img"]` の `<title>`/`<desc>`・`data-origin="0"`

足さない: 動作の無い操作部品（例: 期間切替・CSV・レポート作成・通知・すべて表示・ヘッダの全体検索）。

- 押しても何も起きない部品は、ページ全体の信頼を損なう。テンプレートも持たない
- 例に無い操作部品を置くなら、動作まで結線する

サイドバーと一覧は、結線済みの仕組みへ載せるだけにする（`check_site.py` が外れを落とす）。

- サイドバーの項目は `<a class="nav-item" href="#id">` で、飛び先の節に同じ `id` を付ける（`<button>` にしない）
  - 飛び先の無い項目は置かない（項目を増やすなら節も増やす）
  - 現在地・狭い画面で閉じる動作・スクロール位置の追従は `app.js` が担う
- 一覧の `<table>` には `data-list` を付け、`<thead>` と `<tbody>` を持たせる
  - 検索欄・主要項目の絞り込み・件数表示は `app.js` が表の直前に生成する
  - **検索欄（`input[type=search]`・`role="search"`）は HTML に手書きしない**（結線されない欄になる）
  - 絞り込みの列は `app.js` が決める。全項目の絞り込みは作らない
    - 対象: 行見出しでも `td.num` でもなく、全行が値を持ち、異なる値が 2〜6 個で行数より少ない列
    - 状態・ステータス系を先頭に、最大 2 列
  - 一覧ではないので `data-list` を付けないもの: ヒートマップ表・図の直下の表（`details.chart-data`）・項目表（本体の全行が行見出し + 値 1 列。会社概要など）

次の意匠は、依頼で求められない限り足さない（テンプレートの外から持ち込まれやすく、shadcn/ui の見た目から外れるため）。

- 見出しの一部の語だけを斜体にする強調
- `01` `02` `03` のような番号付きのセクションラベル
- 等幅フォントの見出し・ラベル
- クリーム色・オフホワイトの背景（背景は `var(--background)` のまま）
- ピル形のボタン（新しく足すボタンは `--radius-md`）

テンプレートに既にある要素（配色ピッカーの円形ボタン・バッジなど）の形は変えない。

グラフ種別は次の表を上から順に当て、最初に当たった行で確定する（詳細と根拠は `references/design.md`「グラフ種別の選定」）。
迷って選び直さない（種別が回ごとに揺れる原因は知識不足ではなく、同点のときの決め手が無いことにある）。

| # | データがこうなら | 使う |
|---|---|---|
| 1 | 値が 1 つ | 指標カード（棒 1 本のグラフにしない） |
| 2 | 量的変数 2 つの相関 | 散布図 |
| 3 | 個々を名指ししない多数の観測（注文・取引・セッションなど 30 件以上）の 1 つの量の分布 | ヒストグラム |
| 4 | 分類 2 つの掛け合わせで格子全体の偏り・周期を見せる（曜日×時間帯・コホート×経過月。系列ごとの推移なら時間軸の行（5・6）） | ヒートマップ表 |
| 5 | 時間軸・時点 8 以上（合計に意味がある構成比の推移は規則 8） | 折れ線（主役が 1 系列ならその系列に面を敷く） |
| 6 | 時間軸・時点 7 以下（合計に意味がある構成比の推移は規則 8） | 縦棒 |
| 7 | 部分と全体・分類 5 以下・1 時点 | ドーナツ |
| 8 | 部分と全体・分類 6 以上または複数時点 | 100% 積み上げ横棒 |
| 9 | 大小比較・分類 8 以上またはラベル最長 9 文字以上 | 横棒（降順） |
| 10 | 大小比較（上記以外） | 縦棒 |
| 11 | 意味のある分類が 8 以上で省けない | 表 |

- 時間は必ず横軸へ置く。例外は規則 8 の構成比で、時点を行として縦に並べる
- 縦横の向きは見た目の好みで決めない
- 選んだ種別の SVG 骨格・viewBox 幅の上限・余白の取り方は `references/chart-forms.md` から写して使う
- 軸の無いグラフは出荷しない（検査が落とす）
  - 直交軸チャートには目盛りラベルと目盛り線を最低 3 本ずつ（通常 5〜7 本）置く
  - 刻みは 1・2・5 の倍数にする

チャートを増減するときの注意（詳細は `references/design.md`）:

- 座標は viewBox 内の数値で持つ。系列色は `var(--chart-1..5)`
- 値はマークの `<title>` に書く（`app.js` がホバー・タップで浮き札にする）
  - 時系列は全時点に当たり判定（`.hover-col`）を置き、点を間引いて値の届かない時点を作らない
  - 同じ値を図の直下の `<details class="chart-data">` の表にも置く（キーボード・読み上げ向け。凡例に値があるドーナツ・積み上げ横棒は不要）
- viewBox の縦横比がそのまま図の縦横比になる
  - 高さの上限に固定 px を書かず、`clamp(320px, 46vh, 620px)` にする（固定 px だと広い画面でレターボックスが働き、図だけ小さく残る）
- 図の中の文字は、軸名・凡例・値のラベルも含めすべて `<text class="axis-text">`（軸名は `axis-text axis-title`）
  - `font-size` を個別に書かない（`check_site.py` が落とす）
- x 軸のラベル帯と y 軸の目盛り幅を viewBox の内側に取る（幅は `references/chart-forms.md`「余白の取り方」で数える）
- 静止状態を完成形にする。動きは `[data-animate="in"]` の下だけに書く
  - `opacity: 0` を静止状態に置いたり `animation-fill-mode: forwards` を使ったりすると、背面タブ・JS 無効・印刷で真っ白なページになる（検査で落ちる）
- 円弧の開始位置は SVG 属性の `stroke-dashoffset` で書き、CSS で宣言しない（CSS が属性より優先され、全セグメントが重なる）
- 潰した SVG（`preserveAspectRatio="none"`）に `stroke-dasharray` のドローを使わず、`clip-path` で拭う
- ドーナツ以外の図は `.chart-scroll` で包む（`check_site.py` が落とす）
- `auto-fit` のグリッドに `span` を掛けない。列数を明示する

依頼が指標・内訳・時系列・分布を求めるダッシュボードなら、それぞれ 1 つ以上置く（分布はテンプレートに無いので `references/chart-forms.md` のヒストグラムを写す）。

### 4. 検証する

```bash
python3 /abs/path/to/dest/check_site.py /abs/path/to/dest
```

`FAIL:` の文面が違反箇所と直し方を示す。

`check_site.py` のコントラスト検査は `tokens.json` 上の値で測るので、描画された姿はブラウザでも確かめる。

1. `python3 -m http.server` で配信して開く（`file://` は localStorage が使えず、永続を確認できない）
2. DevTools コンソールに `e2e_contrast.js` を貼り付けて実行する（5 ベースカラー × ライト/ダークの 10 ブロックを巡回する）
   - `verdict` が `GREEN` なら受け入れる。図の文字の描画後の大きさ（12〜13px）・一覧の検索・絞り込みの動作・サイドバーの各項目をクリックした後の現在地も通っている
   - 現在地は開いている幅でしか測れないので、幅 1920px でも 1 回実行する（広い画面では 2 節が同じ行に並び、位置だけで決めると隣の節に付く）
   - `RED` なら `failures`・`textFailures`・`behaviorFailures` に出た項目を直す
3. 幅 320 / 390 / 768 / 1280 / 1920px で `document.documentElement.scrollWidth` が `clientWidth` と一致することを見る（横スクロールが出ていない証拠）
4. 再読込してもテーマとベースカラーが保たれ、白がちらつかないことを見る
5. 図が描き切った状態で止まること、モーションを切っても全部読めることを見る
6. 狭い幅でサイドバーの項目をクリックし、その節へスクロールしてサイドバーが閉じることを見る

## 実装の手順

1. 依頼・計画・仕様から要件の文を拾い、それを満たすコードを書く
2. 書き方は言語・ライブラリ・仕様の現行の推奨で選ぶ。要件の振る舞いを成り立たせる書き方（パラメータ化クエリ、ネットワーク呼び出しのタイムアウト、トランザクションの commit 等）はここに含める
3. 内側は型と呼び出し元を信頼して書く
4. 失敗は例外・エラー値のまま呼び出し元へ返す
5. 入力の拒否・上限の検査は、根拠を引用できるときに、入口へ 1 回だけ書く
   - 根拠: 要件の文・攻撃者と入口・再現できる失敗・外部 API 契約の条項
   - 要件の文: 依頼・仕様・ADR に依頼者の決定として書かれた文
   - 再現できる失敗: 要件の振る舞いが崩れることをテストか手順で示せるもの
6. 失敗の後に続行する経路（握り潰し・既定値・再試行・代替経路）は、続行を決めた文（要件・利用者の指示・外部 API 契約）を引用できるときに書く
7. 5・6 で書いたものは、根拠をコメント 1 行と報告の「追加した防御」に残す
8. 要件に無い改善（ベストプラクティス由来を含む）は、報告の「提案」に理由と出典を付けて書くだけにする。採否は利用者が決める
9. 不具合は原因の箇所で直す
10. 変更で使われなくなったコード・テスト・互換分岐は同じ変更で消す
11. 抽象と設定項目は、今ある呼び出し元が使う分だけ作る
12. コメントは「なぜ」を書く

## 完了条件

次がすべて通っている。

- 手順4 の `check_site.py` PASS・`e2e_contrast.js` GREEN・確認 3〜6
- 一覧に主要項目の絞り込みが生成されている（生成されなくても検査は落ちないので目で確かめる）

完了報告に `追加した防御`（file:line と引用した根拠）を書く。無ければ「なし」と書く。
`提案`（理由と出典）は、該当があるときだけ書く。

## 永続メモリ

- 参照: `. "$HOME/.claq/env.sh"` のあと `claq_run claq.mem.cli search "shadcn ui web template"` を実行する
  - 本文が要る key だけ `claq_run claq.mem.cli show <key>` に渡す
- 記録: 再利用可能な学びだけ `claq_mem_learn` で登録する。基準は `../learn/SKILL.md`
