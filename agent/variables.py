"""Variables du module : lecture de l'export, tri, fichier d'import.

Déroulé dans le module (IHM web, page Acquisition) :
1. Sur une connexion, « Exporter » donne un CSV de toutes les variables.
2. L'agent trie : il garde ce qui sert aux équipements à intégrer (devis, dossier client,
   réponses apprises) et écarte le reste, avec une raison pour chaque variable écartée.
3. Il remplit le modèle d'import du module (« Télécharger le modèle ») et l'importe.
   L'import ne fait que créer des variables, il ne modifie rien.

Format d'import (skill integration-gtb-site) : UTF-8 sans BOM, fin de ligne LF,
séparateur « ; », « ; » final sur chaque ligne, pas de guillemets.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from typing import Iterable, Optional

ENTETE_IMPORT_BACNET = (
    "Path complet récupérable via l'export;Opération (lecture/ecriture);"
    "Variation temporelle (en ms);Variation de valeur (en pas);"
)


@dataclass
class Variable:
    device: str
    nom: str  # path complet, tel que dans l'export du module
    type: str = ""
    lecture_ecriture: bool = False

    @property
    def point(self) -> str:
        """Nom court du point : « /BACNET_TempSoufflage/present-value » → « BACNET_TempSoufflage »."""
        n = self.nom.strip("/")
        n = re.sub(r"/present-value$", "", n)
        return n.split("/")[-1]

    @property
    def champ(self) -> str:
        """Dernier champ d'un point UG56 : « FilPilote-Château-1.presentValue » → « presentValue »."""
        return self.point.rsplit(".", 1)[-1] if "." in self.point else ""


@dataclass
class Decision:
    variable: Variable
    gardee: bool
    raison: str
    equipement: Optional[str] = None


@dataclass
class Tri:
    decisions: list[Decision] = field(default_factory=list)
    a_confirmer: list[Variable] = field(default_factory=list)

    @property
    def gardees(self) -> list[Variable]:
        return [d.variable for d in self.decisions if d.gardee]

    @property
    def ecartees(self) -> list[Decision]:
        return [d for d in self.decisions if not d.gardee]


# Colonnes reconnues dans l'export du module. Les noms exacts de l'export restent à
# confirmer sur un vrai fichier : on accepte plusieurs écritures.
_COLONNES = {
    "device": ("nom du device", "device", "équipement", "equipement"),
    "nom": ("nom de la variable", "variable", "path", "path complet", "nom"),
    "type": ("type de la variable", "type"),
    "rw": ("lecture/écriture", "lecture/ecriture", "opération", "operation", "accès", "acces"),
}


def _colonne(entete: list[str], cle: str) -> Optional[int]:
    bas = [h.strip().lower() for h in entete]
    for nom in _COLONNES[cle]:
        if nom in bas:
            return bas.index(nom)
    return None


def lire_export(texte: str) -> list[Variable]:
    """Lit le CSV exporté depuis une connexion du module (séparateur « ; » ou « , »)."""
    echantillon = texte[:2000]
    sep = ";" if echantillon.count(";") >= echantillon.count(",") else ","
    lignes = list(csv.reader(io.StringIO(texte), delimiter=sep))
    if not lignes:
        return []
    entete = lignes[0]
    i_nom = _colonne(entete, "nom")
    if i_nom is None:
        raise ValueError(
            "Colonne du nom de variable introuvable dans l'export. "
            f"En-tête lu : {entete}. Ajouter son nom dans variables._COLONNES."
        )
    i_dev, i_type, i_rw = (_colonne(entete, c) for c in ("device", "type", "rw"))
    variables = []
    for ligne in lignes[1:]:
        if not any(c.strip() for c in ligne):
            continue
        get = lambda i: ligne[i].strip() if i is not None and i < len(ligne) else ""
        rw = get(i_rw).lower()
        variables.append(
            Variable(
                device=get(i_dev),
                nom=get(i_nom),
                type=get(i_type),
                lecture_ecriture=("écriture" in rw or "ecriture" in rw) and "seule" not in rw,
            )
        )
    return variables


@dataclass
class RegleTri:
    """Une règle de tri apprise. Ex. : écarter les champs de réglage des passerelles UG56."""

    cle: str
    description: str
    champs_ecartes: tuple[str, ...] = ()
    points_ecartes: tuple[str, ...] = ()

    def ecarte(self, v: Variable) -> bool:
        return v.champ in self.champs_ecartes or v.point in self.points_ecartes


# Règle apprise sur APPEE Solution (exemple de la maquette) : à confirmer par l'équipe.
REGLE_UG56_REGLAGES = RegleTri(
    cle="ug56.variables-de-reglage",
    description="Champs de réglage des passerelles UG56 : pas utiles en exploitation",
    champs_ecartes=("deltaValue", "maxInterval", "minInterval", "reportableChange", "resolution", "tagValue", "type"),
)


def trier(
    variables: Iterable[Variable],
    equipements: dict[str, list[str]],
    regles: Iterable[RegleTri] = (),
) -> Tri:
    """Trie les variables.

    `equipements` : nom de l'équipement → motifs (sous-chaînes, insensibles à la casse)
    qui désignent ses variables, établis par l'analyse du devis et du dossier client.
    Une variable écartée par une règle apprise l'est avec la raison de la règle.
    Une variable qui ne correspond à aucun équipement n'est pas gardée en silence :
    elle part dans `a_confirmer`, et l'agent pose la question.
    """
    regles = list(regles)
    tri = Tri()
    for v in variables:
        regle = next((r for r in regles if r.ecarte(v)), None)
        if regle:
            tri.decisions.append(Decision(v, False, regle.description))
            continue
        cible = f"{v.device} {v.nom}".lower()
        equipement = next(
            (e for e, motifs in equipements.items() if any(m.lower() in cible for m in motifs)), None
        )
        if equipement:
            tri.decisions.append(Decision(v, True, f"Variable de « {equipement} »", equipement))
        else:
            tri.a_confirmer.append(v)
    return tri


def fichier_import_bacnet(variables: Iterable[Variable]) -> str:
    """Fichier d'import au format BACnet du module (4 colonnes, « ; » final)."""
    lignes = [ENTETE_IMPORT_BACNET]
    for v in variables:
        if ";" in v.nom:
            raise ValueError(f"« ; » dans le nom de variable, à renommer : {v.nom}")
        operation = "ecriture" if v.lecture_ecriture else "lecture"
        lignes.append(f"{v.nom};{operation};;;")
    return "\n".join(lignes) + "\n"


def controler_import(texte: str) -> list[str]:
    """Relit un fichier d'import : même nombre de colonnes partout, pas de guillemets, pas de BOM."""
    erreurs = []
    if texte.startswith("﻿"):
        erreurs.append("Le fichier commence par un BOM")
    if "\r" in texte:
        erreurs.append("Fins de ligne Windows (CRLF) : LF attendu")
    lignes = [l for l in texte.split("\n") if l]
    if not lignes:
        return ["Fichier vide"]
    n = lignes[0].count(";")
    for i, l in enumerate(lignes[1:], start=2):
        if l.count(";") != n:
            erreurs.append(f"Ligne {i} : {l.count(';')} séparateurs au lieu de {n}")
        if '"' in l:
            erreurs.append(f"Ligne {i} : guillemets interdits")
        if not l.endswith(";"):
            erreurs.append(f"Ligne {i} : « ; » final manquant")
    return erreurs
