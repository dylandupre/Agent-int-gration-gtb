"""Échange entre l'état local (travail/etat.json) et la base partagée de la page de pilotage.

La base est attachée à la page (artefact claude.ai). Claude la lit et l'écrit avec l'outil
ArtifactData ; ce module ne fait que convertir dans les deux sens.

Organisation de la base :
  projets/<id>        un document par projet (même champs que modeles.Projet)
  reponses/<cle>      réponses apprises « pour tous les sites »
  historique/<id>     un document par événement
  meta/scan           dernier scan du bastion (modules connus, nombre, date)

Les humains écrivent depuis la page : réponses aux questions, validations, pause.
L'agent relit donc toujours la base au début d'un passage, et n'écrit à la fin que les
documents qu'il a changés (fusion projet par projet, jamais d'écrasement global).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .etat import Etat, Evenement
from .modeles import Projet
from .questions import BaseReponses, ReponseApprise


def id_doc(cle: str) -> str:
    """Identifiant de document sûr pour une clé de question (« ug56.variables » → « ug56_variables »)."""
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in cle)[:120]


def id_evenement(e: Evenement) -> str:
    return hashlib.sha1(f"{e.date}|{e.projet}|{e.texte}".encode()).hexdigest()[:16]


def depuis_base(dossier: Path) -> Etat:
    """Construit l'état depuis ce que Claude a lu dans la base avec ArtifactData.

    Disposition attendue (celle d'ArtifactData `list` avec out_dir=<dossier>) :
    <dossier>/projets/*.json, reponses/*.json, historique/*.json, meta/scan.json.
    Accepte aussi projets.json, reponses.json, historique.json et meta.json."""

    def lire(nom, defaut):
        # Disposition produite par ArtifactData (out_dir) : <dossier>/<collection>/<doc_id>.json
        sous = dossier / nom.removesuffix(".json")
        if sous.is_dir():
            docs = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(sous.glob("*.json"))]
            return (docs[0] if docs else defaut) if nom == "meta.json" else docs
        f = dossier / nom
        if not f.exists():
            return defaut
        d = json.loads(f.read_text(encoding="utf-8"))
        # ArtifactData list renvoie des documents {id, data} ; on accepte aussi les données brutes.
        if isinstance(d, list):
            return [x.get("data", x) if isinstance(x, dict) else x for x in d]
        return d.get("data", d) if isinstance(d, dict) else d

    meta = lire("meta.json", {}) or {}
    etat = Etat(
        projets={p["id"]: Projet.depuis_dict(p) for p in lire("projets.json", [])},
        reponses=BaseReponses({r["cle"]: ReponseApprise(**r) for r in lire("reponses.json", [])}),
        historique=sorted(
            (Evenement(**{k: e.get(k) for k in ("date", "projet", "texte", "humain", "par")}) for e in lire("historique.json", [])),
            key=lambda e: _tri_date(e.date),
            reverse=True,
        ),
        modules_connus=meta.get("modules_connus", []),
        nb_modules=meta.get("nb_modules", 0),
        dernier_scan=meta.get("dernier_scan"),
    )
    return etat


def _tri_date(d: str | None) -> str:
    # « 30/11/2026 20:45 » → « 2026/11/30 20:45 » pour trier
    try:
        jour, heure = (d or "").split(" ")
        j, m, a = jour.split("/")
        return f"{a}/{m}/{j} {heure}"
    except ValueError:
        return d or ""


def vers_base(etat: Etat, avant: Etat | None = None) -> list[dict]:
    """Opérations à envoyer à la base (format batch d'ArtifactData : set de documents).

    Avec `avant` (l'état lu au début du passage), seuls les documents changés sont écrits.
    """
    ops: list[dict] = []
    avant = avant or Etat()

    for pid, p in etat.projets.items():
        d = p.vers_dict()
        if pid not in avant.projets or avant.projets[pid].vers_dict() != d:
            ops.append({"op": "set", "collection": "projets", "doc_id": pid, "data": d})

    for cle, r in etat.reponses.reponses.items():
        if cle not in avant.reponses.reponses or avant.reponses.reponses[cle] != r:
            ops.append({"op": "set", "collection": "reponses", "doc_id": id_doc(cle), "data": r.__dict__})

    connus = {id_evenement(e) for e in avant.historique}
    for e in etat.historique:
        i = id_evenement(e)
        if i not in connus:
            ops.append({"op": "set", "collection": "historique", "doc_id": i, "data": {**e.__dict__, "tri": _tri_date(e.date)}})

    from . import __version__

    meta = {"modules_connus": etat.modules_connus, "nb_modules": etat.nb_modules, "dernier_scan": etat.dernier_scan,
            "version": __version__}
    if (avant.modules_connus, avant.nb_modules, avant.dernier_scan) != (etat.modules_connus, etat.nb_modules, etat.dernier_scan):
        ops.append({"op": "set", "collection": "meta", "doc_id": "scan", "data": meta})
    return ops
