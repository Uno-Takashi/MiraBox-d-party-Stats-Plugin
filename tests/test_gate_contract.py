"""The request gate allows exactly what contracts/d-party.md lists (constitution IV)."""

from __future__ import annotations

import re
from pathlib import Path

from dparty_stats.domain import gate, stats

CONTRACT = Path(__file__).resolve().parents[1] / "specs" / "001-d-party-stats" / "contracts" / "d-party.md"


def _allow_list_rows() -> list[tuple[str, str, str]]:
    text = CONTRACT.read_text(encoding="utf-8")
    section = text.split("## The allow-list", 1)[1].split("\n## ", 1)[0]
    rows = []
    for line in section.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 4 and cells[0] == "GET":
            path = re.sub(r"`", "", cells[2])
            query = "none" if cells[3] == "none" else re.sub(r"[`]", "", cells[3])
            rows.append((cells[0], path, query))
    return rows


def test_the_gate_allows_exactly_the_contract():
    assert sorted(_allow_list_rows()) == sorted(gate.allow_list())


def test_every_resource_the_plugin_reads_passes_the_gate():
    checker = gate.Gate(gate.REAL_BASE)
    for resource in stats.all_resources():
        checker.check("GET", gate.REAL_BASE + resource.target)


def test_every_resource_is_in_the_requests_table():
    text = CONTRACT.read_text(encoding="utf-8")
    for resource in stats.all_resources():
        assert f"`GET {resource.path}" in text
