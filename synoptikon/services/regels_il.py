"""Citeerregels voor Israël (#203): `s 12 ContractsL`; ingevoegde artikelen met een Hebreeuwse letter (`s 14ג ConsumerL`)."""
from __future__ import annotations

from .artikelen import Regels

_NAMEN = {
    "BL-Dignity": "Basic Law: Human Dignity and Liberty", "BL-Occupation": "Basic Law: Freedom of Occupation",
    "BL-Judiciary": "Basic Law: The Judiciary", "BL-Knesset": "Basic Law: The Knesset", "BL-Government": "Basic Law: The Government",
    "ContractsL": "Contracts (General Part) Law 1973", "RemediesL": "Contracts (Remedies for Breach) Law 1970",
    "StdContractsL": "Standard Contracts Law 1982", "SaleL": "Sale Law 1968", "CISG-L": "Sale (International Sale of Goods) Law 1999",
    "AgencyL": "Agency Law 1965", "GuaranteeL": "Guarantee Law 1967", "PledgesL": "Pledges Law 1967",
    "HireL": "Hire and Loan Law 1971", "ContractorL": "Contract for Services Law 1974", "UnjustEnrL": "Unjust Enrichment Law 1979",
    "TortsO": "Civil Wrongs Ordinance [New Version]", "LandL": "Land Law 1969", "SuccessionL": "Succession Law 1965",
    "PrescriptionL": "Prescription Law 1958", "CompaniesL": "Companies Law 1999",
    "InsolvencyL": "Insolvency and Economic Rehabilitation Law 2018", "CompetitionL": "Economic Competition Law 1988",
    "ConsumerL": "Consumer Protection Law 1981", "PrivacyL": "Protection of Privacy Law 1981", "CopyrightL": "Copyright Law 2007",
    "CivProcR": "Civil Procedure Regulations 2018", "ArbitrationL": "Arbitration Law 1968",
    "EvidenceO": "Evidence Ordinance [New Version]", "PenalL": "Penal Law 1977",
}
REGELS: dict[str, Regels] = {"IL": Regels(None, tuple(_NAMEN), stijl="s", nummer=r"\d+[א-ת]*\d*", namen=_NAMEN)}
