# デシジョンテーブル
#
# A. クラス: facade.catalog.FieldSpec
# | ID | 構築の引数             | 期待値                                                 | 備考               |
# |----|------------------------|--------------------------------------------------------|--------------------|
# | A1 | 機微区分を省く / 全て位置引数 | 省けば TypeError、4 番目が区分・続いて views・in_search | 既定値で通さない |
#
# B. クラス: facade.catalog.Catalog（構築時の _validate）
# | ID | 項目の定義                                         | 期待値                      | 備考                        |
# |----|----------------------------------------------------|-----------------------------|-----------------------------|
# | B1 | パスが重複                                         | ValueError「重複」          |                             |
# | B2 | 未知の機微区分                                     | ValueError「機微区分」      |                             |
# | B3 | personal の項目をビューに入れる                    | ValueError「personal」      |                             |
# | B4 | あるパスが別のパスの祖先                           | ValueError「葉」            | `_ancestors`                |
# | B5 | 型が JSON のスカラーでない（object・大文字・空など） | ValueError「スカラー」    | FIELD_TYPES                 |
# | B6 | パスが PATH_PATTERN か PATH_MAX_CHARS を外れる     | ValueError「パスの書式」    | 101 文字・空・大文字・`..`  |
# | B7 | 長さちょうど 100・4 つの型・前方一致の兄弟         | 定義順のまま載る            | 境界値                      |
#
# C. 関数: facade.catalog.Catalog.view
# | ID | allowed_sensitivity | 期待値                                   | 備考 |
# |----|---------------------|------------------------------------------|------|
# | C1 | 全ての区分          | ビューの項目を定義順                     |      |
# | C2 | 一部の区分          | 許された区分の項目だけ                   |      |
#
# D. 関数: facade.catalog.Catalog.personal_paths
# | ID | 与えたパス              | 期待値                       | 備考 |
# |----|-------------------------|------------------------------|------|
# | D1 | personal を含む         | personal のものだけ（順序保持） |   |
# | D2 | personal を含まない     | `[]`                         |      |
#
# E. 関数: facade.catalog.Catalog.describe
# | ID | query                            | limit       | 期待値                                  | 備考        |
# |----|----------------------------------|-------------|-----------------------------------------|-------------|
# | E1 | 説明に部分一致                   | 一致数未満  | limit 件・total_matches・has_more=True  |             |
# | E2 | パスに大文字で一致               | 十分        | 一致（大文字小文字を区別しない）        | casefold    |
# | E3 | None                             | 十分        | 全件                                    | `query or ""` |
#
# F. 関数: facade.catalog.Catalog.resolve
# | ID | パス                                  | for_search | 期待値                                      | 備考                  |
# |----|---------------------------------------|------------|---------------------------------------------|-----------------------|
# | F1 | 既知・検索可・許された区分            | 真         | そのまま返す                                |                       |
# | F2 | 未知・近いパスあり                    | 偽         | FacadeError「近いパス: …」                  | difflib               |
# | F3 | 未知・近いパスなし                    | 偽         | FacadeError（fields_describe を案内、候補なし） |                   |
# | F4 | 既知・in_search が偽                  | 真         | FacadeError「検索結果には付けられません」   |                       |
# | F5 | 既知・許されない区分                  | 偽         | FacadeError「権限」                         |                       |
#
# G. 関数: facade.catalog.Catalog.summary_view
# | ID | id_path                      | allowed_sensitivity     | 期待値                                   | 備考              |
# |----|------------------------------|-------------------------|------------------------------------------|-------------------|
# | G1 | summary にある・許された区分 | internal + confidential | summary の項目を定義順                   |                   |
# | G2 | 同上                         | internal だけ           | confidential の項目を除く                |                   |
# | G3 | summary にある・許されない区分 | public + confidential | FacadeError（識別できない候補を返さない） |                   |
# | G4 | カタログにあるが summary に無い | 任意                 | ValueError（定義の誤り）                 |                   |
# | G5 | カタログに無い               | 任意                    | ValueError                               | `spec is None`    |

"""facade/catalog.py（項目カタログと、検索結果の 1 件に出す項目）のテスト。"""

from __future__ import annotations

import types
from typing import Any

import pytest


def _catalog(facade: types.SimpleNamespace) -> Any:
    """見本の項目カタログを作る。"""
    spec = facade.catalog.FieldSpec
    return facade.catalog.Catalog(
        "order",
        [
            spec("order_id", "string", "受注 ID", "public", views=("summary", "detail")),
            spec("shipping.address.city", "string", "配送先の市区町村", "internal", views=("detail",), in_search=True),
            spec("shipping.address.postal_code", "string", "配送先の郵便番号", "personal"),
            spec("cost.amount", "number", "原価", "confidential", views=("detail",)),
        ],
    )


class TestCatalog:
    """項目カタログ。"""

    def test_sensitivity_is_required(self, facade: types.SimpleNamespace) -> None:
        """A1: 機微区分は省略できず、path・type・description の次に置く（付け忘れを既定値で通さない）。"""
        with pytest.raises(TypeError):
            facade.catalog.FieldSpec("a", "string", "x")
        spec = facade.catalog.FieldSpec("a", "string", "x", "public", ("summary",), True)
        assert (spec.sensitivity, spec.views, spec.in_search) == ("public", ("summary",), True)

    @pytest.mark.parametrize(
        ("specs", "match"),
        [
            ([("a", "string", "x", "internal"), ("a", "string", "y", "internal")], "重複"),
            ([("a", "string", "x", "secret")], "機微区分"),
            ([("a.b", "string", "x", "personal", ("detail",))], "personal"),
            ([("a", "string", "x", "internal"), ("a.b.c", "string", "y", "personal")], "葉"),
            *(([("a", "string", "x", "internal"), ("b", field_type, "y", "internal")], "スカラー") for field_type in ["object", "array", "null", "String", ""]),
            *(([(path, "string", "x", "internal")], "パスの書式") for path in ["Order_id", "a..b", "a.", ".a", "a b", "a-b", "住所", "a" * 101, ""]),
        ],
        ids=[
            "B1-duplicate",
            "B2-unknown-sensitivity",
            "B3-personal-in-view",
            "B4-ancestor",
            *(f"B5-type-{name}" for name in ["object", "array", "null", "capitalized", "empty"]),
            *(f"B6-path-{name}" for name in ["upper", "double-dot", "trailing-dot", "leading-dot", "space", "hyphen", "non-ascii", "too-long", "empty"]),
        ],
    )
    def test_rejects_bad_definitions(self, facade: types.SimpleNamespace, specs: list[tuple[Any, ...]], match: str) -> None:
        """B1, B2, B3, B4, B5, B6: 定義の誤りを弾く: パスの重複・未知の機微区分・ビューに入れた個人情報（fields で明示されたときだけ返す）・別の項目の祖先のパス（祖先を指定すると子の機微区分を素通りして全体が返る）・JSON のスカラーでない葉の型（object の葉は部分木を丸ごと返す）・ツールの fields 引数の要素と同じ書式（PATH_PATTERN）と長さ（PATH_MAX_CHARS）に収まらないパス（入口で受け付けないパスを載せない）。"""
        with pytest.raises(ValueError, match=match):
            facade.catalog.Catalog("o", [facade.catalog.FieldSpec(*spec) for spec in specs])

    @pytest.mark.parametrize(
        "fields",
        [
            [("a" * 100, "string"), ("shipping.address.postal_code", "string"), ("items2.unit_price.amount", "string")],
            [("string", "string"), ("number", "number"), ("integer", "integer"), ("boolean", "boolean")],
            [("item", "string"), ("items.sku", "string")],
        ],
        ids=["B7-paths-within-input-limits", "B7-scalar-types", "B7-prefix-sibling-is-not-ancestor"],
    )
    def test_accepts_valid_definitions(self, facade: types.SimpleNamespace, fields: list[tuple[str, str]]) -> None:
        """B7: ドット区切りの英小文字・数字・_ で長さが上限（PATH_MAX_CHARS）ちょうどまでのパス、JSON のスカラーの 4 つの型、祖先ではない前方一致の兄弟のパスは、定義順のまま載せる。"""
        catalog = facade.catalog.Catalog("o", [facade.catalog.FieldSpec(path, field_type, "x", "internal") for path, field_type in fields])
        assert [(entry["path"], entry["type"]) for entry in catalog.describe(None, limit=10)["fields"]] == fields

    def test_view(self, facade: types.SimpleNamespace) -> None:
        """C1, C2: ビューに含まれるパスを定義順に返し、主体に返してよい機微区分だけに絞る。"""
        catalog = _catalog(facade)
        everything = set(facade.catalog.SENSITIVITY_LEVELS)
        assert catalog.view("detail", allowed_sensitivity=everything) == ["order_id", "shipping.address.city", "cost.amount"]
        assert catalog.view("detail", allowed_sensitivity={"public"}) == ["order_id"]

    def test_personal_paths(self, facade: types.SimpleNamespace) -> None:
        """D1, D2: 与えたパスのうち、個人情報（personal）のものだけを順序を保って返す（監査ログ用）。"""
        catalog = _catalog(facade)
        assert catalog.personal_paths(["order_id", "shipping.address.postal_code"]) == ["shipping.address.postal_code"]
        assert catalog.personal_paths(["order_id", "cost.amount"]) == []

    def test_describe(self, facade: types.SimpleNamespace) -> None:
        """E1, E2, E3: パスか説明の部分一致で返し（大文字小文字を区別しない）、None なら全件、上限を超えたら has_more を立てる。"""
        catalog = _catalog(facade)
        described = catalog.describe("配送", limit=1)
        assert described["total_matches"] == 2
        assert described["has_more"] is True
        assert described["fields"] == [
            {
                "path": "shipping.address.city",
                "type": "string",
                "description": "配送先の市区町村",
                "views": ["detail"],
                "sensitivity": "internal",
                "in_search": True,
            }
        ]
        assert catalog.describe("ORDER_ID", limit=10)["total_matches"] == 1
        assert catalog.describe(None, limit=10)["total_matches"] == 4

    def test_resolve_returns_valid_paths(self, facade: types.SimpleNamespace) -> None:
        """F1: 既知で検索に使え、許された区分のパスはそのまま返す。"""
        assert _catalog(facade).resolve(["shipping.address.city"], for_search=True, allowed_sensitivity={"public", "internal"}) == [
            "shipping.address.city"
        ]

    @pytest.mark.parametrize(
        ("path", "for_search", "match"),
        [
            ("shiping.address.city", False, "近いパス: shipping.address.city"),
            ("zzz", False, r"^(?!.*近いパス).*fields_describe"),
            ("order_id", True, "検索結果には付けられません"),
            ("shipping.address.postal_code", False, "権限"),
        ],
        ids=["F2-unknown-close", "F3-unknown-far", "F4-not-in-search", "F5-not-allowed"],
    )
    def test_resolve_rejects_with_next_step(self, facade: types.SimpleNamespace, path: str, for_search: bool, match: str) -> None:
        """F2, F3, F4, F5: 未知（近いパスがあれば添える）・検索で使えない・権限の無いパスを、次の行動を添えて拒否する。"""
        with pytest.raises(facade.errors.FacadeError, match=match):
            _catalog(facade).resolve([path], for_search=for_search, allowed_sensitivity={"public", "internal"})


def _summary_catalog(facade: types.SimpleNamespace) -> Any:
    """summary ビューに区分の違う項目を持つカタログを作る（検索結果の要約の検査用）。"""
    spec = facade.catalog.FieldSpec
    return facade.catalog.Catalog(
        "order",
        [
            spec("order_id", "string", "受注 ID", "internal", views=("summary", "detail")),
            spec("label", "string", "注文番号", "internal", views=("summary",)),
            spec("total.amount", "number", "合計金額", "confidential", views=("summary",)),
            spec("customer.label", "string", "顧客名", "internal", views=("detail",)),
            spec("shipping.address.postal_code", "string", "郵便番号", "personal"),
        ],
    )


class TestSummaryView:
    """検索結果の 1 件に出す項目（summary ビューを主体に許された機微区分で絞る）。"""

    @pytest.mark.parametrize(
        ("allowed", "expected"),
        [({"internal", "confidential"}, ["order_id", "label", "total.amount"]), ({"internal"}, ["order_id", "label"])],
        ids=["G1-all-allowed", "G2-confidential-not-allowed"],
    )
    def test_summary_view(self, facade: types.SimpleNamespace, allowed: set[str], expected: list[str]) -> None:
        """G1, G2: summary ビューの項目を定義順に返し、主体に許されない区分（confidential）の項目は要約にも出さない。"""
        assert _summary_catalog(facade).summary_view("order_id", allowed_sensitivity=allowed) == expected

    def test_summary_view_id_not_allowed_raises_facade_error(self, facade: types.SimpleNamespace) -> None:
        """G3: 識別の項目（order_id）自体が許されない区分なら、識別できない候補を返さずに FacadeError にする。"""
        catalog = _summary_catalog(facade)
        with pytest.raises(facade.errors.FacadeError, match="order_id"):
            catalog.summary_view("order_id", allowed_sensitivity={"public", "confidential"})

    @pytest.mark.parametrize("id_path", ["customer.label", "missing"], ids=["G4-outside-summary", "G5-missing"])
    def test_summary_view_id_outside_view_raises_value_error(self, facade: types.SimpleNamespace, id_path: str) -> None:
        """G4, G5: 識別の項目が summary ビューに無いのはカタログの定義の誤りなので、ValueError にする。"""
        catalog = _summary_catalog(facade)
        with pytest.raises(ValueError, match="summary"):
            catalog.summary_view(id_path, allowed_sensitivity={"internal", "confidential"})
