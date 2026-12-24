"""La demande de b-rolls écrite par l'application « Montage vidéo » : la lire, la contrôler, et rendre ses images dans un .zip.

Sans dépendance et lisible seul : le carnet 4-b-rolls.ipynb le recopie.
"""

import base64
import binascii
import json
import re
import zipfile
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

AU_PLUS = 60
FORMAT = [864, 1536]
FIN = 'warm brown and gold color palette'
NUMERO = re.compile(r'br[a-z0-9]{6}')
IMAGE = re.compile(r'(br[a-z0-9]{6})-(\d{2})-([a-z]{3,12})-(\d)')
PHRASE = re.compile(r"[A-Za-z0-9 ,.'():;-]{20,900}")


class DemandeRefusee(Exception):
    """La demande ne peut pas servir. Le message dit quoi faire, en clair."""


def lire_demande(texte):
    """Le bloc collé, ou le même contenu en JSON, devient une demande contrôlée."""
    texte = ''.join(texte.split()) if not texte.lstrip().startswith('{') else texte.strip()
    if len(texte) > 200_000:
        raise DemandeRefusee('Ce texte est trop long pour une demande. Recopie celle de l’application.')
    if texte.startswith('{'):
        brut = texte.encode()
    else:
        signe, empreinte, corps = (texte.split('.') + ['', ''])[:3]
        if not re.fullmatch(r'BROLLS\d+', signe):
            raise DemandeRefusee('Ce n’est pas une demande de b-rolls. Dans l’application, clique « Copier la demande », puis colle-la ici.')
        if signe != 'BROLLS1':
            raise DemandeRefusee('Ce carnet est trop ancien pour cette demande. Ouvre-le de nouveau avec le bouton de l’application.')
        try:
            serre = base64.b64decode(corps + '=' * (-len(corps) % 4), altchars=b'-_', validate=True)
            complet = zlib.crc32(serre) == int(empreinte, 16)
            ouvre = zlib.decompressobj(-15)
            brut = ouvre.decompress(serre, 200_000) if complet else b''
            complet = complet and ouvre.eof
        except (ValueError, binascii.Error, zlib.error):
            complet = False
        if not complet:
            raise DemandeRefusee('Il manque un bout de la demande. Vide la case, recopie la demande dans l’application, et colle-la en entier.')
    try:
        return controler(json.loads(brut))
    except (ValueError, RecursionError):
        raise DemandeRefusee('Cette demande est abîmée. Recopie-la dans l’application.') from None


def controler(recue):
    """Une demande validée par DOUMS, réduite à ce que le carnet connaît. Sinon, un refus."""
    if not isinstance(recue, dict) or recue.get('usine') != 'b-rolls' or recue.get('version') != 1:
        raise DemandeRefusee('Ce n’est pas une demande de b-rolls de l’application.')
    # Le clic de DOUMS sur « Je valide ces images » : c'est lui qui autorise la fabrication.
    try:
        quand = datetime.fromisoformat(recue['valide_le'].replace('Z', '+00:00'))
        valide = quand.tzinfo is not None and quand < datetime.now(timezone.utc) + timedelta(days=1)
    except (KeyError, AttributeError, ValueError):
        valide = False
    if not valide:
        raise DemandeRefusee('Cette demande n’est pas validée. Dans l’application, relis la liste des images, puis clique « Je valide ».')
    identifiant, images = recue.get('id'), recue.get('images')
    if not isinstance(identifiant, str) or not NUMERO.fullmatch(identifiant) or recue.get('format') != FORMAT:
        raise DemandeRefusee('Cette demande est abîmée. Recopie-la dans l’application.')
    if not isinstance(images, list) or not 1 <= len(images) <= AU_PLUS:
        raise DemandeRefusee(f'Une demande tient de 1 à {AU_PLUS} images.')
    propres = []
    for image in images:
        cle = image.get('id') if isinstance(image, dict) else None
        nom = IMAGE.fullmatch(cle) if isinstance(cle, str) else None
        if not nom or nom[1] != identifiant or cle in {p['id'] for p in propres}:
            raise DemandeRefusee('Une image de cette demande n’a pas le bon nom. Recopie la demande dans l’application.')
        description, graine, mouvement = image.get('description'), image.get('graine'), image.get('mouvement', 'static camera')
        if not isinstance(description, str) or not PHRASE.fullmatch(description) or not description.endswith(FIN):
            raise DemandeRefusee(f'La description de l’image {nom[2]} ne vient pas de l’application, ou il en manque la fin.')
        if type(graine) is not int or not 0 <= graine < 2**31 or not isinstance(mouvement, str) or not re.fullmatch(r'[A-Za-z ,-]{3,120}', mouvement):
            raise DemandeRefusee(f'L’image {nom[2]} de cette demande est abîmée. Recopie la demande dans l’application.')
        propres.append({'id': cle, 'description': description, 'graine': graine, 'anime': image.get('anime') is True, 'mouvement': mouvement})
    return {'usine': 'b-rolls', 'version': 1, 'id': identifiant, 'valide_le': recue['valide_le'], 'format': FORMAT, 'images': propres}


def ranger(racine, demande):
    """Le dossier de la demande dans le Drive. Une demande déjà rangée y reprend où elle en était."""
    dossier = Path(racine) / demande['id']
    dossier.mkdir(parents=True, exist_ok=True)
    fiche = dossier / 'demande.json'
    if not fiche.exists():
        provisoire = fiche.with_name('demande.json.part')
        provisoire.write_text(json.dumps(demande, ensure_ascii=False, indent=1), encoding='utf-8')
        provisoire.replace(fiche)
    return dossier


def derniere(racine):
    """La dernière demande pas finie du Drive, pour reprendre après une coupure sans rien recoller. Sinon None."""
    for fiche in sorted(Path(racine).glob('br*/demande.json'), key=lambda f: f.stat().st_mtime, reverse=True):
        try:
            demande = lire_demande(fiche.read_text(encoding='utf-8'))
        except (DemandeRefusee, UnicodeDecodeError):
            continue
        if demande['id'] == fiche.parent.name and not (fiche.parent / nom_du_zip(demande)).exists():
            return demande
    return None


def manquantes(dossier, demande):
    return [image for image in demande['images'] if not (Path(dossier) / f"{image['id']}.jpg").exists()]


def a_animer(dossier, demande):
    return [i for i in demande['images'] if i['anime'] and not (Path(dossier) / f"{i['id']}.mp4").exists()]


def nom_du_zip(demande):
    return f"b-rolls-{demande['id']}.zip"


def emballer(dossier, demande, sortie):
    """Un .zip simple, sans compression (les images le sont déjà), avec seulement les fichiers de la demande."""
    noms = [f"{image['id']}{fin}" for image in demande['images'] for fin in ('.jpg', '.mp4')]
    noms = [nom for nom in noms if (Path(dossier) / nom).exists()]
    with zipfile.ZipFile(sortie, 'w', zipfile.ZIP_STORED) as paquet:
        for nom in noms:
            paquet.write(Path(dossier) / nom, nom)
    return noms
