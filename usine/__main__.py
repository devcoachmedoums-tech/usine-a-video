"""python3 -m usine <commande>"""

import argparse
import sys
from pathlib import Path

from . import montage, projet, script


def nouveau(options):
    fiche = script.lire_script(Path(options.script).read_text(encoding='utf-8'))
    dossier = Path(options.racine) / fiche['id']
    if (dossier / projet.FICHE).exists():
        ancienne = projet.lire(dossier)
        # Le texte ne dit rien de la musique : on garde celle qui est réglée. La validation, elle, tombe si le script a changé.
        fiche['musique'] = ancienne.get('musique')
        fiche['validation'] = ancienne.get('validation')
    projet.ecrire(dossier, fiche)
    for nom in ('medias', 'voix'):
        (dossier / nom).mkdir(exist_ok=True)
    print(f'Fiche rangée : {dossier}')
    montrer(dossier)


def montrer(dossier):
    fiche = projet.lire(dossier)
    print(f'\n{fiche.get("titre") or "Sans titre"} : {projet.etat(dossier)}\n')
    for plan in fiche['plans']:
        partie = f' ({plan["partie"]})' if plan.get('partie') else ''
        print(f'{plan["id"]}  {plan["type"]} {plan["duree"]:g} s{partie}\n    Image : {plan["invite"]}\n    Texte : {plan["texte"]}')
    trouves = projet.problemes(fiche)
    if trouves:
        print('\nÀ corriger :\n- ' + '\n- '.join(trouves))


def valider(options):
    fiche = projet.valider(options.dossier, options.par, relu=options.relu, personne_reelle=not options.aucune_personne_reelle)
    print(f'Script validé par {fiche["validation"]["par"]}.')


def principal(arguments=None):
    lecteur = argparse.ArgumentParser(prog='usine', description="L'usine à vidéo de CoachMe DOUMS")
    commandes = lecteur.add_subparsers(required=True)

    c = commandes.add_parser('nouveau', help='lire un script en texte et ranger sa fiche')
    c.add_argument('script')
    c.add_argument('--racine', default='videos')
    c.set_defaults(fait=nouveau)

    c = commandes.add_parser('voir', help='montrer le script, son état et ce qui bloque')
    c.add_argument('dossier')
    c.set_defaults(fait=lambda options: montrer(options.dossier))

    c = commandes.add_parser('valider', help='valider le script après relecture')
    c.add_argument('dossier')
    c.add_argument('--par', required=True)
    c.add_argument('--relu', action='store_true', help="j'ai relu tout le script")
    c.add_argument('--aucune-personne-reelle', action='store_true', help='aucune personne réelle, aucun faux témoignage')
    c.set_defaults(fait=valider)

    c = commandes.add_parser('monter', help='fabriquer la vidéo')
    c.add_argument('dossier')
    c.set_defaults(fait=lambda options: montage.monter(options.dossier))

    options = lecteur.parse_args(arguments)
    try:
        options.fait(options)
    except projet.Refus as refus:
        print(refus, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(principal())
