"""Lecture du texte d'une image, 100 % en local.

- macOS : OCR intégré d'Apple (framework Vision) via `ocrmac`. Aucun modèle à télécharger.
- Linux / Windows : Tesseract via `pytesseract` (installer aussi le paquet de langue « fra »).
"""
from __future__ import annotations

import sys

# Langues : code Apple Vision -> code Tesseract
_LANGS = {"fr": ("fr-FR", "fra"), "en": ("en-US", "eng")}


def regrouper_en_lignes(annotations, tolerance: float = 0.01) -> str:
    """Remet les blocs OCR dans l'ordre de lecture et fusionne ceux d'une même ligne.

    annotations : liste de (texte, confiance, (x, y, largeur, hauteur)), coordonnées
    normalisées 0-1 avec l'origine en bas à gauche (format Apple Vision).
    Utile pour les tableaux de factures : libellé, quantité et prix restent sur la même ligne.
    """
    blocs = sorted(annotations, key=lambda a: (-(a[2][1] + a[2][3] / 2), a[2][0]))
    lignes: list[list] = []
    for bloc in blocs:
        centre = bloc[2][1] + bloc[2][3] / 2
        if lignes:
            ref = lignes[-1][0][2]
            if abs(centre - (ref[1] + ref[3] / 2)) <= max(tolerance, ref[3] / 2):
                lignes[-1].append(bloc)
                continue
        lignes.append([bloc])
    return "\n".join("  ".join(b[0] for b in sorted(l, key=lambda b: b[2][0])) for l in lignes)


def _apple_vision(chemin: str, lang: str) -> str:
    from ocrmac import ocrmac

    annotations = ocrmac.OCR(
        chemin, recognition_level="accurate", language_preference=[_LANGS.get(lang, (lang,))[0]]
    ).recognize()
    return regrouper_en_lignes(annotations)


def _tesseract(chemin: str, lang: str) -> str:
    import pytesseract
    from PIL import Image

    return pytesseract.image_to_string(Image.open(chemin), lang=_LANGS.get(lang, (lang, lang))[1])


def lire_texte(chemin_image: str, lang: str = "fr", moteur: str = "auto") -> str:
    """moteur : 'auto' (Apple Vision sur Mac, sinon Tesseract), 'apple' ou 'tesseract'."""
    if moteur == "auto":
        moteur = "apple" if sys.platform == "darwin" else "tesseract"
    if moteur == "apple":
        return _apple_vision(chemin_image, lang)
    if moteur == "tesseract":
        return _tesseract(chemin_image, lang)
    raise ValueError(f"Moteur OCR inconnu : {moteur}")
