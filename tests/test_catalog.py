import asyncio
import json
from pathlib import Path

import pytest

from dca.catalog import Baseline, Catalog

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def cat():
    return Catalog()


def test_loads_every_source(cat):
    kinds = {k: sum(e.kind == k for e in cat.entries) for k in ("table", "field", "rule", "map")}
    assert kinds["table"] == 10 and kinds["rule"] == 10 and kinds["map"] == 32
    assert kinds["field"] > 40


def test_every_citation_points_at_a_real_location(cat):
    yaml_text = (ROOT / "catalog/tables.yaml").read_text()
    rules_text = (ROOT / "catalog/rules.md").read_text()
    csv_lines = (ROOT / "catalog/legacy_mapping.csv").read_text().splitlines()
    for e in cat.entries:
        path, _, anchor = e.citation.partition("#")
        if e.kind in ("table", "field"):
            assert path == "catalog/tables.yaml"
            for part in anchor.split("."):
                assert f"{part}:" in yaml_text
        elif e.kind == "rule":
            assert f"## {anchor} " in rules_text
        else:
            path, line = e.citation.rsplit(":", 1)
            assert e.data["legacy_field"] in csv_lines[int(line) - 1]


def test_field_answer_cites_the_field_not_the_table(cat):
    a = cat.find_field("Which field holds the reporting mark of a railcar?")
    assert a.citations == ["catalog/tables.yaml#railcar.car_mark"]


def test_shared_field_name_prefers_named_table(cat):
    a = cat.find_field("what is car_id in the inspection table")
    assert a.ids[0] == "field:inspection.car_id"


def test_rule_by_id_and_by_question(cat):
    assert cat.explain_rule("BR-7").ids[0] == "rule:BR-07"
    assert cat.ask("Who pays for repairs on a NET lease?").ids[0] == "rule:BR-04"


def test_legacy_mapping_shows_transform(cat):
    a = cat.ask("What does the legacy field MTH_RT map to?")
    assert a.tool == "map_legacy_field"
    assert "lease.monthly_rate_usd" in a.answer and "100" in a.answer


def test_same_legacy_name_in_two_tables_uses_the_named_table(cat):
    assert cat.map_legacy_field("CUST_NO in LSEHDR").ids[0] == "map:LSEHDR.CUST_NO"
    assert cat.map_legacy_field("CUST_NO in CUSTMSTR").ids[0] == "map:CUSTMSTR.CUST_NO"


def test_unknown_question_says_so(cat):
    a = cat.find_field("zzzz qqqq")
    assert a.citations == [] and "couldn't find" in a.answer


def test_tools_beat_baseline_on_test_split(cat):
    from eval.run_eval import score
    qs = [q for q in json.loads((ROOT / "eval/questions.json").read_text()) if q["split"] == "test"]
    _, base_cit, _ = score(Baseline(cat), cat, qs)
    _, tool_cit, _ = score(cat, cat, qs)
    assert tool_cit >= 0.8 and tool_cit > base_cit + 0.2


def test_mcp_server_lists_and_calls_tools():
    from fastmcp import Client

    from dca import server

    async def go():
        async with Client(server.mcp) as client:
            names = {t.name for t in await client.list_tools()}
            assert {"find_field", "describe_table", "explain_rule", "map_legacy_field", "ask"} <= names
            result = await client.call_tool("explain_rule", {"question": "BR-05"})
            assert result.data["citations"] == ["catalog/rules.md#BR-05"]

    asyncio.run(go())
