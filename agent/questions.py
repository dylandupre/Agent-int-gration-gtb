"""Questions de l'agent et réponses apprises.

Règle de l'équipe : au moindre doute, l'agent pose une question au lieu de deviner.
Une réponse donnée « pour tous les sites » est apprise : la même question (même clé)
n'est plus posée sur aucun autre site, pour aucun agent de l'équipe.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional

from .modeles import Projet, Question


@dataclass
class ReponseApprise:
    cle: str
    titre: str
    reponse: str
    origine: str  # nom du projet où la réponse a été donnée
    repondu_par: Optional[str] = None
    date: Optional[str] = None


@dataclass
class BaseReponses:
    """Réponses « pour tous les sites », partagées par tous les agents de l'équipe."""

    reponses: dict[str, ReponseApprise] = field(default_factory=dict)

    def connue(self, cle: str) -> Optional[ReponseApprise]:
        return self.reponses.get(cle)

    def apprendre(self, projet: Projet, question: Question) -> None:
        if question.portee != "general" or question.reponse is None:
            return
        self.reponses[question.cle] = ReponseApprise(
            cle=question.cle,
            titre=question.titre,
            reponse=question.reponse,
            origine=projet.nom,
            repondu_par=question.repondu_par,
            date=question.date_reponse,
        )

    def vers_dict(self) -> dict:
        return {cle: asdict(r) for cle, r in self.reponses.items()}

    @classmethod
    def depuis_dict(cls, d: dict) -> "BaseReponses":
        return cls({cle: ReponseApprise(**r) for cle, r in d.items()})


def poser(projet: Projet, base: BaseReponses, question: Question) -> Question:
    """Ajoute une question au projet, sauf si elle est déjà posée ou déjà apprise.

    Si la réponse est apprise, la question est ajoutée déjà répondue, avec son origine,
    pour que la page affiche « déjà répondu ailleurs, appliqué ici ».
    """
    existante = projet.question(question.cle)
    if existante is not None:
        return existante
    apprise = base.connue(question.cle)
    if apprise is not None:
        question.reponse = apprise.reponse
        question.origine = apprise.origine
        question.repondu_par = apprise.repondu_par
        question.date_reponse = apprise.date
        question.portee = "general"
    projet.questions.append(question)
    return question


def repondre(
    projet: Projet,
    base: BaseReponses,
    cle: str,
    reponse: str,
    par: Optional[str] = None,
    portee: Optional[str] = None,
) -> Question:
    """Enregistre une réponse humaine. Une réponse générale est apprise pour tout le monde."""
    question = projet.question(cle)
    if question is None:
        raise KeyError(f"Pas de question « {cle} » sur {projet.nom}")
    question.reponse = reponse
    question.repondu_par = par
    question.date_reponse = datetime.now().strftime("%d/%m/%Y %H:%M")
    if portee:
        question.portee = portee
    base.apprendre(projet, question)
    return question
