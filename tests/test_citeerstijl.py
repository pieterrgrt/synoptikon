"""Een wet die in artikelen telt, wordt als "Art." geciteerd, ook zonder afkorting en buiten DE (#378)."""
import pytest

from synoptikon.db import session
from synoptikon.importers import Artikel, Geparseerd, store
from synoptikon.services import artikelen, claude, correspondentie, opzoeken, wetboek
from synoptikon.services.artikelen import Ref, citeer


def _wet(stelsel: str, stijl: str | None, nummer: str) -> Geparseerd:
    return Geparseerd(wet_id=f"test/{stelsel}/378", titel=f"Testconventie {stelsel}", versie="2026-12-23", bron_url=None,
                      artikelen=[Artikel(nummer=nummer, tekst="Zinsnede zeldzaamwoord."),
                                 Artikel(nummer=str(int(nummer) + 1), tekst="Volgende.")], stijl=stijl)


@pytest.mark.parametrize("stelsel", ["AT", "NO"])
def test_wet_zonder_afkorting_met_artikelstijl(client, stelsel):
    with session() as s:
        w = store.sla_op(s, stelsel, _wet(stelsel, "Art", "9001"), kern=False)
        assert wetboek.ref(w, "9001").citeer == "Art. 9001"
        wid = w.id
    try:
        for url in (f"/stelsels/{stelsel}/wet/{wid}?deel=", f"/artikelen/{stelsel}/9001"):
            pagina = client.get(url).text
            assert "Art. 9001" in pagina and "§ 9001" not in pagina, url
        assert 'data-citaat="Art. 9001"' in client.get(f"/artikelen/{stelsel}/9001").text
    finally:
        with session() as s:
            s.delete(s.get(store.Wettekst, wid))


def test_paragraaf_blijft_paragraaf_en_de_en_cz_gelijk():
    assert Ref("AT", "5").citeer == "§ 5 ABGB"
    assert Ref("DE", "5").citeer == "§ 5 BGB"
    assert citeer("DE", "5", "EGBGB") == "Art. 5 EGBGB"
    assert citeer("CZ", "5", "Ústava", stijl_wet="Art") == "čl. 5 Ústava"
    # De citeerstijl hoort niet bij de identiteit van een verwijzing.
    assert Ref("AT", "5", stijl="Art", los=True) == Ref("AT", "5")


def test_opzoeken_en_artikel_lezen_nemen_de_stijl_van_de_wet():
    with session() as s:
        wid = store.sla_op(s, "AT", _wet("AT", "Art", "9101"), kern=False).id
    try:
        with session() as s:
            assert [g.titel for g in opzoeken.artikelen(s, "art. 9101", "AT")] == ["Art. 9101"]
            assert claude._artikel_lezen(s, "art. 9101", "AT")["artikelen"][0]["citeer"] == "Art. 9101"
    finally:
        with session() as s:
            s.delete(s.get(store.Wettekst, wid))


def test_zonder_wet_gaat_de_kernwet_voor_een_latere_bulkwet():
    """"art. 9201" in Polen blijft het wetboek (met "KC"), ook als een bulkwet met dat nummer later is opgehaald."""
    with session() as s:
        kern = store.sla_op(s, "PL", _wet("PL", "Art", "9201")).id
        bulk = _wet("PL", "Art", "9201")
        bulk.wet_id = "test/PL/bulk"
        bulkid = store.sla_op(s, "PL", bulk, kern=False).id
    try:
        with session() as s:
            wa = correspondentie.wettekst_artikel(s, Ref("PL", "9201"))
            assert wa.wettekst_id == kern
            assert wetboek.met_stijl(Ref("PL", "9201"), wa).citeer.endswith("KC")
    finally:
        with session() as s:
            for i in (kern, bulkid):
                s.delete(s.get(store.Wettekst, i))


def test_wet_met_afkorting_buiten_de():
    with session() as s:
        wid = store.sla_op(s, "AT", _wet("AT", "Art", "9301"), "TestG", kern=False).id
    try:
        artikelen.laad_wetnamen()
        assert Ref("AT", "9301", "TestG").citeer == "Art. 9301 TestG"
    finally:
        artikelen._ART_WETTEN.discard(("AT", "TestG"))
        with session() as s:
            s.delete(s.get(store.Wettekst, wid))
