# L'usine à vidéo : consignes

- Lis `README.md` d'abord. Interface et messages en français simple, qui tutoie.
- Aucun plan ne se fabrique sans `projet.exiger_valide(dossier)`. N'ajoute jamais de passage à côté. Seule exception :
  les scènes d'essai des carnets d'images et de clips, rangées dans `essais`, que le montage ne lit pas.
- Les b-rolls (carnet 4) sont un décor pour une vidéo déjà tournée par DOUMS : leur accord est le champ `valide_le` de la demande, posé par
  son clic dans l'application. Le carnet refuse sans lui (`usine/demande.py`). Ces images restent dans `b-rolls`, que le montage ne lit pas.
- La structure des scripts vient de Djalil : ne l'invente pas.
- `usine/projet.py` et `usine/demande.py` restent sans dépendance et lisibles seuls : les carnets d'images, de clips et de b-rolls les recopient.
- Le format de la demande est partagé avec le dépôt `montage-video` (`moteur/demande.js`). `exemples/demande-b-rolls.txt` est écrit par lui : si l'un change, change l'autre.
- Après un changement dans `usine/` : `python3 outils/carnet.py`, `python3 outils/carnets_ia.py`, puis `python3 -m unittest`.
- Modèles et musiques : usage commercial permis, licence notée. Aucun visage de personne réelle.
- Rien ne se paie, ne se publie ni ne se relie à Vercel sans l'accord de Djalil. Aucune clé dans le dépôt.
- Couleurs de DOUMS : brun `#211c18`, or `#ffc25b`, crème `#fffaf2`. Aucun bleu.
