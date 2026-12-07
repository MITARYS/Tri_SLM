import io
import json

from facture_extract import extract
from facture_extract.completer import completer, trouver_date
from facture_extract.export import ecrire_csv
from facture_extract.schema import Recu

# Texte OCR fictif, sur le modèle d'un reçu de pharmacie québécois
TEXTE_PHARMACIE = """PHARMACIE EXEMPLE
4815 RUE EXEMPLE MONTREAL,QC H0H 0H0
Nov. 24, 2025 5:18 PM
RX RX PM 1
ORDONNANCE  88.05
SOUS-TOTAL:  88.05
1 Article  TOTAL:  $88.05
CARTE DE DEBIT  88.05
TPS #: 123456789 RT0002 TVQ #: 1234567890 TQ0002
www.pharmaprixsondage.ca"""

EPICERIE = {
    "date": "2025-12-01", "fournisseur": "Épicerie Exemple", "categorie": "alimentation",
    "sous_total": 17.0, "tps": 0.85, "tvq": 1.7, "total": 19.55, "devise": "CAD",
}


def test_controle_totaux():
    assert Recu(**EPICERIE).controle_totaux() == "ok"
    assert Recu(**{**EPICERIE, "total": 25}).controle_totaux() == "ecart"
    assert Recu(fournisseur="X").controle_totaux() == "incomplet"


def test_categorie_hors_liste_refusee():
    import pydantic
    import pytest

    with pytest.raises(pydantic.ValidationError):
        Recu(categorie="inventee")


def test_completer_rattrape_un_modele_qui_oublie():
    # Ce que Ministral a renvoyé lors du premier essai réel : presque tout vide, total à 0
    vide = Recu(sous_total=88.05, total=0, devise="CAD")
    r = completer(vide, TEXTE_PHARMACIE)
    assert r.fournisseur == "PHARMACIE EXEMPLE"
    assert r.date == "2025-11-24"
    assert r.total == 88.05
    assert (r.tps, r.tvq) == (0, 0)  # les numéros « TPS # » ne sont pas pris pour des montants
    assert r.categorie == "pharmacie_sante"
    assert r.controle_totaux() == "ok"


def test_completer_ne_remplace_pas_ce_que_le_modele_a_trouve():
    r = completer(Recu(**EPICERIE), TEXTE_PHARMACIE)
    assert r == Recu(**EPICERIE)


TEXTE_QUINCAILLERIE = """QUINCAILLERIE BOULON D'OR
450 rue Fictive
Quebec, QC  G0G 0G0
Dec. 3, 2026  09:15 AM
1 x MARTEAU  19.99
2 x VIS BOITE 100  12.98
1 x RUBAN ADHESIF  4.29
SOUS-TOTAL:  37.26
TPS 5%:  1.86
TVQ 5%:  1.86
TOTAL:  $40.98
CARTE DE CREDIT  ****1234
TPS #: 000000000 RT0001
TVQ #: 0000000000 TQ0001"""


def test_taxes_relues_quand_le_modele_met_0():
    # Résultat réel du test à 5 reçus : taxes à 0, catégorie fausse
    modele = Recu(date="2026-12-03", fournisseur="QUINCAILLERIE BOULON D'OR", categorie="loisirs",
                  sous_total=37.26, tps=0, tvq=0, total=40.98, devise="CAD")
    r = completer(modele, TEXTE_QUINCAILLERIE)
    assert (r.tps, r.tvq) == (1.86, 1.86)
    assert r.categorie == "logement"
    assert r.controle_totaux() == "ok"


def test_categorie_selon_le_nom_du_commerce():
    r = completer(Recu(fournisseur="LIBRAIRIE PAGE BLANCHE", categorie="alimentation"), "")
    assert r.categorie == "loisirs"


def test_trouver_date_formats():
    assert trouver_date("le 24/11/2025") == "2025-11-24"
    assert trouver_date("2025-11-24 17:18") == "2025-11-24"
    assert trouver_date("24 nov. 2025") == "2025-11-24"
    assert trouver_date("Dec 3, 2025") == "2025-12-03"
    assert trouver_date("Date : 2 decembre 2026") == "2026-12-02"
    assert trouver_date("le 1er juillet 2026, juil. 3 2026") == "2026-07-03"
    assert trouver_date("rien ici") is None


def test_csv_une_ligne_par_recu():
    out = io.StringIO()
    ecrire_csv(out, [("a.jpg", Recu(**EPICERIE)), ("b.jpg", Recu(date="2025-01-01"))])
    rows = out.getvalue().strip().splitlines()
    assert rows[0] == "fichier,date,fournisseur,categorie,sous_total,tps,tvq,total,devise,controle_totaux"
    assert rows[1] == "a.jpg,2025-12-01,Épicerie Exemple,alimentation,17,0.85,1.7,19.55,CAD,ok"
    assert rows[2].startswith("b.jpg,2025-01-01,") and rows[2].endswith(",incomplet")


def test_csv_format_fr():
    out = io.StringIO()
    ecrire_csv(out, [("a.jpg", Recu(**EPICERIE))], format_fr=True)
    assert "a.jpg;2025-12-01;Épicerie Exemple;alimentation;17;0,85;1,7;19,55;CAD;ok" in out.getvalue()


def test_extraire_appelle_ollama_en_local(monkeypatch):
    appel = {}

    class Rep:
        def raise_for_status(self): pass
        def json(self): return {"message": {"content": json.dumps({"sous_total": 88.05, "total": 0})}}

    def faux_post(url, json, timeout):
        appel.update(url=url, body=json)
        return Rep()

    monkeypatch.setattr(extract.requests, "post", faux_post)
    r = extract.extraire(TEXTE_PHARMACIE)
    assert appel["url"].startswith("http://localhost")
    assert appel["body"]["format"]["title"] == "Recu"
    assert "TVQ" in appel["body"]["messages"][0]["content"]
    assert r.total == 88.05 and r.categorie == "pharmacie_sante"


def test_ocr_ordre_de_lecture_et_lignes():
    from facture_extract.ocr import regrouper_en_lignes

    # (texte, confiance, (x, y, w, h)) ; y = 0 en bas de l'image
    annotations = [
        ("12,00", 1.0, (0.80, 0.50, 0.10, 0.02)),
        ("FACTURE F-42", 1.0, (0.10, 0.90, 0.30, 0.03)),
        ("Croissant x10", 1.0, (0.10, 0.505, 0.30, 0.02)),
        ("Total TTC 20,05", 1.0, (0.10, 0.20, 0.40, 0.02)),
    ]
    assert regrouper_en_lignes(annotations) == "FACTURE F-42\nCroissant x10  12,00\nTotal TTC 20,05"


def test_ocr_moteur_inconnu():
    import pytest
    from facture_extract.ocr import lire_texte

    with pytest.raises(ValueError):
        lire_texte("x.jpg", moteur="paddle")
