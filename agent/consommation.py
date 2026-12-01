"""Mesure des jetons consommés par un passage de Dydy.

Claude Code écrit le journal de chaque session dans
~/.claude/projects/<dossier>/<id de session>.jsonl. Chaque réponse du modèle y porte son
`usage` : jetons d'entrée, de sortie, d'écriture et de lecture du cache. On les additionne
pour la session en cours : c'est la consommation réelle du passage, pas une estimation.

Une même réponse peut apparaître sur plusieurs lignes (une par bloc de contenu), avec le
même `usage` : on la compte une seule fois (clé : requestId, sinon id du message).

Le coût en euros n'est calculé que si les prix sont renseignés (page > Consommation) :
sur un abonnement, le coût réel est l'abonnement, et les jetons montrent l'usage du quota.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

CHAMPS = {
    "input_tokens": "entree",
    "output_tokens": "sortie",
    "cache_creation_input_tokens": "cache_ecriture",
    "cache_read_input_tokens": "cache_lecture",
}


def trouver_journal(session_id: Optional[str] = None, racine: Optional[Path] = None) -> Optional[Path]:
    """Journal de la session en cours (CLAUDE_CODE_SESSION_ID), sinon le plus récent."""
    racine = racine or Path.home() / ".claude" / "projects"
    if not racine.exists():
        return None
    sid = session_id or os.environ.get("CLAUDE_CODE_SESSION_ID")
    if sid:
        trouves = sorted(racine.glob(f"*/{sid}.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
        if trouves:
            return trouves[0]
    tous = sorted(racine.glob("*/*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    return tous[0] if tous else None


def mesurer(journal: Path, depuis: Optional[str] = None) -> dict:
    """Additionne les jetons du journal. `depuis` (horodatage ISO) ignore ce qui précède."""
    par_reponse: dict[str, dict] = {}
    modeles: set[str] = set()
    debut = fin = None
    with open(journal, encoding="utf-8") as f:
        for ligne in f:
            try:
                d = json.loads(ligne)
            except json.JSONDecodeError:
                continue
            msg = d.get("message")
            if not isinstance(msg, dict) or not isinstance(msg.get("usage"), dict):
                continue
            quand = d.get("timestamp")
            if depuis and quand and quand < depuis:
                continue
            cle = d.get("requestId") or msg.get("id") or d.get("uuid")
            par_reponse[cle] = msg["usage"]
            if msg.get("model"):
                modeles.add(msg["model"])
            if quand:
                debut = quand if debut is None or quand < debut else debut
                fin = quand if fin is None or quand > fin else fin
    jetons = {v: 0 for v in CHAMPS.values()}
    for u in par_reponse.values():
        for k, v in CHAMPS.items():
            if isinstance(u.get(k), int):
                jetons[v] += u[k]
    jetons["total"] = sum(jetons.values())
    return {
        "jetons": jetons,
        "reponses": len(par_reponse),
        "modeles": sorted(modeles),
        "debut": debut,
        "fin": fin,
    }


def enregistrement(personne: str, projets: list[str], mesure: dict, version: str) -> dict:
    """Document de la collection « consommation » de la base partagée."""
    maintenant = datetime.now(timezone.utc)
    duree = None
    if mesure.get("debut") and mesure.get("fin"):
        try:
            a = datetime.fromisoformat(mesure["debut"].replace("Z", "+00:00"))
            b = datetime.fromisoformat(mesure["fin"].replace("Z", "+00:00"))
            duree = int((b - a).total_seconds())
        except ValueError:
            pass
    return {
        "id": f"{maintenant:%Y%m%d-%H%M%S}-{personne}"[:120],
        "date": maintenant.astimezone().strftime("%d/%m/%Y %H:%M"),
        "jour": maintenant.astimezone().strftime("%Y-%m-%d"),
        "tri": maintenant.astimezone().strftime("%Y/%m/%d %H:%M"),
        "personne": personne,
        "projets": projets,
        "jetons": mesure["jetons"],
        "reponses": mesure["reponses"],
        "modeles": mesure["modeles"],
        "duree_s": duree,
        "version": version,
    }


def cout(jetons: dict, prix: dict) -> Optional[float]:
    """Coût estimé en euros, ou None si un prix manque. `prix` en € par million de jetons."""
    try:
        return sum(jetons[k] * float(prix[k]) / 1_000_000 for k in CHAMPS.values())
    except (KeyError, TypeError, ValueError):
        return None
