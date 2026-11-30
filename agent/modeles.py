"""Objets manipulés par l'agent : projets, questions, étapes.

Les noms des champs sont les mêmes que ceux de la page de pilotage (web/index.html)
et de la base partagée, pour que l'agent et la page lisent les mêmes documents.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import IntEnum
from typing import Any, Optional


class Etape(IntEnum):
    """Les 8 étapes d'un projet. L'agent avance seul sauf aux étapes de validation et au déploiement."""

    DETECTION = 0
    ANALYSE = 1
    VALIDATION_1 = 2  # périmètre et variables : validée par un humain
    IMPORT = 3
    VALIDATION_2 = 4  # maquettes : validée par un humain
    CONSTRUCTION = 5
    VERIFICATION = 6
    DEPLOIEMENT = 7  # fait par un humain, jamais par l'agent

    @property
    def libelle(self) -> str:
        return LIBELLES_ETAPES[self]

    @property
    def attend_un_humain(self) -> bool:
        return self in (Etape.VALIDATION_1, Etape.VALIDATION_2, Etape.DEPLOIEMENT)


LIBELLES_ETAPES = {
    Etape.DETECTION: "Détection",
    Etape.ANALYSE: "Analyse",
    Etape.VALIDATION_1: "Validation 1 : périmètre et variables",
    Etape.IMPORT: "Import des variables dans le module",
    Etape.VALIDATION_2: "Validation 2 : maquettes",
    Etape.CONSTRUCTION: "Construction dans le Designer",
    Etape.VERIFICATION: "Vérification globale",
    Etape.DEPLOIEMENT: "Déploiement (humain)",
}


@dataclass
class Question:
    """Une question posée par l'agent dès qu'il a un doute.

    portee = "site"    : la réponse ne vaut que pour ce projet.
    portee = "general" : la réponse est apprise et réutilisée sur tous les sites ;
                         la même question (même `cle`) n'est plus jamais posée.
    """

    cle: str  # identifiant stable du sujet, ex. "ug56.variables-de-reglage"
    titre: str
    contexte: str
    bloquante: bool = False
    portee: str = "site"
    choix: list[str] = field(default_factory=list)
    reponse: Optional[str] = None
    repondu_par: Optional[str] = None
    date_reponse: Optional[str] = None
    origine: Optional[str] = None  # projet où la réponse a été donnée, si appliquée ailleurs
    pieces: list[dict] = field(default_factory=list)  # documents joints depuis la page : {nom, id, url}

    @property
    def ouverte(self) -> bool:
        return self.reponse is None


@dataclass
class Source:
    statut: str  # "ok" | "miss" | "wait"
    nom: str
    detail: str


@dataclass
class Projet:
    id: str
    nom: str
    module: str
    client: str = ""
    attribue_a: Optional[str] = None
    responsable: Optional[str] = None  # responsable du projet dans Odoo
    etape: Etape = Etape.DETECTION
    pause: bool = False
    progression: int = 0
    activite: str = ""
    projet_designer: Optional[str] = None
    dossier_drive: Optional[str] = None
    sources: list[Source] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)
    # Écrits par Claude, affichés tels quels par la page :
    rapport: Optional[dict[str, Any]] = None       # rapport d'analyse (voir CLAUDE.md, format)
    construction: Optional[dict[str, Any]] = None  # {"equipements": [{nom, statut}], "taches": [{texte, statut}]}
    verification: Optional[list[dict[str, Any]]] = None  # [{statut, texte, detail}]
    maj: Optional[str] = None
    demo: bool = False
    demandes: list[dict[str, Any]] = field(default_factory=list)  # « Modifier » depuis la page

    # -- questions ---------------------------------------------------------
    def questions_ouvertes(self) -> list[Question]:
        return [q for q in self.questions if q.ouverte]

    def questions_bloquantes(self) -> list[Question]:
        return [q for q in self.questions_ouvertes() if q.bloquante]

    def question(self, cle: str) -> Optional[Question]:
        return next((q for q in self.questions if q.cle == cle), None)

    # -- état --------------------------------------------------------------
    @property
    def colonne(self) -> str:
        """Colonne de la page de pilotage."""
        if self.questions_bloquantes():
            return "bloque"
        if self.etape <= Etape.ANALYSE:
            return "analyse"
        if self.etape in (Etape.VALIDATION_1, Etape.VALIDATION_2):
            return "valider"
        if self.etape in (Etape.IMPORT, Etape.CONSTRUCTION):
            return "integration"
        return "verifier"

    @property
    def agent_peut_travailler(self) -> bool:
        return not self.pause and not self.questions_bloquantes() and not self.etape.attend_un_humain

    # -- sérialisation -----------------------------------------------------
    def vers_dict(self) -> dict:
        d = asdict(self)
        d["etape"] = int(self.etape)
        return d

    @classmethod
    def depuis_dict(cls, d: dict) -> "Projet":
        # La page peut ajouter des champs : on ne garde que ceux que l'agent connaît.
        garder = lambda typ, x: {k: v for k, v in x.items() if k in typ.__dataclass_fields__}
        d = garder(cls, d)
        d["etape"] = Etape(d.get("etape", 0))
        d["sources"] = [Source(**garder(Source, s)) for s in d.get("sources", [])]
        d["questions"] = [Question(**garder(Question, q)) for q in d.get("questions", [])]
        return cls(**d)
