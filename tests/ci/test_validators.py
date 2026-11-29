# デシジョンテーブル
#
# A. 軸: 各 validator（validate_agents / validate_skills / validate_commands）の対象ディレクトリ
# | ID | 対象ディレクトリ | 期待値                           | 備考                         |
# |----|------------------|----------------------------------|------------------------------|
# | A1 | 無い             | 1、「ディレクトリが見つかりません」 | 消す・改名で成功を報告しない |
#
# B. 関数: claq_dev.validate_agents.validate_agents（_validate_agent_file）
# | ID | エージェント md                                  | 期待値                               | 備考                     |
# |----|--------------------------------------------------|--------------------------------------|--------------------------|
# | B1 | name / description / tools を宣言                | 0、ファイル数を stdout               | tools の値は縛らない     |
# | B2 | name / description / tools のどれかが無い        | 1、欠けた項目を名指し                | tools 未宣言は全権継承   |
# | B3 | frontmatter が無い・読めないファイルが並ぶ       | 1、短絡せずに両方を報告              |                          |
#
# C. 関数: claq_dev.validate_skills.validate_skills（_validate_skill_dir / _frontmatter_field_errors）
# | ID | スキルディレクトリ                                 | 期待値                                 | 備考                         |
# |----|----------------------------------------------------|----------------------------------------|------------------------------|
# | C1 | name / description と真の bool                      | 0、ディレクトリ数を stdout             |                              |
# | C2 | SKILL.md が無い                                    | 1、「SKILL.md が見つかりません」       |                              |
# | C3 | frontmatter が無い                                 | 1                                      |                              |
# | C4 | name / description が無い                          | 1、「がありません」                    |                              |
# | C5 | 真偽値フィールドが bool でない（"true"・yes・1）    | 1、「真偽値でない」                    | ホストは真の bool しか見ない |
# | C6 | 既知フィールドの綴り違い                           | 1、「綴り違い」                        |                              |
# | C7 | 空の SKILL.md と読めない SKILL.md が並ぶ           | 1、短絡せずに両方を報告                |                              |
# | C8 | 実リポジトリの quick-* スキル                      | disable-model-invocation: true を宣言 | 自動発火へ戻さない           |
#
# D. 関数: claq_dev.validate_commands.validate_commands（参照検査と frontmatter 検査）
# | ID | コマンド md                                                     | 期待値                                   | 備考                         |
# |----|-----------------------------------------------------------------|------------------------------------------|------------------------------|
# | D1 | バッククォートの `/name`（引数付き含む）・パス表記               | 名前を取り出す・パスは一致しない         | _COMMAND_REFERENCE_PATTERN   |
# | D2 | 実在する参照・creates: 行・コード内・予約 skill・無い skill      | 0、無い skill だけ警告件数を表示         |                              |
# | D3 | skills ディレクトリが無い                                       | 0、skill 参照をすべて警告                |                              |
# | D4 | 空・読めない・存在しないコマンド / エージェント / ワークフロー   | 1、すべて報告                            |                              |
# | D5 | frontmatter キーの綴り違い（正しい綴り・frontmatter なしと並ぶ） | 1、綴り違いのファイルだけ報告            |                              |
# | D6 | frontmatter を持つのに解析できない（BOM 付き・未終端）・mapping でない | 1                                  | 綴り検査が効かなくなる       |
# | D7 | パーサーが frontmatter なし・空と判定する                       | 0                                        |                              |
#
# E. 関数: 各 validator の main
# | ID | 起動                     | 期待値                       | 備考 |
# |----|--------------------------|------------------------------|------|
# | E1 | main(argv)・`python -m`  | 正しいツリーで 0、件数を表示 |      |

"""CI 検証モジュール（validate_agents / validate_skills / validate_commands）のテスト。"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

from claq_dev import validate_agents, validate_commands, validate_skills
from claq_dev.ci_common import extract_frontmatter

from ._support import _exit_code_as_main, _write_files


def _raise_oserror_on_read(monkeypatch: pytest.MonkeyPatch, broken_file: Path) -> None:
    """指定パスの Path.read_text だけ OSError にする。"""
    original_read_text = Path.read_text

    def fake_read_text(self: Path, *args: object, **kwargs: object) -> str:
        """broken_file だけ読み取りに失敗させる。"""
        if self == broken_file:
            raise OSError("boom")
        return original_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", fake_read_text)


def _run_commands(root: Path, **kwargs: bool) -> int:
    """root 直下の commands / agents / skills を対象に validate_commands を呼ぶ。"""
    return validate_commands.validate_commands(root / "commands", root / "agents", root / "skills", **kwargs)


@pytest.mark.parametrize(
    ("run", "label"),
    [
        pytest.param(lambda root, **kw: validate_agents.validate_agents(root / "agents", **kw), "agents", id="A1-agents"),
        pytest.param(lambda root, **kw: validate_skills.validate_skills(root / "skills", **kw), "skills", id="A1-skills"),
        pytest.param(_run_commands, "commands", id="A1-commands"),
    ],
)
def test_missing_dir_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], run: Callable[..., int], label: str
) -> None:
    """A1: 対象ディレクトリの欠落は失敗すること（消す・改名するだけで検証チェーン全体が成功を報告しないように）。"""
    assert run(tmp_path) == 1
    assert f"{label} ディレクトリが見つかりません" in capsys.readouterr().err


# --- validate_agents ---------------------------------------------------------


@pytest.mark.parametrize(
    "content",
    [
        pytest.param("---\nname: planner\ndescription: d\nmodel: sonnet\ntools: Read\n---\n# Planner\n", id="B1-basic"),
        # tools の値自体は allowlist で縛らない。宣言の有無だけを見る。
        pytest.param("---\nname: agent\ndescription: d\ntools: SomeCustomTool\n---\n", id="B1-custom-tool"),
        pytest.param(
            "﻿---\r\nname: planner\r\ndescription: d\r\nmodel: opus\r\ntools: Read\r\n---\r\n# Planner\r\n",
            id="B1-bom-crlf",
        ),
        # model は検査しない。
        pytest.param("---\nname: agent\ndescription: d\ntools: Read\n---\n", id="B1-no-model"),
    ],
)
def test_validate_agents_accepts(tmp_path: Path, capsys: pytest.CaptureFixture[str], content: str) -> None:
    """B1: name / description / tools を宣言したエージェントは通ること。"""
    _write_files(tmp_path, {"agents/agent.md": content})

    assert validate_agents.validate_agents(tmp_path / "agents") == 0
    assert "1 個のエージェントファイルを検証しました" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("frontmatter", "message"),
    [
        # tools 未宣言は暗黙の全権継承になるため必須。
        pytest.param("name: agent\ndescription: d", "tools が宣言されていません", id="B2-no-tools"),
        # validate_skills と同じ 2 項目を必須にする（docs/adr/definition-and-subagent-design.md）。
        pytest.param("description: d\ntools: Read", "name が宣言されていません", id="B2-no-name"),
        pytest.param("name: agent\ntools: Read", "description が宣言されていません", id="B2-no-description"),
    ],
)
def test_validate_agents_rejects_missing_declaration(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], frontmatter: str, message: str
) -> None:
    """B2: 必須の frontmatter 項目が欠けたエージェントは失敗し、欠けた項目を名指しすること。"""
    _write_files(tmp_path, {"agents/partial.md": f"---\n{frontmatter}\n---\n# Partial\n"})

    assert validate_agents.validate_agents(tmp_path / "agents") == 1
    assert message in capsys.readouterr().err


def test_validate_agents_reports_every_broken_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """B3: frontmatter 欠落と読み取り失敗を短絡せずに両方報告すること。"""
    _write_files(tmp_path, {"agents/missing_frontmatter.md": "plain text", "agents/broken.md": "---\n---\n"})
    _raise_oserror_on_read(monkeypatch, tmp_path / "agents" / "broken.md")

    assert validate_agents.validate_agents(tmp_path / "agents") == 1
    stderr = capsys.readouterr().err
    assert "フロントマターが無いか、解析できません" in stderr
    assert "ファイルの読み取りに失敗しました" in stderr


# --- validate_skills ---------------------------------------------------------


@pytest.mark.parametrize(
    "frontmatter",
    [
        pytest.param("name: planner\ndescription: いつ呼ぶかの説明", id="C1-basic"),
        # 引用符なしの true / false は通る（正しい書き方を落とさない）。
        pytest.param(
            "name: planner\ndescription: 説明\nuser-invocable: true\ndisable-model-invocation: false",
            id="C1-real-booleans",
        ),
    ],
)
def test_validate_skills_accepts(tmp_path: Path, capsys: pytest.CaptureFixture[str], frontmatter: str) -> None:
    """C1: 正しい frontmatter のスキルディレクトリを全件検証して通ること。"""
    skill_md = f"---\n{frontmatter}\n---\n\n# Skill\n"
    _write_files(tmp_path, {"skills/alpha/SKILL.md": skill_md, "skills/beta/SKILL.md": skill_md})

    assert validate_skills.validate_skills(tmp_path / "skills") == 0
    assert "2 個のスキルディレクトリを検証しました" in capsys.readouterr().out


_SKILL_HEAD = "---\nname: planner\ndescription: 説明\n"


@pytest.mark.parametrize(
    ("skill_md", "message"),
    [
        pytest.param(None, "broken/ - SKILL.md が見つかりません", id="C2-no-skill-md"),
        # agents と同じく frontmatter を検査する（「存在する・読める・空でない」だけでは非対称）。
        pytest.param("# heading only\n", "フロントマターが無いか、解析できません", id="C3-no-frontmatter"),
        pytest.param("---\nname: half\n---\n\n# Half\n", "description がありません", id="C4-no-description"),
        # ホストは真の bool しか見ない。"true" / yes / 1 は宣言したつもりで効かず、
        # disable-model-invocation が効かなければスラッシュ起動専用の skill が自動発火へ戻る。
        pytest.param(f'{_SKILL_HEAD}disable-model-invocation: "true"\n---\n', "真偽値でない", id="C5-quoted-true"),
        pytest.param(f"{_SKILL_HEAD}disable-model-invocation: yes\n---\n", "真偽値でない", id="C5-yes"),
        pytest.param(f"{_SKILL_HEAD}disable-model-invocation: 1\n---\n", "真偽値でない", id="C5-number"),
        # background が効かなければ fork が既定のバックグラウンド実行に戻る。
        pytest.param(f'{_SKILL_HEAD}background: "false"\n---\n', "真偽値でない", id="C5-quoted-background"),
        # 綴り違いは自前パーサが「別のキー」として黙って受理し、宣言が丸ごと無視される。
        pytest.param(
            f"{_SKILL_HEAD}disable_model_invocation: true\n---\n",
            "disable_model_invocation は disable-model-invocation の綴り違い",
            id="C6-underscore",
        ),
    ],
)
def test_validate_skills_rejects(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], skill_md: str | None, message: str
) -> None:
    """C2, C3, C4, C5, C6: SKILL.md の欠落・frontmatter 欠落・必須項目欠落・真偽値の型違い・綴り違いを失敗にすること。"""
    skill_dir = tmp_path / "skills" / "broken"
    skill_dir.mkdir(parents=True)
    if skill_md is not None:
        (skill_dir / "SKILL.md").write_text(skill_md, encoding="utf-8")

    assert validate_skills.validate_skills(tmp_path / "skills") == 1
    assert message in capsys.readouterr().err


def test_validate_skills_reports_every_broken_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """C7: 空の SKILL.md と読み取り失敗を短絡せずに両方報告すること。"""
    _write_files(tmp_path, {"skills/empty/SKILL.md": "", "skills/broken/SKILL.md": "broken"})
    _raise_oserror_on_read(monkeypatch, tmp_path / "skills" / "broken" / "SKILL.md")

    assert validate_skills.validate_skills(tmp_path / "skills") == 1
    stderr = capsys.readouterr().err
    assert "SKILL.md - ファイルが空です" in stderr
    assert "SKILL.md - ファイルの読み取りに失敗しました" in stderr


def test_quick_skills_stay_slash_only() -> None:
    """C8: quick 系が `disable-model-invocation: true` を宣言し続けること。

    この宣言が落ちると skill は黙って自動発火へ戻る。人間が実行を担うと決めた
    ときだけ入るモードなので、モデルの推測で入ってはならない。型検査は
    test_validate_skills_rejects が持つので、ここは**宣言が実在すること**だけを見る。
    """
    skills = Path(__file__).resolve().parents[2] / "plugins" / "claq" / "skills"
    quick = sorted(skills.glob("quick-*/SKILL.md"))
    assert len(quick) >= 5, f"quick 系が {len(quick)} 件しか見つからない"
    lapsed = [
        p.parent.name
        for p in quick
        if (extract_frontmatter(p.read_text(encoding="utf-8")) or {}).get("disable-model-invocation") is not True
    ]
    assert lapsed == [], f"自動発火へ戻っている quick 系: {lapsed}"


# --- validate_commands -------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("`/plain`", ["plain"]),
        ("`/with-hyphen`", ["with-hyphen"]),
        ("`/instinct promote`", ["instinct"]),
        ("`/instinct promote <key>`", ["instinct"]),
        ("`/first arg` と `/second`", ["first", "second"]),
        # 引数部は空白始まりに限るので、パス表記は一致しない。
        ("`/usr/bin/env python`", []),
        ("`/tmp/x`", []),
    ],
    ids=["D1-plain", "D1-hyphen", "D1-argument", "D1-placeholder", "D1-two-on-a-line", "D1-path-with-arg", "D1-path"],
)
def test_command_reference_pattern_catches_arguments(text: str, expected: list[str]) -> None:
    """D1: 引数付きのコマンド参照も名前を取り出せ、パス表記は一致しないこと。

    閉じバッククォートが名前の直後に来る形だけを見ると、
    ``/does-not-exist arg`` が素通りし、同じ行の ``/also-missing`` だけが
    エラーになる。
    """
    assert [m.group(1) for m in validate_commands._COMMAND_REFERENCE_PATTERN.finditer(text)] == expected


def test_validate_commands_warns_on_missing_skill_but_passes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """D2: creates: 行・コードブロック内・予約 skill の参照は検査せず、ローカルに無い skill 参照は警告だけで通ること。"""
    (tmp_path / "skills" / "clean").mkdir(parents=True)
    _write_files(
        tmp_path,
        {
            "commands/clean.md": "Clean command.\n",
            "agents/clean.md": "Agent.\n",
            "agents/reviewer.md": "Agent.\n",
            "commands/build.md": "Use `/clean` and agents/clean.md.\n"
            "clean -> reviewer\n"
            "creates: `/missing`\n"
            "skills/clean/docs\n"
            "skills/missing/docs\n"
            "skills/learned/x skills/imported/y\n"
            "```bash\n/missing-inside-code\nagents/missing.md\n```\n",
        },
    )

    assert _run_commands(tmp_path) == 0
    assert "1 件の警告" in capsys.readouterr().out


def test_validate_commands_warns_on_every_skill_reference_without_skills_dir(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """D3: skills ディレクトリが無くても失敗せず、skill 参照はすべてローカルに無いものとして警告すること。"""
    _write_files(tmp_path, {"commands/build.md": "skills/clean/docs\nskills/other/docs\n"})

    assert _run_commands(tmp_path) == 0
    assert "2 件の警告" in capsys.readouterr().out


def test_validate_commands_reports_errors_and_io_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """D4: 空ファイル・読み取り失敗・存在しないコマンド（引数付き含む）/エージェント/ワークフロー参照を全て報告すること。"""
    (tmp_path / "skills").mkdir()
    _write_files(
        tmp_path,
        {
            "commands/existing.md": "Existing command.\n",
            "commands/empty.md": "",
            "commands/broken.md": "Broken command.\n",
            "agents/existing.md": "Agent.\n",
            "commands/bad.md": "Use `/missing` and agents/missing.md.\n"
            "existing -> missing\n"
            "Run `/does-not-exist arg` first.\n",
        },
    )
    _raise_oserror_on_read(monkeypatch, tmp_path / "commands" / "broken.md")

    assert _run_commands(tmp_path) == 1
    stderr = capsys.readouterr().err
    assert "コマンドファイルが空です" in stderr
    assert "ファイルの読み取りに失敗しました" in stderr
    assert "存在しないコマンド /missing" in stderr
    assert "存在しないコマンド /does-not-exist" in stderr
    assert "存在しないエージェント agents/missing.md" in stderr
    assert '存在しないエージェント "missing"' in stderr


def test_validate_commands_rejects_misspelled_frontmatter_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """D5: `argument_hint` のような綴り違いは黙って無視されるので拒否し、正しい綴りと frontmatter の無いファイルは通すこと。"""
    (tmp_path / "agents").mkdir()
    (tmp_path / "skills").mkdir()
    _write_files(
        tmp_path,
        {
            "commands/bad.md": "---\nname: bad\nargument_hint: x\n---\nBody.\n",
            "commands/good.md": "---\nname: good\nargument-hint: x\n---\nBody.\n",
            "commands/plain.md": "Body.\n",
        },
    )

    assert _run_commands(tmp_path) == 1
    stderr = capsys.readouterr().err
    assert "argument_hint は argument-hint の綴り違い" in stderr
    assert "good.md" not in stderr
    assert "plain.md" not in stderr


@pytest.mark.parametrize(
    ("content", "message"),
    [
        pytest.param("---\nname: broken\n  bad: [indent\n---\nBody.\n", "フロントマターを解析できません", id="D6-unparseable"),
        # パーサーは BOM を外して解析するので、BOM 付きでも壊れた frontmatter は拒否する。
        pytest.param("\ufeff---\nname: x\n  bad: [\n---\nBody.\n", "フロントマターを解析できません", id="D6-bom-unparseable"),
        pytest.param("---\nname: x\nBody.\n", "フロントマターを解析できません", id="D6-unterminated"),
        pytest.param("---\n- a\n---\nBody.\n", "マッピングではありません", id="D6-non-mapping"),
    ],
)
def test_validate_commands_rejects_broken_frontmatter(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: str, message: str
) -> None:
    """D6: frontmatter を持つのに解析できない・mapping でないファイルは、綴り違いの検査が効かないので不合格にすること。"""
    (tmp_path / "agents").mkdir()
    (tmp_path / "skills").mkdir()
    _write_files(tmp_path, {"commands/broken.md": content})

    assert _run_commands(tmp_path) == 1
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    "content",
    [
        # 先頭行が --- ちょうどでなければ、パーサーは frontmatter なしと判定する。
        pytest.param("----\nBody.\n", id="D7-four-dashes"),
        pytest.param("---x\nBody.\n", id="D7-dashes-with-suffix"),
        pytest.param("---\n---\nBody.\n", id="D7-empty"),
    ],
)
def test_validate_commands_accepts_files_the_parser_treats_as_without_frontmatter(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: str
) -> None:
    """D7: パーサーが frontmatter なし・空と判定するファイルは不合格にしないこと。"""
    (tmp_path / "agents").mkdir()
    (tmp_path / "skills").mkdir()
    _write_files(tmp_path, {"commands/plain.md": content})

    assert _run_commands(tmp_path) == 0
    assert "plain.md" not in capsys.readouterr().err


# --- CLI エントリポイント -----------------------------------------------------


@pytest.mark.parametrize(
    ("module", "dirs", "noun"),
    [
        pytest.param(validate_skills, ("skills",), "スキルディレクトリ", id="E1-skills"),
        pytest.param(validate_agents, ("agents",), "エージェントファイル", id="E1-agents"),
        pytest.param(validate_commands, ("commands", "agents", "skills"), "コマンドファイル", id="E1-commands"),
    ],
)
def test_main_and_module_entrypoint_succeed(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    module: ModuleType,
    dirs: tuple[str, ...],
    noun: str,
) -> None:
    """E1: main() と `python -m` 実行の両方が正しいツリーで 0 を返すこと。"""
    _write_files(
        tmp_path,
        {
            "skills/alpha/SKILL.md": "---\nname: alpha\ndescription: いつ呼ぶかの説明\n---\n\n# Skill\n",
            "agents/alpha.md": "---\nname: alpha\ndescription: d\nmodel: sonnet\ntools: Read\n---\n",
            "commands/alpha.md": "Use `/alpha`.\n",
        },
    )
    argv = [arg for name in dirs for arg in (f"--{name}-dir", str(tmp_path / name))]

    assert module.main(argv) == 0
    assert f"1 個の{noun}を検証しました" in capsys.readouterr().out

    monkeypatch.setattr(sys, "argv", [module.__name__, *argv])
    assert _exit_code_as_main(module.__name__) == 0
