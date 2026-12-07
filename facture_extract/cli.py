"""Commande : facture-extract photo1.jpg photo2.png -o factures.csv"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .export import ecrire_csv
from .extract import MODELE, OLLAMA_URL, extraire
from .ocr import lire_texte


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="facture-extract", description="Extrait les infos de photos de factures en CSV, 100 %% en local.")
    p.add_argument("images", nargs="+", help="Photos ou scans de factures")
    p.add_argument("-o", "--sortie", help="Fichier CSV de sortie (défaut : écran)")
    p.add_argument("--format-fr", action="store_true", help="Séparateur ';' et virgule décimale (Excel FR)")
    p.add_argument("--json", action="store_true", help="Sortie JSON au lieu de CSV")
    p.add_argument("--modele", default=MODELE, help=f"Modèle Ollama (défaut : {MODELE})")
    p.add_argument("--ollama-url", default=OLLAMA_URL)
    p.add_argument("--lang", default="fr", help="Langue de la facture : fr, en… (défaut : fr)")
    p.add_argument("--ocr", default="auto", choices=["auto", "apple", "tesseract"],
                   help="Moteur OCR (défaut : Apple Vision sur Mac, Tesseract ailleurs)")
    p.add_argument("--debug", action="store_true", help="Affiche le texte lu par l'OCR (ce que reçoit Ministral)")
    a = p.parse_args(argv)

    resultats = []
    for image in a.images:
        print(f"→ {image}", file=sys.stderr)
        texte = lire_texte(image, lang=a.lang, moteur=a.ocr)
        if a.debug:
            print(f"--- Texte OCR ---\n{texte}\n-----------------", file=sys.stderr)
        resultats.append((os.path.basename(image), extraire(texte, modele=a.modele, url=a.ollama_url)))

    sortie = open(a.sortie, "w", newline="", encoding="utf-8-sig") if a.sortie else sys.stdout
    try:
        if a.json:
            json.dump([{"fichier": f, **fac.model_dump()} for f, fac in resultats], sortie, ensure_ascii=False, indent=2)
        else:
            ecrire_csv(sortie, resultats, format_fr=a.format_fr)
    finally:
        if a.sortie:
            sortie.close()
    if a.sortie:
        a_verifier = [img for img, f in resultats if f.controle_totaux() != "ok"]
        print(f"✓ {len(resultats)} reçu(s) écrit(s) dans {a.sortie}", file=sys.stderr)
        if a_verifier:
            print(f"⚠ Totaux à vérifier : {', '.join(a_verifier)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
