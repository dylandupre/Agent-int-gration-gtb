"""Assemble la page de pilotage publiée : web/index.html.

    python web/construire.py

entete.html (titre, styles) + app.js et suivi.js (logique) + demo/base-exemple.json (exemples
affichés quand la base n'est pas disponible) + la version (agent/__init__.py), le journal des
versions (CHANGELOG.md) et le catalogue des outils (agent/outils.json). Relancer après chaque modification de l'un des trois.
"""
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
entete = (RACINE / "web" / "entete.html").read_text(encoding="utf-8")
import json
import re

app = (RACINE / "web" / "app.js").read_text(encoding="utf-8") + "\n" + (RACINE / "web" / "suivi.js").read_text(encoding="utf-8")
version = re.search(r'__version__ = "([^"]+)"', (RACINE / "agent" / "__init__.py").read_text(encoding="utf-8")).group(1)
nouveautes = []
for bloc in re.split(r"^## ", (RACINE / "CHANGELOG.md").read_text(encoding="utf-8"), flags=re.M)[1:]:
    tete, *reste = bloc.strip().split("\n")
    v, _, date = tete.partition(" · ")
    nouveautes.append({"version": v.strip(), "date": date.strip(), "lignes": [l[2:].strip() for l in reste if l.startswith("- ")]})
outils = json.loads((RACINE / "agent" / "outils.json").read_text(encoding="utf-8"))
donnees = "".join(f"const {nom}={json.dumps(val, ensure_ascii=False)};\n" for nom, val in
                  (("VERSION", version), ("NOUVEAUTES", nouveautes), ("OUTILS_BASE", outils))).replace("<", "\\u003c")
exemple = (RACINE / "demo" / "base-exemple.json").read_text(encoding="utf-8").replace("<", "\\u003c")
page = f'{entete.rstrip()}\n\n<div id="app"></div>\n\n<script>\nconst EXEMPLE={exemple};\n{donnees}{app}</script>\n'
(RACINE / "web" / "index.html").write_text(page, encoding="utf-8")
print(f"web/index.html : {len(page) // 1024} Ko")
