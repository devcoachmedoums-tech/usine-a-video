"""Les essais. Aucun réseau, aucun modèle : FFmpeg fabrique lui-même les images, les clips et les sons."""

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from usine import montage, projet, script, sous_titres
from usine.__main__ import principal

RACINE = Path(__file__).parent.parent
OR = (255, 194, 91)


def lavfi(source, sortie, *options):
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', source, *options, str(sortie)], check=True)


def pixel(video, instant, x, y):
    brut = subprocess.run(
        ['ffmpeg', '-loglevel', 'error', '-ss', str(instant), '-i', str(video), '-frames:v', '1',
         '-vf', f'crop=2:2:{x}:{y},scale=1:1,format=rgb24', '-f', 'rawvideo', '-'],
        check=True, capture_output=True,
    ).stdout
    return tuple(brut[:3])


def volume(video, debut, duree):
    texte = subprocess.run(
        ['ffmpeg', '-hide_banner', '-ss', str(debut), '-t', str(duree), '-i', str(video), '-vn', '-af', 'volumedetect', '-f', 'null', '-'],
        check=True, capture_output=True, text=True,
    ).stderr
    return float(texte.split('mean_volume:')[1].split('dB')[0])


class Base(unittest.TestCase):
    def setUp(self):
        temporaire = tempfile.TemporaryDirectory()
        self.addCleanup(temporaire.cleanup)
        self.racine = Path(temporaire.name)
        self.lancer('nouveau', str(RACINE / 'exemples/script-essai.txt'), '--racine', str(self.racine))
        self.dossier = self.racine / 'essai-technique'

    def lancer(self, *arguments):
        self.dit = io.StringIO()
        with contextlib.redirect_stdout(self.dit), contextlib.redirect_stderr(self.dit):
            return principal(arguments)

    def valider(self):
        return projet.valider(self.dossier, 'Essai', relu=True, personne_reelle=False)

    def changer(self, **champs):
        projet.ecrire(self.dossier, {**projet.lire(self.dossier), **champs})


class Script(Base):
    def test_lecture(self):
        fiche = projet.lire(self.dossier)
        self.assertEqual([(p['id'], p['type'], p['duree']) for p in fiche['plans']], [('01', 'image', 4), ('02', 'clip', 4), ('03', 'image', 4)])
        self.assertEqual(fiche['plans'][1]['texte'], "Texte d'essai numéro deux, avec des accents : é, è, ç, œ.")
        self.assertEqual(projet.problemes(fiche), [])

    def test_texte_sur_plusieurs_lignes(self):
        fiche = script.lire_script('Titre : A\nDurée : 5\n[image 5]\nImage : x\nTexte : Une phrase\nqui continue.')
        self.assertEqual(fiche['plans'][0]['texte'], 'Une phrase qui continue.')

    def test_ligne_perdue_refusee(self):
        for texte in ('Titre : A\n[photo 5]', 'Bonjour', 'Titre : A\n[image 5]\nbonjour'):
            with self.assertRaises(projet.Refus):
                script.lire_script(texte)

    def test_problemes_dits(self):
        fiche = projet.lire(self.dossier)
        fiche['duree_cible'] = 60
        fiche['plans'][0]['texte'] = 'a' * 81
        fiche['plans'][1]['duree'] = 7
        fiche['plans'][2]['id'] = '../01'
        fiche['musique'] = {'fichier': 'a.mp3'}
        dits = '\n'.join(projet.problemes(fiche))
        for attendu in ('la cible est de 60 s', 'trop long', 'un clip dure 6 s au plus', 'minuscules', 'licence'):
            self.assertIn(attendu, dits)


class Validation(Base):
    def test_rien_sans_validation(self):
        with self.assertRaisesRegex(projet.Refus, "n'est pas validé"):
            projet.exiger_valide(self.dossier)
        self.assertEqual(self.lancer('monter', str(self.dossier)), 1)
        self.assertFalse((self.dossier / 'sortie').exists())

    def test_les_cases_refusent_par_defaut(self):
        self.assertEqual(self.lancer('valider', str(self.dossier), '--par', 'Essai'), 1)
        self.assertEqual(self.lancer('valider', str(self.dossier), '--par', 'Essai', '--relu'), 1)
        self.assertEqual(self.lancer('valider', str(self.dossier), '--par', ' ', '--relu', '--aucune-personne-reelle'), 1)
        self.assertIsNone(projet.lire(self.dossier)['validation'])
        self.assertEqual(self.lancer('valider', str(self.dossier), '--par', 'Essai', '--relu', '--aucune-personne-reelle'), 0)
        projet.exiger_valide(self.dossier)

    def test_changer_un_mot_annule(self):
        self.valider()
        fiche = projet.lire(self.dossier)
        fiche['plans'][0]['texte'] += ' Encore.'
        projet.ecrire(self.dossier, fiche)
        with self.assertRaisesRegex(projet.Refus, 'a changé'):
            projet.exiger_valide(self.dossier)
        self.assertEqual(projet.etat(self.dossier), 'à relire de nouveau')

    def test_ranger_deux_fois_le_meme_script_garde_la_validation(self):
        self.valider()
        self.lancer('nouveau', str(RACINE / 'exemples/script-essai.txt'), '--racine', str(self.racine))
        projet.exiger_valide(self.dossier)


class SousTitres(unittest.TestCase):
    def test_deux_lignes_au_plus_et_rien_de_perdu(self):
        texte = 'Une première phrase assez longue pour prendre plus de deux lignes entières à l’écran. Puis une courte.'
        blocs = sous_titres.morceaux(texte)
        self.assertTrue(all(bloc.count('\n') <= 1 for bloc in blocs))
        self.assertEqual(' '.join(blocs).replace('\n', ' '), texte)

    def test_jamais_un_mot_seul_a_la_fin(self):
        blocs = sous_titres.morceaux("Texte d'essai numéro deux, avec des accents : é, è, ç, œ.")
        self.assertGreater(len(blocs[-1].split('\n')[-1].split()), 1)

    def test_un_texte_ne_donne_pas_d_ordre(self):
        ass = sous_titres.fabriquer([(0, 2, r'{\pos(0,0)}Bonjour')])
        self.assertNotIn('{', ass.split('[Events]')[1])

    def test_les_temps_couvrent_le_plan(self):
        ass = sous_titres.fabriquer([(2, 4, 'Un deux trois. Quatre cinq six.')])
        self.assertIn('0:00:02.00', ass)
        self.assertIn('0:00:06.00', ass)


class Montage(Base):
    def setUp(self):
        super().setUp()
        medias = self.dossier / 'medias'
        lavfi('color=c=0xFFC25B:s=864x1536', medias / '01.png', '-frames:v', '1')
        # Un clip comme en fabrique le carnet : 704 x 1280, 24 images par seconde, sans son.
        lavfi('testsrc2=s=704x1280:r=24:d=3.5', medias / '02.mp4', '-pix_fmt', 'yuv420p')
        lavfi('color=c=0x93DBCA:s=864x1536', medias / '03.png', '-frames:v', '1')

    def voix(self, nom, duree):
        lavfi(f'sine=f=300:d={duree}', self.dossier / 'voix' / f'{nom}.wav')

    def test_un_media_manque(self):
        (self.dossier / 'medias/02.mp4').unlink()
        self.valider()
        self.assertEqual(projet.etat(self.dossier), 'à fabriquer (2 plans sur 3)')
        with self.assertRaisesRegex(projet.Refus, '02'):
            montage.monter(self.dossier, dire=lambda _: None)

    def test_un_clip_trop_court(self):
        lavfi('testsrc2=s=704x1280:r=24:d=2', self.dossier / 'medias/02.mp4', '-pix_fmt', 'yuv420p')
        self.valider()
        with self.assertRaisesRegex(projet.Refus, 'le clip dure 2.0 s'):
            montage.monter(self.dossier, dire=lambda _: None)

    def test_une_voix_trop_longue(self):
        self.voix('01', 5)
        self.valider()
        with self.assertRaisesRegex(projet.Refus, 'La voix serait coupée'):
            montage.monter(self.dossier, dire=lambda _: None)

    def test_une_musique_hors_du_dossier(self):
        self.changer(musique={'fichier': '../../ailleurs.mp3', 'licence': 'essai'})
        self.valider()
        with self.assertRaisesRegex(projet.Refus, 'Musique introuvable'):
            montage.monter(self.dossier, dire=lambda _: None)

    def test_avec_voix_musique_et_fondu(self):
        self.voix('01', 3)
        self.voix('03', 2)
        lavfi('sine=f=900:d=5', self.dossier / 'musique.wav')
        self.changer(musique={'fichier': 'musique.wav', 'licence': 'son de synthèse, essai'})
        self.valider()
        video = montage.monter(self.dossier, dire=lambda _: None)

        montage.controler(video, 12)
        self.assertEqual(projet.etat(self.dossier), 'montée, à regarder avant de publier')
        self.assertTrue((self.dossier / 'sortie/couverture.jpg').stat().st_size > 1000)
        # L'or reste l'or, du premier fichier au dernier.
        for vu, voulu in zip(pixel(video, 1, 540, 200), OR):
            self.assertAlmostEqual(vu, voulu, delta=6)
        # La voix est là où son plan commence, et domine la musique.
        self.assertGreater(volume(video, 0.5, 2), volume(video, 5, 2) + 6)
        self.assertGreater(volume(video, 8.2, 1.5), volume(video, 5, 2) + 6)
        # Le début du fichier porte son index : Instagram le demande.
        debut = video.read_bytes()[:200_000]
        self.assertIn(b'moov', debut)

    def test_sans_son_et_sans_fondu(self):
        self.changer(transition='coupe')
        self.valider()
        montage.controler(montage.monter(self.dossier, dire=lambda _: None), 12)
        rapport = json.loads((self.dossier / 'sortie/montage.json').read_text())
        self.assertFalse(rapport['voix'])


if __name__ == '__main__':
    unittest.main()
