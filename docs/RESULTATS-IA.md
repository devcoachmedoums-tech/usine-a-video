# IA images et vidéos : choix et essais du 22 décembre 2026

## Ce qu'on utilise
| Besoin | Modèle | Licence | Où |
|---|---|---|---|
| Clips de 5 s, sans son | FastWan 2.2 5B (FastVideo), sur la base de Wan 2.2 5B (Alibaba) | Apache 2.0, usage commercial permis | Colab gratuit, carnet `colab/3-clips.ipynb` |
| Images | Z-Image-Turbo (Alibaba) | Apache 2.0, usage commercial permis | Colab gratuit, carnet `colab/2-images.ipynb` |
| B-rolls, des images de film | FLUX.2 klein 4B (Black Forest Labs), puis Z-Image-Turbo s'il ne passe pas | Apache 2.0 tous les deux, usage commercial permis | Colab gratuit, carnet `colab/4-b-rolls.ipynb` |
| Scripts, invites, contrôle des clips | Qwen4-35B-A3B (Alibaba), par OpenRouter | Apache 2.0 | Pas encore branché. Il lit images et vidéos, il ne répond qu'en texte |
| Écarté pour l’instant par Djalil, trop cher | Muse Video 2 (Meta), par OpenRouter | API | 0,08 $ la seconde, 720p, avec son, 4 à 30 s |

## Ce qu'on n'utilise pas, et pourquoi
- `quanhaol/Wan2.2-TI2V-5B-Turbo` et ses copies GGUF : le dépôt d'origine est en CC BY-NC-SA, usage commercial interdit, même si une copie affiche « Apache ».
- Qwen-Image-2.1 : licence de recherche, usage commercial interdit sans accord. Qwen-Image-2512 est libre, mais ses fichiers pèsent 57 Go : trop lourd pour le Colab gratuit.
- MiniMax H3 et HunyuanVideo 1.5 : leur licence exclut l'Union européenne.
- LTX-2.5 : demande 32 Go de mémoire graphique. Kandinsky 6 Lite : 46 Go de mémoire vive mesurés. Le Colab gratuit offre 16 Go et environ 12,7 Go.

- FLUX.2 klein 9B et FLUX.2 dev : licence non commerciale. Seul le 4B est libre.

## FLUX.2 klein 4B ou Z-Image-Turbo (24 décembre 2026)
| | FLUX.2 klein 4B | Z-Image-Turbo |
|---|---|---|
| Passages par image | 4 | 9 |
| À télécharger | environ 16 Go | environ 33 Go |
| Mémoire graphique | environ 13 Go d'après [sa fiche](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B), moins si le lecteur de texte s'en va d'abord, comme ici | tient sur la T4 de Djalil |
| Sur une vraie T4 | **jamais essayé** | 0,9 minute par image, le 22 décembre |
| Rendu vu | visages, mains et peau très naturels sur les images faites ici, sur processeur, en 640 x 1136 | très propre sur les objets ; visages pas jugés |

Le carnet propose klein d'abord, et passe seul à Z-Image-Turbo s'il échoue. Klein y calcule en bfloat16, le format de ses auteurs, que la T4
fait lentement : le temps par image reste à mesurer. Le premier essai de Djalil dira lequel garder.

## Règles de Colab gratuit
- 12 heures au plus, souvent moins, carte T4 non garantie, coupure possible à tout moment ([FAQ](https://research.google.com/colaboratory/faq.html)).
- Pas de contrôle à distance, pas de travail mené surtout par une interface web ajoutée, pas de service hébergé. Une personne ouvre donc le carnet et le lance. Pas d'agent branché dessus jour et nuit.

## Essais
Faits sur processeur, sans carte graphique, avec les vrais fichiers des modèles, sauf les deux derniers.
- Clips : 5 secondes complètes calculées (121 images, 448 x 832) sur la scène du carnet et du rideau. Une image par seconde regardée : couleurs justes, objets stables, rideau qui s'ouvre doucement. Défauts : des stylos en trop, un peu flous. Il a été calculé en bfloat16, plus lent ; le réglage rapide du carnet (float16) a été essayé avec succès, sur 17 images seulement.
- Clips trop courts : à 17 images au lieu de 121, les couleurs sont fausses. Garder 121 images.
- Images : une scène en 512 x 896, très propre. Seul défaut vu : le téléphone est face visible alors que la description disait face cachée.
- Panne trouvée et corrigée : le réglage rapide de la carte T4 (float16) donnait une image noire. Le carnet divise maintenant par 32 la sortie des couches en cause. L'image est revenue, quasi identique à celle du calcul de référence.
- Carnet des clips avec un faux Drive et de petits modèles : script non validé refusé, seuls les plans « clip » manquants sont fabriqués, une relance ne refait rien. Le carnet des images partage ce code ; ses étapes ont été jouées en essai libre, pas sur une fiche.
- Images sur le vrai Colab de Djalil, le 22 décembre : deux scènes en 864 x 1536, nettes, 0,9 minute par image, rangées dans Drive avec le journal. La pluie au crépuscule est sortie en bleu : la scène d'essai demande maintenant des tons bruns et or.
- Un clip sur le vrai Colab de Djalil, le 23 décembre : 2,6 minutes en 448 x 832. Mouvement non jugé d'ici (capture seulement). Défauts : un écran de téléphone bleu vif, des couleurs trop poussées, et ce qui ressemble à un bout de main au bord. Les images sont plus propres que les clips : préférer une image animée, et garder les clips pour l'eau, les rideaux, la lumière, sans écran ni téléphone.

## Pas encore prouvé
- Le carnet des b-rolls sur un vrai Colab : FLUX.2 klein sur une T4, le temps par image, le téléchargement du `.zip`.
- Animer un b-roll à partir de son image. FastWan a été entraîné surtout à partir d'un texte : le mouvement peut être faible ou se déformer.
  L'image fixe reste toujours dans le `.zip`.
- La qualité soignée des clips (704 x 1280) n'a pas été essayée. Estimation : 5 à 10 minutes par clip.
- Deux clips et trois images seulement ont été regardés : la qualité des autres scènes reste à juger.
