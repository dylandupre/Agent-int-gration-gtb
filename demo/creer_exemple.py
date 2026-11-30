"""Crée les données d'exemple de la page de pilotage (3 projets fictifs).

    python demo/creer_exemple.py            → demo/base-exemple.json

1. Lance l'agent en mode démo pour deux personnes (« demo » et « collegue-demo ») :
   scan, attribution, préparation, questions. C'est ce que fait le vrai code.
2. Ajoute ce que Claude écrirait en vrai (rapport, avancement de la construction),
   pris dans demo/exemple-contenu.json.
3. Écrit les opérations à envoyer dans la base de la page (format batch d'ArtifactData).
   La page embarque aussi ce fichier pour s'afficher quand la base n'est pas disponible.

Tous les documents portent demo = true : on les supprime avant de passer en réel.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from agent import connecteurs, pipeline  # noqa: E402
from agent.base import vers_base  # noqa: E402
from agent.etat import Etat, Evenement  # noqa: E402
from agent.modeles import Etape, Question, Source  # noqa: E402
from agent.questions import ReponseApprise, poser  # noqa: E402


def main() -> None:
    contenu = json.loads((RACINE / "demo" / "exemple-contenu.json").read_text(encoding="utf-8"))
    etat = Etat()
    c = connecteurs.charger({})
    for r in contenu["reponses"]:
        etat.reponses.reponses[r["cle"]] = ReponseApprise(
            r["cle"], r["titre"], r["reponse"], r["origine"], r.get("repondu_par"), r.get("date"))
    pipeline.scanner(etat, c, "30/11/2026 07:00")
    for personne in ("demo", "collegue-demo"):
        for p in pipeline.attribuer(etat, c, personne):
            pipeline.preparer(etat, c, p)

    for pid, ajout in contenu.items():
        if pid not in etat.projets:
            continue
        p = etat.projets[pid]
        p.etape = Etape(ajout["etape"])
        p.progression = ajout["progression"]
        p.responsable = ajout.get("responsable", p.responsable)
        p.sources = [Source(**s) for s in ajout["sources"]]
        p.questions = []
        for q in ajout["questions"]:
            poser(p, etat.reponses, Question(**q))
        # Question déjà répondue ailleurs : affichée « appliquée ici sans la reposer ».
        if pid == "chateau-montvillargenne":
            poser(p, etat.reponses, Question(
                "ug56.variables-de-reglage", "Variables de réglage des passerelles UG56 : je les écarte ?",
                "deltaValue, maxInterval, minInterval, reportableChange, resolution, tagValue, type.", portee="general"))
        p.rapport = ajout.get("rapport")
        p.construction = ajout.get("construction")
        p.activite = ajout.get("activite", "")
    for e in etat.historique:  # dates fixes : les exemples ne dépendent pas de l'heure du lancement
        e.date = "30/11/2026 07:01"
    for p in etat.projets.values():
        p.demo = True
        p.maj = "30/11/2026 08:12"
    etat.historique = [Evenement(**e) for e in contenu["historique"]] + etat.historique

    ops = vers_base(etat)
    sortie = RACINE / "demo" / "base-exemple.json"
    sortie.write_text(json.dumps(ops, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(ops)} documents écrits dans {sortie.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
