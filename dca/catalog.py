"""Load the metadata catalog and answer questions about it, with a citation for every answer.

Two ways of searching are kept side by side so they can be compared:

* `baseline_search` is plain BM25 over document chunks: one chunk per table, per rule, and per
  mapping row. Citations can only point at a whole table, not at a field.
* `Catalog.ask` routes each question to one of four tools (find a field, describe a table, explain a
  rule, map a legacy field), matches exact identifiers first, and cites the exact field, rule, or row.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from rank_bm25 import BM25Okapi

ROOT = Path(__file__).resolve().parent.parent / "catalog"

# Words people use that the catalog spells differently. Kept small and generic on purpose.
SYNONYMS = {
    "reporting": ["mark"], "initial": ["mark"], "id": ["key"], "number": ["number"],
    "rent": ["rate", "rent"], "price": ["rate"], "cost": ["cost"], "returned": ["off"],
    "delivered": ["on"], "pays": ["bill"], "pay": ["bill"], "billed": ["bill"],
    "retire": ["retirement", "retired", "service", "life"], "old": ["legacy"],
    "test": ["inspection"], "retest": ["inspection", "qualification"], "weight": ["weight"],
    "deposit": ["deposit", "credit"], "dispute": ["disputed"], "shop": ["shop"],
}

STOP = set("a an the of for to in on is are was what which who how does do i we our it its be by with "
           "and or that this when where can should must there any field column table rule".split())


def tokens(text: str) -> list[str]:
    out = []
    for raw in re.findall(r"[A-Za-z0-9]+", text.replace("_", " ").lower()):
        w = raw[:-1] if len(raw) > 3 and raw.endswith("s") and not raw.endswith("ss") else raw
        if w in STOP:
            continue
        out.append(w)
        out.extend(SYNONYMS.get(w, []))
    return out


@dataclass
class Entry:
    id: str            # e.g. field:railcar.car_mark, table:railcar, rule:BR-03, map:CAR_INIT
    kind: str          # field | table | rule | map
    text: str
    citation: str      # file plus anchor, e.g. catalog/tables.yaml#railcar.car_mark
    data: dict = field(default_factory=dict)


@dataclass
class Answer:
    tool: str
    answer: str
    citations: list[str]
    ids: list[str]


class Catalog:
    def __init__(self, root: Path = ROOT):
        self.root = root
        self.entries: list[Entry] = []
        self._load_tables()
        self._load_rules()
        self._load_mappings()
        self.by_id = {e.id: e for e in self.entries}
        self._index = {k: self._bm25([e for e in self.entries if e.kind == k])
                       for k in ("field", "table", "rule", "map")}

    # ---- loading ----------------------------------------------------------------------
    def _load_tables(self):
        data = yaml.safe_load((self.root / "tables.yaml").read_text())
        for t, spec in data.items():
            names = " ".join(spec["fields"])
            self.entries.append(Entry(f"table:{t}", "table", f"{t} {t} {spec['description']} {names}",
                                      f"catalog/tables.yaml#{t}", {"table": t, **spec}))
            for f, fs in spec["fields"].items():
                text = f"{f} {f} {t} {fs['type']} {fs['description']}"
                self.entries.append(Entry(f"field:{t}.{f}", "field", text, f"catalog/tables.yaml#{t}.{f}",
                                          {"table": t, "field": f, **fs}))

    def _load_rules(self):
        text = (self.root / "rules.md").read_text()
        for m in re.finditer(r"^## (BR-\d+) (.+?)\n(.+?)(?=\n## |\Z)", text, re.S | re.M):
            rid, title, body = m.group(1), m.group(2), m.group(3).strip()
            self.entries.append(Entry(f"rule:{rid}", "rule", f"{title} {title} {body}",
                                      f"catalog/rules.md#{rid}", {"id": rid, "title": title, "body": body}))

    def _load_mappings(self):
        with open(self.root / "legacy_mapping.csv", newline="") as fh:
            for line_no, row in enumerate(csv.DictReader(fh), start=2):
                lf = row["legacy_field"]
                text = (f"{lf} {row['legacy_table']} {row['legacy_system']} {row['canonical_table']} "
                        f"{row['canonical_field']} {row['transform']}")
                self.entries.append(Entry(f"map:{row['legacy_table']}.{lf}", "map", text,
                                          f"catalog/legacy_mapping.csv:{line_no}", dict(row)))

    @staticmethod
    def _bm25(entries):
        return entries, BM25Okapi([tokens(e.text) for e in entries])

    def _rank(self, kind: str, query: str, k: int = 3) -> list[Entry]:
        entries, bm25 = self._index[kind]
        scores = bm25.get_scores(tokens(query))
        order = sorted(range(len(entries)), key=lambda i: -scores[i])
        return [entries[i] for i in order[:k] if scores[i] > 0]

    # ---- the four tools ---------------------------------------------------------------
    def find_field(self, query: str) -> Answer:
        hits = self._exact_fields(query) or self._rank("field", query)
        return self._answer("find_field", hits, lambda e: f"{e.data['table']}.{e.data['field']} "
                                                          f"({e.data['type']}): {e.data['description']}")

    def describe_table(self, query: str) -> Answer:
        q = query.lower()
        # "Which table ..." asks us to find a table, so search descriptions instead of matching a name.
        exact = [] if q.startswith("which table") else \
            [e for e in self.entries if e.kind == "table" and re.search(rf"\b{e.data['table']}\b", q)]
        hits = exact[:1] or self._rank("table", query, 1)
        return self._answer("describe_table", hits, lambda e: f"{e.data['table']}: {e.data['description']} "
                                                              f"Fields: {', '.join(e.data['fields'])}.")

    def explain_rule(self, query: str) -> Answer:
        m = re.search(r"\bBR-?(\d+)\b", query, re.I)
        hits = ([self.by_id[f"rule:BR-{int(m.group(1)):02d}"]] if m and f"rule:BR-{int(m.group(1)):02d}" in self.by_id
                else self._rank("rule", query))
        return self._answer("explain_rule", hits, lambda e: f"{e.data['id']} {e.data['title']}: {e.data['body']}")

    def map_legacy_field(self, query: str) -> Answer:
        words = set(re.findall(r"[A-Z][A-Z0-9_]{2,}", query))
        exact = [e for e in self.entries if e.kind == "map" and e.data["legacy_field"] in words]
        if len(exact) > 1:  # the same field name in two legacy tables: prefer the one whose table is named
            named = [e for e in exact if e.data["legacy_table"] in words]
            exact = named or exact
        hits = exact or self._rank("map", query)
        return self._answer("map_legacy_field", hits, lambda e: (
            f"{e.data['legacy_system']}.{e.data['legacy_table']}.{e.data['legacy_field']} -> "
            f"{e.data['canonical_table']}.{e.data['canonical_field']} ({e.data['transform']})"))

    def _exact_fields(self, query: str) -> list[Entry]:
        q = query.lower()
        dotted = [e for e in self.entries if e.kind == "field" and f"{e.data['table']}.{e.data['field']}" in q]
        if dotted:
            return dotted
        named = [e for e in self.entries if e.kind == "field" and "_" in e.data["field"]
                 and re.search(rf"\b{e.data['field']}\b", q)]
        if len(named) > 1:  # e.g. car_id exists in several tables; prefer the table the question names
            in_table = [e for e in named if re.search(rf"\b{e.data['table']}\b", q)]
            named = in_table or [e for e in named if e.data["field"].startswith(e.data["table"])] or named
        return named

    @staticmethod
    def _answer(tool, hits, fmt) -> Answer:
        if not hits:
            return Answer(tool, "I couldn't find this in the catalog.", [], [])
        return Answer(tool, fmt(hits[0]), [h.citation for h in hits[:1]], [h.id for h in hits])

    # ---- routing ----------------------------------------------------------------------
    def route(self, question: str) -> str:
        q = question.lower()
        if re.search(r"\b(legacy|old system|fleetmaster|leasepro|shoptrak|migrat)", q) or \
                re.search(r"\b[A-Z]{2,}_[A-Z]{2,}\b|\b[A-Z]{4,}\b", question):
            return "map_legacy_field"
        if re.search(r"\bbr-?\d+\b|\brule\b|\bpolicy\b|\ballowed\b|\bcan (a|we|i)\b|\bmust\b|\bwho pays\b|"
                     r"\bhow (is|are|do|does)\b.*\b(calculated|billed|prorated|handled)\b|\bwhen (does|do|must|is)\b|"
                     r"\bwhat happens\b|\brequired\b", q):
            return "explain_rule"
        if re.search(r"\b(describe|what is in|what does the .* table|which table|table hold|table store)\b", q):
            return "describe_table"
        return "find_field"

    def ask(self, question: str) -> Answer:
        return getattr(self, self.route(question))(question)

    def resolve(self, citation: str) -> bool:
        """True if a citation points at something that really exists in the source files."""
        return any(e.citation == citation for e in self.entries)


# ---- baseline: one BM25 index over whole document chunks -------------------------------
class Baseline:
    """Plain BM25 over chunks: a whole table, a rule, or a mapping row. No routing, no exact matching."""

    def __init__(self, catalog: Catalog):
        self.chunks = [e for e in catalog.entries if e.kind != "field"]
        self.bm25 = BM25Okapi([tokens(e.text) for e in self.chunks])

    def ask(self, question: str) -> Answer:
        scores = self.bm25.get_scores(tokens(question))
        order = sorted(range(len(self.chunks)), key=lambda i: -scores[i])
        top = [self.chunks[i] for i in order[:3]]
        return Answer("baseline", top[0].text[:200], [top[0].citation], [c.id for c in top])
