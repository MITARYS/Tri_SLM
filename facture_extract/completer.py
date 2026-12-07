"""Filet de sécurité : complète ce que Ministral a laissé vide en relisant le texte OCR.

Un modèle de 3B oublie parfois un champ évident. Ces règles simples (sans IA) le rattrapent :
- TPS / TVQ vides ou à 0 -> montant sur la ligne « TPS » / « TVQ » (pas les lignes « TPS # » = n° d'inscription)
- fournisseur vide -> première ligne de texte du reçu
- total / sous-total vides ou à 0 -> montant sur la ligne « TOTAL » / « SOUS-TOTAL »
- date vide -> première date reconnue dans le texte
- catégorie -> si le nom du commerce contient un mot-clé connu (librairie, quincaillerie…), il l'emporte
  sur le choix du modèle ; sinon mots-clés dans tout le texte quand le modèle a mis « autre »
"""
from __future__ import annotations

import re

from .schema import Recu

_MONTANT = re.compile(r"(\d{1,6}[.,]\d{2})(?!\d)")

_MOIS = {
    "jan": 1, "janv": 1, "fev": 2, "feb": 2, "mar": 3, "mars": 3, "avr": 4, "apr": 4, "mai": 5, "may": 5,
    "jun": 6, "juin": 6, "jul": 7, "juil": 7, "aou": 8, "aug": 8, "sep": 9, "sept": 9, "oct": 10,
    "nov": 11, "dec": 12,
}

CATEGORIES_MOTS_CLES = {
    "pharmacie_sante": ["pharma", "pharmacie", "ordonnance", "jean coutu", "uniprix", "familiprix", "proxim", "brunet", "clinique", "dentiste"],
    "alimentation": ["epicerie", "iga", "metro", "maxi", "provigo", "super c", "costco", "walmart", "adonis", "boulangerie", "marche"],
    "restaurant": ["restaurant", "resto", "cafe", "tim hortons", "mcdonald", "pizza", "pourboire", "tip", "a emporter"],
    "transport": ["essence", "petro", "shell", "esso", "ultramar", "couche-tard", "stm", "opus", "uber", "taxi", "stationnement", "parking"],
    "vetements": ["vetement", "simons", "winners", "h&m", "zara", "uniqlo", "chaussure"],
    "electronique": ["best buy", "apple", "bureau en gros", "staples", "electronique"],
    "loisirs": ["cinema", "billet", "spectacle", "renaud-bray", "librairie", "jeux"],
    "logement": ["loyer", "hydro", "rona", "canadian tire", "home depot", "ikea", "quincaillerie"],
    "services": ["studio", "graphi", "consultation", "honoraires", "bell", "videotron", "fizz", "rogers", "telus", "abonnement", "coiffure"],
}


def _mois(mot: str) -> int | None:
    """'decembre', 'dec', 'December', 'juil.' -> numéro du mois."""
    return _MOIS.get(mot[:4]) or _MOIS.get(mot[:3])


def _sans_accents(t: str) -> str:
    return t.lower().translate(str.maketrans("éèêëàâäîïôöûüùç", "eeeeaaaiioouuuc"))


def _nombre(s: str) -> float:
    return float(s.replace(",", "."))


def montant_ligne(texte: str, mots: str, exclure: str | None = None) -> float | None:
    """Dernier montant de la première ligne contenant `mots` (regex), en ignorant `exclure`."""
    for ligne in texte.splitlines():
        l = _sans_accents(ligne)
        if re.search(mots, l) and not (exclure and re.search(exclure, l)):
            montants = _MONTANT.findall(ligne)
            if montants:
                return _nombre(montants[-1])
    return None


def trouver_date(texte: str) -> str | None:
    t = _sans_accents(texte)
    if m := re.search(r"\b(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})\b", t):
        a, mo, j = m.groups()
    elif m := re.search(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](20\d{2})\b", t):
        j, mo, a = m.groups()  # format québécois/français : JJ/MM/AAAA
    elif (m := re.search(r"\b([a-z]{3,9})\.?\s+(\d{1,2}),?\s+(20\d{2})\b", t)) and _mois(m.group(1)):
        mois, j, a = m.groups()  # Nov. 24, 2025
        mo = _mois(mois)
    elif (m := re.search(r"\b(\d{1,2})\s+([a-z]{3,9})\.?\s+(20\d{2})\b", t)) and _mois(m.group(2)):
        j, mois, a = m.groups()  # 24 nov. 2025 / 2 decembre 2026
        mo = _mois(mois)
    else:
        return None
    if not (1 <= int(mo) <= 12 and 1 <= int(j) <= 31):
        return None
    return f"{int(a):04d}-{int(mo):02d}-{int(j):02d}"


def trouver_categorie(texte: str, fournisseur: str | None = None) -> str:
    t = _sans_accents(f"{fournisseur or ''}\n{texte}")
    for categorie, mots in CATEGORIES_MOTS_CLES.items():
        if any(re.search(rf"\b{re.escape(m)}", t) for m in mots):
            return categorie
    return "autre"


def completer(r: Recu, texte: str) -> Recu:
    r = r.model_copy()
    if not r.tps:
        r.tps = montant_ligne(texte, r"\b(tps|gst)\b", exclure=r"#|no\b|n°") or 0.0
    if not r.tvq:
        r.tvq = montant_ligne(texte, r"\b(tvq|qst)\b", exclure=r"#|no\b|n°") or 0.0
    if not r.fournisseur:
        r.fournisseur = next((l.strip() for l in texte.splitlines() if re.search(r"[A-Za-zÀ-ÿ]{3}", l)), None)
    if not r.total:
        r.total = montant_ligne(texte, r"\btotal\b", exclure=r"sous|sub")
    if r.sous_total is None:
        r.sous_total = montant_ligne(texte, r"sous[- ]?total|subtotal")
    if r.sous_total is None and r.total and not (r.tps or r.tvq):
        r.sous_total = r.total  # pas de taxes affichées : sous-total = total
    if not r.date:
        r.date = trouver_date(texte)
    selon_nom = trouver_categorie("", r.fournisseur)
    if selon_nom != "autre":
        r.categorie = selon_nom
    elif r.categorie == "autre":
        r.categorie = trouver_categorie(texte, r.fournisseur)
    return r
