"""Tests de l'agent, en mode démo. Lancer : python -m unittest discover tests"""
from __future__ import annotations

import unittest

from agent import connecteurs, pipeline, variables
from agent.etat import Etat
from agent.modeles import Etape, Projet, Question
from agent.noms import rapprocher, score
from agent.questions import poser, repondre


def demo():
    return connecteurs.charger({})


class Noms(unittest.TestCase):
    def test_module_et_projet_odoo(self):
        self.assertGreaterEqual(score("cowool-chateau-de-montviallargenne-crear", "Château de Montvillargenne"), 0.86)

    def test_ordre_des_mots(self):
        self.assertTrue(rapprocher("melun-cinema-module-1", ["Cinéma Melun", "Beaumier Val Thorens"]).sur)

    def test_un_seul_mot_commun_donne_une_question(self):
        r = rapprocher("Cinéma Melun", ["Melun", "Beaumier Val Thorens"])
        self.assertFalse(r.sur)
        self.assertTrue(r.douteux)

    def test_rien_de_proche(self):
        r = rapprocher("Cinéma Melun", ["Beaumier Val Thorens"])
        self.assertFalse(r.sur)
        self.assertFalse(r.douteux)


class Scan(unittest.TestCase):
    def test_premier_passage_ne_cree_que_les_projets_odoo(self):
        etat = Etat()
        res = pipeline.scanner(etat, demo(), "30/11")
        self.assertTrue(res.premier_passage)
        self.assertEqual(sorted(res.projets_crees), ["beaumier-val-thorens", "chateau-montvillargenne", "cinema-melun"])

    def test_un_nouveau_module_est_detecte(self):
        etat = Etat()
        c = demo()
        pipeline.scanner(etat, c, "30/11")
        etat.modules_connus.remove("beaumier-val-thorens")
        etat.nb_modules -= 1
        del etat.projets["beaumier-val-thorens"]
        res = pipeline.scanner(etat, c, "01/12")
        self.assertEqual(res.nouveaux, ["beaumier-val-thorens"])
        self.assertEqual(res.delta, 1)
        self.assertIn("beaumier-val-thorens", etat.projets)

    def test_module_sans_projet_odoo_pose_une_question_bloquante(self):
        etat = Etat()
        c = demo()
        pipeline.scanner(etat, c, "30/11")
        etat.modules_connus.remove("appee-lvmh-eole")
        res = pipeline.scanner(etat, c, "01/12")
        self.assertEqual(res.sans_projet_odoo, ["appee-lvmh-eole"])
        p = etat.projets["appee-lvmh-eole"]
        self.assertTrue(p.questions_bloquantes())


class Attribution(unittest.TestCase):
    def test_chacun_ses_projets(self):
        etat = Etat()
        c = demo()
        pipeline.scanner(etat, c, "30/11")
        mes = {p.id for p in pipeline.attribuer(etat, c, "demo")}
        autres = {p.id for p in pipeline.attribuer(etat, c, "collegue-demo")}
        self.assertEqual(mes, {"chateau-montvillargenne", "beaumier-val-thorens"})
        self.assertEqual(autres, {"cinema-melun"})


class Preparation(unittest.TestCase):
    def setUp(self):
        self.etat = Etat()
        self.c = demo()
        pipeline.scanner(self.etat, self.c, "30/11")

    def test_projet_complet_passe_en_analyse(self):
        p = self.etat.projets["beaumier-val-thorens"]
        pipeline.preparer(self.etat, self.c, p)
        self.assertEqual(p.etape, Etape.ANALYSE)
        self.assertEqual(p.questions_ouvertes(), [])

    def test_plans_manquants_question_non_bloquante(self):
        p = self.etat.projets["chateau-montvillargenne"]
        pipeline.preparer(self.etat, self.c, p)
        self.assertEqual([q.cle for q in p.questions_ouvertes()], ["drive.plans-manquants"])
        self.assertEqual(p.etape, Etape.ANALYSE)

    def test_melun_bloque_avec_ses_questions(self):
        p = self.etat.projets["cinema-melun"]
        pipeline.preparer(self.etat, self.c, p)
        cles = {q.cle for q in p.questions_bloquantes()}
        self.assertEqual(cles, {"drive.dossier-introuvable", "designer.ou-creer", "bastion.aucune-variable"})
        self.assertEqual(p.colonne, "bloque")
        self.assertIn("Dans le projet existant « Melun »", p.question("designer.ou-creer").choix)
        self.assertFalse(p.agent_peut_travailler)


class Questions(unittest.TestCase):
    def test_reponse_generale_jamais_reposee(self):
        etat = Etat()
        a, b = Projet("a", "Site A", "m-a"), Projet("b", "Site B", "m-b")
        poser(a, etat.reponses, Question("cle.x", "Question ?", "contexte", portee="general"))
        repondre(a, etat.reponses, "cle.x", "Oui", par="demo", portee="general")
        q = poser(b, etat.reponses, Question("cle.x", "Question ?", "contexte", portee="general"))
        self.assertEqual(q.reponse, "Oui")
        self.assertEqual(q.origine, "Site A")
        self.assertEqual(b.questions_ouvertes(), [])

    def test_reponse_de_site_non_partagee(self):
        etat = Etat()
        a, b = Projet("a", "Site A", "m-a"), Projet("b", "Site B", "m-b")
        poser(a, etat.reponses, Question("cle.y", "Q ?", "c"))
        repondre(a, etat.reponses, "cle.y", "Non")
        q = poser(b, etat.reponses, Question("cle.y", "Q ?", "c"))
        self.assertIsNone(q.reponse)

    def test_meme_question_pas_posee_deux_fois_sur_un_site(self):
        etat = Etat()
        a = Projet("a", "Site A", "m-a")
        poser(a, etat.reponses, Question("cle.z", "Q ?", "c"))
        poser(a, etat.reponses, Question("cle.z", "Q ?", "c"))
        self.assertEqual(len(a.questions), 1)


class Validation(unittest.TestCase):
    def projet(self):
        return Projet("a", "Site A", "m", responsable="resp", attribue_a="moi", etape=Etape.VALIDATION_1)

    def test_seul_le_responsable_valide(self):
        etat, p = Etat(), self.projet()
        with self.assertRaises(PermissionError):
            pipeline.valider(etat, p, "moi", "responsable")
        pipeline.valider(etat, p, "resp", "responsable")
        self.assertEqual(p.etape, Etape.IMPORT)

    def test_question_bloquante_empeche_la_validation(self):
        etat, p = Etat(), self.projet()
        p.questions.append(Question("q", "Q ?", "c", bloquante=True))
        self.assertFalse(pipeline.peut_valider(p, "resp", "responsable")[0])

    def test_l_agent_ne_deploie_jamais(self):
        etat, p = Etat(), self.projet()
        p.etape = Etape.DEPLOIEMENT
        with self.assertRaises(PermissionError):
            pipeline.avancer(etat, p, Etape.DEPLOIEMENT)

    def test_l_agent_ne_passe_pas_une_validation(self):
        etat, p = Etat(), self.projet()
        with self.assertRaises(PermissionError):
            pipeline.avancer(etat, p, Etape.VALIDATION_1)

    def test_pause(self):
        p = Projet("a", "Site A", "m", attribue_a="moi", etape=Etape.ANALYSE)
        self.assertTrue(p.agent_peut_travailler)
        p.pause = True
        self.assertFalse(p.agent_peut_travailler)


class Reglages(unittest.TestCase):
    def test_projets_max_et_mode_test(self):
        etat = Etat()
        a = Projet("a", "Site A", "m", attribue_a="moi", etape=Etape.ANALYSE)
        b = Projet("b", "Site B", "m", attribue_a="moi", etape=Etape.CONSTRUCTION)
        c = Projet("c", "Site C", "m", attribue_a="moi", etape=Etape.IMPORT)
        etat.projets = {"a": a, "b": b, "c": c}
        self.assertEqual([p.id for p in pipeline.a_faire(etat, "moi", projets_max=2)], ["b", "c"])
        self.assertEqual([p.id for p in pipeline.a_faire(etat, "moi", jusqua="rapport")], ["a"])
        self.assertEqual([p.id for p in pipeline.a_faire(etat, "moi", jusqua="import")], ["c", "a"])


class Variables(unittest.TestCase):
    def export(self):
        return demo().bastion.exporter_variables("cowool-chateau-de-montviallargenne-crear", "hangar-UG56")

    def test_lecture_export(self):
        vs = variables.lire_export(self.export())
        self.assertEqual(len(vs), 190)
        self.assertEqual(vs[0].champ, "deltaValue")

    def test_tri_avec_regle_apprise(self):
        vs = variables.lire_export(self.export())
        tri = variables.trier(vs, {"Fil pilote": ["FilPilote"]}, [variables.REGLE_UG56_REGLAGES])
        self.assertEqual(len(tri.gardees), 42)  # presentValue + status pour 21 zones
        self.assertEqual(len(tri.ecartees), 147)
        self.assertEqual([v.point for v in tri.a_confirmer], ["ScorpioConnectModule"])

    def test_fichier_import_conforme(self):
        ex = demo().bastion.exporter_variables("cowool-chateau-de-montviallargenne-crear", "ISMA-CTA-SalonDebussy")
        vs = variables.lire_export(ex)
        f = variables.fichier_import_bacnet(vs)
        self.assertEqual(variables.controler_import(f), [])
        self.assertIn("/BACNET_ConsigneTemperature/present-value;ecriture;;;", f)
        self.assertIn("/BACNET_TempSoufflage/present-value;lecture;;;", f)

    def test_point_virgule_dans_un_nom_refuse(self):
        with self.assertRaises(ValueError):
            variables.fichier_import_bacnet([variables.Variable("d", "/a;b/present-value")])


class Sauvegarde(unittest.TestCase):
    def test_aller_retour(self):
        etat = Etat()
        c = demo()
        pipeline.scanner(etat, c, "30/11")
        pipeline.preparer(etat, c, etat.projets["cinema-melun"])
        relu = Etat.depuis_dict(etat.vers_dict())
        self.assertEqual(relu.vers_dict(), etat.vers_dict())
        self.assertEqual(relu.projets["cinema-melun"].colonne, "bloque")


class Base(unittest.TestCase):
    def test_aller_retour_par_la_base(self):
        import json, tempfile
        from pathlib import Path
        from agent.base import depuis_base, vers_base

        etat = Etat()
        c = demo()
        pipeline.scanner(etat, c, "30/11/2026 08:00")
        for p in pipeline.attribuer(etat, c, "demo"):
            pipeline.preparer(etat, c, p)
        ops = vers_base(etat)
        with tempfile.TemporaryDirectory() as d:
            par_coll = {}
            for o in ops:
                par_coll.setdefault(o["collection"], []).append({"id": o["doc_id"], "data": o["data"]})
            for coll, docs in par_coll.items():
                nom = "meta.json" if coll == "meta" else f"{coll}.json"
                contenu = docs[0] if coll == "meta" else docs
                Path(d, nom).write_text(json.dumps(contenu, ensure_ascii=False))
            relu = depuis_base(Path(d))
        self.assertEqual(set(relu.projets), set(etat.projets))
        self.assertEqual(relu.nb_modules, etat.nb_modules)
        self.assertEqual(vers_base(relu, relu), [])  # rien de changé : rien à écrire

    def test_seuls_les_changements_sont_ecrits(self):
        from agent.base import vers_base

        etat = Etat()
        pipeline.scanner(etat, demo(), "30/11/2026 08:00")
        avant = Etat.depuis_dict(etat.vers_dict())
        etat.projets["cinema-melun"].pause = True
        ops = vers_base(etat, avant)
        self.assertEqual([(o["collection"], o["doc_id"]) for o in ops], [("projets", "cinema-melun")])


class Consommation(unittest.TestCase):
    def test_mesure_sans_double_compte(self):
        import json, tempfile
        from pathlib import Path
        from agent.consommation import cout, enregistrement, mesurer

        u = {"input_tokens": 10, "output_tokens": 200, "cache_creation_input_tokens": 1000, "cache_read_input_tokens": 5000}
        lignes = [
            {"requestId": "r1", "timestamp": "2026-12-02T08:00:00Z", "message": {"id": "m1", "model": "claude-x", "usage": u}},
            {"requestId": "r1", "timestamp": "2026-12-02T08:00:01Z", "message": {"id": "m1", "model": "claude-x", "usage": u}},
            {"requestId": "r2", "timestamp": "2026-12-02T08:05:00Z", "message": {"id": "m2", "model": "claude-x", "usage": u}},
            {"type": "user", "message": {"content": "bonjour"}},
            "ligne cassée",
        ]
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "s.jsonl")
            f.write_text("\n".join(json.dumps(l) if isinstance(l, dict) else l for l in lignes))
            m = mesurer(f)
            self.assertEqual(m["reponses"], 2)
            self.assertEqual(m["jetons"]["sortie"], 400)
            self.assertEqual(m["jetons"]["total"], 2 * 6210)
            self.assertEqual(mesurer(f, depuis="2026-12-02T08:01:00Z")["reponses"], 1)
            doc = enregistrement("demo", ["a"], m, "0.4.0")
            self.assertEqual(doc["duree_s"], 300)
            self.assertEqual(doc["version"], "0.4.0")
        prix = {"entree": 3, "sortie": 15, "cache_ecriture": 3.75, "cache_lecture": 0.3}
        self.assertAlmostEqual(cout({"entree": 1_000_000, "sortie": 0, "cache_ecriture": 0, "cache_lecture": 0}, prix), 3.0)
        self.assertIsNone(cout(m["jetons"], {"entree": 3}))

    def test_catalogue_des_outils(self):
        import json
        from pathlib import Path

        outils = json.loads(Path("agent/outils.json").read_text(encoding="utf-8"))
        ids = [o["id"] for o in outils]
        self.assertEqual(len(ids), len(set(ids)))
        for o in outils:
            self.assertIn(o["type"], {"skill", "artefact", "connecteur", "document"})
            self.assertTrue(all(1 <= e <= 8 for e in o["etapes"]))
            self.assertTrue(o.get("lien", "https://").startswith("https://"))


if __name__ == "__main__":
    unittest.main()
