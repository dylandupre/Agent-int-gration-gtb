"""Connecteurs de démonstration : ils lisent les fichiers JSON et CSV de `demo/`.

Ils permettent de faire tourner l'agent de bout en bout avant d'avoir les clés.
Les données sont des exemples, pas des données réelles.
"""
from __future__ import annotations

import json
from pathlib import Path

from .base import (
    Connexion,
    Devis,
    FichierDrive,
    LigneDevis,
    Module,
    ProjetOdoo,
)

DEMO = Path(__file__).resolve().parents[2] / "demo"


def _json(nom: str):
    return json.loads((DEMO / nom).read_text(encoding="utf-8"))


class BastionDemo:
    def __init__(self, scan: str = "bastion.json"):
        self._d = _json(scan)

    def modules(self) -> list[Module]:
        return [Module(**m) for m in self._d["modules"]]

    def connexions(self, module: str) -> list[Connexion]:
        return [Connexion(**c) for c in self._d.get("connexions", {}).get(module, [])]

    def exporter_variables(self, module: str, connexion: str) -> str:
        fichier = self._d.get("exports", {}).get(module, {}).get(connexion)
        return (DEMO / fichier).read_text(encoding="utf-8") if fichier else ""

    def modele_import(self, module: str, type_import: str) -> str:
        from ..variables import ENTETE_IMPORT_BACNET

        return ENTETE_IMPORT_BACNET

    def importer_variables(self, module: str, connexion: str, type_import: str, csv: str) -> None:
        sortie = DEMO.parent / "sortie" / f"import-{module}-{connexion}.csv"
        sortie.parent.mkdir(exist_ok=True)
        sortie.write_text(csv, encoding="utf-8")


class OdooDemo:
    def __init__(self):
        self._d = _json("odoo.json")

    def projets_csm(self) -> list[ProjetOdoo]:
        return [ProjetOdoo(**p) for p in self._d["projets"]]

    def devis(self, projet: ProjetOdoo) -> list[Devis]:
        return [
            Devis(d["reference"], [LigneDevis(**l) for l in d["lignes"]])
            for d in self._d.get("devis", {}).get(str(projet.id), [])
        ]


class DriveDemo:
    def __init__(self):
        self._d = _json("drive.json")

    def dossiers_clients(self) -> list[str]:
        return list(self._d)

    def fichiers(self, dossier: str) -> list[FichierDrive]:
        return [FichierDrive(**f) for f in self._d.get(dossier, [])]


class AttributionDemo:
    def __init__(self):
        self._d = _json("attribution.json")

    def projets_de(self, personne: str) -> list[str]:
        return self._d.get(personne, [])


class DesignerDemo:
    def __init__(self):
        self._d = _json("designer.json")

    def projets(self) -> list[str]:
        return self._d["projets"]
