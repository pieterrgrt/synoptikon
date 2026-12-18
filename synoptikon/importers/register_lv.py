"""Register van de Letse kernwetten (likumi.lv, regio "europa").

Eén regel per wet: stelsel, citeerafkorting (`None` = de hoofdcodificatie Civillikums), importer, de id zoals
likumi.lv die in `/ta/id/{id}` gebruikt (nummer-slug), en de titel. De ids zijn nagekeken op 18-12-2026.

De Civillikums (1937, hersteld 1992) staat op likumi.lv in vijf zelfstandige publicaties (Ievads en de vier
delen); de samengevoegde publicatie `/ta/id/225418` heeft geen artikelnummers en is daarom niet bruikbaar.
Het internationaal privaatrecht staat in de Ievads (art. 8–27). De voorwaarden en robots.txt zijn nagelezen op
18-12-2026; likumi.lv vraagt om `Crawl-delay: 1`.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("LV", None, "likumi", "90224-civillikums-ievads", "Civillikums · Ievads"),
    Wet("LV", None, "likumi", "90223-civillikums-pirma-dala-gimenes-tiesibas", "Civillikums · Pirmā daļa. Ģimenes tiesības"),
    Wet("LV", None, "likumi", "90222-civillikums-otra-dala-mantojuma-tiesibas", "Civillikums · Otrā daļa. Mantojuma tiesības"),
    Wet("LV", None, "likumi", "90221-civillikums-tresa-dala-lietu-tiesibas", "Civillikums · Trešā daļa. Lietu tiesības"),
    Wet("LV", None, "likumi", "90220-civillikums-ceturta-dala-saistibu-tiesibas", "Civillikums · Ceturtā daļa. Saistību tiesības"),
    Wet("LV", "Satversme", "likumi", "57980-latvijas-republikas-satversme", "Latvijas Republikas Satversme"),
    Wet("LV", "KL", "likumi", "5490-komerclikums", "Komerclikums"),
    Wet("LV", "PTAL", "likumi", "23309-pateretaju-tiesibu-aizsardzibas-likums", "Patērētāju tiesību aizsardzības likums"),
    Wet("LV", "CPL", "likumi", "50500-civilprocesa-likums", "Civilprocesa likums"),
]
