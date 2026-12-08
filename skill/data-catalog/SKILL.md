---
name: data-catalog
description: Answer questions about the canonical data model, business rules, and legacy field mappings using the data-catalog MCP tools, citing the exact field, rule, or mapping row for every claim.
---

# Data catalog questions

Use this when someone asks where a piece of data lives, what a table or field means, what a business
rule says, or what an old system's field became in the new model.

## Steps

1. Pick the tool that fits the question. Use `ask` if unsure; it routes for you.
   - `find_field`: "where is X stored?", "what does table.field mean?"
   - `describe_table`: "describe the lease table", "which table holds one row per car on a lease?"
   - `explain_rule`: a rule ID (BR-05) or a policy question ("who pays for repairs on a net lease?")
   - `map_legacy_field`: an old field name (MTH_RT, CAR_STS) or "which legacy field became X?"
2. Answer only from what the tool returns. Put each citation after the sentence it supports, in the
   form the tool gives it, for example `catalog/tables.yaml#lease.monthly_rate_usd` or
   `catalog/legacy_mapping.csv:18`.
3. If a question needs more than one fact (a field and the rule that governs it), call a tool for each
   and cite both.
4. If the tool says it couldn't find the answer, say that plainly. Do not guess a field name or a rule.
5. When a legacy mapping has a transform (divide by 100, code mapping, null sentinel), always state it:
   that is where migration bugs come from.
