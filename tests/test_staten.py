"""Engelse staatsnamen van depositarissen naar de stelselcode."""
import pytest

from synoptikon.importers import bronnen_wereld
from synoptikon.services.staten import ENGELS, code


@pytest.mark.parametrize("naam,verwacht", [
    ("Netherlands (Kingdom of the)", "NL"),
    ("Germany2,3", "DE"),
    ("United Kingdom of Great Britain and Northern Ireland", "GB"),
    ("Cote d'Ivoire", "CI"),
    ("Viet Nam", "VN"),
    ("Türkiye", "TR"),
    ("Atlantis", None),
])
def test_code(naam, verwacht):
    assert code(naam) == verwacht


def test_alle_codes_bestaan_en_minstens_193():
    codes = bronnen_wereld.per_code()
    assert all(c in codes for c in ENGELS.values())
    assert len(set(ENGELS.values())) >= 193
