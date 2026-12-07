# facture-extract

Extrait les informations d'une photo ou d'un scan de facture puis les trier (date, commerce, catégorie, sous-total, TPS, TVQ, total) et les écrit en **CSV**.
Tout tourne **en local** : l'OCR intégré à macOS (Apple Vision) lit le texte (Tesseract sur Linux/Windows), puis [Ministral 3 3B](https://ollama.com/library/ministral-3) via Ollama le range dans un schéma fixe. Aucune donnée ne quitte la machine.

## Installation

```bash
ollama pull ministral-3:3b
pip install -e .
```

Sur Mac, rien d'autre à installer : l'OCR d'Apple est fourni par macOS.

Sur Linux / Windows, installer Tesseract et sa langue française, puis l'extra Python :

```bash
sudo apt install tesseract-ocr tesseract-ocr-fra   # ou l'installeur Windows
pip install -e ".[tesseract]"
```

Aucun accès réseau n'est nécessaire pendant l'extraction (Ollama tourne sur `localhost`).

## Utilisation

```bash
facture-extract facture1.jpg facture2.png -o factures.csv
facture-extract *.jpg --format-fr -o factures.csv   # ';' et virgule décimale pour Excel FR
facture-extract facture1.jpg --json                  # sortie JSON
facture-extract facture1.jpg --ocr tesseract         # forcer Tesseract
```

## Format du CSV

Une ligne par reçu :

| fichier | date | fournisseur | categorie | sous_total | tps | tvq | total | devise | controle_totaux |
|---|---|---|---|---|---|---|---|---|---|
| recu_quincaillerie.jpg | 2026-12-03 | QUINCAILLERIE BOULON D'OR | logement | 37,26 | 1,86 | 1,86 | 40,98 | CAD | ok |

Catégories possibles : alimentation, restaurant, pharmacie_sante, transport, logement, vetements, electronique, loisirs, services, autre.

`controle_totaux` vaut `ok` si sous-total + TPS + TVQ = total, `ecart` sinon, `incomplet` s'il manque un montant.

## Comment ça marche

1. `ocr.py` lit le texte de la photo (Apple Vision sur Mac, Tesseract ailleurs).
2. `extract.py` envoie ce texte à Ministral avec une consigne et un schéma imposé.
3. `completer.py` rattrape sans IA ce que le modèle a oublié (total, date, fournisseur, catégorie par mots-clés).
4. `export.py` écrit le CSV.

`--debug` affiche le texte lu par l'OCR, pour comprendre une erreur.

## Exemples et résultats

Le dossier `exemples/` contient 6 reçus et factures **fictifs** (commerces imaginaires) et `attendu.csv`, les bonnes réponses.

```bash
facture-extract exemples/*.jpg --format-fr -o resultat.csv
```

Sur un MacBook Air (Apple Vision + `ministral-3:3b`), 6 sur 6 sont justes, plus un vrai ticket de pharmacie testé en privé (7/7).
Taxes, dates écrites de plusieurs façons, numéros de TPS/TVQ pièges, facture de 3 lignes : tout passe.

Ce que le test a montré : Ministral 3B seul laissait parfois les taxes à 0 ou choisissait une mauvaise catégorie.
C'est `completer.py` (des règles simples, sans IA) et le contrôle sous-total + TPS + TVQ = total qui rattrapent ces oublis.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

## Licence

Apache 2.0
