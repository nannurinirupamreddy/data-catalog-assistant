# Data Catalog Assistant

An MCP server (built with [FastMCP](https://gofastmcp.com)) that answers questions about a data model, its business rules, and how old system fields
map into it. Every answer comes with a citation to the exact field, rule, or mapping row it came from,
so a reviewer can check it in one click. A Claude Code skill tells the model how to use the tools.

> **The data is fictional.** The catalog describes a made-up railcar leasing company ("Northline Rail")
> with three made-up legacy systems. It is written to look like a real migration project: cents stored
> as integers, code values that need mapping, `99999999` used as "no date", the same field name in two
> tables. None of it comes from a real company.

## What's in the catalog

| File | Contents |
|---|---|
| `catalog/tables.yaml` | 10 canonical tables, 54 typed and described fields |
| `catalog/rules.md` | 10 business rules (BR-01 to BR-10) |
| `catalog/legacy_mapping.csv` | 32 legacy-to-canonical field mappings from 3 legacy systems, each with its transform |

## Tools

| Tool | Example question | Example citation |
|---|---|---|
| `find_field` | Which field holds the reporting mark of a railcar? | `catalog/tables.yaml#railcar.car_mark` |
| `describe_table` | Which table stores one row per car on a lease? | `catalog/tables.yaml#lease_line` |
| `explain_rule` | Who pays for repairs on a NET lease? | `catalog/rules.md#BR-04` |
| `map_legacy_field` | Where did MTH_RT from LEASEPRO go? | `catalog/legacy_mapping.csv:18` |
| `ask` | any of the above; routes to the right tool | |

How it answers: exact identifiers first (`repair_order.bill_to`, `BR-7`, `CUST_NO in LSEHDR`), then BM25
over the right kind of entry (fields, tables, rules, or mappings) with a small list of synonyms
("rent" → rate, "returned" → off-lease). If nothing matches, it says so and returns no citation.

## Evaluation

`eval/questions.json` has 40 questions with the expected field, table, rule, or mapping row, split
20 dev / 20 test. I tuned only on dev and left the test questions alone.

Two scores:
- **answer accuracy**: the top result is the right item (a baseline answer that returns the table
  containing the right field gets credit here)
- **citation correctness**: the citation points at that exact item and resolves to a real location in
  the source files

The baseline is plain BM25 over whole chunks (one per table, rule, and mapping row).

| Method | Split | Answer accuracy | Citation correctness |
|---|---|---|---|
| Baseline: BM25 over chunks | dev | 55.0% | 55.0% |
| Baseline: BM25 over chunks | test | 60.0% | 50.0% |
| Tools: routing + exact match | dev | 100.0% | 100.0% |
| Tools: routing + exact match | **test** | **85.0%** | **85.0%** |

The 3 test misses are left in on purpose; they show where the approach is weak:
- "Are disputed invoices counted as overdue?" and "Does rent still accrue while a car is in the shop?"
  are rule questions with no rule words in them, so the router sends them to `find_field`.
- "Which old field became lease_line.on_lease_date?" names a canonical field exactly, and exact field
  matching wins over the legacy route.

Fixing those on the test set would just be fitting the test set; a real fix is a better router (or
letting the model pick the tool, which is what the skill does).

```
python eval/run_eval.py        # scores
python eval/run_eval.py -v     # plus every miss
```

## Run it

```
pip install -r requirements.txt
pytest -q                      # 10 tests
python -m dca.server           # MCP server on stdio
```

In Claude Code, `.mcp.json` registers the server for this folder. To use the skill, copy
`skill/data-catalog` into `.claude/skills/`.

## Tests

10 tests cover loading, citations that resolve to real lines, field-level (not table-level) citations,
a field or legacy name shared by two tables, routing, the "not found" answer, a check that the tools
beat the baseline on test, and an MCP round trip (list tools, call one). To check the tests themselves,
I planted 6 bugs in `dca/catalog.py` one at a time; each one made at least 1 test fail.

CI runs the tests and the eval on Python 3.10, 3.11, and 3.12.

## License

MIT
