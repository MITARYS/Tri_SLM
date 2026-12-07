"""Schéma des données extraites d'un reçu (format Québec : TPS / TVQ). Une ligne par reçu."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Categorie = Literal[
    "alimentation", "restaurant", "pharmacie_sante", "transport", "logement",
    "vetements", "electronique", "loisirs", "services", "autre",
]


class Recu(BaseModel):
    date: str | None = Field(None, description="Date d'achat, format AAAA-MM-JJ")
    fournisseur: str | None = Field(None, description="Nom du commerce, en haut du reçu")
    categorie: Categorie = Field("autre", description="Type de dépense")
    sous_total: float | None = Field(None, description="Montant avant taxes (SOUS-TOTAL)")
    tps: float | None = Field(None, description="Montant de la TPS (5 %), 0 si absente")
    tvq: float | None = Field(None, description="Montant de la TVQ (9,975 %), 0 si absente")
    total: float | None = Field(None, description="Montant payé, taxes incluses (TOTAL)")
    devise: str | None = Field(None, description="Code ISO, ex. CAD")

    def controle_totaux(self, tolerance: float = 0.02) -> str:
        """'ok' si sous-total + TPS + TVQ = total, 'ecart' sinon, 'incomplet' s'il manque un montant."""
        if self.sous_total is None or not self.total:
            return "incomplet"
        taxes = (self.tps or 0) + (self.tvq or 0)
        return "ok" if abs(self.sous_total + taxes - self.total) <= tolerance else "ecart"
