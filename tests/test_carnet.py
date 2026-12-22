"""Le carnet du montage, joué cellule par cellule comme dans Colab, avec un faux Google Drive."""

import contextlib
import io
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from outils import carnet
from tests.test_usine import lavfi


class Carnet(unittest.TestCase):
    def test_a_jour(self):
        self.assertEqual(carnet.CARNET.read_text(encoding='utf-8'), carnet.texte(), 'Relance : python3 outils/carnet.py')

    def test_du_script_a_la_video(self):
        temporaire = tempfile.TemporaryDirectory()
        self.addCleanup(temporaire.cleanup)
        base = Path(temporaire.name)
        cellules = [''.join(c['source']) for c in json.loads(carnet.texte())['cells'] if c['cell_type'] == 'code']
        montre = []
        colab = types.ModuleType('google.colab')
        colab.drive = types.SimpleNamespace(mount=lambda _: None)
        ecran = types.ModuleType('IPython.display')
        ecran.Video = lambda chemin, **_: chemin
        ecran.display = montre.append
        faux = {'google': types.ModuleType('google'), 'google.colab': colab, 'IPython': types.ModuleType('IPython'), 'IPython.display': ecran}
        # Le carnet doit se servir du code qu'il emporte, pas de celui du dépôt.
        gardes = {nom: module for nom, module in sys.modules.items() if nom.split('.')[0] == 'usine'}
        for nom in gardes:
            del sys.modules[nom]
        espace = {}
        dit = io.StringIO()

        def jouer(rang, **champs):
            code = cellules[rang].replace('/content/drive/MyDrive', str(base / 'drive')).replace('/content', str(base))
            for nom, valeur in champs.items():
                avant = code
                code = '\n'.join(f'{nom} = {valeur!r}' if ligne.startswith(f'{nom} = ') else ligne for ligne in code.split('\n'))
                self.assertNotEqual(avant, code, nom)
            exec(compile(code, f'cellule {rang}', 'exec'), espace)

        chemins = list(sys.path)
        try:
            with mock.patch.dict(sys.modules, faux), contextlib.redirect_stdout(dit), contextlib.redirect_stderr(dit):
                jouer(0)
                self.assertTrue(sys.modules['usine'].__file__.startswith(str(base)))
                jouer(1)
                dossier = base / 'drive/usine-a-video/essai-technique'
                lavfi('color=c=0xFFC25B:s=864x1536', dossier / 'medias/01.png', '-frames:v', '1')
                lavfi('testsrc2=s=448x832:r=24:d=5', dossier / 'medias/02.mp4', '-pix_fmt', 'yuv420p')
                lavfi('color=c=0x93DBCA:s=864x1536', dossier / 'medias/03.png', '-frames:v', '1')
                lavfi('sine=f=400:d=4', dossier / 'fond.wav')

                jouer(4, VIDEO='essai-technique')
                self.assertEqual(montre, [], 'rien ne se monte sans validation')
                jouer(2, VIDEO='essai-technique', TON_PRENOM='Essai', J_AI_TOUT_RELU=True, AUCUNE_PERSONNE_REELLE_NI_FAUX_TEMOIGNAGE=True)
                jouer(3, VIDEO='essai-technique', FICHIER='fond.wav', LICENCE='')
                self.assertIn('licence', dit.getvalue())
                jouer(3, VIDEO='essai-technique', FICHIER='fond.wav', LICENCE='son de synthèse, essai')
                jouer(4, VIDEO='essai-technique')
        finally:
            sys.path[:] = chemins
            for nom in [n for n in sys.modules if n.split('.')[0] == 'usine']:
                del sys.modules[nom]
            sys.modules.update(gardes)
        self.assertEqual(montre, [str(dossier / 'sortie/video.mp4')], dit.getvalue())


if __name__ == '__main__':
    unittest.main()
