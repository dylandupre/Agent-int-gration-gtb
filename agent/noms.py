"""Rapprochement des noms : module du bastion = projet Odoo = dossier Drive = projet Designer.

La règle de l'équipe : ces quatre éléments portent le même nom. En pratique les noms
diffèrent par la casse, les accents, les tirets ou un suffixe technique
(« cowool-chateau-de-montviallargenne-crear » contre « Château de Montvillargenne »).
On normalise, puis on compare. Un rapprochement incertain devient une question,
jamais un choix au hasard.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

# Mots qui n'aident pas à reconnaître un site.
MOTS_VIDES = {"de", "du", "des", "la", "le", "les", "l", "d", "et", "a", "au", "aux", "module", "site"}

SEUIL_SUR = 0.86  # au-dessus : même site
SEUIL_DOUTE = 0.6  # entre les deux : on pose la question


def normaliser(nom: str) -> str:
    sans_accents = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode()
    sans_accents = sans_accents.lower()
    sans_accents = re.sub(r"\bmodule[\s_-]*\d+\b", " ", sans_accents)
    mots = re.split(r"[^a-z0-9]+", sans_accents)
    return " ".join(m for m in mots if m and m not in MOTS_VIDES)


def score(a: str, b: str) -> float:
    """Ressemblance entre deux noms, de 0 à 1.

    Tient compte du cas où un nom contient l'autre plus un préfixe ou suffixe
    (client, intégrateur) : « cowool chateau montviallargenne crear » contient
    « chateau montvillargenne » à une faute près.
    """
    na, nb = normaliser(a), normaliser(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    if sorted(na.split()) == sorted(nb.split()):
        return 0.99  # mêmes mots, ordre différent : « melun cinema » / « cinema melun »
    direct = SequenceMatcher(None, na, nb).ratio()
    court, long_ = sorted((na.split(), nb.split()), key=len)
    if len(court) == 1 and len(long_) > 1:
        # Un seul mot en commun (« Melun » dans « Cinéma Melun ») : on ne tranche jamais seul.
        return max(direct, 0.75 if court[0] in long_ else 0.0)
    meilleur = 0.0
    for i in range(len(long_) - len(court) + 1):
        fenetre = " ".join(long_[i : i + len(court)])
        meilleur = max(meilleur, SequenceMatcher(None, " ".join(court), fenetre).ratio())
    # Une sous-partie qui correspond vaut un peu moins qu'une égalité complète.
    return max(direct, meilleur * 0.97)


@dataclass
class Rapprochement:
    trouve: str | None
    score: float
    candidats: list[tuple[str, float]]

    @property
    def sur(self) -> bool:
        return self.trouve is not None

    @property
    def douteux(self) -> bool:
        return self.trouve is None and bool(self.candidats)


def rapprocher(nom: str, possibles: list[str]) -> Rapprochement:
    """Cherche `nom` parmi `possibles`.

    - Un seul candidat sûr : il est retenu.
    - Plusieurs candidats proches, ou un seul candidat moyen : rien n'est retenu,
      les candidats sont rendus pour poser la question.
    """
    notes = sorted(((p, score(nom, p)) for p in possibles), key=lambda x: x[1], reverse=True)
    candidats = [(p, s) for p, s in notes if s >= SEUIL_DOUTE]
    surs = [(p, s) for p, s in candidats if s >= SEUIL_SUR]
    if len(surs) == 1 and (len(candidats) == 1 or candidats[1][1] < surs[0][1] - 0.08):
        return Rapprochement(surs[0][0], surs[0][1], candidats)
    return Rapprochement(None, candidats[0][1] if candidats else 0.0, candidats)


def identifiant(nom: str) -> str:
    return normaliser(nom).replace(" ", "-") or "projet"
