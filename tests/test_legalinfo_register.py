import json

from synoptikon.importers import legalinfo_register as lr


def _antwoord(*rijen, totaal=3):
    blok = "".join(
        f'<div class="shine-huuli-content"><a href="detail?lawId={i}" class="act-name">{t}</a>'
        f'<span data-block="enforcementdate"><span>{d}</span></span></div>' for i, t, d in rijen)
    return json.dumps({"Html": blok + f"<p>Нийт {totaal}</p>"}).encode()


def test_lees_geeft_id_titel_datum_en_totaal():
    uit, totaal = lr.lees(_antwoord(("12", "Иргэний хууль", "2002-01-01"), ("13", "Татварын  хууль", "2020-05-01"), totaal=969))
    assert totaal == 969
    assert uit == [("12", "Иргэний хууль", "2002-01-01"), ("13", "Татварын хууль", "2020-05-01")]


def test_wijzigings_en_invoeringswetten_vallen_buiten_de_lijst():
    rijen = [("1", "Татварын хууль", None), ("2", "Татварын хуульд нэмэлт, өөрчлөлт оруулах тухай", None),
             ("3", "Хуулийг дагаж мөрдөх журмын тухай", None), ("4", "Х хуулийг хүчингүй болсонд тооцох тухай", None)]
    assert lr.geldende_wetten(rijen) == {"1": "Татварын хууль"}
