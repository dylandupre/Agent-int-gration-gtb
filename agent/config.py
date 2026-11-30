"""Réglages de l'agent : config/agent.toml, plus la personne dans AGENT_PERSONNE."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]


@dataclass
class Config:
    personne: str
    connecteurs: dict[str, str] = field(default_factory=dict)
    valideurs: str = "responsable"  # "responsable" | "attribue" | "les_deux"
    odoo_domaine: list = field(default_factory=list)
    mails: list[str] = field(default_factory=list)
    etat: Path = RACINE / "travail" / "etat.json"


def charger(chemin: str | os.PathLike | None = None, personne: str | None = None) -> Config:
    f = Path(chemin) if chemin else RACINE / "config" / "agent.toml"
    if not f.exists():
        f = RACINE / "config" / "agent.example.toml"
    d = tomllib.loads(f.read_text(encoding="utf-8"))
    qui = personne or os.environ.get("AGENT_PERSONNE") or d.get("agent", {}).get("personne", "")
    if not qui:
        raise SystemExit(
            "Personne inconnue : mettre AGENT_PERSONNE dans les secrets de l'environnement, "
            "ou [agent] personne dans config/agent.toml."
        )
    return Config(
        personne=qui,
        connecteurs=d.get("connecteurs", {}),
        valideurs=d.get("validation", {}).get("valideurs", "responsable"),
        odoo_domaine=d.get("odoo", {}).get("domaine_projets", []),
        mails=d.get("notifications", {}).get("mails", []),
        etat=RACINE / d.get("agent", {}).get("fichier_etat", "travail/etat.json"),
    )
