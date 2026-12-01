"""Ligne de commande de l'agent. L'agent (Claude) l'appelle pendant chaque passage.

    python -m agent passage                 scan + attribution + préparation, résumé en JSON
    python -m agent a-faire                 projets sur lesquels l'agent peut travailler
    python -m agent trier ...               tri des variables d'une connexion + fichier d'import
    python -m agent question ...            poser une question (jamais deux fois la même)
    python -m agent repondre ...            enregistrer une réponse humaine
    python -m agent valider ...             validation humaine (réservée au valideur prévu)
    python -m agent avancer ...             l'agent a fini une étape
    python -m agent pause / reprendre ...   mettre un projet en pause
    python -m agent resume                  état lisible de tous les projets

Options communes : --personne (sinon AGENT_PERSONNE), --config (sinon config/agent.toml).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from . import config as cfg
from . import connecteurs, pipeline, variables
from .etat import Etat
from .modeles import Etape, Question
from .questions import poser, repondre


def _maintenant() -> str:
    return datetime.now().strftime("%d/%m/%Y %H:%M")


def _projet(etat: Etat, ident: str):
    if ident in etat.projets:
        return etat.projets[ident]
    from .noms import rapprocher

    r = rapprocher(ident, [p.nom for p in etat.projets.values()])
    if r.sur:
        return next(p for p in etat.projets.values() if p.nom == r.trouve)
    sys.exit(f"Projet introuvable : {ident}")


def _reglages(personne: str, dossier: str = "travail/base") -> dict:
    """Réglages de l'agent écrits depuis la page (collection « reglages », document au nom de la personne)."""
    from .noms import identifiant

    for nom in (identifiant(personne), personne):
        f = Path(dossier) / "reglages" / f"{nom}.json"
        if f.exists():
            return json.loads(f.read_text(encoding="utf-8"))
    return {}


def _a_faire(etat: Etat, personne: str, reglages: dict):
    return pipeline.a_faire(etat, personne, reglages.get("projets_max"), reglages.get("jusqua", "construction"))


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="agent", description="Dydy, l'agent d'intégration GTB")
    ap.add_argument("--personne")
    ap.add_argument("--config")
    sp = ap.add_subparsers(dest="cmd", required=True)

    sp.add_parser("passage")
    sp.add_parser("a-faire")
    sp.add_parser("resume")

    t = sp.add_parser("trier", help="Trier les variables exportées d'une connexion")
    t.add_argument("--projet", required=True)
    t.add_argument("--connexion", required=True)
    t.add_argument("--equipement", action="append", default=[], metavar="NOM=motif1,motif2",
                   help="Équipement et motifs de ses variables, ex. « CTA Salon=AAC20,CTA »")
    t.add_argument("--sortie", default="travail")

    q = sp.add_parser("question")
    q.add_argument("--projet", required=True)
    q.add_argument("--cle", required=True)
    q.add_argument("--titre", required=True)
    q.add_argument("--contexte", required=True)
    q.add_argument("--bloquante", action="store_true")
    q.add_argument("--generale", action="store_true", help="La réponse vaudra pour tous les sites")
    q.add_argument("--choix", action="append", default=[])

    r = sp.add_parser("repondre")
    r.add_argument("--projet", required=True)
    r.add_argument("--cle", required=True)
    r.add_argument("--reponse", required=True)
    r.add_argument("--par")
    r.add_argument("--portee", choices=["site", "general"])

    v = sp.add_parser("valider")
    v.add_argument("--projet", required=True)
    v.add_argument("--par", required=True)

    a = sp.add_parser("avancer")
    a.add_argument("--projet", required=True)
    a.add_argument("--etape", required=True, type=int, help="Numéro de l'étape terminée (0 à 7)")
    a.add_argument("--activite", default="")

    sp.add_parser("version", help="Version de Dydy")
    ou = sp.add_parser("outils", help="Outils que Dydy doit utiliser (catalogue + ajouts de la page)")
    ou.add_argument("--dossier", default="travail/base")
    ou.add_argument("--etape", type=int, help="Seulement ceux d'une étape (1 à 8)")
    co = sp.add_parser("consommation", help="Mesurer les jetons du passage en cours")
    co.add_argument("--projets", default="", help="Projets travaillés pendant le passage, séparés par des virgules")
    co.add_argument("--journal", help="Journal de session à mesurer (sinon la session en cours)")
    co.add_argument("--depuis", help="Horodatage ISO du début du passage")
    co.add_argument("--sortie", default="travail/consommation.json")
    b1 = sp.add_parser("depuis-base", help="Construire travail/etat.json depuis l'export de la base")
    b1.add_argument("--dossier", default="travail/base")
    b2 = sp.add_parser("vers-base", help="Écrire les opérations à envoyer à la base")
    b2.add_argument("--dossier", default="travail/base")
    b2.add_argument("--sortie", default="travail/vers-base.json")

    for nom in ("pause", "reprendre"):
        x = sp.add_parser(nom)
        x.add_argument("--projet", required=True)

    args = ap.parse_args(argv)
    conf = cfg.charger(args.config, args.personne)
    etat = Etat.lire(conf.etat)
    sortie: object = None

    reglages = _reglages(conf.personne)

    if args.cmd == "passage":
        if reglages.get("actif") is False:
            print(json.dumps({"personne": conf.personne, "agent_actif": False}, ensure_ascii=False))
            return
        c = connecteurs.charger(conf.connecteurs, conf.odoo_domaine)
        scan = pipeline.scanner(etat, c, _maintenant())
        mes = pipeline.attribuer(etat, c, conf.personne)
        for p in mes:
            if not p.pause and p.etape <= Etape.ANALYSE:
                pipeline.preparer(etat, c, p)
        sortie = {
            "personne": conf.personne,
            "modules": scan.nb_modules,
            "delta": scan.delta,
            "premier_passage": scan.premier_passage,
            "nouveaux_modules": scan.nouveaux,
            "projets_crees": scan.projets_crees,
            "mes_projets": [p.id for p in mes],
            "a_faire": [{"projet": p.id, "etape": p.etape.libelle} for p in _a_faire(etat, conf.personne, reglages)],
            "reglages": {k: reglages.get(k) for k in ("projets_max", "jusqua", "prudence", "mails", "notif") if k in reglages},
            "questions_ouvertes": {p.id: [q.titre for q in p.questions_ouvertes()] for p in mes if p.questions_ouvertes()},
        }

    elif args.cmd == "a-faire":
        sortie = [{"projet": p.id, "nom": p.nom, "etape": int(p.etape), "libelle": p.etape.libelle}
                  for p in _a_faire(etat, conf.personne, reglages)]

    elif args.cmd == "trier":
        p = _projet(etat, args.projet)
        c = connecteurs.charger(conf.connecteurs, conf.odoo_domaine)
        export = c.bastion.exporter_variables(p.module, args.connexion)
        vs = variables.lire_export(export)
        equipements = {}
        for e in args.equipement:
            nom, _, motifs = e.partition("=")
            equipements[nom.strip()] = [m.strip() for m in motifs.split(",") if m.strip()]
        regles = [variables.REGLE_UG56_REGLAGES] if (r := etat.reponses.connue(variables.REGLE_UG56_REGLAGES.cle)) and r.reponse.lower().startswith("oui") else []
        tri = variables.trier(vs, equipements, regles)
        dossier = Path(args.sortie)
        dossier.mkdir(parents=True, exist_ok=True)
        fichier = dossier / f"import-{p.id}-{args.connexion}.csv"
        contenu = variables.fichier_import_bacnet(tri.gardees)
        fichier.write_text(contenu, encoding="utf-8", newline="\n")
        if tri.a_confirmer:
            poser(p, etat.reponses, Question(
                cle=f"variables.a-confirmer.{args.connexion}",
                titre=f"{len(tri.a_confirmer)} variables de « {args.connexion} » ne correspondent à aucun équipement : je les garde ?",
                contexte="Exemples : " + ", ".join(v.point for v in tri.a_confirmer[:6]),
            ))
        sortie = {
            "fichier_import": str(fichier),
            "controle": variables.controler_import(contenu) or "ok",
            "gardees": len(tri.gardees),
            "ecartees": [{"variable": d.variable.point, "raison": d.raison} for d in tri.ecartees[:50]],
            "nb_ecartees": len(tri.ecartees),
            "a_confirmer": [v.point for v in tri.a_confirmer],
        }

    elif args.cmd == "question":
        p = _projet(etat, args.projet)
        qu = poser(p, etat.reponses, Question(
            cle=args.cle, titre=args.titre, contexte=args.contexte, bloquante=args.bloquante,
            portee="general" if args.generale else "site", choix=args.choix,
        ))
        if qu.reponse:
            sortie = {"deja_repondue": True, "reponse": qu.reponse, "origine": qu.origine}
        else:
            etat.noter(p.id, f"Question posée : {qu.titre}")
            sortie = {"posee": True}

    elif args.cmd == "repondre":
        p = _projet(etat, args.projet)
        qu = repondre(p, etat.reponses, args.cle, args.reponse, args.par, args.portee)
        etat.noter(p.id, f"Réponse : « {qu.titre} » → {qu.reponse}", humain=True, par=args.par)
        sortie = {"ok": True, "apprise": qu.portee == "general"}

    elif args.cmd == "valider":
        p = _projet(etat, args.projet)
        pipeline.valider(etat, p, args.par, conf.valideurs)
        sortie = {"ok": True, "etape": p.etape.libelle}

    elif args.cmd == "avancer":
        p = _projet(etat, args.projet)
        pipeline.avancer(etat, p, Etape(args.etape), args.activite)
        sortie = {"ok": True, "etape": p.etape.libelle}

    elif args.cmd in ("pause", "reprendre"):
        p = _projet(etat, args.projet)
        p.pause = args.cmd == "pause"
        etat.noter(p.id, "Projet mis en pause." if p.pause else "Projet repris.", humain=True)
        sortie = {"ok": True, "pause": p.pause}

    elif args.cmd == "version":
        from . import __version__

        sortie = {"version": __version__}

    elif args.cmd == "outils":
        base = json.loads((Path(__file__).parent / "outils.json").read_text(encoding="utf-8"))
        par_id = {o["id"]: o for o in base}
        for f in sorted((Path(args.dossier) / "outils").glob("*.json")):
            o = json.loads(f.read_text(encoding="utf-8"))
            o = o.get("data", o)
            par_id[o.get("id", f.stem)] = {**par_id.get(o.get("id", f.stem), {}), **o}
        sortie = [o for o in par_id.values()
                  if o.get("actif", True) is not False and (args.etape is None or args.etape in o.get("etapes", []))]

    elif args.cmd == "consommation":
        from . import __version__
        from .consommation import enregistrement, mesurer, trouver_journal

        journal = Path(args.journal) if args.journal else trouver_journal()
        if not journal or not journal.exists():
            sys.exit("Erreur : journal de session introuvable, consommation non mesurée.")
        projets = [p.strip() for p in args.projets.split(",") if p.strip()]
        doc = enregistrement(conf.personne, projets, mesurer(journal, args.depuis), __version__)
        Path(args.sortie).parent.mkdir(parents=True, exist_ok=True)
        Path(args.sortie).write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        sortie = doc

    elif args.cmd == "depuis-base":
        from .base import depuis_base

        etat = depuis_base(Path(args.dossier))
        etat.ecrire(conf.etat)
        (Path(args.dossier) / "etat-initial.json").write_text(
            json.dumps(etat.vers_dict(), ensure_ascii=False), encoding="utf-8")
        sortie = {"projets": len(etat.projets), "reponses": len(etat.reponses.reponses), "historique": len(etat.historique)}

    elif args.cmd == "vers-base":
        from .base import vers_base

        f = Path(args.dossier) / "etat-initial.json"
        avant = Etat.depuis_dict(json.loads(f.read_text(encoding="utf-8"))) if f.exists() else None
        ops = vers_base(etat, avant)
        conso = Path("travail/consommation.json")
        if conso.exists():
            doc = json.loads(conso.read_text(encoding="utf-8"))
            ops.append({"op": "set", "collection": "consommation", "doc_id": doc["id"], "data": doc})
        Path(args.sortie).parent.mkdir(parents=True, exist_ok=True)
        Path(args.sortie).write_text(json.dumps(ops, ensure_ascii=False, indent=1), encoding="utf-8")
        sortie = {"operations": len(ops), "fichier": args.sortie}

    elif args.cmd == "resume":
        lignes = [f"Dernier scan : {etat.dernier_scan or 'jamais'} · {etat.nb_modules} modules"]
        for p in etat.projets.values():
            lignes.append(
                f"- {p.nom} [{p.colonne}] étape {int(p.etape) + 1}/8 {p.etape.libelle}"
                f"{' · EN PAUSE' if p.pause else ''} · attribué à {p.attribue_a or '—'}"
                f" · {len(p.questions_ouvertes())} question(s) ouverte(s)"
            )
        print("\n".join(lignes))

    etat.ecrire(conf.etat)
    if sortie is not None:
        print(json.dumps(sortie, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (connecteurs.ConnecteurNonConfigure, PermissionError, ValueError, KeyError) as e:
        sys.exit(f"Erreur : {e}")
