"""Fabrique colab/1-script-et-montage.ipynb à partir du code de usine/.

Le dépôt est privé : Colab ne peut pas le lire sans clé. Le carnet emporte donc le code avec lui.
À relancer après chaque changement dans usine/ : python3 outils/carnet.py
"""

import base64
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
CARNET = RACINE / 'colab' / '1-script-et-montage.ipynb'
DRIVE = '/content/drive/MyDrive/usine-a-video'

INTRO = """# L'usine à vidéo · script et montage

Ce carnet fait la première et la dernière étape. Il n'a pas besoin de carte graphique.

1. **Prépare** l'outil et relie ton Google Drive.
2. **Écris** le script, puis **valide-le**. Rien ne se fabrique avant.
3. Ouvre le carnet des images et celui des clips : ils remplissent le dossier `medias`.
4. Reviens ici et lance le **montage**.

Tout est rangé dans ton Drive, dossier `usine-a-video`."""

PREPARER = """#@title 1. Préparer (à lancer à chaque ouverture)
import base64, sys
from pathlib import Path
from google.colab import drive

drive.mount('/content/drive')
RACINE = Path('{drive}')
RACINE.mkdir(parents=True, exist_ok=True)

FICHIERS = {fichiers}
POLICE = '{police}'

code = Path('/content/outil/usine')
(code / 'polices').mkdir(parents=True, exist_ok=True)
for nom, contenu in FICHIERS.items():
    (code / nom).write_text(contenu, encoding='utf-8')
(code / 'polices/Montserrat-Bold.ttf').write_bytes(base64.b64decode(POLICE))
sys.path.insert(0, str(code.parent))
from usine.__main__ import principal
print('Prêt. Tes vidéos :', ', '.join(sorted(d.name for d in RACINE.iterdir() if (d / 'projet.json').exists())) or 'aucune pour le moment')"""

ECRIRE = '''#@title 2. Écrire le script
# Remplace le texte entre les guillemets, puis lance la cellule.
# [image 5] : une image de 5 secondes. [clip 5] : un clip animé, 6 secondes au plus.
# « Image » décrit ce qu'on voit, en anglais, sans visage ni texte à lire. « Texte » est dit et affiché.
SCRIPT = r"""
{script}
"""

Path('/content/script.txt').write_text(SCRIPT, encoding='utf-8')
principal(['nouveau', '/content/script.txt', '--racine', str(RACINE)]);'''

VALIDER = """#@title 3. Valider le script
VIDEO = '' #@param {type:"string", placeholder:"le nom du dossier, par exemple essai-technique"}
TON_PRENOM = '' #@param {type:"string"}
J_AI_TOUT_RELU = False #@param {type:"boolean"}
AUCUNE_PERSONNE_REELLE_NI_FAUX_TEMOIGNAGE = False #@param {type:"boolean"}

ordre = ['valider', str(RACINE / VIDEO), '--par', TON_PRENOM]
if J_AI_TOUT_RELU: ordre.append('--relu')
if AUCUNE_PERSONNE_REELLE_NI_FAUX_TEMOIGNAGE: ordre.append('--aucune-personne-reelle')
principal(ordre);"""

ENTRE_DEUX = """## Entre les deux

- **Images et clips** : lance les deux autres carnets. Ils rangent leurs fichiers dans `medias`.
- **Voix** (facultatif) : enregistre-la au téléphone et dépose-la dans `voix`, un fichier par plan (`01.m4a`, `02.m4a`…) ou un seul `voix.m4a`.
- **Musique** (facultatif) : dépose le fichier dans le dossier de la vidéo et remplis la cellule 4. Il faut une licence qui permet l'usage commercial."""

MUSIQUE = """#@title 4. Choisir la musique (facultatif)
VIDEO = '' #@param {type:"string"}
FICHIER = '' #@param {type:"string", placeholder:"musique.mp3"}
LICENCE = '' #@param {type:"string", placeholder:"d'où elle vient et ce qui est permis"}

from usine import projet
try:
    fiche = projet.lire(RACINE / VIDEO)
    fiche['musique'] = {'fichier': FICHIER, 'licence': LICENCE} if FICHIER else None
    fautes = [f for f in projet.problemes(fiche) if 'musique' in f]
    if fautes: raise projet.Refus(fautes[0])
    projet.ecrire(RACINE / VIDEO, fiche)
    print('Musique réglée.' if FICHIER else 'Pas de musique.')
except projet.Refus as refus:
    print(refus)"""

MONTER = """#@title 5. Monter la vidéo
VIDEO = '' #@param {type:"string"}

if principal(['monter', str(RACINE / VIDEO)]) == 0:
    from IPython.display import Video, display
    display(Video(str(RACINE / VIDEO / 'sortie/video.mp4'), embed=True, width=320))"""

FIN = """## Avant de publier

Regarde la vidéo en entier. À la publication, coche l'étiquette **« Créé avec l'IA »** d'Instagram : sans elle, une vidéo réaliste
faite par IA n'est plus recommandée aux nouvelles personnes. Ce carnet ne publie rien."""


def fabriquer():
    fichiers = {f.name: f.read_text(encoding='utf-8') for f in sorted((RACINE / 'usine').glob('*.py'))}
    police = base64.b64encode((RACINE / 'usine/polices/Montserrat-Bold.ttf').read_bytes()).decode()
    script = (RACINE / 'exemples/script-essai.txt').read_text(encoding='utf-8').strip()
    lignes = ''.join(f'    {nom!r}: {contenu!r},\n' for nom, contenu in fichiers.items())
    preparer = PREPARER.format(drive=DRIVE, fichiers='{\n' + lignes + '}', police=police)
    cellules = [
        ('markdown', INTRO), ('code', preparer), ('code', ECRIRE.format(script=script)), ('code', VALIDER),
        ('markdown', ENTRE_DEUX), ('code', MUSIQUE), ('code', MONTER), ('markdown', FIN),
    ]
    return {
        'nbformat': 4,
        'nbformat_minor': 5,
        'metadata': {
            'colab': {'provenance': []},
            'kernelspec': {'name': 'python3', 'display_name': 'Python 3'},
            'language_info': {'name': 'python'},
        },
        'cells': [
            {
                'id': f'cellule-{rang}',
                'cell_type': sorte,
                'metadata': {'cellView': 'form'} if sorte == 'code' and 'SCRIPT = r' not in source else {},
                'source': source.splitlines(keepends=True),
                **({'execution_count': None, 'outputs': []} if sorte == 'code' else {}),
            }
            for rang, (sorte, source) in enumerate(cellules)
        ],
    }


def texte():
    return json.dumps(fabriquer(), ensure_ascii=False, indent=1) + '\n'


if __name__ == '__main__':
    CARNET.write_text(texte(), encoding='utf-8')
    print(f'Écrit : {CARNET}', file=sys.stderr)
