"""
Évaluation de la détection du port du casque PAR PASSAGE (et non par image).

Principe :
1. Les boîtes de conducteur d'une même vidéo sont reliées d'une image à la suivante
   par recouvrement (IoU) : une chaîne de boîtes forme un passage.
2. Les vrais passages viennent des annotations, les passages prédits des détections.
3. Chaque passage prédit reçoit une décision par vote : casque, sans_casque ou incertain.
4. On compare cette décision à l'étiquette majoritaire du vrai passage associé.

Utilisation depuis le notebook : régler conf_min, n_min et majorite sur les plis
de validation, puis mesurer une seule fois sur le test avec les réglages retenus.
"""
import glob
import os
from collections import Counter, defaultdict

DHELMET, DNOHELMET, UNDEFINED = 0, 1, 3
CLASSES_VERITE = {DHELMET, DNOHELMET}               # un vrai passage = un conducteur classé
CLASSES_PREDITES = {DHELMET, DNOHELMET, UNDEFINED}  # undefined est suivi mais ne vote pas


def video_et_numero(chemin):
    """'002_13_jpg.rf.xxx.jpg' -> ('002', 13). Numéro en entier pour trier 2 avant 10."""
    video, numero = os.path.basename(chemin).split("_")[:2]
    return video, int(numero)


def iou(a, b):
    """Recouvrement entre deux boîtes (x1, y1, x2, y2) normalisées."""
    largeur = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    hauteur = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = largeur * hauteur
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def lire_verite(dossier_images):
    """Annotations : {video: {numero: [(classe, 1.0, boite)]}}, conducteurs classés uniquement."""
    verite = defaultdict(dict)
    for image in glob.glob(os.path.join(dossier_images, "*")):
        video, numero = video_et_numero(image)
        etiquette = os.path.splitext(image.replace("/images/", "/labels/"))[0] + ".txt"
        boites = []
        if os.path.exists(etiquette):
            for ligne in open(etiquette):
                champs = ligne.split()
                if len(champs) == 5 and int(champs[0]) in CLASSES_VERITE:
                    cx, cy, w, h = map(float, champs[1:])
                    # format YOLO (centre, taille) converti en coins pour l'IoU
                    boites.append((int(champs[0]), 1.0, (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)))
        verite[video][numero] = boites
    return verite


def predire(modele, dossier_images, imgsz=960, batch=16):
    """Détections gardées dès conf 0,10 : le vrai seuil est appliqué plus tard, pendant le réglage."""
    predictions = defaultdict(dict)
    for r in modele.predict(dossier_images, imgsz=imgsz, conf=0.10, batch=batch, stream=True, verbose=False):
        video, numero = video_et_numero(r.path)
        b = r.boxes
        predictions[video][numero] = [
            (int(c), float(s), tuple(x))
            for c, s, x in zip(b.cls.tolist(), b.conf.tolist(), b.xyxyn.tolist())
            if int(c) in CLASSES_PREDITES
        ]
    return predictions


RAPPORT_ASPECT = 1280 / 720   # x normalisé par la largeur, y par la hauteur : on remet x à l'échelle de y


def centre_hauteur(b):
    """Centre (en unités de hauteur d'image) et hauteur d'une boîte normalisée."""
    return (b[0] + b[2]) / 2 * RAPPORT_ASPECT, (b[1] + b[3]) / 2, b[3] - b[1]


def suivre(images_video, conf_min=0.0, dist_max=1.0, trou_max=2):
    """Relie les boîtes d'une vidéo en passages : liste de {numero: detection}.

    Critère : distance entre les centres, en hauteurs de boîte, par image écoulée.
    L'IoU ne convient pas : à 0,4 s d'intervalle, un motard proche de la caméra se décale
    de plus que sa largeur et ses boîtes successives ne se recouvrent plus.
    Deux boîtes de tailles trop différentes (rapport des hauteurs > 1,5) ne sont pas reliées.
    """
    passages = []
    for numero in sorted(images_video):
        detections = [d for d in images_video[numero] if d[1] >= conf_min]
        candidats = []
        for i, p in enumerate(passages):
            derniere = max(p)
            ecart = numero - derniere
            if ecart > trou_max + 1:
                continue  # passage terminé
            x1, y1, h1 = centre_hauteur(p[derniere][2])
            for j, d in enumerate(detections):
                x2, y2, h2 = centre_hauteur(d[2])
                if max(h1, h2) > 1.5 * min(h1, h2):
                    continue  # tailles incompatibles : sans doute deux personnes différentes
                distance = ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5 / ((h1 + h2) / 2) / ecart
                if distance <= dist_max:
                    candidats.append((distance, i, j))
        pris_p, pris_d = set(), set()
        for _, i, j in sorted(candidats):  # les liaisons les plus courtes d'abord
            if i not in pris_p and j not in pris_d:
                passages[i][numero] = detections[j]
                pris_p.add(i)
                pris_d.add(j)
        # une boîte non reliée ouvre un nouveau passage
        passages += [{numero: d} for j, d in enumerate(detections) if j not in pris_d]
    return passages


def etiquette_verite(passage):
    """Classe majoritaire du vrai passage ; None en cas d'égalité (passage écarté)."""
    sans = sum(1 for d in passage.values() if d[0] == DNOHELMET)
    avec = len(passage) - sans
    return "sans_casque" if sans > avec else "casque" if avec > sans else None


def decider(passage, n_min, majorite):
    """Règle de décision du système : vote des images où le conducteur est classé."""
    votes = [d[0] for d in passage.values() if d[0] in (DHELMET, DNOHELMET)]
    if len(votes) < n_min:
        return "incertain"  # trop peu d'images fiables
    part_sans = votes.count(DNOHELMET) / len(votes)
    if part_sans >= majorite:
        return "sans_casque"
    if part_sans <= 1 - majorite:
        return "casque"
    return "incertain"  # vote trop partagé


def apparier(vrais, predits, iou_min=0.5):
    """Associe chaque vrai passage au passage prédit qui le recouvre sur le plus d'images."""
    paires = []
    for i, v in enumerate(vrais):
        for j, p in enumerate(predits):
            communes = sum(1 for n in v if n in p and iou(v[n][2], p[n][2]) >= iou_min)
            if communes:
                paires.append((communes, i, j))
    lien, pris = {}, set()
    for _, i, j in sorted(paires, reverse=True):
        if i not in lien and j not in pris:
            lien[i] = j
            pris.add(j)
    return lien


def preparer(verite, predictions, conf_min, longueur_min=1):
    """Suivi et appariement pour un seuil de confiance (étape coûteuse, une fois par seuil).

    Renvoie [(étiquette vraie, passage prédit ou None)] et les passages prédits sans vrai passage.
    """
    couples, orphelins = [], []
    for video in verite:
        vrais = suivre(verite[video])
        predits = suivre(predictions.get(video, {}), conf_min=conf_min)
        lien = apparier(vrais, predits)
        for i, v in enumerate(vrais):
            etiquette = etiquette_verite(v)
            if etiquette is not None and len(v) >= longueur_min:  # passages trop courts écartés
                couples.append((etiquette, predits[lien[i]] if i in lien else None))
        utilises = set(lien.values())
        orphelins += [p for j, p in enumerate(predits) if j not in utilises]
    return couples, orphelins


def compter(couples, orphelins, n_min, majorite):
    """Tableau vrai passage x décision, plus les alertes sans conducteur réel derrière."""
    tableau = {"sans_casque": Counter(), "casque": Counter()}
    for etiquette, passage in couples:
        decision = "manque" if passage is None else decider(passage, n_min, majorite)
        tableau[etiquette][decision] += 1
    alertes_orphelines = sum(1 for p in orphelins if decider(p, n_min, majorite) == "sans_casque")
    return tableau, alertes_orphelines


def metriques(tableau, alertes_orphelines):
    """Indicateurs qui comptent pour le panneau."""
    sans, avec = tableau["sans_casque"], tableau["casque"]
    n_sans, n_avec = sum(sans.values()), sum(avec.values())
    vraies = sans["sans_casque"]
    fausses = avec["sans_casque"] + alertes_orphelines
    return {
        "passages_sans_casque": n_sans,
        "passages_casque": n_avec,
        "alerte_si_sans_casque": vraies / max(n_sans, 1),
        "fausse_alerte_si_casque": avec["sans_casque"] / max(n_avec, 1),
        "precision_alertes": vraies / max(vraies + fausses, 1),
        "incertain_sans_casque": sans["incertain"] / max(n_sans, 1),
        "incertain_casque": avec["incertain"] / max(n_avec, 1),
        "manques": (sans["manque"] + avec["manque"]) / max(n_sans + n_avec, 1),
    }
