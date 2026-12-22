"""Le script écrit en texte simple, et sa fiche.

    Titre : Le silence après la rupture
    Durée : 60

    [image 5]
    Partie : accroche
    Image : une tasse encore fumante sur une table en bois, lumière dorée
    Texte : Tu regardes encore ton téléphone.

« Partie » est libre : la structure des scripts de DOUMS s'écrira là, rien n'est imposé ici.
"""

import re

from .projet import Refus, en_id

_PLAN = re.compile(r'\[\s*(image|clip)\s+(\d+(?:[.,]\d+)?)\s*s?\s*\]', re.I)
_CHAMP = re.compile(r'([^\W\d_]+)\s*:\s*(.*)')
_CHAMPS_PLAN = {'partie': 'partie', 'image': 'invite', 'texte': 'texte'}


def _nombre(texte, ligne):
    try:
        return float(texte.replace(',', '.').rstrip('s '))
    except ValueError:
        raise Refus(f'Ligne {ligne} : « {texte} » n’est pas un nombre de secondes.') from None


def lire_script(texte):
    fiche = {'version': 1, 'id': '', 'titre': '', 'duree_cible': 60, 'transition': 'coupe', 'musique': None, 'plans': [], 'validation': None}
    plan = None
    champ = None
    for numero, brute in enumerate(texte.splitlines(), 1):
        ligne = brute.strip()
        if not ligne:
            champ = None
            continue
        ouvre = _PLAN.fullmatch(ligne)
        if ouvre:
            plan = {
                'id': f'{len(fiche["plans"]) + 1:02d}',
                'type': ouvre[1].lower(),
                'partie': '',
                'invite': '',
                'texte': '',
                'duree': _nombre(ouvre[2], numero),
            }
            fiche['plans'].append(plan)
            champ = None
            continue
        if ligne.startswith('['):
            raise Refus(f'Ligne {numero} : un plan s’écrit [image 5] ou [clip 5].')
        trouve = _CHAMP.match(ligne)
        nom = trouve[1].lower() if trouve else None
        if plan is None:
            if nom == 'titre':
                fiche['titre'] = trouve[2].strip()
            elif nom in ('durée', 'duree'):
                fiche['duree_cible'] = _nombre(trouve[2].strip(), numero)
            elif nom == 'transition':
                fiche['transition'] = trouve[2].strip().lower()
            else:
                raise Refus(f'Ligne {numero} : avant le premier plan, seuls Titre, Durée et Transition sont lus.')
        elif nom in _CHAMPS_PLAN:
            champ = _CHAMPS_PLAN[nom]
            plan[champ] = trouve[2].strip()
        elif champ:
            # La suite d'un champ, sur la ligne d'après.
            plan[champ] = f'{plan[champ]} {ligne}'.strip()
        else:
            raise Refus(f'Ligne {numero} : je ne sais pas où ranger « {ligne[:40]} ». Commence par Partie, Image ou Texte.')
    fiche['id'] = en_id(fiche['titre'])
    return fiche
