"""Ce que l'agent fait à chaque passage.

Partie automatique (ce code) :
  1. Scan du bastion : nouveaux modules depuis le dernier passage.
  2. Rapprochement : module = projet Odoo (CSM) = dossier Drive = projet Designer.
  3. Attribution : l'agent ne travaille que sur les projets attribués à sa personne.
  4. Questions : tout ce qui manque ou qui est incertain devient une question.

Partie raisonnée (Claude, avec les skills, voir CLAUDE.md) :
  5. Analyse du dossier client et du devis, tri des variables, rapport.
  6. Après validation : import, construction dans le Designer, vérification.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .connecteurs import Connecteurs
from .etat import Etat
from .modeles import Etape, Projet, Question, Source
from .noms import identifiant, rapprocher
from .questions import poser


@dataclass
class ResultatScan:
    nb_modules: int
    delta: int
    nouveaux: list[str] = field(default_factory=list)
    projets_crees: list[str] = field(default_factory=list)
    sans_projet_odoo: list[str] = field(default_factory=list)
    premier_passage: bool = False


def scanner(etat: Etat, c: Connecteurs, maintenant: str) -> ResultatScan:
    """Compare la liste des modules du bastion à celle du dernier passage.

    La règle de l'équipe est « +1 module = nouveau module ». On compte, et on compare
    aussi les noms : le compte seul ne dit pas lequel est nouveau, et un module
    supprimé en même temps qu'un autre est ajouté laisserait le compte inchangé.

    Au premier passage, rien n'est « nouveau » : on prend les projets CSM d'Odoo
    qui ont déjà un module (les intégrations en cours), sans créer 300 projets.
    """
    modules = c.bastion.modules()
    noms = [m.nom for m in modules]
    premier = not etat.modules_connus
    nouveaux = [] if premier else [n for n in noms if n not in etat.modules_connus]
    res = ResultatScan(len(noms), len(noms) - etat.nb_modules if etat.nb_modules else 0, nouveaux, premier_passage=premier)

    projets_odoo = c.odoo.projets_csm()
    noms_odoo = [p.nom for p in projets_odoo]
    a_examiner = nouveaux
    if premier:
        a_examiner = [n for n in noms if rapprocher(n, noms_odoo).sur]

    for nom_module in a_examiner:
        r = rapprocher(nom_module, noms_odoo)
        projet_odoo = next((p for p in projets_odoo if p.nom == r.trouve), None)
        nom = projet_odoo.nom if projet_odoo else nom_module
        pid = identifiant(nom)
        if pid in etat.projets:
            continue
        p = Projet(
            id=pid,
            nom=nom,
            module=nom_module,
            client=projet_odoo.client if projet_odoo else "",
            responsable=projet_odoo.responsable if projet_odoo else None,
            etape=Etape.DETECTION,
        )
        p.sources.append(Source("ok", "Module bastion", f"{nom_module} · détecté le {maintenant}"))
        if projet_odoo:
            p.sources.append(Source("ok", "Projet Odoo (CSM)", f"« {projet_odoo.nom} »"))
        else:
            res.sans_projet_odoo.append(nom_module)
            p.sources.append(Source("miss", "Projet Odoo (CSM)", "Aucun projet CSM au même nom. Question posée."))
            poser(p, etat.reponses, Question(
                cle="odoo.projet-introuvable",
                titre="À quel projet Odoo correspond ce module ?",
                contexte=(
                    f"Le module « {nom_module} » est nouveau sur le bastion, mais je ne trouve pas de projet CSM "
                    "au même nom dans Odoo."
                    + (f" Noms proches : {', '.join(n for n, _ in r.candidats)}." if r.candidats else "")
                ),
                bloquante=True,
                choix=[n for n, _ in r.candidats],
            ))
        etat.projets[pid] = p
        etat.noter(pid, f"Nouveau module détecté sur le bastion : {nom_module}.")
        res.projets_crees.append(pid)

    etat.modules_connus = noms
    etat.nb_modules = len(noms)
    etat.dernier_scan = maintenant
    return res


def attribuer(etat: Etat, c: Connecteurs, personne: str) -> list[Projet]:
    """Marque les projets attribués à `personne` sur le site d'attribution et les renvoie."""
    attribues = c.attribution.projets_de(personne)
    mes_projets = []
    for p in etat.projets.values():
        r = rapprocher(p.nom, attribues) if attribues else None
        if r and r.sur:
            p.attribue_a = personne
        if p.attribue_a == personne:
            mes_projets.append(p)
    return mes_projets


def preparer(etat: Etat, c: Connecteurs, p: Projet) -> None:
    """Rassemble les sources d'un projet et pose une question pour chaque manque ou doute.

    Ne fait rien d'irréversible : lecture seule.
    """
    deja = {s.nom for s in p.sources}

    # Dossier client sur le Drive
    if "Dossier Drive" not in deja or p.dossier_drive is None:
        r = rapprocher(p.nom, c.drive.dossiers_clients())
        p.sources = [s for s in p.sources if s.nom != "Dossier Drive"]
        if r.sur:
            p.dossier_drive = r.trouve
            fichiers = c.drive.fichiers(r.trouve)
            p.sources.append(Source("ok", "Dossier Drive", f"« {r.trouve} » · {len(fichiers)} fichiers"))
            if not any("plan" in f.nom.lower() for f in fichiers):
                poser(p, etat.reponses, Question(
                    cle="drive.plans-manquants",
                    titre="Pouvez-vous m'envoyer les plans d'étage ?",
                    contexte="Aucun plan dans le dossier client. Sans plan, je ne fais ni les plans SVG ni les synoptiques "
                    "d'implantation. Le reste de l'intégration peut avancer.",
                ))
        elif r.douteux:
            p.sources.append(Source("miss", "Dossier Drive", "Plusieurs dossiers possibles. Question posée."))
            poser(p, etat.reponses, Question(
                cle="drive.dossier-ambigu",
                titre="Quel est le bon dossier client sur le Drive ?",
                contexte=f"Plusieurs dossiers ressemblent à « {p.nom} ».",
                bloquante=True,
                choix=[n for n, _ in r.candidats],
            ))
        else:
            p.sources.append(Source("miss", "Dossier Drive", "Aucun dossier trouvé. Question posée."))
            poser(p, etat.reponses, Question(
                cle="drive.dossier-introuvable",
                titre="Où est le dossier client sur le Drive ?",
                contexte=f"Je n'ai trouvé aucun dossier qui ressemble à « {p.nom} ». Ajoutez-le ou donnez-moi son nom.",
                bloquante=True,
            ))

    # Projet dans le Designer : créé par l'équipe, jamais par l'agent
    r = rapprocher(p.nom, c.designer.projets())
    p.sources = [s for s in p.sources if s.nom != "Projet Designer"]
    q_ou = p.question("designer.ou-creer")
    if q_ou and q_ou.reponse:
        p.projet_designer = q_ou.reponse
        p.sources.append(Source("ok", "Projet Designer", f"Choisi par l'équipe : {q_ou.reponse}"))
    elif r.sur:
        p.projet_designer = r.trouve
        p.sources.append(Source("ok", "Projet Designer", f"« {r.trouve} » créé par l'équipe"))
    else:
        p.sources.append(Source("miss", "Projet Designer", "Pas de projet au même nom. Question posée."))
        poser(p, etat.reponses, Question(
            cle="designer.ou-creer",
            titre="Où créer l'application ?",
            contexte=f"Il n'y a pas de projet « {p.nom} » dans le Designer. L'équipe crée le projet ; "
            "je commence quand je le vois." + (f" Projets proches : {', '.join(n for n, _ in r.candidats)}." if r.candidats else ""),
            bloquante=True,
            choix=[f"Dans le projet existant « {n} »" for n, _ in r.candidats] + [f"Nouveau projet « {p.nom} », créé par l'équipe"],
        ))

    # Variables qui remontent dans le module
    connexions = c.bastion.connexions(p.module)
    p.sources = [s for s in p.sources if s.nom not in ("Connexions du module",)]
    if not connexions or not any(x.nb_variables for x in connexions):
        p.sources.append(Source("miss", "Connexions du module", "Aucune variable ne remonte. Question posée."))
        poser(p, etat.reponses, Question(
            cle="bastion.aucune-variable",
            titre="Aucune variable ne remonte dans le module : pouvez-vous ajouter les équipements ?",
            contexte="Le module n'a pas de connexion, ou ses connexions ne remontent rien. "
            "Vous les ajoutez plus vite que moi : je reprends dès que des variables remontent.",
            bloquante=True,
        ))
    else:
        total = sum(x.nb_variables for x in connexions)
        noms = ", ".join(x.nom for x in connexions)
        p.sources.append(Source("ok", "Connexions du module", f"{len(connexions)} connexion(s) : {noms} · {total} variables"))

    if p.etape == Etape.DETECTION and not p.questions_bloquantes():
        p.etape = Etape.ANALYSE
        etat.noter(p.id, "Sources réunies. Analyse du dossier client et du devis.")


VALIDATIONS = {Etape.VALIDATION_1: Etape.IMPORT, Etape.VALIDATION_2: Etape.CONSTRUCTION}


def peut_valider(p: Projet, qui: str, valideurs: str) -> tuple[bool, str]:
    if p.etape not in VALIDATIONS:
        return False, f"Le projet est à l'étape « {p.etape.libelle} » : rien à valider."
    if p.questions_bloquantes():
        return False, "Des questions bloquantes attendent une réponse."
    ok = {
        "responsable": qui == p.responsable,
        "attribue": qui == p.attribue_a,
        "les_deux": qui in (p.responsable, p.attribue_a),
    }.get(valideurs, False)
    return (ok, "" if ok else f"Réservé au {'responsable du projet' if valideurs == 'responsable' else 'valideur prévu'}.")


def valider(etat: Etat, p: Projet, qui: str, valideurs: str) -> None:
    ok, raison = peut_valider(p, qui, valideurs)
    if not ok:
        raise PermissionError(raison)
    libelle = p.etape.libelle
    p.etape = VALIDATIONS[p.etape]
    etat.noter(p.id, f"{libelle} donnée.", humain=True, par=qui)


def avancer(etat: Etat, p: Projet, fin_de: Etape, activite: str = "") -> None:
    """L'agent a fini une étape qu'il fait seul. Il ne passe jamais une validation ni le déploiement."""
    if fin_de.attend_un_humain:
        raise PermissionError(f"« {fin_de.libelle} » est faite par un humain, pas par l'agent.")
    if p.etape != fin_de:
        raise ValueError(f"Le projet est à « {p.etape.libelle} », pas à « {fin_de.libelle} ».")
    p.etape = Etape(fin_de + 1)
    p.activite = activite
    etat.noter(p.id, f"{fin_de.libelle} : terminée." + (f" {activite}" if activite else ""))


JUSQUA = {"rapport": Etape.VALIDATION_1, "import": Etape.VALIDATION_2, "construction": Etape.DEPLOIEMENT}


def a_faire(etat: Etat, personne: str, projets_max: int | None = None, jusqua: str = "construction") -> list[Projet]:
    """Projets sur lesquels l'agent de `personne` peut travailler maintenant.

    Réglages de la page (Réglages > Mon agent) :
    - projets_max : nombre de projets traités en même temps ; les plus avancés passent d'abord ;
    - jusqua : « rapport » (lecture seule, pour tester), « import » ou « construction ».
    """
    limite = JUSQUA.get(jusqua, Etape.DEPLOIEMENT)
    possibles = [
        p for p in etat.projets.values()
        if p.attribue_a == personne and p.agent_peut_travailler and p.etape < limite
    ]
    possibles.sort(key=lambda p: (-int(p.etape), p.nom))
    return possibles[:projets_max] if projets_max else possibles
