"""Registerregels voor Israël (#203). Bron: Hebreeuwse Wikisource (tweede bron), zie `wikisource_he.py`.

De id is de paginatitel. Geen burgerlijk wetboek: het privaatrecht staat in losse wetten. Voor het Weens koopverdrag is er
`חוק המכר (מכר טובין בין-לאומי)`, voor het IPR geen algemene wet.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [Wet("IL", afk, "wikisource_he", titel, titel, systematiek=True) for afk, titel in (
    ("BL-Dignity", "חוק-יסוד: כבוד האדם וחירותו"),
    ("BL-Occupation", "חוק-יסוד: חופש העיסוק"),
    ("BL-Judiciary", "חוק-יסוד: השפיטה"),
    ("BL-Knesset", "חוק-יסוד: הכנסת"),
    ("BL-Government", "חוק-יסוד: הממשלה"),
    ("ContractsL", "חוק החוזים (חלק כללי)"),
    ("RemediesL", "חוק החוזים (תרופות בשל הפרת חוזה)"),
    ("StdContractsL", "חוק החוזים האחידים"),
    ("SaleL", "חוק המכר"),
    ("CISG-L", "חוק המכר (מכר טובין בין-לאומי)"),
    ("AgencyL", "חוק השליחות"),
    ("GuaranteeL", "חוק הערבות"),
    ("PledgesL", "חוק המשכון"),
    ("HireL", "חוק השכירות והשאילה"),
    ("ContractorL", "חוק חוזה קבלנות"),
    ("UnjustEnrL", "חוק עשיית עושר ולא במשפט"),
    ("TortsO", "פקודת הנזיקין"),
    ("LandL", "חוק המקרקעין"),
    ("SuccessionL", "חוק הירושה"),
    ("PrescriptionL", "חוק ההתיישנות"),
    ("CompaniesL", "חוק החברות"),
    ("InsolvencyL", "חוק חדלות פירעון ושיקום כלכלי"),
    ("CompetitionL", "חוק התחרות הכלכלית"),
    ("ConsumerL", "חוק הגנת הצרכן"),
    ("PrivacyL", "חוק הגנת הפרטיות"),
    ("CopyrightL", "חוק זכות יוצרים"),
    ("CivProcR", "תקנות סדר הדין האזרחי"),
    ("ArbitrationL", "חוק הבוררות"),
    ("EvidenceO", "פקודת הראיות"),
    ("PenalL", "חוק העונשין"),
)]
