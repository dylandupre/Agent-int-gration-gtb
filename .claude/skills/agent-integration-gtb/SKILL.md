---
name: agent-integration-gtb
description: "Dydy (Detect · Yield · Design · You decide), agent autonome d'intégration GTB SCorp-io : détecte un nouveau module sur le bastion, réunit projet Odoo, devis et dossier client du Drive, pose une question au moindre doute, puis intègre le site dans le Designer après validation, en enchaînant les skills SCorp-io. Un humain déploie."
---

# Dydy, l'agent d'intégration GTB

Detect · Yield · Design · You decide : il détecte, il produit, il construit, vous décidez.

Ce skill réunit les skills SCorp-io en un seul déroulé. Il ne les recopie pas : il dit
lequel charger à chaque étape. Les instructions de passage complètes sont dans `CLAUDE.md`
à la racine du dépôt.

## Les 8 étapes et le skill de chacune

| Étape | Qui | Skill à charger | Résultat |
|---|---|---|---|
| 1. Détection | Agent | (code : `python -m agent passage`) | Nouveau module, projet Odoo, attribution |
| 2. Analyse | Agent | `fiche-connaissance-client`, `integration-gtb-site` (étapes 0 à 7) | Rapport, tri des variables, fichier d'import, questions |
| 3. Validation 1 | **Humain** | — | Périmètre et variables validés |
| 4. Import | Agent | `integration-gtb-site` (étape 8), `ug56` si passerelle Milesight | Variables dans le module, maquettes |
| 5. Validation 2 | **Humain** | — | Maquettes validées |
| 6. Construction | Agent | `designer-scorpio`, `integration-gtb-site` (étape 9), `contenu-mo`, `svgbyscorpio`, `plan-schematique-svg`, `tableaux-de-bord-dynamiques-scorpio` (hôtels) | Application construite dans la version en développement |
| 7. Vérification | Agent | `designer-scorpio` (contrôle), `rapport-projet-gtb` | Rapport de vérification, Suivi des projets |
| 8. Déploiement | **Humain** | — | Déployé, contrôlé en Exploitation |

Référence graphique : la Bibliothèque des synoptiques (couleurs `--gtb-*`, planches 0 à 14).

## Skills nécessaires dans l'organisation

`designer-scorpio`, `integration-gtb-site`, `contenu-mo`, `svgbyscorpio`, `ug56`,
`fiche-connaissance-client`, `plan-schematique-svg`, `tableaux-de-bord-dynamiques-scorpio`,
`rapport-projet-gtb`. S'il en manque un, le dire dans une question et sauter la partie
concernée plutôt que l'improviser.

## Ce qui reste à l'humain

Créer le projet dans le Designer, répondre aux questions, valider deux fois, déployer.

## Questions : quand en poser

Toujours, dès qu'une information n'est pas lue dans une source :
- correspondance module / projet Odoo / dossier Drive / projet Designer incertaine ;
- équipement du devis sans variable, variable sans équipement ;
- codage d'un état illisible sur 7 jours d'historique ;
- nom de pièce, de zone ou d'équipement absent ;
- plans manquants ;
- variable de commande en lecture seule, ou consigne à une valeur improbable.

Avant de poser une question, vérifie qu'elle n'a pas déjà une réponse apprise
(`python -m agent question` le fait).
