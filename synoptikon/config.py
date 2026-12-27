"""Configuratie uit omgevingsvariabelen.

Alles wat per installatie verschilt (paden, geheimen, API-sleutels) komt
hier vandaan; de rest van de code importeert alleen `settings`.
"""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

# Bewaartermijn van opzoekingen op /opzoeken (dagen; art. 5 lid 1 sub e AVG). Oudere verdwijnen in de nachtelijke
# ronde (services/opzoeken.verlopen_wissen); de privacyverklaring noemt dezelfde termijn.
OPZOEKING_BEWAARDAGEN = 90


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return value


@dataclass
class Settings:
    # Pad naar de map met de SQLite-database en de lokaal opgeslagen wetteksten.
    data_dir: Path = field(default_factory=lambda: Path(_env("SYNOPTIKON_DATA_DIR", "./data")).resolve())

    # Authenticatie. AUTH_MODE=password (standaard) toont een inlogformulier
    # en zet een ondertekende sessiecookie; AUTH_MODE=none laat alles door en
    # is bedoeld voor achter nginx basic auth. Het wachtwoord staat als
    # scrypt-hash in SYNOPTIKON_PASSWORD_HASH (zie `synoptikon hash-password`).
    auth_mode: str = field(default_factory=lambda: _env("SYNOPTIKON_AUTH_MODE", "password"))
    password_hash: str | None = field(default_factory=lambda: _env("SYNOPTIKON_PASSWORD_HASH"))
    secret_key: str = field(default_factory=lambda: _env("SYNOPTIKON_SECRET_KEY") or secrets.token_hex(32))
    session_days: int = field(default_factory=lambda: int(_env("SYNOPTIKON_SESSION_DAYS", "30")))
    cookie_secure: bool = field(default_factory=lambda: _env("SYNOPTIKON_COOKIE_SECURE", "1") == "1")

    # Légifrance (PISTE). Zonder client-ID/secret slaat de importer netjes over.
    legifrance_client_id: str | None = field(default_factory=lambda: _env("LEGIFRANCE_CLIENT_ID"))
    legifrance_client_secret: str | None = field(default_factory=lambda: _env("LEGIFRANCE_CLIENT_SECRET"))
    legifrance_sandbox: bool = field(default_factory=lambda: _env("LEGIFRANCE_SANDBOX", "0") == "1")

    # Aanmelden (/aanmelden): wie deze code heeft, maakt zelf een account (rol lezer: lezen, leerlijsten, delen,
    # reageren). Leeg = aanmelden staat uit.
    aanmeldcode: str | None = field(default_factory=lambda: _env("SYNOPTIKON_AANMELDCODE"))

    # Demo (/demo): wie geen account heeft, kijkt rond als het profiel `demo` (rol lezer, alleen lezen, geen Claude).
    # SYNOPTIKON_DEMO=0 zet het uit.
    demo: bool = field(default_factory=lambda: _env("SYNOPTIKON_DEMO", "1") != "0")
    # Een vraag met een openbare link, zonder account te openen (services/vergelijking_delen.py). Standaard uit.
    delen_vergelijking: bool = field(default_factory=lambda: _env("SYNOPTIKON_DELEN_VERGELIJKING", "0") == "1")

    # Wordt Synoptikon commercieel gebruikt? Dan slaan importers die ernaar vragen (nu ZA) bronnen over die alleen
    # niet-commercieel hergebruik toestaan (services/gegevensbronnen.py, `mag_importeren`). Zet SYNOPTIKON_COMMERCIEEL=1 vóór zo'n stap.
    commercieel: bool = field(default_factory=lambda: _env("SYNOPTIKON_COMMERCIEEL", "0") == "1")

    # Koppeling met Wunderkammer (routes/wunderkammer.py): Bearer-token, minstens 24 tekens; leeg = uit.
    wk_token: str | None = field(default_factory=lambda: _env("SYNOPTIKON_WK_TOKEN"))
    wk_url: str = field(default_factory=lambda: _env("SYNOPTIKON_WK_URL", "https://kammer.regoort.me").rstrip("/"))
    # Na een wijziging in de kaarten Wunderkammer meteen laten ophalen (services/wk.py), in plaats van op de cron te
    # wachten. Standaard aan als het token er is; SYNOPTIKON_WK_PUSH=0 zet het uit. Het adres is alleen anders als de
    # container Wunderkammer intern moet bereiken (bijv. http://172.17.0.1:8093).
    wk_push: bool = field(default_factory=lambda: _env("SYNOPTIKON_WK_PUSH", "1") == "1")
    wk_push_url: str | None = field(default_factory=lambda: _env("SYNOPTIKON_WK_PUSH_URL"))
    # Wunderkammer haalt de kaarten van één profiel op (WK_SYNOPTIKON_PROFIEL daar). Alleen dat profiel ziet de koppeling;
    # leeg = profiel 1, net als in Wunderkammer.
    wk_profiel: str | None = field(default_factory=lambda: _env("SYNOPTIKON_WK_PROFIEL"))

    @property
    def wk_ingesteld(self) -> bool:
        return len(self.wk_token or "") >= 24

    def wk_voor(self, p) -> bool:
        """Is dit het profiel dat Wunderkammer ophaalt? Alleen dan heeft de koppeling (en alles wat ernaar verwijst) zin."""
        if p is None:
            return False
        if self.wk_profiel:
            return (p.gebruikersnaam or "").lower() == self.wk_profiel.strip().lower()
        return p.id == 1

    def wk_aan(self, p) -> bool:
        """Koppeling ingesteld, dit profiel is het profiel van Wunderkammer en het heeft hem aangezet."""
        return self.wk_ingesteld and self.wk_voor(p) and bool(p.wunderkammer)

    # Eén aanmelding met de andere apps op het domein (sso.py): gedeeld geheim (≥ 32 tekens, hetzelfde als WK_SSO_SECRET
    # in Wunderkammer) en het cookiedomein, bijv. ".regoort.me". Leeg = uit.
    sso_geheim: str | None = field(default_factory=lambda: _env("SYNOPTIKON_SSO_SECRET"))
    sso_domein: str | None = field(default_factory=lambda: _env("SYNOPTIKON_SSO_DOMEIN"))

    # Claude (services/claude.py): opzoeken op /opzoeken en rechtsvergelijkend onderzoek bij een vraag. Zonder sleutel
    # werkt alles behalve die twee. Het maandbudget is een harde grens; daarboven weigert de app elke aanroep.
    anthropic_api_key: str | None = field(default_factory=lambda: _env("SYNOPTIKON_ANTHROPIC_API_KEY") or _env("ANTHROPIC_API_KEY"))
    claude_model: str = field(default_factory=lambda: _env("SYNOPTIKON_CLAUDE_MODEL", "claude-opus-5-5"))
    llm_budget_usd: float = field(default_factory=lambda: float(_env("SYNOPTIKON_LLM_BUDGET_USD", "20")))
    # Grens per profiel per maand, als de beheerder op /beheer/profielen geen andere instelt (een beheerder zelf: geen).
    llm_profiel_usd: float = field(default_factory=lambda: float(_env("SYNOPTIKON_LLM_PROFIEL_USD", "1")))

    # Stelsels die alleen de beheerder ziet, tot de voorwaarden van hun bron zijn nagekeken (verborgen.py en
    # services/gegevensbronnen.py). Leeg = niets verborgen.
    verborgen_stelsels: tuple[str, ...] = field(default_factory=lambda: tuple(
        c.strip().upper() for c in os.environ.get("SYNOPTIKON_VERBORGEN_STELSELS", "TR,GR,MH,TO").split(",") if c.strip()))

    # Kaarten uit notities (services/notities.py): een kopie van de notitiemap (scripts/notities.sh zet die in
    # data/notities) en per map het vak in Wunderkammer, "Zivilrecht 1A=ZR Ia; Kapitalmarktrecht=W". Mappen zonder vak
    # worden overgeslagen. Leeg = uit.
    notities_dir: Path = field(default_factory=lambda: Path(_env("SYNOPTIKON_NOTITIES_DIR", "") or Path(_env("SYNOPTIKON_DATA_DIR", "./data")) / "notities").resolve())
    notities_vakken: str = field(default_factory=lambda: _env("SYNOPTIKON_NOTITIES_VAKKEN", ""))

    # Standaardtaal voor vertalingen in de synopse.
    # Uitgaande mail, alleen voor `synoptikon wachtlijst --doen` (het bericht bij de opening). Poort 465 is SSL,
    # elke andere poort STARTTLS.
    smtp_host: str | None = field(default_factory=lambda: _env("SYNOPTIKON_SMTP_HOST"))
    smtp_port: int = field(default_factory=lambda: int(_env("SYNOPTIKON_SMTP_PORT", "587")))
    smtp_user: str | None = field(default_factory=lambda: _env("SYNOPTIKON_SMTP_USER"))
    smtp_password: str | None = field(default_factory=lambda: _env("SYNOPTIKON_SMTP_PASSWORD"))
    smtp_van: str | None = field(default_factory=lambda: _env("SYNOPTIKON_SMTP_FROM"))
    # Het openbare adres van de app, voor links in mail (afmelden van de wachtlijst).
    publieke_url: str = field(default_factory=lambda: _env("SYNOPTIKON_URL", "https://synoptikon.regoort.me").rstrip("/"))

    ui_lang: str = field(default_factory=lambda: _env("SYNOPTIKON_UI_LANG", "nl"))

    @property
    def db_path(self) -> Path:
        return self.data_dir / "synoptikon.db"

    @property
    def wetteksten_dir(self) -> Path:
        return self.data_dir / "wetteksten"

    # Opslag van de ruwe bestanden (importers/store.py). Het archief mag buiten de datamap staan (een grotere schijf, of
    # wat scripts/storagebox.sh naar een Storage Box spiegelt); standaard is het dezelfde map als de wetteksten.
    # RUW_HOUDEN: zoveel versies per wet lokaal, oudere naar het archief (of weg als archief = lokaal); 0 = alles houden.
    archief_env: str | None = field(default_factory=lambda: _env("SYNOPTIKON_ARCHIEF_DIR"))
    ruw_houden: int = field(default_factory=lambda: int(_env("SYNOPTIKON_RUW_HOUDEN", "0")))
    # Uitgepakte LEGI-dump (FR), bijgehouden door `synoptikon legi` en `synoptikon bijwerken`.
    legi_env: str | None = field(default_factory=lambda: _env("SYNOPTIKON_LEGI_DIR"))
    # Bijwerken stopt netjes als er minder vrij is op de schijf van de datamap, het archief of de LEGI-map.
    min_vrij_gb: float = field(default_factory=lambda: float(_env("SYNOPTIKON_MIN_VRIJ_GB", "4")))
    # Bijwerkronde (#70): geheugengrens per bron-subproces, en het plafond voor volledige registers (S-004).
    geheugen_per_bron_mb: int = field(default_factory=lambda: int(_env("SYNOPTIKON_GEHEUGEN_PER_BRON_MB", "1536")))
    plafond_gb: float = field(default_factory=lambda: float(_env("SYNOPTIKON_PLAFOND_GB", "40")))
    # Dekkingsmeting: minuten die één bron mag duren (services/dekking.py; trage bronnen staan daar in RUIME_GRENS).
    dekking_minuten: float = field(default_factory=lambda: float(_env("SYNOPTIKON_DEKKING_MINUTEN", "45")))

    @property
    def archief_dir(self) -> Path:
        return Path(self.archief_env).resolve() if self.archief_env else self.wetteksten_dir

    @property
    def legi_dir(self) -> Path:
        return Path(self.legi_env).resolve() if self.legi_env else self.data_dir / "legi"


settings = Settings()
