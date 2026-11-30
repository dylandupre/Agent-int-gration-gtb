"""Connecteurs vers les vrais services.

Ils lisent leurs clés dans les variables d'environnement (secrets de l'environnement
cloud Claude Code). Une clé absente lève ConnecteurNonConfigure avec la marche à suivre.
Rien n'est écrit en dur : ni adresse, ni identifiant, ni mot de passe.

État de chaque connecteur :
- Odoo        : prêt (API externe XML-RPC standard d'Odoo), à tester avec une clé.
- Bastion     : squelette. Les adresses de l'API du bastion sont à confirmer.
- Attribution : squelette. L'API du site d'attribution est à confirmer.
- Designer    : squelette. L'accès (clé API ou compte dédié) est à définir.
- Drive       : pas de code ici. L'agent lit le Drive avec le connecteur Google Drive
                de Claude (voir CLAUDE.md), pas avec une clé.
"""
from __future__ import annotations

import json
import os
import urllib.request
import xmlrpc.client
from typing import Any

from .base import (
    Connexion,
    ConnecteurNonConfigure,
    Devis,
    LigneDevis,
    Module,
    ProjetOdoo,
)


def _env(*noms: str, service: str) -> list[str]:
    manquants = [n for n in noms if not os.environ.get(n)]
    if manquants:
        raise ConnecteurNonConfigure(
            f"{service} : ajouter {', '.join(manquants)} dans les secrets de l'environnement "
            "Claude Code (voir README, section « Brancher les connecteurs »)."
        )
    return [os.environ[n] for n in noms]


def _http_json(methode: str, url: str, jeton: str, corps: Any = None, texte: bool = False):
    donnees = None if corps is None else (corps if isinstance(corps, bytes) else json.dumps(corps).encode())
    req = urllib.request.Request(url, data=donnees, method=methode)
    req.add_header("Authorization", f"Bearer {jeton}")
    if corps is not None and not isinstance(corps, bytes):
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=60) as r:
        brut = r.read().decode("utf-8")
    return brut if texte else json.loads(brut or "null")


# ------------------------------------------------------------------------ Odoo
class OdooReel:
    """Projets CSM et devis, par l'API externe d'Odoo.

    Secrets : ODOO_URL, ODOO_BASE, ODOO_UTILISATEUR, ODOO_CLE_API.
    Le filtre des projets CSM se règle dans config/agent.toml ([odoo] domaine_projets).
    """

    def __init__(self, domaine_projets: list | None = None):
        self.url, self.base, self.utilisateur, self.cle = _env(
            "ODOO_URL", "ODOO_BASE", "ODOO_UTILISATEUR", "ODOO_CLE_API", service="Odoo"
        )
        self.domaine = domaine_projets or []
        commun = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/common")
        self.uid = commun.authenticate(self.base, self.utilisateur, self.cle, {})
        if not self.uid:
            raise ConnecteurNonConfigure("Odoo : identifiants refusés. Vérifier ODOO_UTILISATEUR et ODOO_CLE_API.")
        self.modeles = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/object")

    def _lire(self, modele: str, domaine: list, champs: list[str]) -> list[dict]:
        return self.modeles.execute_kw(
            self.base, self.uid, self.cle, modele, "search_read", [domaine], {"fields": champs}
        )

    def projets_csm(self) -> list[ProjetOdoo]:
        lignes = self._lire("project.project", self.domaine, ["id", "name", "partner_id", "user_id", "stage_id"])
        nom = lambda v: v[1] if isinstance(v, list) and len(v) > 1 else ""
        return [
            ProjetOdoo(l["id"], l["name"], nom(l.get("partner_id")), nom(l.get("user_id")) or None, nom(l.get("stage_id")))
            for l in lignes
        ]

    def devis(self, projet: ProjetOdoo) -> list[Devis]:
        # Rattachement devis ↔ projet : par le client du projet. À affiner si l'équipe
        # relie les devis aux projets autrement (champ projet sur le devis, étiquette…).
        commandes = self._lire(
            "sale.order", [["partner_id.name", "=", projet.client]], ["id", "name", "state"]
        )
        resultat = []
        for c in commandes:
            lignes = self._lire(
                "sale.order.line", [["order_id", "=", c["id"]]], ["product_id", "name", "product_uom_qty"]
            )
            resultat.append(
                Devis(
                    c["name"],
                    [
                        LigneDevis(
                            (l["product_id"] or [None, ""])[1], l.get("name", ""), l.get("product_uom_qty", 1)
                        )
                        for l in lignes
                    ],
                )
            )
        return resultat


# --------------------------------------------------------------------- Bastion
class BastionReel:
    """Bastion SCorp-io : modules, connexions, export et import de variables.

    Secrets : BASTION_URL, BASTION_JETON.
    À CONFIRMER : les adresses ci-dessous sont des hypothèses. Le bastion n'a peut-être pas
    d'API ; dans ce cas l'agent passe par le navigateur (Playwright), comme le skill ug56,
    avec un compte dédié, et ces méthodes pilotent la page au lieu d'appeler une API.
    """

    def __init__(self):
        self.url, self.jeton = _env("BASTION_URL", "BASTION_JETON", service="Bastion")

    def modules(self) -> list[Module]:
        d = _http_json("GET", f"{self.url}/api/modules", self.jeton)
        return [Module(m["nom"], m.get("client", ""), m.get("categorie", ""), m.get("en_ligne", True), m.get("version", "")) for m in d]

    def connexions(self, module: str) -> list[Connexion]:
        d = _http_json("GET", f"{self.url}/api/modules/{module}/connexions", self.jeton)
        return [Connexion(c["nom"], c.get("statut_ok", True), c.get("nb_variables", 0)) for c in d]

    def exporter_variables(self, module: str, connexion: str) -> str:
        return _http_json("GET", f"{self.url}/api/modules/{module}/connexions/{connexion}/export", self.jeton, texte=True)

    def modele_import(self, module: str, type_import: str) -> str:
        return _http_json("GET", f"{self.url}/api/modules/{module}/import/modele?type={type_import}", self.jeton, texte=True)

    def importer_variables(self, module: str, connexion: str, type_import: str, csv: str) -> None:
        _http_json(
            "POST",
            f"{self.url}/api/modules/{module}/connexions/{connexion}/import?type={type_import}",
            self.jeton,
            csv.encode("utf-8"),
            texte=True,
        )


# ----------------------------------------------------------------- Attribution
class AttributionReel:
    """Site d'attribution des projets (créé par le responsable opérationnel).

    Secrets : ATTRIBUTION_URL, ATTRIBUTION_JETON.
    À CONFIRMER : format de l'API. Hypothèse : GET /api/attributions?personne=<nom>
    renvoie une liste de noms de projets.
    """

    def __init__(self):
        self.url, self.jeton = _env("ATTRIBUTION_URL", "ATTRIBUTION_JETON", service="Site d'attribution")

    def projets_de(self, personne: str) -> list[str]:
        from urllib.parse import quote

        return _http_json("GET", f"{self.url}/api/attributions?personne={quote(personne)}", self.jeton)


# -------------------------------------------------------------------- Designer
class DesignerReel:
    """Designer SCorp-io.

    Secrets : DESIGNER_URL, DESIGNER_CLE_API (ou un compte dédié à l'agent).
    À DÉFINIR avec l'équipe technique. Sans API, l'agent pilote le Designer par le
    navigateur en suivant le skill designer-scorpio.
    """

    def __init__(self):
        self.url, self.cle = _env("DESIGNER_URL", "DESIGNER_CLE_API", service="Designer")

    def projets(self) -> list[str]:
        return [p["name"] for p in _http_json("GET", f"{self.url}/configuration/projects", self.cle)]
