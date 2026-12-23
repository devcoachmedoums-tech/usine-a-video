# L'usine à vidéo · CoachMe DOUMS

Fabrique des vidéos verticales pour le compte Instagram de DOUMS : un script validé, des images et des clips faits par des modèles
libres sur Google Colab, puis un montage avec sous-titres, voix et musique. Durée réglable, une minute visée.

Rien ne se publie d'ici, rien ne se paie d'ici, et aucun plan ne se fabrique avant la validation du script.

## Le trajet

| Étape | Où | Carte graphique |
| --- | --- | --- |
| 1. Écrire et valider le script | `colab/1-script-et-montage.ipynb` | non |
| 2. Fabriquer les images et les clips | `colab/2-images.ipynb`, `colab/3-clips.ipynb` | oui, la T4 gratuite de Colab |
| 3. Monter la vidéo | `colab/1-script-et-montage.ipynb` | non |
| 4. Regarder, puis publier à la main | Instagram | non |

Pour ouvrir un carnet : Google Colab, Fichier, Importer le notebook, puis choisir le fichier `.ipynb`. C'est une personne qui le lance,
à chaque fois : ni agent permanent, ni astuce pour garder une session ouverte.

## Un script

```
Titre : Essai technique
Durée : 12
Transition : fondu

[image 4]
Partie : premier plan
Image : A steaming cup on a wooden table, warm golden morning light, no people
Texte : Texte d'essai numéro un.

[clip 4]
Image : Slow waves on an empty beach at sunset, golden light, no people
Texte : Texte d'essai numéro deux.
```

- `Partie` est libre. La structure des scripts viendra de Djalil : elle n'est ni écrite ni supposée ici.
- `Image` décrit ce qu'on voit, en anglais (les modèles le comprennent mieux), sans visage ni texte à lire. Pour rester dans les couleurs de
  DOUMS, termine par `warm brown and gold color palette` : sans ça, un soir ou une pluie peut sortir en bleu.
- `Texte` est affiché en sous-titres, et dit si une voix est posée.
- Un clip dure 6 secondes au plus. Le total doit tomber à 10 % près de la durée demandée. Un texte trop long pour son plan est refusé.
- Changer un mot, une image ou une durée après la validation l'annule : il faut relire et valider de nouveau.

## Un essai libre

Ces deux carnets savent aussi jouer des scènes d'essai, sans script, pour juger un modèle. Elles vont dans `usine-a-video/essais`, à
part : le montage ne lit jamais ce dossier.

## Le dossier d'une vidéo

Dans Google Drive, `Mon Drive/usine-a-video/<vidéo>/` :

| Chemin | Contenu |
| --- | --- |
| `projet.json` | la fiche : script, plans, validation, musique et sa licence |
| `medias/01.png`, `medias/02.mp4` | un fichier par plan, au nom du plan |
| `voix/01.m4a` ou `voix/voix.m4a` | facultatif : une voix par plan, ou une seule pour tout |
| `sortie/video.mp4` | la vidéo : 1080 x 1920, 30 images par seconde, H.264 et AAC, moins de 300 Mo |
| `sortie/couverture.jpg` | l'image de couverture |

## Où ranger les vidéos

Une minute pèse 90 Mo au plus. Prix relevés le 22 décembre 2026, en dollars et hors taxes, sauf mention contraire.

| Solution | Gratuit | Ensuite | Télécharger | Pour nous |
| --- | --- | --- | --- | --- |
| [Supabase](https://supabase.com/pricing) | 1 Go, 50 Mo par fichier | formule Pro, 100 Go compris | 5 Go par mois | trop petit : une vidéo d'une minute peut dépasser 50 Mo |
| Google Drive | [15 Go](https://one.google.com/about/plans?gl=FR&hl=fr) | [1,99 € par mois les 100 Go](https://blog.internxt.com/fr/tarification-de-google-one-tous-les-forfaits-niveaux-et-une-alternative-privee/) (relevé par un concurrent) | compris | **pour fabriquer et garder** : Colab y écrit directement |
| [Cloudflare R2](https://developers.cloudflare.com/r2/pricing/) | 10 Go, soit une centaine de vidéos | 0,0185 $ par Go et par mois | gratuit, sans limite | **pour publier automatiquement**, le jour venu |
| [Backblaze B2](https://www.backblaze.com/cloud-storage/pricing) | 10 Go | 0,00695 $ par Go et par mois | gratuit jusqu'à 3 fois le volume gardé, puis 0,01 $ par Go | moins cher si l'archive devient énorme |

Choix proposé : Google Drive seul tant que la publication se fait à la main, sans aucun compte à créer. Cloudflare R2 s'ajoute quand
l'application publiera elle-même : [Instagram vient alors chercher la vidéo à une adresse publique](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/media),
ce que Drive ne fait pas proprement. Dans les deux cas, la base ne garde que la fiche : titre, état, durée et lien.

## Règles

- Seulement des modèles permis en usage commercial. Retenus, tous deux sous licence Apache 2.0 : `Tongyi-MAI/Z-Image-Turbo` pour les
  images, `FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers` pour les clips. À ne pas prendre : `Qwen-Image-2.1` et
  `quanhaol/Wan2.2-TI2V-5B-Turbo`, interdits en usage commercial.
- Aucune personne réelle, aucun faux témoignage, aucune donnée de cliente.
- Une musique ne se pose qu'avec sa licence écrite dans la fiche.
- À la publication, coche l'étiquette d'Instagram pour l'IA. Elle est [demandée pour une vidéo réaliste](https://help.instagram.com/761121959519495) ;
  sans elle, [la vidéo n'est plus recommandée](https://techcrunch.com/2026/12/02/instagram-cracks-down-on-undisclosed-realistic-ai-generated-content/) aux nouvelles personnes.
  L'étiquette elle-même ne fait pas baisser la portée.
- Aucune clé dans le dépôt. Ce dépôt n'est pas relié à Vercel.

## Travailler dessus

Python et FFmpeg suffisent, sans rien installer.

```sh
python3 -m usine nouveau exemples/script-essai.txt     # range la fiche dans videos/
python3 -m usine voir videos/essai-technique
python3 -m usine valider videos/essai-technique --par Prénom --relu --aucune-personne-reelle
python3 -m usine monter videos/essai-technique

python3 outils/carnet.py       # refait le carnet 1 après un changement dans usine/
python3 outils/carnets_ia.py   # refait les carnets d'images et de clips
python3 -m unittest            # les essais, sans réseau ni modèle
```

La police est Montserrat, sous licence libre OFL (`usine/polices/OFL.txt`).

## Ce qui est prouvé

- Essayé ici : lecture et validation du script, montage complet (images, clips, fondus, sous-titres, voix, musique), format demandé par
  Instagram, et le carnet 1 joué cellule par cellule avec un faux Google Drive.
- Une vraie image et un vrai clip, faits par ces modèles, enchaînés par un fondu dans le montage.
- Les carnets d'images et de clips : refus d'un script non validé, choix des plans, reprise. Les deux modèles ont calculé une vraie image
  et un vrai clip, mais sur processeur.
- Le carnet des images, sur le vrai Google Colab de Djalil, le 22 décembre 2026 : deux images de 864 x 1536, rangées dans son Google Drive.
- Le carnet des clips, sur le même Colab, le 23 décembre : un clip de 5 secondes en 2,6 minutes, qualité rapide.
- Pas encore essayé : les carnets d'images et de clips sur une vraie fiche, le carnet 1 sur le vrai Colab, la qualité soignée des clips,
  une vraie voix. Détail : `docs/RESULTATS-IA.md`.
