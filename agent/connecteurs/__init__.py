"""Choix des connecteurs : démo ou réels, source par source.

Dans config/agent.toml, section [connecteurs], chaque source vaut "demo" ou "reel".
On peut brancher les vraies sources une par une.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import demo
from .base import Attribution, Bastion, ConnecteurNonConfigure, Designer, Drive, FichierDrive, Odoo


class DriveManifeste:
    """Drive en mode réel.

    Le Drive se lit avec le connecteur Google Drive de Claude, pas avec une clé.
    En début de passage, l'agent (Claude) liste les dossiers clients et leurs fichiers
    avec ce connecteur et les écrit dans travail/drive.json, au même format que
    demo/drive.json : {"<nom du dossier>": [{"nom": ..., "type": ..., "lien": ...}]}.
    """

    def __init__(self, chemin: str = "travail/drive.json"):
        import json
        from pathlib import Path

        f = Path(chemin)
        if not f.exists():
            raise ConnecteurNonConfigure(
                "Drive : travail/drive.json manquant. L'agent doit d'abord lister les dossiers "
                "clients avec le connecteur Google Drive (CLAUDE.md, étape 1)."
            )
        self._d = json.loads(f.read_text(encoding="utf-8"))

    def dossiers_clients(self) -> list[str]:
        return list(self._d)

    def fichiers(self, dossier: str) -> list[FichierDrive]:
        return [FichierDrive(**x) for x in self._d.get(dossier, [])]


@dataclass
class Connecteurs:
    bastion: Bastion
    odoo: Odoo
    drive: Drive
    attribution: Attribution
    designer: Designer


def charger(modes: dict[str, str], odoo_domaine: list | None = None) -> Connecteurs:
    from . import reels

    def choisir(nom, fab_demo, fab_reel):
        mode = modes.get(nom, "demo")
        if mode == "demo":
            return fab_demo()
        if mode == "reel":
            if fab_reel is None:
                raise ConnecteurNonConfigure(
                    f"{nom} : pas de connecteur Python. Voir CLAUDE.md (l'agent utilise le connecteur Claude)."
                )
            return fab_reel()
        raise ValueError(f"Mode inconnu pour {nom} : {mode} (attendu : demo ou reel)")

    return Connecteurs(
        bastion=choisir("bastion", demo.BastionDemo, reels.BastionReel),
        odoo=choisir("odoo", demo.OdooDemo, lambda: reels.OdooReel(odoo_domaine)),
        drive=choisir("drive", demo.DriveDemo, DriveManifeste),
        attribution=choisir("attribution", demo.AttributionDemo, reels.AttributionReel),
        designer=choisir("designer", demo.DesignerDemo, reels.DesignerReel),
    )


__all__ = ["Connecteurs", "ConnecteurNonConfigure", "charger"]
