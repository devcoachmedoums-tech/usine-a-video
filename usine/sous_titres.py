"""Les sous-titres incrustés, au format ASS (lu par FFmpeg)."""

# Couleurs de DOUMS, écrites à l'envers comme le veut le format ASS : bleu, vert, rouge.
CREME = '&H00F2FAFF'
BRUN = '&H00181C21'

CARACTERES_PAR_LIGNE = 28
LIGNES = 2

ENTETE = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Alignment, MarginL, MarginR, MarginV, BorderStyle, Outline, Shadow
Style: Texte,Montserrat,80,{CREME},{BRUN},{BRUN},-1,2,90,90,520,1,6,0

[Events]
Format: Layer, Start, End, Style, Text
"""


def _couper(mots, largeur):
    lignes = [mots[0]]
    for mot in mots[1:]:
        if len(lignes[-1]) + 1 + len(mot) <= largeur:
            lignes[-1] += ' ' + mot
        else:
            lignes.append(mot)
    return lignes


def _equilibrer(mots):
    """Autant de lignes que nécessaire, puis les plus étroites possible : jamais un mot seul à la fin."""
    voulues = len(_couper(mots, CARACTERES_PAR_LIGNE))
    for largeur in range(1, CARACTERES_PAR_LIGNE + 1):
        lignes = _couper(mots, largeur)
        if len(lignes) == voulues:
            return lignes
    return _couper(mots, CARACTERES_PAR_LIGNE)


def morceaux(texte):
    """Coupe un texte en sous-titres de deux lignes au plus. Une phrase ne se mélange pas à la suivante."""
    phrases = [[]]
    for mot in texte.split():
        if phrases[-1] and phrases[-1][-1][-1] in '.!?…' and mot not in ('!', '?', ':', ';', '»'):
            phrases.append([])
        phrases[-1].append(mot)
    blocs = []
    for mots in filter(None, phrases):
        lignes = _equilibrer(mots)
        blocs += ['\n'.join(lignes[rang:rang + LIGNES]) for rang in range(0, len(lignes), LIGNES)]
    return blocs


def _temps(secondes):
    centiemes = round(secondes * 100)
    return f'{centiemes // 360000}:{centiemes // 6000 % 60:02d}:{centiemes // 100 % 60:02d}.{centiemes % 100:02d}'


def _propre(texte):
    """Une accolade ou une barre inverse donnerait un ordre au lieu de s'afficher."""
    return texte.replace('\\', '/').replace('{', '(').replace('}', ')').replace('\n', r'\N')


def fabriquer(plans):
    """`plans` : des (début, durée, texte). Le temps se partage selon la longueur de chaque morceau."""
    evenements = []
    for debut, duree, texte in plans:
        blocs = morceaux(texte or '')
        poids = sum(len(bloc) for bloc in blocs)
        instant = debut
        for bloc in blocs:
            fin = instant + duree * len(bloc) / poids
            evenements.append(f'Dialogue: 0,{_temps(instant)},{_temps(fin)},Texte,{_propre(bloc)}')
            instant = fin
    return ENTETE + '\n'.join(evenements) + '\n'
