"""La demande de b-rolls écrite par l'application, et le carnet 4 joué cellule par cellule, avec un faux Drive et de faux modèles."""

import base64
import contextlib
import io
import json
import sys
import tempfile
import types
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest import mock

from outils import carnet, carnets_ia
from usine import demande
from usine.demande import DemandeRefusee, lire_demande

# Écrit par l'application elle-même (moteur/demande.js, enBloc) : si l'un des deux côtés change de format, cet essai tombe.
BLOC = (carnet.RACINE / 'exemples/demande-b-rolls.txt').read_text(encoding='utf-8')


def bloc(contenu):
    serreur = zlib.compressobj(9, zlib.DEFLATED, -15)
    serre = serreur.compress(json.dumps(contenu).encode()) + serreur.flush()
    return f"BROLLS1.{zlib.crc32(serre):08x}.{base64.urlsafe_b64encode(serre).decode().rstrip('=')}"


class Lire(unittest.TestCase):
    def setUp(self):
        self.bonne = lire_demande(BLOC)

    def refuse(self, motif, **change):
        with self.assertRaisesRegex(DemandeRefusee, motif):
            lire_demande(bloc({**self.bonne, **change}))

    def test_le_bloc_de_l_application(self):
        self.assertEqual([i['id'] for i in self.bonne['images']], ['bressai0-01-souvenir-1', 'bressai0-02-attente-2', 'bressai0-03-solitude-3'])
        self.assertEqual([i['anime'] for i in self.bonne['images']], [False, False, True])
        self.assertTrue(all(i['description'].endswith('warm brown and gold color palette') for i in self.bonne['images']))
        self.assertEqual(lire_demande(f'  {BLOC[:80]}\n{BLOC[80:]} '), self.bonne, 'un retour à la ligne en trop ne casse rien')
        self.assertEqual(lire_demande(json.dumps(self.bonne)), self.bonne)

    def test_sans_validation_rien_ne_se_fabrique(self):
        for quand in (None, '', 'oui', 12, '2026-12-24', '2099-01-01T00:00:00Z'):
            with self.subTest(quand):
                self.refuse('pas validée', valide_le=quand)
        sans = {k: v for k, v in self.bonne.items() if k != 'valide_le'}
        with self.assertRaisesRegex(DemandeRefusee, 'pas validée'):
            lire_demande(bloc(sans))

    def test_un_bout_qui_manque_se_voit(self):
        for coupe in (BLOC[:-20], BLOC[:200], BLOC.replace('BROLLS1.', 'BROLLS1.f'), 'BROLLS1', 'BROLLS1.zz.@@'):
            with self.subTest(coupe[:30]), self.assertRaisesRegex(DemandeRefusee, 'manque un bout'):
                lire_demande(coupe)
        with self.assertRaisesRegex(DemandeRefusee, 'Copier la demande'):
            lire_demande('Bonjour, voici mes images')
        with self.assertRaisesRegex(DemandeRefusee, 'trop ancien'):
            lire_demande('BROLLS2.00.aa')
        with self.assertRaisesRegex(DemandeRefusee, 'trop long'):
            lire_demande('a' * 300_000)

    def test_une_demande_bricolee_est_refusee(self):
        image = self.bonne['images'][0]
        for change in (
            {'id': '../../autre'}, {'id': 'brautre0-01-souvenir-1'}, {'id': None},
            {'description': 'Une phrase accentuée, warm brown and gold color palette'},
            {'description': 'A window under the rain at night, cinematic'},
            {'graine': '12'}, {'graine': -1}, {'graine': True}, {'mouvement': 'rm -rf /'},
        ):
            with self.subTest(change), self.assertRaises(DemandeRefusee):
                lire_demande(bloc({**self.bonne, 'images': [{**image, **change}]}))
        self.refuse('1 à 60', images=[])
        self.refuse('1 à 60', images=[{**image, 'id': f'bressai0-{i:02d}-souvenir-1'} for i in range(61)])
        self.refuse('bon nom', images=[image, image])
        self.refuse('abîmée', id='../x')
        self.refuse('abîmée', format=[4000, 4000])
        # Une bombe : quelques octets qui en deviendraient des millions.
        serreur = zlib.compressobj(9, zlib.DEFLATED, -15)
        serre = serreur.compress(b'{' + b' ' * 50_000_000) + serreur.flush()
        with self.assertRaises(DemandeRefusee):
            lire_demande(f"BROLLS1.{zlib.crc32(serre):08x}.{base64.urlsafe_b64encode(serre).decode()}")


class FausseImage:
    def __init__(self, moyenne=(120, 90, 60), etendue=(5, 240), octets=b'\xff\xd8\xff image'):
        self.moyenne, self.etendue, self.octets = moyenne, etendue, octets

    def convert(self, _): return self
    def getextrema(self): return self.etendue
    def resize(self, *_): return self
    def getpixel(self, _): return self.moyenne
    def thumbnail(self, _): return None
    def save(self, ou, *_, **__): ou.write(self.octets) if hasattr(ou, 'write') else Path(ou).write_bytes(self.octets)


class CarnetBRolls(unittest.TestCase):
    def setUp(self):
        temporaire = tempfile.TemporaryDirectory()
        self.addCleanup(temporaire.cleanup)
        self.base = Path(temporaire.name)
        (self.base / 'tmp').mkdir()
        self.code = [''.join(c['source']) for c in json.loads(carnets_ia.carnet_brolls())['cells'] if c['cell_type'] == 'code']
        self.recus, self.installe, self.appels = [], [], []

    def test_a_jour_et_lisible(self):
        ecrit = (carnet.RACINE / 'colab' / carnets_ia.BROLLS).read_text(encoding='utf-8')
        self.assertEqual(ecrit, carnets_ia.carnet_brolls(), 'Relance : python3 outils/carnets_ia.py')
        for rang, source in enumerate(self.code):
            compile(source, f'cellule {rang}', 'exec')

    def tout_executer(self, colle='', modele=None, chargeurs=None, clips=None):
        """« Tout exécuter » : les cellules dans l'ordre, et la première qui s'arrête arrête le reste. Rend ce qui s'est affiché."""
        rien = types.SimpleNamespace
        torch = types.ModuleType('torch')
        torch.cuda = rien(is_available=lambda: True, empty_cache=lambda: None, get_device_properties=lambda _: rien(name='Fausse T4', total_memory=16e9))
        torch.no_grad = lambda: lambda f: f
        colab = types.ModuleType('google.colab')
        colab.drive, colab.files = rien(mount=lambda _: None), rien(download=self.recus.append)
        ecran, pil = types.ModuleType('IPython.display'), types.ModuleType('PIL')
        ecran.HTML, ecran.display = str, lambda _: None
        pil.Image = rien(open=lambda _: FausseImage())
        hub, constantes = types.ModuleType('huggingface_hub'), types.ModuleType('huggingface_hub.constants')
        constantes.HF_HUB_CACHE = str(self.base / 'cache')
        faux = {'torch': torch, 'google': types.ModuleType('google'), 'google.colab': colab, 'IPython': types.ModuleType('IPython'),
                'IPython.display': ecran, 'PIL': pil, 'huggingface_hub': hub, 'huggingface_hub.constants': constantes}
        espace, dit = {}, io.StringIO()
        with mock.patch.dict(sys.modules, faux), mock.patch('subprocess.run', lambda *a, **_: self.installe.append(a)), contextlib.redirect_stdout(dit):
            try:
                for rang, source in enumerate(self.code):
                    source = source.replace('/content/drive/MyDrive', str(self.base / 'drive')).replace('"/tmp"', repr(str(self.base / 'tmp')))
                    if rang == 0:
                        lignes = source.split('\n')
                        self.assertEqual(sum(l.startswith('DEMANDE = ') for l in lignes), 1)
                        source = '\n'.join(f'DEMANDE = {colle!r}' if l.startswith('DEMANDE = ') else f'MODELE = {modele!r}' if modele and l.startswith('MODELE = ') else l for l in lignes)
                    if rang == 4 and clips:
                        source = source.replace('A_FAIRE = [dict(', 'animer_tout = CLIPS\nA_FAIRE = [dict(')
                        espace['CLIPS'] = lambda: clips(espace)
                    exec(compile(source, f'cellule {rang}', 'exec'), espace)
                    if rang == 2:
                        espace['CHARGEURS'] = {nom: (lambda nom=nom, f=f: self.appels.append(nom) or f) for nom, f in (chargeurs or {}).items()}
            except SystemExit as arret:
                print('ARRÊT :', arret, file=dit)
        return dit.getvalue()

    def dossier(self): return self.base / 'drive/usine-a-video/b-rolls/bressai0'

    @staticmethod
    def clip(espace):
        for plan in espace['A_FAIRE']:
            (espace['DOSSIER'] / f"{plan['id']}.mp4").write_bytes(b'clip')

    def test_de_la_demande_au_zip(self):
        bien = lambda description, graine: FausseImage()
        dit = self.tout_executer(BLOC, chargeurs={'FLUX.2 klein': bien, 'Z-Image-Turbo': bien}, clips=self.clip)
        self.assertNotIn('ARRÊT', dit)
        self.assertEqual(self.appels, ['FLUX.2 klein'], 'le plus beau d’abord, et lui seul')
        self.assertEqual(len(self.recus), 1)
        with zipfile.ZipFile(self.recus[0]) as z:
            self.assertEqual(z.namelist(), ['bressai0-01-souvenir-1.jpg', 'bressai0-02-attente-2.jpg', 'bressai0-03-solitude-3.jpg', 'bressai0-03-solitude-3.mp4'])
            self.assertTrue(all(i.compress_type == zipfile.ZIP_STORED for i in z.infolist()))
        self.assertTrue((self.dossier() / 'b-rolls-bressai0.zip').exists())
        self.assertIn('FLUX.2 klein', (self.dossier() / 'journal-ia.csv').read_text(encoding='utf-8-sig'))
        self.assertEqual(list(self.dossier().glob('*.part')), [])

        # Recoller la même demande ne recharge rien : le .zip repart, c'est tout.
        self.appels.clear(), self.installe.clear()
        self.assertNotIn('ARRÊT', self.tout_executer(BLOC))
        self.assertEqual((self.appels, self.installe, len(self.recus)), ([], [], 2))
        # Et une case vide n'a plus rien à reprendre.
        self.assertIn('Rien à reprendre', self.tout_executer(''))

    def test_une_demande_non_validee_arrete_tout(self):
        sans = {k: v for k, v in lire_demande(BLOC).items() if k != 'valide_le'}
        dit = self.tout_executer(bloc(sans), chargeurs={'FLUX.2 klein': lambda *_: self.fail('rien ne doit se fabriquer')})
        self.assertIn('pas validée', dit)
        self.assertFalse((self.base / 'drive').exists())
        # Même glissée dans le Drive, elle n'est jamais reprise.
        self.dossier().mkdir(parents=True)
        (self.dossier() / 'demande.json').write_text(json.dumps(sans))
        self.assertIn('Rien à reprendre', self.tout_executer(''))

    def test_reprise_apres_une_coupure(self):
        faites = []

        def coupe(description, graine):
            if len(faites) == 1:
                raise SystemExit('Google coupe')
            faites.append(graine)
            return FausseImage()

        self.assertIn('Google coupe', self.tout_executer(BLOC, chargeurs={'FLUX.2 klein': coupe}))
        self.assertEqual(self.recus, [])
        reprises = []
        dit = self.tout_executer('', chargeurs={'FLUX.2 klein': lambda d, g: reprises.append(g) or FausseImage()}, clips=self.clip)
        self.assertNotIn('ARRÊT', dit)
        self.assertEqual(len(reprises), 2, 'la première image n’est pas refaite')
        self.assertEqual(len(self.recus), 1)

    def test_le_second_modele_prend_le_relais(self):
        def trop_petit(description, graine):
            raise RuntimeError('CUDA out of memory')
        dit = self.tout_executer(BLOC, chargeurs={'FLUX.2 klein': trop_petit, 'Z-Image-Turbo': lambda d, g: FausseImage()}, clips=self.clip)
        self.assertEqual(self.appels, ['FLUX.2 klein', 'Z-Image-Turbo'])
        self.assertIn('Je passe tout seul', dit)
        self.assertEqual(len(self.recus), 1)
        self.assertIn('Z-Image-Turbo', (self.dossier() / 'journal-ia.csv').read_text(encoding='utf-8-sig'))

    def test_bleu_ou_vide_un_autre_essai(self):
        demandees = []

        def bleue_puis_chaude(description, graine):
            demandees.append(graine)
            return FausseImage((60, 80, 140)) if len(demandees) == 1 else FausseImage()
        self.tout_executer(BLOC, modele='Z-Image-Turbo (déjà prouvé sur ta carte)', chargeurs={'Z-Image-Turbo': bleue_puis_chaude}, clips=self.clip)
        self.assertEqual(self.appels, ['Z-Image-Turbo'])
        self.assertEqual(len(demandees), 4)
        self.assertEqual(demandees[1], demandees[0] + 1)
        self.assertEqual(len(self.recus), 1)

    def test_vide_partout_s_arrete_en_le_disant(self):
        dit = self.tout_executer(BLOC, chargeurs={'FLUX.2 klein': lambda d, g: FausseImage(etendue=(0, 3)), 'Z-Image-Turbo': lambda d, g: FausseImage(etendue=(0, 3))})
        self.assertIn('ARRÊT', dit)
        self.assertIn('sort vide', dit)
        self.assertEqual(self.recus, [])

    def test_un_clip_rate_n_arrete_rien(self):
        def rate(espace):
            raise RuntimeError('plus de place')
        dit = self.tout_executer(BLOC, chargeurs={'FLUX.2 klein': lambda d, g: FausseImage()}, clips=rate)
        self.assertIn('images fixes suffisent', dit)
        with zipfile.ZipFile(self.recus[0]) as z:
            self.assertEqual(len(z.namelist()), 3)


if __name__ == '__main__':
    unittest.main()
