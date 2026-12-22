"""La fiche d'une vidéo : la lire, la contrôler, la valider.

Un dossier par vidéo, avec dedans :
    projet.json   la fiche (le script, plan par plan)
    medias/       une image ou un clip par plan, nommé d'après le plan : 01.png, 02.mp4
    voix/         facultatif : un fichier par plan (01.wav), ou un seul voix.wav pour toute la vidéo
    sortie/       ce que le montage fabrique
"""

import hashlib
import json
import os
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

FICHE = 'projet.json'
IMAGES = ('.png', '.jpg', '.jpeg', '.webp')
CLIPS = ('.mp4', '.mov', '.webm')
SONS = ('.wav', '.mp3', '.m4a')
TRANSITIONS = ('coupe', 'fondu')

# Une vidéo doit tomber à 10 % près de sa durée cible.
ECART_DUREE = 0.10
# Au-delà, un sous-titre passe trop vite pour être lu.
CARACTERES_PAR_SECONDE = 20
# Le modèle fabrique 5 s au plus ; le montage sait ralentir un clip d'un cinquième, sans que ça se voie.
CLIP_MAX = 6

_ID = re.compile(r'[a-z0-9][a-z0-9-]{0,39}')


class Refus(Exception):
    """Une règle n'est pas respectée. Le message se lit tel quel."""


def est_id(texte):
    return isinstance(texte, str) and _ID.fullmatch(texte) is not None


def en_id(titre):
    sans_accent = unicodedata.normalize('NFKD', titre).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', sans_accent)[:40].strip('-') or 'video'


def lire(dossier):
    chemin = Path(dossier) / FICHE
    try:
        fiche = json.loads(chemin.read_text(encoding='utf-8'))
    except FileNotFoundError:
        raise Refus(f'Pas de fiche ici : {chemin}') from None
    except json.JSONDecodeError as erreur:
        raise Refus(f'La fiche est abîmée, ligne {erreur.lineno} : {chemin}') from None
    if not isinstance(fiche, dict):
        raise Refus(f'La fiche est abîmée : {chemin}')
    return fiche


def ecrire(dossier, fiche):
    """D'abord à côté, puis d'un coup : une coupure ne laisse jamais une fiche à moitié écrite."""
    chemin = Path(dossier) / FICHE
    chemin.parent.mkdir(parents=True, exist_ok=True)
    essai = chemin.with_suffix('.json.nouveau')
    essai.write_text(json.dumps(fiche, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(essai, chemin)


def _duree(valeur):
    return isinstance(valeur, (int, float)) and not isinstance(valeur, bool) and 0 < valeur <= 900


def problemes(fiche):
    """Tout ce qui empêche de valider ce script, d'un coup."""
    trouves = []
    if not str(fiche.get('titre') or '').strip():
        trouves.append('Il manque un titre.')
    cible = fiche.get('duree_cible')
    if not _duree(cible):
        trouves.append('La durée cible doit être un nombre de secondes.')
        cible = None
    if fiche.get('transition', 'coupe') not in TRANSITIONS:
        trouves.append(f'Transition inconnue. Choix possibles : {", ".join(TRANSITIONS)}.')

    musique = fiche.get('musique')
    if musique and not (
        isinstance(musique, dict) and str(musique.get('fichier') or '').strip() and str(musique.get('licence') or '').strip()
    ):
        trouves.append("La musique doit donner son fichier et sa licence : sans droit d'usage commercial, elle ne se pose pas.")

    plans = fiche.get('plans')
    if not isinstance(plans, list) or not plans:
        return [*trouves, "Il n'y a aucun plan."]

    vus = set()
    total = 0
    for rang, plan in enumerate(plans, 1):
        if not isinstance(plan, dict):
            trouves.append(f'Plan {rang} : illisible.')
            continue
        nom = f'Plan {plan.get("id") or rang}'
        if not est_id(plan.get('id')):
            trouves.append(f'{nom} : son nom ne prend que des minuscules, des chiffres et des tirets.')
        elif plan['id'] in vus:
            trouves.append(f'{nom} : deux plans portent ce nom.')
        else:
            vus.add(plan['id'])
        if plan.get('type') not in ('image', 'clip'):
            trouves.append(f'{nom} : choisis « image » ou « clip ».')
        if not str(plan.get('invite') or '').strip():
            trouves.append(f"{nom} : décris ce qu'on doit voir.")
        if not _duree(plan.get('duree')):
            trouves.append(f'{nom} : il manque sa durée en secondes.')
            continue
        total += plan['duree']
        if plan.get('type') == 'clip' and plan['duree'] > CLIP_MAX:
            trouves.append(f'{nom} : un clip dure {CLIP_MAX} s au plus. Coupe-le en deux plans.')
        texte = str(plan.get('texte') or '').strip()
        if len(texte) > plan['duree'] * CARACTERES_PAR_SECONDE:
            besoin = len(texte) / CARACTERES_PAR_SECONDE
            trouves.append(f'{nom} : texte trop long pour {plan["duree"]:g} s, il faut au moins {besoin:.0f} s.')

    if cible and abs(total - cible) > cible * ECART_DUREE:
        trouves.append(f'Les plans font {total:g} s au total, la cible est de {cible:g} s (10 % de marge).')
    return trouves


def empreinte(fiche):
    """Le résumé de ce qui a été relu. Changer un mot, une image ou une durée la change."""
    relu = {
        'titre': fiche.get('titre'),
        'duree_cible': fiche.get('duree_cible'),
        'plans': [
            {cle: plan.get(cle) for cle in ('id', 'type', 'partie', 'invite', 'texte', 'duree')}
            for plan in fiche.get('plans') or []
            if isinstance(plan, dict)
        ],
    }
    return hashlib.sha256(json.dumps(relu, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def valider(dossier, par, relu=False, personne_reelle=True):
    """`relu` et `personne_reelle` viennent de deux cases : par défaut, elles refusent."""
    fiche = lire(dossier)
    trouves = problemes(fiche)
    if trouves:
        raise Refus('Ce script ne peut pas encore être validé :\n- ' + '\n- '.join(trouves))
    if not str(par or '').strip():
        raise Refus('Écris ton prénom : on doit savoir qui a validé.')
    if not relu:
        raise Refus('Relis le script en entier, puis coche la case.')
    if personne_reelle:
        raise Refus("Un script qui montre une personne réelle ou un faux témoignage ne se fabrique pas ici.")
    fiche['validation'] = {
        'par': par.strip(),
        'le': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'empreinte': empreinte(fiche),
    }
    ecrire(dossier, fiche)
    return fiche


def est_valide(fiche):
    validation = fiche.get('validation')
    return isinstance(validation, dict) and validation.get('empreinte') == empreinte(fiche) and not problemes(fiche)


def exiger_valide(dossier):
    """À appeler avant toute fabrication : aucun clip sans script validé."""
    fiche = lire(dossier)
    if est_valide(fiche):
        return fiche
    if fiche.get('validation'):
        raise Refus('Le script a changé depuis sa validation. Relis-le et valide-le de nouveau.')
    raise Refus("Ce script n'est pas validé. Rien ne se fabrique avant.")


def _fichier(dossier, nom, extensions):
    for extension in extensions:
        chemin = Path(dossier) / f'{nom}{extension}'
        if chemin.is_file() and chemin.stat().st_size > 0:
            return chemin
    return None


def media(dossier, plan):
    extensions = CLIPS if plan['type'] == 'clip' else IMAGES
    return _fichier(Path(dossier) / 'medias', plan['id'], extensions)


def voix(dossier, nom='voix'):
    return _fichier(Path(dossier) / 'voix', nom, SONS)


def manquants(dossier, fiche):
    return [plan for plan in fiche['plans'] if media(dossier, plan) is None]


def etat(dossier):
    """L'état se calcule toujours à partir des fichiers : il ne peut pas mentir."""
    fiche = lire(dossier)
    if not est_valide(fiche):
        return 'à relire de nouveau' if fiche.get('validation') else 'brouillon'
    reste = manquants(dossier, fiche)
    if reste:
        return f'à fabriquer ({len(fiche["plans"]) - len(reste)} plans sur {len(fiche["plans"])})'
    rapport = Path(dossier) / 'sortie' / 'montage.json'
    if rapport.is_file():
        monte = json.loads(rapport.read_text(encoding='utf-8'))
        if monte.get('empreinte') == empreinte(fiche):
            return 'montée, à regarder avant de publier'
    return 'prête à monter'
