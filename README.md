# Dydy, l'agent d'intégration GTB

**D**etect · **Y**ield · **D**esign · **Y**ou decide : il détecte, il produit, il construit, vous décidez.

Un agent par personne de l'équipe. Chaque agent :

1. **détecte** les nouveaux modules sur le bastion (+1 module = nouveau module) ;
2. **retrouve** le projet CSM dans Odoo, le devis et le dossier client sur le Drive (même nom partout) ;
3. **ne prend que les projets attribués** à sa personne sur le site d'attribution ;
4. **pose une question au moindre doute**, et ne repose jamais une question déjà répondue pour tous les sites ;
5. écrit un **rapport** : ce qu'il va intégrer, avec quelles variables, et pourquoi ;
6. après **validation**, importe les variables dans le module et **construit l'application dans le Designer** ;
7. fait une **vérification globale**. Un humain déploie.

La page de pilotage montre les projets par étape, les questions, la pause par projet et
l'avancement en direct : https://claude.ai/artifact/VcA3e166GsepHHbCXgFQYq
Elle a une **base partagée** : l'équipe y répond, valide et met en pause ; les agents la
lisent au début de chaque passage et y écrivent à la fin.

> État actuel : la page et sa base fonctionnent, avec 3 projets d'exemple (marqués « Exemple »).
> Les sources (bastion, Odoo, Drive, attribution, Designer) sont en **mode démo**.
> Il ne reste qu'à brancher les connecteurs.

## Comment c'est organisé

```
agent/
  pipeline.py        scan du bastion, rapprochement des noms, attribution, questions, étapes
  noms.py            module = projet Odoo = dossier Drive = projet Designer (sinon : question)
  questions.py       questions et réponses apprises (jamais deux fois la même question)
  variables.py       lecture de l'export du module, tri, fichier d'import (format du module)
  etat.py            état partagé de l'équipe (projets, réponses, historique)
  connecteurs/       démo (demo/) ou réels (clés dans les secrets), source par source
CLAUDE.md            ce que fait l'agent à chaque passage (lu par Claude)
.claude/skills/      skill qui enchaîne les skills SCorp-io
prompts/             texte de la tâche planifiée de chaque personne
agent/base.py        échange avec la base partagée de la page
web/                 page de pilotage : entete.html + app.js, assemblées par construire.py en index.html
demo/creer_exemple.py  crée les 3 projets d'exemple (demo/base-exemple.json) avec le vrai code
tests/               tests, en mode démo
```

Le code fait la partie automatique (scan, rapprochement, tri, questions, étapes).
Claude fait la partie qui demande du jugement (lire un dossier client, écrire le rapport,
construire dans le Designer avec les skills).

## Essayer en mode démo

```
python -m agent passage                              # agent de la personne « demo »
python -m agent --personne collegue-demo passage     # agent d'un collègue
python -m agent resume
python -m agent trier --projet chateau-montvillargenne --connexion hangar-UG56 --equipement "Fil pilote=FilPilote"
python -m unittest discover tests
```

Python 3.11 ou plus, sans autre dépendance.

## Un agent par personne

Le code est le même pour tout le monde. Ce qui change, c'est la tâche planifiée et un réglage :

1. Ouvrir une session Claude Code sur ce dépôt.
2. Dans les réglages de l'environnement, ajouter `AGENT_PERSONNE` = son nom, écrit comme sur le site d'attribution.
3. Créer une tâche planifiée avec le texte de `prompts/tache-planifiee.md` (toutes les heures, 7 h à 19 h).

Tous les agents partagent la même page et la même base : projets, questions, réponses apprises,
historique. Une réponse donnée par une personne « pour tous les sites » sert à tous les agents.

## Brancher les connecteurs

Les clés ne vont **jamais** dans le code ni dans le chat. On les ajoute dans les réglages de
l'environnement Claude Code (menu de l'environnement cloud, puis Modifier), en secrets ou en
variables d'environnement. Une nouvelle session les prend en compte. Liste : `.env.example`.

Puis, dans `config/agent.toml` (copie de `config/agent.example.toml`), passer la source de `demo` à `reel`.

| Source | Secrets | État du code | Reste à faire |
|---|---|---|---|
| Odoo | `ODOO_URL`, `ODOO_BASE`, `ODOO_UTILISATEUR`, `ODOO_CLE_API` | Prêt (API externe d'Odoo) | Clé API en lecture seule ; dire comment repérer les projets CSM (`[odoo] domaine_projets`) et comment un devis est relié à un projet |
| Google Drive | aucun | Prêt | Connecter le connecteur Google Drive à Claude ; dire où sont les dossiers clients |
| Bastion | `BASTION_URL`, `BASTION_JETON` | Squelette | Savoir si le bastion a une API. Sinon : compte dédié et pilotage du navigateur |
| Site d'attribution | `ATTRIBUTION_URL`, `ATTRIBUTION_JETON` | Squelette | Format de l'API du site du responsable opérationnel |
| Designer | `DESIGNER_URL`, `DESIGNER_CLE_API` | Squelette | Clé API ou compte dédié à l'agent, avec l'équipe technique |
| Page de pilotage | aucun | **Branchée** | Partager la page à l'équipe (menu Partager), en accès « peut utiliser » pour répondre et valider |

## Outils, consommation et versions (page de pilotage)

- **Outils** : les skills, artefacts, connecteurs et documents que Dydy utilise, par étape
  (catalogue de départ : `agent/outils.json`). On peut en ajouter depuis la page, avec un
  fichier joint (SKILL.md, PDF) ; Dydy les lit au passage suivant. « Utilisé par Dydy » décoché :
  il l'ignore.
- **Consommation** : à la fin de chaque passage, `python -m agent consommation` lit les jetons
  réels dans le journal de la session Claude Code (sans double compte) et les enregistre. La
  page montre le mois, les 30 derniers jours, par personne, par projet, par type de jeton, et
  un coût estimé si les prix sont renseignés.
- **Versions** : numéro dans `agent/__init__.py`, journal dans `CHANGELOG.md`, étiquette Git
  `vX.Y.Z` par version. Chaque passage enregistre sa version.

## Réglages de chaque agent (page > Réglages > Mon agent)

Agent actif, jours et heures de travail, fréquence, projets traités en même temps, jusqu'où
l'agent va seul (rapport, import, construction), prudence des questions, mail de notification.
Enregistrés dans la base (`reglages/<personne>`), lus par l'agent à chaque passage.
« Scanner maintenant » lance un passage tout de suite quand la tâche planifiée est connue
(`trigger_id` dans les réglages) et que le connecteur Claude Code Remote est autorisé.

Dans les réponses aux questions, le bouton « Joindre un document » envoie un fichier (plan,
liste de points…) que l'agent récupère au passage suivant.

## Passer des exemples au réel

Les 3 projets d'exemple portent `demo: true`. Avant le premier vrai passage, demander à Claude :
« supprime de la base de la page tous les documents d'exemple (demo = true) et leur historique ».

## Modifier la page

Modifier `web/app.js` ou `web/entete.html`, lancer `python web/construire.py`, puis demander à
Claude de republier `web/index.html` à la même adresse (sans changer les capacités `db` et `user`).

## Règles de l'agent

- Au moindre doute, il pose une question. Il ne fait rien au hasard.
- Il ne crée pas de projet dans le Designer : l'équipe le crée.
- Il n'intègre qu'après la validation du responsable du projet (réglable dans `[validation]`).
- Il ne déploie jamais.
- Il ne touche pas à un projet en pause.
- Aucune IP, aucun mot de passe, aucun accès dans un rapport, une question ou un commit.

## Points à confirmer avec l'équipe

- Noms exacts des colonnes de l'export d'une connexion (le code accepte plusieurs écritures, voir `variables._COLONNES`).
- Repérage des projets CSM dans Odoo, et lien devis ↔ projet.
- API du bastion et du site d'attribution.
- Accès de l'agent au Designer.
- La règle apprise « variables de réglage UG56 écartées » est un exemple de la démo : à confirmer.
- Validation : aujourd'hui, toute personne qui peut utiliser la page peut valider (son nom est
  enregistré). Pour la réserver au responsable du projet, il faudra relier les comptes Claude
  aux noms d'Odoo (avec le site d'attribution).
