"""Fabrique les carnets d'images et de clips. Ce qui est commun aux deux n'est écrit qu'une fois, ici.

Le contrôle du script (usine/projet.py) est recopié dedans : à relancer après chaque changement.
    python3 outils/carnets_ia.py
"""

import json
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
CONTROLE = (RACINE / "usine/projet.py").read_text(encoding="utf-8").rstrip()
DIFFUSERS, TRANSFORMERS = "0.43.0", "5.27.1"

def carnet(nom, t):
    c = []
    def md(s): c.append({"cell_type": "markdown", "metadata": {}, "source": s.strip()})
    def code(s, cache=True):
        x = {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": s.strip()}
        if cache: x["metadata"]["cellView"] = "form"
        c.append(x)
    md(f"""
# Usine à vidéo : fabriquer les {t['noms']}

{t['but']}

**Avant de commencer :** menu *Exécution*, puis *Modifier le type d'exécution*, puis *T4 GPU*. Ensuite, lance les étapes de 1 à 6, dans l'ordre, avec le bouton ▶.

**Trois règles**
- Pas de personne reconnaissable, pas de faux témoignage, aucun nom ni histoire de cliente dans les descriptions.
- Regarde tout avant de t'en servir : l'IA fait des erreurs.
- Sur Instagram, coche l'étiquette IA quand le résultat a l'air réel.

**La session est gratuite et limitée.** Google peut la couper à tout moment. Garde l'onglet ouvert. Tout est rangé dans Google Drive au fur et à mesure : après une coupure, relance les étapes, ce qui est déjà fait est sauté.
""")
    code(f"""
#@title 1. Tes réglages
#@markdown Le nom du dossier de la vidéo, dans *Mon Drive / usine-a-video*. Laisse vide pour un essai avec les scènes de l'étape 2.
VIDEO = "" #@param {{type:"string"}}
#@markdown Pour un essai seulement : commence petit, pour voir la qualité et le temps.
NOMBRE_D_ESSAIS = {t['essais']} #@param {{type:"slider", min:1, max:36, step:1}}
{t['reglages']}
#@markdown Change ce numéro pour obtenir d'autres versions. Pour refaire un plan d'une vidéo, efface d'abord son fichier dans *medias*.
VERSION = 1 #@param {{type:"integer"}}
print("Vidéo :", VIDEO.strip() or "aucune, simple essai", "|", largeur, "x", hauteur)
""")
    scenes = t["scenes"]
    code("""
#@title 2. Les scènes d'essai { display-mode: "code" }
# Une ligne par scène : le sujet, puis la description EN ANGLAIS (le modèle la comprend mieux).
# Décris un lieu, un objet, une lumière%s. Évite les visages, les mains et les textes à lire.
SCENES = [
%s
]
print(len(SCENES), "scènes d'essai.")
""" % (t["conseil"], "\n".join(f"    ({s!r}, {d!r}),".replace("'", '"') for s, d in scenes)), cache=False)
    code("%%writefile controle_script.py\n" + CONTROLE)
    code(f"""
#@title 3. Préparer la machine et le dossier (environ 2 minutes)
import re, subprocess, sys, unicodedata
from pathlib import Path
import torch

if not torch.cuda.is_available():
    raise SystemExit("Pas de carte graphique. Menu Exécution, Modifier le type d'exécution, T4 GPU. "
                     "Si Google refuse, le quota gratuit est atteint : réessaie demain.")
CARTE = "cuda"
carte = torch.cuda.get_device_properties(0)
print(f"Carte : {{carte.name}}, {{carte.total_memory / 1e9:.0f}} Go")
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "diffusers=={DIFFUSERS}", "transformers=={TRANSFORMERS}",
                "accelerate", {t['paquets']}], check=True)

from google.colab import drive
drive.mount("/content/drive")
USINE = Path("/content/drive/MyDrive/usine-a-video")
""")
    code(f"""
#@title 4. Choisir quoi fabriquer, puis charger l'IA ({t['chargement']})
import gc
{t['imports']}
from controle_script import Refus, est_id, exiger_valide, manquants

def vider():
    gc.collect()
    torch.cuda.empty_cache()

def nom_simple(texte):
    texte = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", texte).strip("-")

A_FAIRE = []
if VIDEO.strip():
    if not est_id(VIDEO.strip()):
        raise SystemExit("Le nom du dossier ne prend que des minuscules, des chiffres et des tirets.")
    DOSSIER = USINE / VIDEO.strip()
    try:
        fiche = exiger_valide(DOSSIER)
    except Refus as refus:
        raise SystemExit(str(refus))
    a_fabriquer = {{plan["id"] for plan in manquants(DOSSIER, fiche)}}
    for rang, plan in enumerate(fiche["plans"]):
        if plan["type"] == "{t['type']}" and plan["id"] in a_fabriquer:
            A_FAIRE.append(dict(description=plan["invite"], graine=VERSION * 1000 + rang,
                                fichier=DOSSIER / "medias" / f"{{plan['id']}}{t['ext']}"))
else:
    DOSSIER = USINE / "essais"
    for i in range(NOMBRE_D_ESSAIS):
        n, graine = i % len(SCENES), VERSION * 1000 + i // len(SCENES)
        sujet, description = SCENES[n]
        # L'empreinte change avec la description : une scène modifiée donne un nouveau fichier.
        empreinte = sum(ord(l) * (p + 1) for p, l in enumerate(description)) % 100000
        nom = f"{{nom_simple(sujet)}}-{{n + 1:02d}}-{{largeur}}x{{hauteur}}-g{{graine}}-{{empreinte:05d}}{t['ext']}"
        A_FAIRE.append(dict(description=description, graine=graine, fichier=DOSSIER / nom))
A_FAIRE = [plan for plan in A_FAIRE if not plan["fichier"].exists()]
if not A_FAIRE:
    raise SystemExit("Rien à fabriquer : tout est déjà dans le dossier. Passe à l'étape 6.")
print(len(A_FAIRE), "{t['nom']}(s) à fabriquer, dans", A_FAIRE[0]["fichier"].parent)

{t['charger'].strip()}
vider()
print("L'IA est prête.")
""")
    code(f"""
#@title 5. Fabriquer
import csv, os, shutil, time
from datetime import datetime
{t['fabriquer'].strip()}

def noter(plan, secondes):
    journal = DOSSIER / "journal-ia.csv"
    neuf = not journal.exists()
    with journal.open("a", newline="", encoding="utf-8-sig" if neuf else "utf-8") as f:
        ligne = csv.writer(f, delimiter=";")
        if neuf:
            ligne.writerow(["date", "fichier", "description", "graine", "secondes de calcul", "origine"])
        ligne.writerow([datetime.now().strftime("%Y-%m-%d %H:%M"), plan["fichier"].name, plan["description"],
                        plan["graine"], round(secondes), "Fabriqué par une IA ({t['modele']})"])

for numero, plan in enumerate(A_FAIRE, 1):
    fichier = plan["fichier"]
    if fichier.exists():
        continue
    debut = time.time()
    try:
        resultat = fabriquer(TEXTES[plan["description"]], plan["graine"])
    except torch.cuda.OutOfMemoryError:
        vider()
        raise SystemExit("La carte manque de place. {t['moins']}, puis menu Exécution, "
                         "Redémarrer la session, et relance tout.")
    brouillon = Path("/tmp") / fichier.name
    enregistrer(resultat, brouillon)
    # Copie sous un nom provisoire : un fichier coupé en route ne passe jamais pour un plan fini.
    fichier.parent.mkdir(parents=True, exist_ok=True)
    provisoire = fichier.with_name(fichier.name + ".part")
    shutil.copyfile(brouillon, provisoire)
    os.replace(provisoire, fichier)
    brouillon.unlink()
    secondes = time.time() - debut
    noter(plan, secondes)
    print(f"{{numero}}/{{len(A_FAIRE)}}  {{fichier.name}}  en {{secondes / 60:.1f}} min. "
          f"Reste environ {{secondes * (len(A_FAIRE) - numero) / 60:.0f}} min.")
    vider()
print("Terminé.")
""")
    code(t["regarder"])
    md(f"""
**Quand tu as fini :** menu *Exécution*, puis *Déconnecter et supprimer l'environnement d'exécution*. Cela rend la carte et ménage ton quota gratuit. Tes fichiers restent dans Drive.

{t['credits']}
""")
    for i, x in enumerate(c):
        x["id"] = f"etape-{i}"
    nb = {
        "cells": c,
        "metadata": {
            "accelerator": "GPU",
            "colab": {"provenance": [], "gpuType": "T4", "name": nom},
            "kernelspec": {"name": "python3", "display_name": "Python 3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    return json.dumps(nb, ensure_ascii=False, indent=1) + "\n"

S = [("Rupture", "A switched-off smartphone with a dark screen on a wooden bedside table at night, warm lamp light, soft shadows, brown and gold color palette{0}, cinematic, shallow depth of field", "slow camera push in"),
 ("Rupture", "Rain running down a window in the evening, warm amber street lights blurred behind the glass, brown and gold color palette{0}, melancholic and calm, cinematic", "static camera"),
 ("Dépendance affective", "A steaming cup of tea next to a phone on a kitchen table, morning light{0}, warm brown and gold tones, cinematic", "static camera"),
 ("Dépendance affective", "A pair of shoes and a bag waiting beside an open front door, sunlight entering the hallway{0}, cinematic", "slow camera move toward the light"),
 ("Schémas relationnels", "Circles spreading slowly on the surface of dark still water, golden reflections, top view{0}, cinematic", "static camera"),
 ("Schémas relationnels", "A spiral stone staircase seen from above, warm light{0}, cinematic", "slow rotating camera"),
 ("Limites", "A half-open wooden garden gate in soft evening light, tall grass moving in the wind{0}, cinematic", "static camera"),
 ("Limites", "A calm sea stopping at the edge of a sandy beach, gentle waves, golden hour, low camera angle{0}, cinematic", "static camera"),
 ("Confiance", "An open blank notebook and a pen on a desk near a window, linen curtain moving in the breeze, warm morning light{0}, cinematic", "slow camera push in"),
 ("Confiance", "A small green plant on a windowsill, sunlight on its leaves, close shot{0}, shallow depth of field, cinematic", "static camera"),
 ("Aimer à nouveau", "Two coffee cups on a small cafe terrace table, sunlight through tree leaves{0}, warm tones, cinematic", "slow camera move to the right"),
 ("Aimer à nouveau", "Sunrise over a quiet path through a wheat field, light mist{0}, golden light, cinematic", "slow forward camera move")]

clips = dict(noms="clips", nom="clip", type="clip", ext=".mp4", essais=1, modele="FastWan 2.2 5B",
 but="Ce carnet fabrique de courts plans d'ambiance de 5 secondes, sans son. Ils servent d'images sous la voix ou le texte. Le montage se fait ensuite dans l'usine à vidéo.",
 conseil=" et un seul mouvement", scenes=[(s, d.format(", " + m)) for s, d, m in S],
 reglages='''FORMAT = "Vertical (Reel, story)" #@param ["Vertical (Reel, story)", "Horizontal"]
QUALITE = "Rapide (448 x 832)" #@param ["Rapide (448 x 832)", "Soignée (704 x 1280)"]
petit, grand = (448, 832) if QUALITE.startswith("Rapide") else (704, 1280)
largeur, hauteur = (petit, grand) if FORMAT.startswith("Vertical") else (grand, petit)
IMAGES, IMAGES_PAR_SECONDE = 121, 24''',
 paquets='"ftfy", "imageio", "imageio-ffmpeg"', chargement="10 à 20 minutes, environ 24 Go à télécharger",
 imports="import html, ftfy\nfrom diffusers import AutoencoderKLWan, WanTransformer3DModel\nfrom transformers import AutoTokenizer, UMT5EncoderModel",
 moins="Choisis « Rapide » à l'étape 1",
 charger='''
# Deux modèles libres, licence Apache 2.0 : usage commercial permis. Versions figées.
WAN = dict(pretrained_model_name_or_path="Wan-AI/Wan2.2-TI2V-5B-Diffusers", revision="b8fff7315c768468a5333511427288870b2e9635")
FASTWAN = dict(pretrained_model_name_or_path="FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers", revision="3e187042a324f6f5fb68fd22110a78725253de8f")

# D'abord le modèle qui lit les descriptions, seul sur la carte, puis on l'enlève.
transformeur = decodeur = None
vider()
lecteur = AutoTokenizer.from_pretrained(**WAN, subfolder="tokenizer")
encodeur = UMT5EncoderModel.from_pretrained(**WAN, subfolder="text_encoder", dtype=torch.bfloat16, device_map=CARTE)
TEXTES = {}
with torch.no_grad():
    for description in {plan["description"] for plan in A_FAIRE}:
        propre = re.sub(r"\\s+", " ", html.unescape(ftfy.fix_text(description))).strip()
        mots = lecteur(propre, padding="max_length", max_length=512, truncation=True, return_tensors="pt").to(CARTE)
        sortie = encodeur(mots.input_ids, mots.attention_mask).last_hidden_state
        # Au-delà de la fin du texte, le modèle attend des zéros.
        TEXTES[description] = (sortie * mots.attention_mask[..., None]).float().cpu()
del encodeur, sortie
vider()

# Ensuite le modèle qui dessine, rangé en 8 bits pour laisser de la place, et celui qui rend les images.
transformeur = WanTransformer3DModel.from_pretrained(**FASTWAN, subfolder="transformer", torch_dtype=torch.float16, device_map=CARTE)
transformeur.enable_layerwise_casting(storage_dtype=torch.float8_e4m3fn, compute_dtype=torch.float16)
decodeur = AutoencoderKLWan.from_pretrained(**WAN, subfolder="vae", torch_dtype=torch.float16).to(CARTE)
decodeur.enable_tiling()
''',
 fabriquer='''
import imageio

# FastWan dessine en trois passages, à ces trois niveaux de bruit (valeurs données par ses auteurs).
PASSAGES = [1000, 757, 522]

@torch.no_grad()
def fabriquer(texte, graine):
    hasard = torch.Generator("cpu").manual_seed(graine)
    forme = (1, decodeur.config.z_dim, (IMAGES - 1) // 4 + 1, hauteur // 16, largeur // 16)
    bruit = lambda: torch.randn(forme, generator=hasard).to(CARTE)
    image = bruit()
    texte = texte.to(CARTE, torch.float16)
    for rang, passage in enumerate(PASSAGES):
        prevision = transformeur(hidden_states=image.half(), timestep=torch.tensor([passage], device=CARTE),
                                 encoder_hidden_states=texte, return_dict=False)[0].float()
        image = image - passage / 1000 * prevision
        if rang + 1 < len(PASSAGES):
            suivant = PASSAGES[rang + 1] / 1000
            image = (1 - suivant) * image + suivant * bruit()
    vider()
    moyenne = torch.tensor(decodeur.config.latents_mean, device=CARTE).view(1, -1, 1, 1, 1)
    ecart = torch.tensor(decodeur.config.latents_std, device=CARTE).view(1, -1, 1, 1, 1)
    video = decodeur.decode((image * ecart + moyenne).half(), return_dict=False)[0][0]
    if not torch.isfinite(video).all():
        raise SystemExit("Le calcul a débordé, le clip serait noir. Change VERSION à l'étape 1 et relance.")
    return ((video.float().clamp(-1, 1) + 1) * 127.5).round().byte().permute(1, 2, 3, 0).cpu().numpy()

def enregistrer(images, chemin):
    imageio.mimwrite(chemin, images, fps=IMAGES_PAR_SECONDE, codec="libx264", quality=8, macro_block_size=1)
''',
 regarder='''
#@title 6. Regarder les clips
import base64, html
from IPython.display import HTML, display

if VIDEO.strip():
    faits = sorted((USINE / VIDEO.strip() / "medias").glob("*.mp4"))
else:
    faits = sorted((USINE / "essais").glob("*.mp4"), key=lambda f: f.stat().st_mtime, reverse=True)
blocs = []
for fichier in faits[:12]:
    donnees = base64.b64encode(fichier.read_bytes()).decode()
    blocs.append(f'<figure style="margin:0;width:220px"><video controls loop muted style="width:100%" '
                 f'src="data:video/mp4;base64,{donnees}"></video><figcaption>{html.escape(fichier.name)}</figcaption></figure>')
display(HTML('<div style="display:flex;flex-wrap:wrap;gap:12px">' + "".join(blocs) + "</div>"))
print(len(faits), "clip(s). Au plus 12 sont montrés ici, le reste est dans Drive.")
''',
 credits="Modèles : [FastWan 2.2 5B](https://huggingface.co/FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers) et [Wan 2.2 5B](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B-Diffusers), licence Apache 2.0.")

images = dict(noms="images", nom="image", type="image", ext=".png", essais=2, modele="Z-Image-Turbo",
 but="Ce carnet fabrique des images d'ambiance pour les vidéos, les publications et les stories. Le texte s'ajoute ensuite, au montage.",
 conseil="", scenes=[(s, d.format("")) for s, d, m in S],
 reglages='''FORMAT = "Vidéo et story 9:16 (864 x 1536)" #@param ["Vidéo et story 9:16 (864 x 1536)", "Publication 4:5 (1024 x 1280)", "Carré (1024 x 1024)"]
import re
largeur, hauteur = map(int, re.search(r"(\\d+) x (\\d+)", FORMAT).groups())''',
 paquets='"pillow"', chargement="10 à 20 minutes, environ 33 Go à télécharger",
 imports="from diffusers import ZImagePipeline, ZImageTransformer2DModel\nfrom transformers import AutoModel",
 moins="Choisis le format carré à l'étape 1",
 charger='''
# Modèle libre d'Alibaba, licence Apache 2.0 : usage commercial permis. Version figée.
Z = dict(pretrained_model_name_or_path="Tongyi-MAI/Z-Image-Turbo", revision="f332072aa78be7aecdf3ee76d5c247082da564a6")

# D'abord le modèle qui lit les descriptions, seul sur la carte, puis on l'enlève.
atelier = dessinateur = None
vider()
encodeur = AutoModel.from_pretrained(**Z, subfolder="text_encoder", dtype=torch.bfloat16, device_map=CARTE)
lecture = ZImagePipeline.from_pretrained(**Z, transformer=None, vae=None, text_encoder=encodeur)
TEXTES = {}
with torch.no_grad():
    for description in {plan["description"] for plan in A_FAIRE}:
        TEXTES[description] = lecture.encode_prompt(description, device=CARTE, do_classifier_free_guidance=False)[0][0].cpu()
del encodeur, lecture
vider()

# Ensuite le modèle qui dessine, rangé en 8 bits pour laisser de la place.
CALCUL = torch.float16
dessinateur = ZImageTransformer2DModel.from_pretrained(**Z, subfolder="transformer", torch_dtype=CALCUL, device_map=CARTE)
dessinateur.enable_layerwise_casting(storage_dtype=torch.float8_e4m3fn, compute_dtype=CALCUL)
# La carte T4 calcule quatre fois plus vite en float16, mais certaines couches y dépassent le maximum et donnent une image noire.
# Leur sortie passe juste après dans une normalisation, qui ignore l'échelle : on la divise par 32 sans changer l'image.
for nom, couche in dessinateur.named_modules():
    if nom.endswith("feed_forward.w3"):
        couche.register_forward_hook(lambda couche, entree, sortie: sortie / 32)
    elif nom.endswith("to_out.0"):
        couche.register_forward_pre_hook(lambda couche, entree: (entree[0] / 32,))
atelier = ZImagePipeline.from_pretrained(**Z, transformer=dessinateur, text_encoder=None, tokenizer=None, torch_dtype=torch.float32)
atelier.vae.to(CARTE)
atelier.vae.enable_tiling()
''',
 fabriquer='''
def fabriquer(texte, graine):
    dessin = atelier(prompt_embeds=[texte.to(CARTE, CALCUL)], width=largeur, height=hauteur, num_inference_steps=9,
                     guidance_scale=0.0, generator=torch.Generator("cpu").manual_seed(graine)).images[0]
    clair, sombre = dessin.convert("L").getextrema()[::-1]
    if clair - sombre < 8:
        raise SystemExit("L'image est vide. Change VERSION à l'étape 1 et relance.")
    return dessin

def enregistrer(dessin, chemin):
    dessin.save(chemin)
''',
 regarder='''
#@title 6. Regarder les images
import base64, html, io
from IPython.display import HTML, display
from PIL import Image

if VIDEO.strip():
    faites = sorted((USINE / VIDEO.strip() / "medias").glob("*.png"))
else:
    faites = sorted((USINE / "essais").glob("*.png"), key=lambda f: f.stat().st_mtime, reverse=True)
blocs = []
for fichier in faites[:24]:
    vignette = Image.open(fichier).convert("RGB")
    vignette.thumbnail((440, 780))
    tampon = io.BytesIO()
    vignette.save(tampon, "JPEG", quality=85)
    donnees = base64.b64encode(tampon.getvalue()).decode()
    blocs.append(f'<figure style="margin:0;width:220px"><img style="width:100%" src="data:image/jpeg;base64,{donnees}">'
                 f'<figcaption>{html.escape(fichier.name)}</figcaption></figure>')
display(HTML('<div style="display:flex;flex-wrap:wrap;gap:12px">' + "".join(blocs) + "</div>"))
print(len(faites), "image(s). Au plus 24 sont montrées ici, le reste est dans Drive.")
''',
 credits="Modèle : [Z-Image-Turbo](https://huggingface.co/Tongyi-MAI/Z-Image-Turbo), licence Apache 2.0.")
CARNETS = {"2-images.ipynb": images, "3-clips.ipynb": clips}

if __name__ == "__main__":
    for nom, contenu in CARNETS.items():
        (RACINE / "colab" / nom).write_text(carnet(nom, contenu), encoding="utf-8")
        print("Écrit :", nom)
