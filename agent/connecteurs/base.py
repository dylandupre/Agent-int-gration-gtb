"""Interfaces des connecteurs.

Chaque source a deux versions :
- une version démo, qui lit les fichiers de `demo/` (utilisée tant que la clé n'est pas là) ;
- une version réelle, branchée sur le vrai service avec les clés des secrets de l'environnement.

Le reste du code ne connaît que ces interfaces : brancher un connecteur ne change rien ailleurs.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Protocol


class ConnecteurNonConfigure(RuntimeError):
    """La clé ou l'adresse du service manque. Le message dit quoi ajouter et où."""


# --------------------------------------------------------------------- bastion
@dataclass
class Module:
    nom: str
    client: str = ""
    categorie: str = ""
    en_ligne: bool = True
    version: str = ""


@dataclass
class Connexion:
    nom: str  # ex. « hangar-UG56 », « ISMA-CTA-SalonDebussy »
    statut_ok: bool = True
    nb_variables: int = 0


class Bastion(Protocol):
    def modules(self) -> list[Module]: ...
    def connexions(self, module: str) -> list[Connexion]: ...
    def exporter_variables(self, module: str, connexion: str) -> str:
        """CSV de l'export « Exporter » d'une connexion (page Acquisition du module)."""
        ...
    def modele_import(self, module: str, type_import: str) -> str:
        """En-tête du modèle d'import (« Télécharger le modèle »)."""
        ...
    def importer_variables(self, module: str, connexion: str, type_import: str, csv: str) -> None: ...


# ------------------------------------------------------------------------ odoo
@dataclass
class ProjetOdoo:
    id: int
    nom: str
    client: str = ""
    responsable: Optional[str] = None
    etape: str = ""


@dataclass
class LigneDevis:
    produit: str
    description: str
    quantite: float = 1


@dataclass
class Devis:
    reference: str
    lignes: list[LigneDevis] = field(default_factory=list)


class Odoo(Protocol):
    def projets_csm(self) -> list[ProjetOdoo]: ...
    def devis(self, projet: ProjetOdoo) -> list[Devis]: ...


# ----------------------------------------------------------------------- drive
@dataclass
class FichierDrive:
    nom: str
    type: str  # "pdf", "image", "xlsx", "doc"…
    lien: str = ""


class Drive(Protocol):
    def dossiers_clients(self) -> list[str]: ...
    def fichiers(self, dossier: str) -> list[FichierDrive]: ...


# --------------------------------------------------------------- attribution
class Attribution(Protocol):
    def projets_de(self, personne: str) -> list[str]:
        """Noms des projets attribués à cette personne sur le site d'attribution."""
        ...


# -------------------------------------------------------------------- designer
class Designer(Protocol):
    def projets(self) -> list[str]: ...
