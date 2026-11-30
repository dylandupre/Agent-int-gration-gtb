"""État partagé de l'équipe : projets, réponses apprises, historique, dernier scan.

Source de vérité : la base de la page de pilotage (artefact claude.ai), commune à tous
les agents. Une session cloud est effacée après chaque passage, donc :
- au début, l'agent (Claude) lit la base et l'écrit dans travail/etat.json ;
- le code Python travaille sur ce fichier ;
- à la fin, l'agent réécrit dans la base ce que le code a changé.
Voir CLAUDE.md, étapes 1 et 6.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from .modeles import Projet
from .questions import BaseReponses


@dataclass
class Evenement:
    date: str
    projet: str
    texte: str
    humain: bool = False
    par: Optional[str] = None


@dataclass
class Etat:
    projets: dict[str, Projet] = field(default_factory=dict)
    reponses: BaseReponses = field(default_factory=BaseReponses)
    historique: list[Evenement] = field(default_factory=list)
    modules_connus: list[str] = field(default_factory=list)
    nb_modules: int = 0
    dernier_scan: Optional[str] = None

    def noter(self, projet_id: str, texte: str, humain: bool = False, par: Optional[str] = None) -> None:
        self.historique.insert(0, Evenement(datetime.now().strftime("%d/%m/%Y %H:%M"), projet_id, texte, humain, par))

    # -- fichier -----------------------------------------------------------
    def vers_dict(self) -> dict:
        return {
            "projets": {k: p.vers_dict() for k, p in self.projets.items()},
            "reponses": self.reponses.vers_dict(),
            "historique": [e.__dict__ for e in self.historique],
            "modules_connus": self.modules_connus,
            "nb_modules": self.nb_modules,
            "dernier_scan": self.dernier_scan,
        }

    @classmethod
    def depuis_dict(cls, d: dict) -> "Etat":
        return cls(
            projets={k: Projet.depuis_dict(p) for k, p in d.get("projets", {}).items()},
            reponses=BaseReponses.depuis_dict(d.get("reponses", {})),
            historique=[Evenement(**e) for e in d.get("historique", [])],
            modules_connus=d.get("modules_connus", []),
            nb_modules=d.get("nb_modules", 0),
            dernier_scan=d.get("dernier_scan"),
        )

    @classmethod
    def lire(cls, chemin: Path) -> "Etat":
        if not chemin.exists():
            return cls()
        return cls.depuis_dict(json.loads(chemin.read_text(encoding="utf-8")))

    def ecrire(self, chemin: Path) -> None:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(json.dumps(self.vers_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
