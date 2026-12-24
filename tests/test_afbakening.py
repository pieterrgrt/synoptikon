"""De titelregels van `importers/afbakening.py`: per regel een titel die eruit valt en een die erin blijft."""
import pytest

from synoptikon.importers import afbakening

# (stelsel, titel die eruit valt, jaar, reden, titel die erin blijft, jaar)
REGELS = [
    ("IT", "Conversione in legge del decreto-legge 1° marzo 1980, n. 40", 1980, "conversie van decreto-legge",
     "Disciplina della conversione dei titoli di credito", 1980),
    ("IT", "Ratifica ed esecuzione dell'Accordo di Parigi", 2016, "goedkeuring verdrag",
     "Riforma del sistema italiano di diritto internazionale privato", 1995),
    ("IT", "Stato di previsione della spesa del Ministero del tesoro", 1988, "begroting en rekening",
     "Nuove norme in materia di procedimento amministrativo", 1990),
    ("IT", "Contributo al comune di Roma per le celebrazioni", 1960, "uitgave, lening of steun",
     "Disciplina delle locazioni di immobili urbani", 1978),
    ("IT", "Erezione in comune della frazione di Torviscosa", 1950, "gebied, gemeente, persoon",
     "Disciplina del condominio negli edifici", 2012),
    ("IT", "Modifica all'articolo 1279 del codice della navigazione", 1988, "wijzigingswet",
     "Codice dell'amministrazione digitale", 2005),
    ("IT", "Trattamento economico dei sottufficiali", 1967, "organisatie en personeel overheid",
     "Norme sulla tutela della libertà e dignità dei lavoratori", 1970),
    ("IT", "Concessioni ferroviarie", 1912, "van vóór de jaargrens, geen kernonderwerp",
     "Sulla cittadinanza italiana", 1912),
    ("CL", "Concede, por gracia, nacionalidad a don Juan", 1990, "persoon (por gracia, nationaliteit, tijd)",
     "Establece normas sobre protección de los derechos de los consumidores", 1997),
    ("CL", "Ley de Presupuestos para el sector público", 2026, "begroting en uitgave", "Fija el texto refundido del Código Civil", 2000),
    ("CL", "Modifica la ley Nº 19.496", 2004, "wijzigingswet", "Sobre arrendamiento de predios urbanos", 1982),
    ("BR", "Abre ao Ministério da Fazenda o crédito especial", 2000, "krediet en begroting",
     "Institui o Código Civil.", 2002),
    ("BR", "Concede pensão especial à viúva", 1949, "persoon of instelling",
     "Lei Geral de Proteção de Dados Pessoais (LGPD).", 2018),
    ("BR", "Institui o Dia Nacional da Matemática", 2013, "herdenking, naam of titel",
     "Institui a arbitragem.", 1996),
    ("BR", "Altera a Lei nº 8.069, de 1990", 2016, "wijzigingswet",
     "Dispõe sobre as sociedades por ações.", 1976),
    ("BR", "Autoriza o Poder Executivo a doar um terreno", 1936, "overheidsvermogen, gebied, project",
     "Aprova a Consolidação das Leis do Trabalho.", 1943),
    ("BR", "Fixa os vencimentos dos servidores", 1964, "organisatie en personeel overheid",
     "Dispõe sobre as locações dos imóveis urbanos.", 1991),
    ("BR", "Dispõe sobre o Município de Santos", 2025, "gebied of tijdelijk",
     "Regula o mandado de segurança.", 2009),
    ("BR", "Dispõe sobre o comércio de ovos", 1940, "van vóór de jaargrens, geen kernonderwerp",
     "Dispõe sobre a falência.", 1945),
]


@pytest.mark.parametrize("stelsel,uit,jaar_uit,reden,in_,jaar_in", REGELS)
def test_regel_in_en_uit(stelsel, uit, jaar_uit, reden, in_, jaar_in):
    assert afbakening.buiten(stelsel, uit, jaar_uit) == reden
    assert afbakening.buiten(stelsel, in_, jaar_in) is None


def test_stelsel_zonder_regels_wordt_niet_gefilterd():
    assert afbakening.buiten("NL", "Wijzigingswet", 1900) is None


def test_afbaken_telt_redenen_en_voegt_toe():
    s = afbakening.afbaken("IT", {
        "a": ("Modifica della legge 1", 1990),
        "b": ("Disciplina del contratto", 1990),
        "urn:nir:stato:legge:1981-11-24;689": ("Modifiche al sistema penale", 1981),
    })
    assert "b" in s.binnen and "urn:nir:stato:legge:1981-11-24;689" in s.binnen and "a" not in s.binnen
    assert "urn:nir:stato:regio.decreto:1933-12-14;1669" in s.binnen
    assert s.redenen == {"wijzigingswet": 1} and s.aantal_buiten == 1
    assert afbakening.getal(29042) == "29.042"


@pytest.mark.parametrize("titel", ["Sulla libertà e dignità dei lavoratori", "Sulla liberta' e dignita' dei lavoratori"])
def test_kern_met_accent_of_apostrof(titel):
    assert afbakening.buiten("IT", titel, 1900) is None


@pytest.mark.parametrize("titel", ["Dà esecuzione all'Accordo di Parigi", "Da' piena esecuzione all'Accordo di Parigi"])
def test_uitvoering_verdrag_met_accent_of_apostrof(titel):
    assert afbakening.buiten("IT", titel, 1950) == "goedkeuring verdrag"
