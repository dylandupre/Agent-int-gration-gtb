"""Assemble la page de pilotage publiée : web/index.html.

    python web/construire.py

entete.html (titre, styles) + app.js (logique) + demo/base-exemple.json (exemples affichés
quand la base n'est pas disponible). Relancer après chaque modification de l'un des trois.
"""
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
entete = (RACINE / "web" / "entete.html").read_text(encoding="utf-8")
app = (RACINE / "web" / "app.js").read_text(encoding="utf-8")
exemple = (RACINE / "demo" / "base-exemple.json").read_text(encoding="utf-8").replace("<", "\\u003c")
page = f'{entete.rstrip()}\n\n<div id="app"></div>\n\n<script>\nconst EXEMPLE={exemple};\n{app}</script>\n'
(RACINE / "web" / "index.html").write_text(page, encoding="utf-8")
print(f"web/index.html : {len(page) // 1024} Ko")
