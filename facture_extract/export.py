"""Export CSV : une ligne par reçu."""
from __future__ import annotations

import csv
from typing import IO, Iterable

from .schema import Recu

COLONNES = [
    "fichier", "date", "fournisseur", "categorie",
    "sous_total", "tps", "tvq", "total", "devise", "controle_totaux",
]


def _nombre(v, virgule: bool) -> str:
    if v is None:
        return ""
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    return s.replace(".", ",") if virgule else s


def ligne_csv(fichier: str, r: Recu, virgule: bool = False) -> dict:
    return {
        "fichier": fichier,
        "date": r.date or "",
        "fournisseur": r.fournisseur or "",
        "categorie": r.categorie,
        **{k: _nombre(getattr(r, k), virgule) for k in ("sous_total", "tps", "tvq", "total")},
        "devise": r.devise or "",
        "controle_totaux": r.controle_totaux(),
    }


def ecrire_csv(sortie: IO[str], recus: Iterable[tuple[str, Recu]], format_fr: bool = False) -> None:
    """format_fr : séparateur ';' et virgule décimale, pour Excel en français."""
    w = csv.DictWriter(sortie, fieldnames=COLONNES, delimiter=";" if format_fr else ",")
    w.writeheader()
    for fichier, r in recus:
        w.writerow(ligne_csv(fichier, r, virgule=format_fr))
