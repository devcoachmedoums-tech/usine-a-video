"""Le montage : les plans mis bout à bout, les sous-titres, la voix et la musique.

Sort un Reel prêt à publier : 1080 x 1920, 30 images par seconde, H.264 et AAC, 300 Mo au plus.
Tout passe par FFmpeg, déjà présent sur Google Colab.
"""

import json
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from . import projet, sous_titres
from .projet import Refus

LARGEUR, HAUTEUR, CADENCE = 1080, 1920, 30
FONDU = 0.4
POLICE = Path(__file__).parent / 'polices' / 'Montserrat-Bold.ttf'
# Les limites d'Instagram pour un Reel publié par son interface.
POIDS_MAX = 300 * 1000 * 1000
DUREES = (3, 900)

# Les couleurs de la vidéo HD (bt709), dites à chaque étape : sinon l'or vire à la lecture.
_BT709 = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv']
_INTERMEDIAIRE = ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14', *_BT709]


def _cadre(fois=1):
    """Remplit tout l'écran, quitte à couper les bords."""
    l, h = LARGEUR * fois, HAUTEUR * fois
    return (
        f'scale={l}:{h}:force_original_aspect_ratio=increase:flags=lanczos:out_color_matrix=bt709:out_range=tv,'
        f'crop={l}:{h},setsar=1,format=yuv420p'
    )


def _ffmpeg(arguments, dossier=None):
    fait = subprocess.run(
        ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-y', *map(str, arguments)],
        cwd=dossier, capture_output=True, text=True, errors='replace',
    )
    if fait.returncode:
        raise Refus('FFmpeg a échoué :\n' + fait.stderr.strip()[-1500:])


def mesurer(chemin):
    """Ce que contient vraiment un fichier vidéo ou son."""
    fait = subprocess.run(
        ['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(chemin)],
        capture_output=True, text=True,
    )
    if fait.returncode:
        raise Refus(f'Fichier illisible : {Path(chemin).name}')
    brut = json.loads(fait.stdout)
    flux = {f['codec_type']: f for f in reversed(brut.get('streams', []))}
    return {'duree': float(brut['format'].get('duration') or 0), 'video': flux.get('video'), 'son': flux.get('audio')}


def _plan_image(source, duree, sortie, rang):
    """Une image fixe prend vie : un zoom lent de 8 %, vers l'avant puis vers l'arrière, un plan sur deux."""
    images = round(duree * CADENCE)
    avance = f'on/{max(images - 1, 1)}'
    zoom = f'1+0.08*{avance}' if rang % 2 == 0 else f'1.08-0.08*{avance}'
    # Agrandie deux fois d'abord : sans ça, le zoom tremble.
    _ffmpeg([
        '-i', source, '-frames:v', images, '-an', '-vf',
        f"{_cadre(2)},zoompan=z='{zoom}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={images}:s={LARGEUR}x{HAUTEUR}:fps={CADENCE}",
        *_INTERMEDIAIRE, sortie,
    ])


def _plan_clip(source, duree, utile, sortie, nom):
    """`utile` : la durée voulue par le script. `duree` y ajoute le fondu, tenu sur la dernière image."""
    mesure = mesurer(source)
    if not mesure['video']:
        raise Refus(f'Plan {nom} : ce fichier ne contient pas de vidéo.')
    reel = mesure['duree']
    ralenti = max(1.0, utile / reel) if reel else 99
    if ralenti > 1.25:
        raise Refus(f'Plan {nom} : le clip dure {reel:.1f} s, le script en demande {utile:g}. Refais le clip ou raccourcis le plan.')
    _ffmpeg([
        '-i', source, '-an', '-vf',
        f'setpts={ralenti:.5f}*(PTS-STARTPTS),{_cadre()},fps={CADENCE},tpad=stop_mode=clone:stop_duration={duree:g}',
        '-frames:v', round(duree * CADENCE), *_INTERMEDIAIRE, sortie,
    ])


def _pistes_voix(dossier, fiche, debuts):
    """Une voix par plan, posée au début de son plan ; sinon une seule voix pour toute la vidéo."""
    par_plan = [(projet.voix(dossier, plan['id']), plan, debut) for plan, debut in zip(fiche['plans'], debuts)]
    par_plan = [ligne for ligne in par_plan if ligne[0]]
    entiere = projet.voix(dossier)
    if par_plan and entiere:
        raise Refus('Choisis : une voix par plan, ou un seul fichier « voix » pour toute la vidéo. Pas les deux.')
    if entiere:
        total = sum(plan['duree'] for plan in fiche['plans'])
        par_plan = [(entiere, {'id': 'entière', 'duree': total}, 0)]
    trop_longues = []
    for fichier, plan, _ in par_plan:
        duree = mesurer(fichier)['duree']
        if duree > plan['duree'] + 0.15:
            trop_longues.append(f'{plan["id"]} : la voix dure {duree:.1f} s, pour {plan["duree"]:g} s prévues')
    if trop_longues:
        raise Refus('La voix serait coupée. Allonge le plan ou réenregistre :\n- ' + '\n- '.join(trop_longues))
    return [(fichier, debut) for fichier, _, debut in par_plan]


def _musique(dossier, fiche):
    if not fiche.get('musique'):
        return None
    racine = Path(dossier).resolve()
    fichier = (racine / fiche['musique']['fichier']).resolve()
    if racine not in fichier.parents or not fichier.is_file():
        raise Refus(f'Musique introuvable dans le dossier de la vidéo : {fiche["musique"]["fichier"]}')
    return fichier


def _filtre_son(voix, musique, total, premier):
    """Rend le filtre du son, ou None s'il n'y a rien à entendre. `premier` : le rang de la première entrée sonore."""
    commun = 'aresample=48000,aformat=channel_layouts=stereo'
    lignes = []
    for rang, (_, debut) in enumerate(voix):
        lignes.append(f'[{premier + rang}:a]{commun},adelay={round(debut * 1000)}:all=1[v{rang}]')
    if voix:
        entrees = ''.join(f'[v{rang}]' for rang in range(len(voix)))
        lignes.append(f'{entrees}amix=inputs={len(voix)}:duration=longest:normalize=0,apad,atrim=0:{total:g}[voix]')
    if musique:
        sortie = max(total - 1.5, 0)
        lignes.append(
            f'[{premier + len(voix)}:a]{commun},atrim=0:{total:g},volume={0.22 if voix else 0.8},'
            f'afade=t=in:d=0.8,afade=t=out:st={sortie:g}:d=1.5,apad,atrim=0:{total:g}[musique]'
        )
    if voix and musique:
        # La musique baisse d'elle-même quand la voix parle.
        lignes.append('[voix]asplit[voixa][voixb]')
        lignes.append('[musique][voixb]sidechaincompress=threshold=0.03:ratio=6:attack=80:release=500[fond]')
        lignes.append('[voixa][fond]amix=inputs=2:duration=first:normalize=0[mixe]')
    elif voix:
        lignes.append('[voix]anull[mixe]')
    elif musique:
        lignes.append('[musique]anull[mixe]')
    else:
        return None
    lignes.append(f'[mixe]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,atrim=0:{total:g}[son]')
    return ';'.join(lignes)


def _filtre_image(plans, fondu, total):
    """Les plans déjà mis au format, enchaînés, puis les sous-titres."""
    lignes = []
    if fondu:
        dernier = '[0:v]'
        debut = 0
        for rang in range(1, len(plans)):
            debut += plans[rang - 1]['duree']
            lignes.append(f'{dernier}[{rang}:v]xfade=transition=fade:duration={fondu}:offset={debut:g}[x{rang}]')
            dernier = f'[x{rang}]'
    else:
        entrees = ''.join(f'[{rang}:v]' for rang in range(len(plans)))
        lignes.append(f'{entrees}concat=n={len(plans)}:v=1:a=0[x]')
        dernier = '[x]'
    lignes.append(f'{dernier}subtitles=textes.ass:fontsdir=polices,trim=0:{total:g},format=yuv420p[image]')
    return ';'.join(lignes)


def controler(chemin, attendue):
    """Le fichier fini passe-t-il chez Instagram, et dure-t-il ce que dit le script ?"""
    mesure = mesurer(chemin)
    video, son = mesure['video'], mesure['son']
    fautes = []
    if not video or (video['width'], video['height']) != (LARGEUR, HAUTEUR):
        fautes.append('mauvaise taille d’image')
    if not video or video['codec_name'] != 'h264' or video.get('pix_fmt') != 'yuv420p':
        fautes.append('mauvais format vidéo')
    if not son or son['codec_name'] != 'aac':
        fautes.append('piste son absente ou au mauvais format')
    if abs(mesure['duree'] - attendue) > 0.2:
        fautes.append(f'durée de {mesure["duree"]:.1f} s au lieu de {attendue:g}')
    if not DUREES[0] <= mesure['duree'] <= DUREES[1]:
        fautes.append('Instagram prend de 3 secondes à 15 minutes')
    if Path(chemin).stat().st_size > POIDS_MAX:
        fautes.append('fichier de plus de 300 Mo')
    if fautes:
        raise Refus('Le montage ne passe pas le contrôle : ' + ', '.join(fautes) + '.')
    return mesure


def monter(dossier, dire=print):
    dossier = Path(dossier)
    fiche = projet.exiger_valide(dossier)
    reste = projet.manquants(dossier, fiche)
    if reste:
        raise Refus('Il manque des images ou des clips dans « medias » : ' + ', '.join(plan['id'] for plan in reste))

    plans = fiche['plans']
    total = sum(plan['duree'] for plan in plans)
    debuts = [sum(plan['duree'] for plan in plans[:rang]) for rang in range(len(plans))]
    fondu = FONDU if fiche.get('transition') == 'fondu' and len(plans) > 1 else 0
    if fondu and min(plan['duree'] for plan in plans) <= fondu:
        raise Refus(f'Avec un fondu, chaque plan dure plus de {FONDU} s.')
    voix = _pistes_voix(dossier, fiche, debuts)
    musique = _musique(dossier, fiche)

    # Le travail se fait hors de Google Drive, trop lent pour ça : seul le résultat y retourne.
    with tempfile.TemporaryDirectory(prefix='usine-') as brut:
        atelier = Path(brut)
        (atelier / 'polices').mkdir()
        shutil.copy(POLICE, atelier / 'polices')
        (atelier / 'textes.ass').write_text(
            sous_titres.fabriquer([(debut, plan['duree'], plan.get('texte')) for plan, debut in zip(plans, debuts)]),
            encoding='utf-8',
        )

        entrees = []
        for rang, plan in enumerate(plans):
            dire(f'Plan {rang + 1} sur {len(plans)}')
            source = projet.media(dossier, plan).resolve()
            segment = atelier / f'{rang:03d}.mp4'
            duree = plan['duree'] + (fondu if rang < len(plans) - 1 else 0)
            if plan['type'] == 'image':
                _plan_image(source, duree, segment, rang)
            else:
                _plan_clip(source, duree, plan['duree'], segment, plan['id'])
            entrees += ['-i', segment.name]
        for fichier, _ in voix:
            entrees += ['-i', fichier.resolve()]
        if musique:
            entrees += ['-stream_loop', '-1', '-i', musique]

        filtre = _filtre_image(plans, fondu, total)
        son = _filtre_son(voix, musique, total, len(plans))
        if son:
            filtre += ';' + son
            piste = '[son]'
        else:
            # Une piste muette plutôt que pas de piste : certains lecteurs refusent une vidéo sans son.
            entrees += ['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo']
            piste = f'{len(plans)}:a'

        dire('Assemblage, sous-titres et son')
        _ffmpeg([
            *entrees, '-filter_complex', filtre, '-map', '[image]', '-map', piste, '-t', f'{total:g}',
            '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-maxrate', '12M', '-bufsize', '24M',
            '-profile:v', 'high', '-g', CADENCE * 2, '-flags', '+cgop', '-r', CADENCE, *_BT709,
            '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-movflags', '+faststart', 'video.mp4',
        ], atelier)
        mesure = controler(atelier / 'video.mp4', total)
        _ffmpeg(['-ss', f'{min(1, total / 2):g}', '-i', 'video.mp4', '-frames:v', 1, '-q:v', 2, 'couverture.jpg'], atelier)

        sortie = dossier / 'sortie'
        sortie.mkdir(exist_ok=True)
        for nom in ('video.mp4', 'couverture.jpg'):
            shutil.copy(atelier / nom, sortie / nom)

    rapport = {
        'le': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'empreinte': projet.empreinte(fiche),
        'duree': round(mesure['duree'], 2),
        'poids': (sortie / 'video.mp4').stat().st_size,
        'plans': len(plans),
        'voix': bool(voix),
        'musique': fiche['musique'] if musique else None,
    }
    (sortie / 'montage.json').write_text(json.dumps(rapport, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    dire(f'Fini : {sortie / "video.mp4"} ({rapport["duree"]:g} s, {rapport["poids"] / 1e6:.0f} Mo)')
    return sortie / 'video.mp4'
