"""Markdown → HTML voor analyses, notities en definities; wettekst → HTML zoals ze in de bron staat (`render_wet`)."""
from __future__ import annotations

import re

from markdown_it import MarkdownIt
from markdown_it.rules_core.replacements import RARE_RE, replace_rare
from markdown_it.rules_core.state_core import StateCore
from markupsafe import Markup, escape

def _vervang(state: StateCore) -> None:
    """Alleen `...` en `--`: de standaardregel maakt ook van onderdeel "(c)" een ©-teken en van "(r)" een ®."""
    if state.md.options.typographer:
        for token in state.tokens:
            if token.type == "inline" and token.children and RARE_RE.search(token.content):
                replace_rare(token.children)


def _maak(html: bool) -> MarkdownIt:
    # Juridische teksten gebruiken §, ′ en Franse guillemets; laat de typografische vervangingen dat ongemoeid.
    md = MarkdownIt("commonmark", {"typographer": True, "linkify": False, "html": html, "quotes": "“”‘’"})
    md.enable(["table", "strikethrough", "replacements", "smartquotes"])
    md.core.ruler.at("replacements", _vervang)
    return md


# Notities, reacties en gedeelde lijsten komen van gebruikers: HTML daarin verschijnt als tekst, niet als opmaak.
_md = _maak(html=False)
_md_html = _maak(html=True)  # alleen om tags uit platte tekst te halen
_SUP = re.compile(r"&lt;(/?su[bp])&gt;")  # Estland nummert met <sup>: § 1<sup>1</sup>
_SUP_OF_TAG = re.compile(r"(<[^>]*>)|&lt;(/?su[bp])&gt;")


def _met_sup(html: str) -> Markup:
    """Zet `<sup>` en `<sub>` terug, maar niet in een attribuut (de titel van een link)."""
    return Markup(_SUP_OF_TAG.sub(lambda m: m[1] or f"<{m[2]}>", html))


def render(tekst: str | None) -> Markup:
    if not tekst:
        return Markup("")
    return _met_sup(_md.render(tekst))


def render_inline(tekst: str | None) -> Markup:
    if not tekst:
        return Markup("")
    return _met_sup(_md.renderInline(tekst))


# --- wettekst ------------------------------------------------------------------------------------------------------
# Een wettekst is geen Markdown. Als Markdown gelezen telt de browser een opsomming zelf door (bron: 1, 2; scherm: 3, 4),
# lopen onderdelen en tabelrijen in één alinea, wordt een ingesprongen onderdeel een codeblok en valt een streepje in
# een tabelcel weg. Hier blijft elke regel staan zoals ze is opgeslagen.


def render_wet(tekst: str | None) -> Markup:
    """Een witregel is een nieuwe alinea, een regeleinde een nieuwe regel, vier spaties vooraan een trap inspringen."""
    alineas = []
    for blok in re.split(r"\n[^\S\n]*\n", tekst or ""):
        html, vorige_blok = "", True
        for regel in blok.split("\n"):
            if not regel.strip():
                continue
            trap = min((len(regel) - len(regel.lstrip(" "))) // 4, 4)
            schoon = _SUP.sub(r"<\1>", str(escape(regel.strip())))
            if trap:
                html += f'\n<span class="trap trap-{trap}">{schoon}</span>'
            else:
                html += ("\n" if vorige_blok else "<br>\n") + schoon
            vorige_blok = bool(trap)
        if html:
            alineas.append(f"<p>{html.strip()}</p>\n")
    return Markup("".join(alineas))


def render_bron(tekst: str | None, soort: str | None) -> Markup:
    """De tekst (of vertaling) van een bron: een wet letterlijk, rechtspraak en literatuur als Markdown."""
    return render_wet(tekst) if soort == "wet" else render(tekst)


def platte_tekst(tekst: str | None) -> str:
    """Markdown of HTML als platte tekst, voor titels en lijsten: `**AG München**` wordt `AG München`."""
    if not tekst:
        return ""
    return Markup(_md_html.render(tekst)).striptags()


# --- één lid uitlichten --------------------------------------------------------------------------------------------
# Een wettekst staat per lid als blok: "1. Hij die …" (NL), "(1) Wer …" (DE, CH, EU). Een blok zonder nummer hoort bij
# het lid ervoor (de opsomming onder § 311 Abs. 2). Wordt een lid aangehaald ("6:162 lid 2", "§ 823 Abs. 1"), dan
# krijgt dat lid de nadruk en blijven de andere leesbaar maar stil.

_LID_IN_DETAIL = re.compile(r"(?:\b(?:lid|leden|Abs\.?|Absatz|al\.?|alinéa|comma|apartado|par\.?|para\.?)\s*|^\s*\()(\d+[a-z]?)", re.I)
_LID_BEGIN = re.compile(r"^\s*(?:\((\d+[a-z]?)\)|(\d+[a-z]?)\.\s)")


def lid_uit(detail: str | None) -> str | None:
    """"lid 2" → "2", "Abs. 1 S. 2" → "1", "(1)(a)" → "1"."""
    m = _LID_IN_DETAIL.search(detail or "")
    return m.group(1).lower() if m else None


def render_lid(tekst: str | None, detail: str | None) -> Markup:
    """Als `render_wet`, maar met het lid uit `detail` uitgelicht (class "gekozen"); zonder herkenbaar lid gewoon `render_wet`."""
    n = lid_uit(detail)
    if not tekst or not n:
        return render_wet(tekst)
    groepen: list[list] = []
    stijl = None  # "(" of ".": wie met (1) nummert, heeft onder een lid opsommingen met 1., 2. (§ 311 Abs. 2 BGB)
    for blok in re.split(r"\n\s*\n", tekst):
        m = _LID_BEGIN.match(blok)
        if m and stijl is None:
            stijl = "(" if m.group(1) else "."
        if m and (stijl == "(") == bool(m.group(1)):
            groepen.append([(m.group(1) or m.group(2)).lower(), [blok]])
        elif groepen:
            groepen[-1][1].append(blok)
        else:
            groepen.append([None, [blok]])
    if n not in [g[0] for g in groepen] or len(groepen) < 2:
        return render_wet(tekst)
    delen = []
    for nr, blokken in groepen:
        html = render_wet("\n\n".join(blokken))
        delen.append(f'<div class="lid-blok gekozen" aria-current="true">{html}</div>' if nr == n else f'<div class="lid-blok">{html}</div>')
    return Markup('<div class="met-lid">' + "".join(delen) + "</div>")
