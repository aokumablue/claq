---
name: refactor-prep
description: "`/refactor` のステップ1 からの委譲専用。リファクタ着手前に対象分割・依存可視化・実行前テストセットを最小コストで確定する。"
context: fork
background: false
user-invocable: false
---

# リファクタ事前準備

`refactor` の実行前に、対象の分割・依存関係・検証テストを固定して手戻りを減らす。

止まるのは、テキストのサマリーと JSON 契約を返すときだけ。
それ以外では、次の手順を予告して終わる要約・続けてよいかの伺い・作業を止めない判断事項の列挙・区切りや長さを理由にした報告で応答を終えない（ツール呼び出しの無い応答で fork は終わり、未完了の結果が呼び出し元へ返るため）。

## 手順

1. 対象の確定（優先順）:
   1. 引数パス（ディレクトリ = 配下の全ファイル / ファイル = そのファイル）
   2. `--base <ref>` 指定時: `git diff --name-only --diff-filter=d $(git merge-base HEAD <ref>)`
   3. 未コミットの変更: `git diff --name-only --diff-filter=d HEAD`
   4. 未コミットの変更が無ければ、既定ブランチ（`origin/HEAD`、無ければ `main`）との分岐点からの差分
2. 分割: 同時に変える必要がある塊でグループにする。依存の薄いグループを先に処理する
3. 依存の可視化: import・参照関係を確かめ、グループ間の依存順を `deps` に明示する（循環もそのまま残す）
4. テストセットの確定: baseline（全体のテスト + lint。final gate が既存の失敗を除いて比べるため、同じ種類を揃える）・グループ単位・final gate（テスト + lint）

## 出力

テキストのサマリーと、下流（`refactor-rollback` と `refactor` コマンド）が読む JSON 契約を両方返す。

```
Refactor Preflight
──────────────────────────────
Scope:      {n} files
Groups:     {g1}, {g2}, ...
Dependencies:
  - {g2} depends on {g1}
Test Set:
  - baseline: {cmd}
  - group: {cmds}
  - final: {cmds}
──────────────────────────────
```

JSON 契約（`deps.from` / `deps.to` は `groups` 配列のインデックス）:

```json
{
  "scope_files": ["path/a.py", "path/b.py"],
  "groups": [["path/a.py"], ["path/b.py"]],
  "deps": [{"from": 1, "to": 0}],
  "tests": {
    "baseline": ["python3 -m pytest -q", "<プロジェクトの linter コマンド>"],
    "group": ["python3 -m pytest -q tests/test_a.py", "python3 -m pytest -q tests/test_b.py"],
    "final": ["python3 -m pytest -q", "<プロジェクトの linter コマンド>"]
  }
}
```

- `scope_files` / `groups` / `deps` / `tests.baseline` / `tests.group` / `tests.final` のキーは必ず出す（値は空でもよい）
- baseline / group / final のカテゴリ全体で実在するコマンドを確認できなければ、その配列を空にする
  - 空配列が JSON 契約上の「検証手段なし」で、JSON だけを読む `refactor-rollback` はそれで判定する
  - テキスト側の「検証手段なし」は人間向けの表記
- `tests.group[i]` は `groups[i]` を検証するコマンドで、`len(tests.group) == len(groups)`（または全体が空配列）にする
  - `groups[i]` にだけ検証手段が無ければ、配列ごと空にせず `tests.group[i]` を空文字列 `""` にする
  - `refactor-rollback` は添字で引いて各ファイルの `verify` を決める
  - 長さがずれると、リバートした対象を検証しないコマンドを検証として提示することになる

## ルール

- 既存のテスト/lint だけを使う
- 依存が不明なファイルは単独のグループにする
- 公開 API を含む変更は最後のグループにする
- Test Set に載せるコマンドは、テストファイルとランナー設定を Grep/Read で確かめてから出す。確かめられないコマンドは載せず「検証手段なし」と書く

## テストコマンドの検出

プロジェクトルートのマニフェストから決める。

- `pyproject.toml` / `setup.cfg` → `python3 -m pytest -q`
- `package.json` → `scripts.test`（無ければ未検出）
- `go.mod` → `go test ./...`
- `Cargo.toml` → `cargo test`
- 複数当たれば対象ファイルの拡張子で選ぶ
- CLAUDE.md・AGENTS.md・CI 設定に指定があれば、それを優先する
- 依頼文で利用者がテストコマンドを指定していれば、それを最優先する（マニフェストの無いリポジトリでも、利用者の指定は推測ではない）
- linter も同じく、CLAUDE.md と設定ファイルから決める

## 永続メモリ

- search: `. "$HOME/.claq/env.sh"` のあと `claq_run claq.mem.cli search "..."` を実行する
  - クエリ例: `refactor preflight scope split dependency testset`
  - 返るのは `- [kind] title (key)` の 1 行だけ。本文が要る key だけ `claq_run claq.mem.cli show <key>` に渡す
- record: 再利用可能な学びだけ `claq_mem_learn` で登録する。基準は `../learn/SKILL.md` の「記録する / しない」
