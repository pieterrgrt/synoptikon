"""Guinee en Mali (#314): wetboeken uit pdf, zonder netwerk (de fixture is de tekstlaag per pagina)."""
import json
from pathlib import Path

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, jo_fr, register
from synoptikon.models import Stelsel
from synoptikon.services.artikelen import herken

PAGINAS = json.loads((Path(__file__).parent / "fixtures" / "jo_fr_kort.json").read_text())


def _parse(naam, wet_id):
    return jo_fr.parse(b"", wet_id, paginas=PAGINAS[naam])


def test_art_in_hoofdletters_en_kop_over_twee_regels():
    g = _parse("ml_obligations", "ml-obligations")
    assert [a.nummer for a in g.artikelen][:5] == ["1", "2", "3", "4", "5"]
    assert g.artikelen[0].tekst.startswith("Sauf dispositions particulières")
    assert g.artikelen[0].pad.startswith("Titre premier Dispositions générales")


def test_franse_nummering():
    g = _parse("ml_penal", "ml-penal")
    assert [a.nummer for a in g.artikelen] == ["111-1", "111-2", "111-3", "111-4", "111-5"]
    assert g.artikelen[0].pad.startswith("LIVRE I")


def test_eerste_artikel_paginakop_verwijzing_en_ondertekening():
    regels = ["ARTICLE PREMIER : Un.", "Page 5ART. 2 Deux, voir", "Article 1 de la loi.", "JO Spécial Août 2019 JOURNAL OFFICIEL 05",
              "Art.3.- Trois.", "A Bamako, le 30 décembre 2011", "Le Président de la République"]
    g = jo_fr.parse(b"", "ml-famille", paginas=[regels])
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [("1", "Un."), ("2", "Deux, voir Article 1 de la loi."), ("3", "Trois.")]


def test_twee_kolommen_links_eerst(monkeypatch):
    class Pagina:
        class mediabox:
            width = 600

        def extract_text(self, visitor_text):
            for x, y, tekst in ((320, 700, "Article 2: Deux."), (40, 650, "de gauche."), (40, 700, "Article 1: Un")):
                visitor_text(tekst, [1, 0, 0, 1, 0, 0], [1, 0, 0, 1, x, y], None, 10)

    monkeypatch.setattr(jo_fr, "PdfReader", lambda bestand: type("R", (), {"pages": [Pagina()]})())
    assert jo_fr._kolommen(b"") == [["Article 1: Un", "de gauche.", "Article 2: Deux."]]


def test_register_inventaris_en_verwijzing():
    per = bronnen_wereld.per_code()
    with database.session() as s:
        for code in ("GN", "ML"):
            assert s.get(Stelsel, code) is not None
            assert bronnen_wereld.status(per[code]) == "importer"
    assert all(w.id in jo_fr.BRONNEN for w in register.WETTEN if w.importer == "jo_fr")
    assert len([w for w in register.WETTEN if w.importer == "jo_fr"]) == len(jo_fr.BRONNEN) == 12
    assert ("ML", "111-1", "CP") in [(r.stelsel, r.nummer, r.wet) for r in herken("art. 111-1 CP")]


def test_keuze_uit_het_franse_code_civil_springt_in_de_nummering():
    g = _parse("km_civil", "km-civil")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3", "4", "5", "6", "7", "8", "11", "14", "15", "16", "102", "103"]


def test_congo_article_premier():
    g = _parse("cg_constitution", "cg-constitution")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]


def test_paginakoppen_van_de_staatsbladen():
    regels = ["Article 1: Un.", "4 Journal officiel de la République du Congo Edition spéciale N° 8-2015", "Suite.",
              "5 JOURNAL OFFICIEL DE LA REPUBLIQUE ALGERIENNE N° 82", "Fin.", "Imprimé dans les ateliers", "B.P.: 2087"]
    g = jo_fr.parse(b"", "cg-constitution", paginas=[regels])
    assert g.artikelen[0].tekst == "Un. Suite. Fin."


def test_register_congo_comoren_algerije_en_benin():
    per = bronnen_wereld.per_code()
    with database.session() as s:
        for code in ("CG", "KM", "DZ"):
            assert s.get(Stelsel, code) is not None
            assert bronnen_wereld.status(per[code]) == "importer"
    assert bronnen_wereld.status(per["BJ"]) == "geen_bron" and "23-12-2026" in per["BJ"].reden


def test_tikfouten_in_de_nummering_van_de_bron():
    regels = ["Article 1: Un.", "Article : 2 Deux.", "Articule 3 : Trois.", "Article 4: Quatre.", "Article 4: Cinq.",
              "Article 6: Six.", "Article 6: Zes bis.", "Article 8 : Huit.", "Article 9 : Neuf.", "Article 1 0 : Dix."]
    g = jo_fr.parse(b"", "ml-famille", paginas=[regels])
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"]
    assert g.artikelen[4].tekst == "Cinq."


def test_meervoud_subkoppen_paginakop_en_titel_over_twee_regels():
    regels = ["CHAPITRE II DE L'ABSENT ET DU", "NON PRESENT", "Article 111-1 : Nul.", "Article 112-1 : Un.",
              "2113 Décembre 2024   JOURNAL OFFICIEL DE LA REPUBLIQUE DU MALI", "Suite.",
              "SOUS-SECTION I : DE LA RECLUSION", "Articles 113-1 : Deux.", "Articles 5 et 6 sont abrogés."]
    g = jo_fr.parse(b"", "ml-penal", paginas=[regels])
    assert [(a.nummer, a.tekst) for a in g.artikelen][1:] == [("112-1", "Un. Suite."), ("113-1", "Deux. Articles 5 et 6 sont abrogés.")]
    assert g.artikelen[0].pad == "CHAPITRE II DE L'ABSENT ET DU NON PRESENT"
    assert g.artikelen[2].pad.endswith("› SOUS-SECTION I DE LA RECLUSION")


def test_inhoudsopgave_voor_de_promulgatie_levert_geen_pad():
    regels = ["LIVRE V DE L'ARBITRAGE", "a adopté la loi dont la teneur suit :", "Article 1: Un."]
    assert jo_fr.parse(b"", "gn-civil", paginas=[regels]).artikelen[0].pad is None


def test_paragraaf_is_een_eigen_niveau():
    regels = ["SECTION I : DES PEINES", "Article 1: Un.", "PARAGRAPHE I : DES JOURS-AMENDE", "Article 2: Deux.",
              "Sous-paragraphe 1 : Du montant", "Article 3: Trois."]
    g = jo_fr.parse(b"", "gn-penal", paginas=[regels])
    assert g.artikelen[0].tekst == "Un."
    assert g.artikelen[1].pad == "SECTION I DES PEINES › PARAGRAPHE I DES JOURS-AMENDE"
    assert g.artikelen[2].pad.endswith("› Sous-paragraphe 1 Du montant") and g.artikelen[1].tekst == "Deux."


def test_een_regel_die_met_president_begint_kapt_het_artikel_niet_af():
    regels = ["Article 1: La loi est promulguée par le", "Président de la République,", "selon la Constitution.",
              "Le Président de la République veille.", "Le Président du Tribunal statue.", "Article 2: Fin.",
              "Le Président de la République,", "Untel."]
    g = jo_fr.parse(b"", "ml-penal", paginas=[regels])
    assert [a.tekst for a in g.artikelen] == [
        "La loi est promulguée par le Président de la République, selon la Constitution. "
        "Le Président de la République veille. Le Président du Tribunal statue.", "Fin."]


def test_voetregels_van_congo_en_de_comoren():
    regels = ["Article 1: Un", "Journal officiel de la République du CongoDe novembre 2015  3",
              "Code civil 1/138", "publié au", "Journal officiel de la République du Congo."]
    g = jo_fr.parse(b"", "cg-constitution", paginas=[regels])
    assert g.artikelen[0].tekst == "Un publié au Journal officiel de la République du Congo."


def test_paragraafteken_en_tikfouten_in_de_comorese_strafvordering():
    regels = ["CHAPITRE : V DE L'OUVERTURE", "Article 1: Un.", "§ 1er : Du Président", "ARTTICLE 2 Deux.", "ARTILE 3 : Trois."]
    g = jo_fr.parse(b"", "km-procedure-penale", paginas=[regels])
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [("1", "Un."), ("2", "Deux."), ("3", "Trois.")]
    assert g.artikelen[1].pad == "CHAPITRE V DE L'OUVERTURE › § 1 Du Président"


def test_arabische_glyfnamen_worden_een_melding():
    regels = ["Art. 1. — Il jure :", "/لعلاللهاب مسقu064f.damma/", "u064a.initial.yeh", "Art. 2. — Deux."]
    g = jo_fr.parse(b"", "dz-constitution", paginas=[regels])
    assert g.artikelen[0].tekst == "Il jure : [Arabische tekst niet overgenomen; zie de bron]"


def test_afgebroken_verwijzing_naar_een_boek_is_geen_kop():
    regels = ["Article 1: Par dérogation au Titre II du", "Livre 1 du présent Code :", "a) un.", "§2 : Des peines", "Article 2: Deux."]
    g = jo_fr.parse(b"", "ml-penal", paginas=[regels])
    assert "Livre 1 du présent Code" in g.artikelen[0].tekst and "a) un." in g.artikelen[0].tekst
    assert "§2" not in g.artikelen[0].tekst and g.artikelen[1].pad.endswith("§ 2 Des peines")


def test_algerije_tussenkop_en_vertaling_van_de_eed():
    regels = ["Art. 1. — Il jure :", "LE HAUT CONSEIL DE SECURITE", "Art. 2. — Deux.", "Fait à Alger.",
              "Traduction des termes du serment prévu à l'article 1 de la Constitution :", "« Je jure. »",
              "Imprimerie Officielle", "BP 376"]
    g = jo_fr.parse(b"", "dz-constitution", paginas=[regels])
    assert g.artikelen[0].tekst.startswith("Il jure :") and g.artikelen[0].tekst.endswith("« Je jure. »")
    assert "CONSEIL" not in g.artikelen[0].tekst and g.artikelen[1].tekst == "Deux."


def test_koppelteken_aan_het_eind_van_een_regel():
    """Een bron die niet afbreekt, houdt zijn streepjes; een bron die dat wel doet, alleen waar het woord het zegt (#380)."""
    heel = ["ARTICLE 1", "Le procès-verbal est signé ; un procès-", "verbal vaut preuve pendant vingt-", "quatre heures, sauf non-", "lieu."]
    assert jo_fr.artikelen(heel)[0].tekst == "Le procès-verbal est signé ; un procès-verbal vaut preuve pendant vingt-quatre heures, sauf non-lieu."
    afgebroken = ["ARTICLE 1", "La prescription et la propriété. La prescrip-", "tion, le débi-", "teur et la pro-", "priété ; celui-ci et celui-", "ci."]
    assert jo_fr.artikelen(afgebroken)[0].tekst == "La prescription et la propriété. La prescription, le débiteur et la propriété ; celui-ci et celui-ci."


def test_tussenkoppen_horen_niet_bij_het_artikel():
    km = jo_fr.artikelen(["Article 1", "Le président de la cour d’assises.", "Sous-section2 :", "DE LA DETENTION PROVISOIRE", "ARTICLE 2", "En matière."])
    assert km[0].tekst == "Le président de la cour d’assises."
    assert km[1].pad == "Sous-section 2 DE LA DETENTION PROVISOIRE"
    regels = ["Art. 1. — Le droit de grâce par le Président.", "De la Haute Cour de l'Etat", "Art. 2. — La Haute Cour connaît des actes",
              "Du Président de la République.", "Art. 3. — Fin."]
    dz = jo_fr.artikelen(regels, kapitaalkop=True)
    assert [a.tekst for a in dz] == ["Le droit de grâce par le Président.", "La Haute Cour connaît des actes Du Président de la République.", "Fin."]


def test_los_streepje_aan_het_eind_plakt_niet():
    regels = ["ARTICLE 1", "Le prêt de consommation ou simplement -", "prêt, constaté par procès-verbal."]
    assert jo_fr.artikelen(regels)[0].tekst == "Le prêt de consommation ou simplement prêt, constaté par procès-verbal."
