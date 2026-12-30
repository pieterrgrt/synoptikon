"""De tekens per stelsel op /dekking (services/dekking.py) komen uit een index, niet uit de tabel zelf (#510)."""
from sqlalchemy import text

from synoptikon import db as database


def test_tekens_per_stelsel_via_dekkende_index():
    with database.session() as s:
        plan = " ".join(r[3] for r in s.execute(text(
            "EXPLAIN QUERY PLAN SELECT stelsel_code, SUM(grootte) FROM wettekst GROUP BY stelsel_code")))
    assert "COVERING INDEX ix_wettekst_grootte" in plan
