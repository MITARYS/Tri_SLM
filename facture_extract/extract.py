"""Structuration du texte OCR en facture JSON avec Ministral via Ollama (local)."""
from __future__ import annotations

import json

import requests

from .completer import completer
from .schema import Recu

OLLAMA_URL = "http://localhost:11434/api/chat"
MODELE = "ministral-3:3b"

CONSIGNE = """Tu lis le texte OCR d'un reçu ou d'une facture (souvent du Québec) et tu le ranges en JSON.
Règles :
- Réponds uniquement en JSON conforme au schéma. N'invente rien : champ introuvable = null.
- date : la date d'achat, convertie en AAAA-MM-JJ (ex. « Nov. 24, 2025 » -> 2025-11-24).
- fournisseur : le nom du commerce, en général la première ligne du reçu.
- categorie : le type de dépense, déduit du nom du commerce, de son site web et des articles.
  Exemples : Pharmaprix, Jean Coutu, une ordonnance -> pharmacie_sante ; IGA, Metro, Maxi -> alimentation ;
  essence, Petro-Canada, STM -> transport ; café, restaurant, pourboire -> restaurant.
- sous_total : le montant avant taxes (ligne SOUS-TOTAL).
- total : le montant payé, taxes incluses (ligne TOTAL). Ne mets jamais 0 si un TOTAL est écrit.
- tps : la TPS, taxe fédérale de 5 % (en anglais GST). tvq : la TVQ, taxe du Québec de 9,975 % (en anglais QST).
  Si le reçu n'affiche pas de montant de TPS ou de TVQ, mets 0.
  Attention : « TPS # » ou « TVQ # » suivi d'un long numéro est un numéro d'inscription, pas un montant.
- Ignore les lignes de paiement (CARTE DE DÉBIT, CRÉDIT, MONNAIE), les codes-barres et les publicités.
- devise : CAD si le reçu vient du Canada (adresse au Québec, TPS/TVQ).
- Montants : nombres avec un point décimal, sans symbole (ex. 88.05)."""


def extraire(texte_ocr: str, modele: str = MODELE, url: str = OLLAMA_URL, timeout: int = 300) -> Recu:
    reponse = requests.post(
        url,
        json={
            "model": modele,
            "stream": False,
            "format": Recu.model_json_schema(),  # sortie contrainte au schéma
            "options": {"temperature": 0},
            "messages": [
                {"role": "system", "content": CONSIGNE},
                {"role": "user", "content": f"Texte OCR du reçu :\n\n{texte_ocr}"},
            ],
        },
        timeout=timeout,
    )
    reponse.raise_for_status()
    contenu = reponse.json()["message"]["content"]
    return completer(Recu.model_validate(json.loads(contenu)), texte_ocr)
