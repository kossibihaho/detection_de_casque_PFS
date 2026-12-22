# Partie intelligence artificielle

## Introduction

La partie intelligence artificielle fournit au système un modèle qui, sur chaque image de la caméra, trouve les deux-roues motorisés et dit si leur conducteur porte un casque. Ce modèle doit tourner hors ligne sur un Raspberry Pi 4 sans accélérateur, à au moins 3 images par seconde (ENF1 du cahier des charges).

Le modèle livré (version 2) fonctionne en deux étapes. Un détecteur YOLO11n trouve les motos et les personnes. Un classifieur yolo11s-cls décide ensuite « casque » ou « sans casque » sur un recadrage de la tête. Une règle de décision combine enfin les images d’un même passage pour produire un seul statut : `helmet`, `no_helmet` ou `uncertain`.

Ce chapitre couvre les objectifs 1, 3, 4 et 8 du sujet : l’étude des approches existantes, l’entraînement et l’évaluation du modèle, son optimisation pour le Pi, et la mesure de sa précision, de son temps de traitement et de sa fiabilité. Le code, les notebooks et les résultats détaillés sont dans le dossier `model/` et le fichier `docs/resultats.md` du dépôt.

## État de l’art

La détection automatique du port du casque est passée en dix ans de méthodes à caractéristiques manuelles à des détecteurs profonds de type YOLO. Les meilleures équipes ajoutent aujourd’hui une deuxième étape de classification et une logique temporelle sur la vidéo. Notre choix (détecteur léger, classifieur de tête, vote par passage) suit cette tendance, mais avec des modèles assez petits pour un Raspberry Pi.

### Méthodes classiques

[Dahiya et al. (IJCNN 2016)](https://raiithold.iith.ac.in/2987) détectent les deux-roues par soustraction de fond, puis classent la région de la tête avec des descripteurs HOG, SIFT ou LBP. Ils annoncent 93,8 % de précision en 11,6 ms par image. Ces méthodes demandent une caméra fixe et un fond stable, et elles supportent mal les occlusions et la circulation dense.

### Détecteurs profonds en une étape

[Siebert et Lin (2019)](https://arxiv.org/abs/1910.13232) entraînent un RetinaNet sur 910 séquences filmées au Myanmar, avec 36 classes qui combinent la position et le casque de chaque occupant. Ils obtiennent 72,3 % de mAP pondérée à 14 images/s sur GPU. Ce travail montre que le nombre de classes et le déséquilibre entre elles sont la principale difficulté.

Le [7e AI City Challenge (Naphade et al., CVPR 2023)](https://arxiv.org/abs/2304.07500) a fait de la détection des infractions au port du casque sa piste 5. Les vidéos sont filmées en Inde en 1920×1080 à 10 images/s, avec sept classes : la moto, puis le conducteur et deux passagers, chacun avec ou sans casque ([Agorku et al., 2023](https://arxiv.org/abs/2304.09246)). Notre jeu de données provient de cette piste. La plupart des équipes y entraînent un seul détecteur sur toutes les classes :

- [Agorku et al. (2023)](https://arxiv.org/abs/2304.09246) combinent cinq YOLOv5 et obtiennent 0,527 de mAP (11e place).
- [Tsai et al. (CVPRW 2023)](https://openaccess.thecvf.com/content/CVPR2023W/AICity/papers/Tsai_Video_Analytics_for_Detecting_Motorcyclist_Helmet_Rule_Violations_CVPRW_2023_paper.pdf) utilisent un YOLOv7-E6E avec un module d’attention et atteignent 0,642 (4e place).

### Approches en deux étapes et logique vidéo

- [Zhang, Cui et Su (CVPRW 2024)](https://openaccess.thecvf.com/content/CVPR2024W/AICity/html/Zhang_A_Coarse-to-fine_Two-stage_Helmet_Detection_Method_for_Motorcyclists_CVPRW_2024_paper.html) localisent d’abord grossièrement les personnes et les motos, puis un second modèle classe finement chaque personne (39,4 % de mAP sur le test 2024).
- [Van Luong et al. (CVPRW 2024)](https://openaccess.thecvf.com/content/CVPR2024W/AICity/papers/Van_Luong_Motorcyclist_Helmet_Violation_Detection_Framework_by_Leveraging_Robust_Ensemble_and_CVPRW_2024_paper.pdf) fusionnent quatre détecteurs, associent personnes et motos, suivent les objets avec SORT et corrigent les scores des classes rares (0,479, 3e place).

Ces systèmes gagnent en précision en empilant de gros modèles sur GPU. Aucun ne vise un processeur embarqué.

### Briques retenues pour l’embarqué

| Brique | Référence | Rôle dans notre système |
| --- | --- | --- |
| YOLO11 (tailles n à x, variante -cls pour la classification) | [Khanam et Hussain, 2024](https://arxiv.org/abs/2410.17725) | Détecteur YOLO11n et classifieur yolo11s-cls |
| ByteTrack | [Zhang et al., 2021](https://arxiv.org/abs/2110.06864) | Suivi des personnes d’une image à l’autre pour voter par passage |
| NCNN | [Tencent, dépôt GitHub](https://github.com/Tencent/ncnn) | Inférence optimisée pour processeur ARM, sans dépendance externe |

### Positionnement

Notre travail reprend trois idées de l’état de l’art : un détecteur YOLO récent, une deuxième étape spécialisée sur la tête comme Zhang et al., et une décision prise sur toute la trajectoire plutôt que sur une image. Il en diffère sur un point : la contrainte de 3 images/s sur un Raspberry Pi 4 sans accélérateur. Nous avons donc choisi les plus petits modèles (2,6 M de paramètres pour le détecteur, 0,27 GFLOP pour le classifieur) et mesuré le coût de chaque ajout en millisecondes.

## Données

Le modèle est entraîné sur 4 118 images de 97 vidéos de circulation indiennes, découpées par vidéo en 5 plis de validation et 15 vidéos de test jamais vues avant l’évaluation finale.

### Source et classes

Les images viennent de la piste 5 de l’AI City Challenge, dans sa [copie Roboflow, version 1](https://universe.roboflow.com/thesis-dataset-dxaoy/ai-city-challenge/dataset/1) : 4 168 images en 1280×720 extraites de 98 vidéos. Le dataset d’origine est réservé à un usage académique. Nous le citons ici mais ne le redistribuons pas.

Cette version a 4 classes au lieu des 7 de la piste d’origine :

| Classe | Ce que la boîte entoure | Rôle dans notre système |
| --- | --- | --- |
| `DHelmet` | Le conducteur entier, avec casque | Personne à juger |
| `DNoHelmet` | Le conducteur entier, sans casque | Personne à juger |
| `motorbike` | Le deux-roues motorisé | Regroupe les occupants d’un même véhicule |
| `undefined` | Un passager, ou un conducteur impossible à classer | Personne, ignorée pour la décision |

### Nettoyage

Le nettoyage retire la vidéo 001, dont les annotations sont fausses (50 images), et une boîte vide. Il reste 4 118 images et 22 847 boîtes : 10 694 `motorbike`, 7 078 `DHelmet`, 2 888 `DNoHelmet` et 2 187 `undefined`. La classe à détecter, `DNoHelmet`, est donc 2,5 fois plus rare que `DHelmet`.

Les têtes sont petites. Une boîte de conducteur mesure en médiane 83 px de haut avec casque et 93 px sans casque, sur une image de 720 px. La tête n’en occupe qu’environ 40 %, soit 35 px environ.

### Découpage par vidéo

Toutes les images d’une même vidéo restent dans le même groupe. Sinon, des images presque identiques se retrouveraient à la fois en entraînement et en test, et les scores seraient trop optimistes. Le découpage est figé dans `model/donnees/decoupage.csv` (graine 42) et équilibré en classes :

| Groupe | Vidéos | DHelmet | DNoHelmet | motorbike | undefined |
| --- | --- | --- | --- | --- | --- |
| Pli 0 | 17 | 1 213 | 561 | 1 963 | 466 |
| Pli 1 | 17 | 1 196 | 448 | 1 763 | 258 |
| Pli 2 | 16 | 1 215 | 452 | 1 923 | 331 |
| Pli 3 | 16 | 1 127 | 480 | 1 693 | 414 |
| Pli 4 | 16 | 1 140 | 522 | 1 778 | 364 |
| Test | 15 | 1 187 | 425 | 1 574 | 354 |

Chaque choix de méthode est jugé en validation croisée sur les 5 plis (moyenne ± écart-type). Le test sert une seule fois, pour le modèle final.

## Première étape : le détecteur YOLO11n

Le détecteur retenu est un YOLO11n pré-entraîné sur COCO, entraîné à 960 px pendant 17 époques sur les 82 vidéos d’entraînement. Il atteint un mAP50 de 0,635 sur le test (0,638 ± 0,031 en validation croisée), mais seulement 0,443 sur la classe `DNoHelmet`.

### Règles de la démarche

- **Un seul changement par expérience**, jugé sur le mAP50 de `DNoHelmet` en validation, sans perdre plus de 0,02 au global.
- **Bruit mesuré avant de conclure** : deux graines donnent jusqu’à 0,063 d’écart sur `DNoHelmet`. Un gain sur une seule graine doit donc dépasser 0,06, sinon il est vérifié avec une seconde graine.
- **Test utilisé une seule fois**, après tous les choix.
- **Environnement** : Kaggle, GPU Tesla T4, Ultralytics 8.4, graine 0. Le notebook `model/notebooks/01_detecteur_kaggle.ipynb` refait toute la chaîne.

### Expériences sur le pli 0

| Expérience | Changement | DNoHelmet (mAP50) | Décision |
| --- | --- | --- | --- |
| Référence | YOLO11n, 960 px, paramètres par défaut | 0,570 | Retenue |
| E1 | Perte pondérée par classe (`cls_pw=0.5`) | Pas de gain mesurable | Rejetée |
| E2 | Résolution 640 px | 0,491 (−0,079) | Rejetée, 960 px confirmé |
| E3 | Images dégradées ajoutées (brume, flou, nuit) | +0,028 avec la graine 0, −0,132 avec la graine 1 | Rejetée |

Aucune correction ne bat la référence. L’analyse des erreurs explique pourquoi : sur le pli 0, 47 % des conducteurs sans casque sont détectés comme casqués, dans 10 des 11 vidéos concernées. Le cas typique est un motard aux cheveux foncés vu de dos, que le modèle confond avec un casque noir. L’erreur est visuelle : elle ne vient ni du déséquilibre des classes ni seulement de la qualité d’image.

### Validation croisée et modèle final

La validation croisée sur les 5 plis estime le mAP50 de `DNoHelmet` à 0,51 ± 0,12. L’écart entre plis (0,12) dépasse l’écart entre graines : la performance dépend d’abord des vidéos. Le modèle final est entraîné sur les 82 vidéos et arrêté à l’époque 17, le maximum de la courbe moyenne des plis.

| Classe | Validation croisée | Test (15 vidéos) |
| --- | --- | --- |
| DHelmet | 0,715 ± 0,074 | 0,777 |
| DNoHelmet | 0,507 ± 0,122 | 0,443 |
| motorbike | 0,859 ± 0,060 | 0,866 |
| undefined | 0,473 ± 0,091 | 0,454 |
| Toutes classes | 0,638 ± 0,031 | 0,635 |

Toutes les classes du test restent dans la fourchette de la validation croisée. Le point faible est la précision de `DNoHelmet` : 0,32 par image, car 23 % des casqués et 40 % des passagers sont pris pour des sans casque.

### Optimisation pour le Raspberry Pi

Le modèle est exporté au format NCNN avec une entrée rectangulaire 544×960 au lieu de 960×960. Les bandes de remplissage disparaissent : le calcul passe de 14,9 à 8,4 GFLOPs (−44 %) et les détections sont identiques à 100 % à celles de PyTorch. Une version 384×640 est aussi exportée en solution de repli si le Pi est trop lent.

Ce détecteur seul ne suffisait pas : par passage, il n’alertait que 38 % des motards sans casque en validation croisée, avec une précision des alertes de 39 %. C’est ce constat qui a motivé la deuxième étape.

## Deuxième étape : le classifieur de tête (modèle v2)

Le modèle v2 garde le détecteur v1 pour trouver les personnes et confie le jugement « casque ou non » à un classifieur yolo11s-cls de 96 px, qui regarde seulement la tête. Ce classifieur atteint une AUC de 0,901 en validation croisée, contre 0,584 pour le même classifieur sur le corps entier.

![Chaîne de traitement du modèle v2](figures/chaine_modele_v2.png)

### Pourquoi une deuxième étape

Dans le détecteur, la tête d’un motard ne fait que quelques pixels une fois l’image réduite à 544×960. Le même réseau doit à la fois trouver la personne et juger ce détail. Le classifieur, lui, reçoit un recadrage de la tête pris dans l’image complète en 1280×720 : il voit environ deux fois plus de pixels, et sur la seule zone utile. Cette approche reprend l’idée du « grossier puis fin » de Zhang et al. (2024), avec des modèles assez petits pour le Pi.

### Données du classifieur

Aucune nouvelle photo n’a été prise. Les 9 966 boîtes `DHelmet` et `DNoHelmet` déjà annotées donnent autant de recadrages de tête. Chaque recadrage est un carré de côté égal à 40 % de la hauteur de la boîte, qui commence 5 % au-dessus du haut de la boîte. Le découpage par vidéo reste le même que pour le détecteur.

### Choix du classifieur

Six configurations ont été comparées en validation croisée sur les vraies boîtes, avec 20 époques chacune. Le rappel et la précision portent sur la classe « sans casque » au seuil 0,5.

| Configuration | AUC | Rappel | Précision |
| --- | --- | --- | --- |
| yolo11n-cls, 96 px (base) | 0,888 | 0,511 | 0,923 |
| Recadrage à 50 % au lieu de 40 % | 0,868 | 0,436 | 0,932 |
| 3e classe « inconnu » pour les passagers | 0,870 | 0,543 | 0,927 |
| yolo11n-cls, 128 px | 0,891 | 0,585 | 0,873 |
| 3e classe + 128 px | 0,884 | 0,606 | 0,934 |
| **yolo11s-cls, 96 px (retenu)** | **0,901** | **0,649** | **0,897** |
| Témoin : corps entier au lieu de la tête | 0,584 |  |  |

La version « s » à 96 px a la meilleure AUC et le meilleur rappel. Elle ne coûte que 0,27 GFLOP par tête, 30 fois moins que le détecteur. Le témoin sur le corps entier confirme que le gain vient bien du recadrage de la tête.

Ce classifieur prend 25 % des passagers (`undefined`) pour des sans casque. Seul le conducteur vote dans la règle par passage, ce qui limite l’effet de ces erreurs.

### Variantes testées de bout en bout

Trois variantes ont été comparées en validation croisée, chaque pli avec son propre détecteur, sur 94 passages sans casque et 226 avec casque.

| Variante | Sans casque alertés | Fausses alertes | Précision des alertes |
| --- | --- | --- | --- |
| Détecteur seul (référence) | 28 % | 2,7 % | 57 % |
| A : détecteur seul, seuil sans casque à 0,70 et passagers exclus | 23 % | 0 % | 88 % |
| **B : le classifieur remplace le jugement du détecteur (retenue)** | **52 %** | **2,2 %** | **72 %** |

La variante A ne laisse passer aucune fausse alerte mais rate plus de motards que le détecteur seul. La variante B double le taux d’alerte et réduit les fausses alertes. Un détecteur réentraîné sur une seule classe « personne » a aussi été essayé : il n’a pas atteint le critère de 85 % de précision fixé à l’avance et n’a pas été gardé.

## Règle de décision par passage

Le système ne décide pas image par image : il attend d’avoir vu un motard pendant au moins 1,6 s, puis tranche par un vote pondéré, ou répond « incertain ». Cette règle applique le §9 du cahier des charges. Elle est codée dans `edge/counter.py` et réglée dans `config/config.example.yaml`.

### Fonctionnement

1. **Un vote par image.** Parmi les personnes rattachées à une moto, seule la plus sûre selon le détecteur vote. Les passagers ne votent donc pas.
2. **Une détection peu sûre ne vote pas.** Seules les personnes détectées avec une confiance d’au moins 0,55 sont envoyées au classifieur, qui retient la classe la plus probable.
3. **Chaque vote a un poids** égal à la confiance du classifieur multipliée par la surface de la boîte. Une personne proche et nette pèse plus qu’une silhouette lointaine.
4. **Présence minimale de 1,6 s**, soit 5 images à 0,4 s d’intervalle. En dessous, le passage est « incertain ».
5. **Seuil de 60 %.** Le statut `helmet` ou `no_helmet` n’est donné que si un côté réunit au moins 60 % des votes pondérés. Sinon, le passage est « incertain ».

### Réglage

Les valeurs (seuil de 60 %, 5 images, pondération confiance × surface) ont été choisies en validation croisée de bout en bout, chaque pli étant jugé par son propre détecteur. Le critère était fixé avant le réglage : au plus 5 % de motards casqués accusés à tort, puis le plus d’alertes justes possible. Le test n’a servi qu’après ce choix.

Pour le panneau LED, nous conseillons un message ciblé seulement pour `no_helmet`, et un message général de sécurité pour `helmet` et `uncertain`. Une erreur coûte alors peu : un motard casqué mal jugé voit au pire un rappel général.

## Résultats : précision, temps de traitement et fiabilité

Sur les 15 vidéos de test, le modèle v2 alerte 64 % des motards sans casque, accuse à tort 2,1 % des motards casqués et a raison dans 98 % des passages tranchés. Il coûte 163 ms par image sur un processeur Kaggle, contre 111 ms pour le détecteur seul.

### Précision par passage sur le test

Le test compte 14 passages de motards sans casque et 48 de motards casqués. Les deux modèles utilisent la même règle du §9.

| Indicateur | Détecteur seul (v1) | Deux étapes (v2) |
| --- | --- | --- |
| Sans casque alertés | 64 % (9/14) | 64 % (9/14), intervalle 39 à 84 % |
| Casqués accusés à tort | 6,2 % (3/48) | 2,1 % (1/48), intervalle 0,4 à 11 % |
| Précision des alertes | 56 % | 69 % |
| Exactitude hors incertains (EF5) | 92 % | 98 % |
| Passages incertains | 21 % | 15 % |
| Passages manqués | 19 % | 19 % |

Intervalles de Wilson à 95 %. Le gain du v2 porte sur les fausses alertes, pas sur le rappel : il trouve autant de sans casque, mais en accuse trois fois moins à tort. En validation croisée (94 et 226 passages, échantillon plus grand), il passe de 28 à 52 % de sans casque alertés et de 87,5 à 91,3 % d’exactitude.

### Temps de traitement

Mesures sur le processeur Kaggle (4 cœurs Intel), au format NCNN, par image :

| Étape | Temps |
| --- | --- |
| Détecteur 544×960 | 111 ms |
| Classifieur de tête (par tête) | 5,9 ms |
| Chaîne complète v2 | 163 ms (+48 %) |
| Détecteur réduit 384×640 (repli) | 50 ms |

Ces temps ne prédisent pas ceux du Raspberry Pi, dont le processeur ARM est plus lent. La mesure sur le Pi se fait avec `model/deploiement/mesurer_vitesse_pi.py`, qui donne la médiane, le 95e centile et le nombre d’images par seconde pour le détecteur seul et pour les deux étapes. Si le Pi n’atteint pas 3 images/s, le détecteur 384×640 divise le temps de détection par deux.

### Fiabilité

- **Le gain n’est pas dû au hasard du test.** En rééchantillonnant les vidéos du test (bootstrap), le v2 est meilleur que le v1 dans 99 % des tirages pour la précision des alertes et 90 % pour les fausses alertes. Pour le rappel, ce n’est le cas que dans 65 % des tirages : sur ce point, les deux modèles ne se distinguent pas.
- **Les décisions sont reproductibles** : deux exécutions sur les mêmes vidéos donnent exactement les mêmes statuts (EF2).
- **La taille de la tête compte** : le classifieur a raison dans 80 % des cas pour les têtes de moins de 60 px, et jusqu’à 91 % au-delà de 130 px. La caméra du campus doit donc être placée assez près du passage.
- **L’identification du conducteur est imparfaite** : les règles géométriques testées pour séparer conducteur et passager ne retrouvent le conducteur que dans 58 à 62 % des cas. Le système fait donc voter la personne la plus sûre.

### Conformité au cahier des charges

| Exigence | Cible | Mesure | Statut |
| --- | --- | --- | --- |
| EF2 : décisions reproductibles | Identiques entre deux exécutions | Identiques | Atteint |
| EF5 : exactitude par passage | Au moins 85 % | 98 % sur le test | Atteint |
| EF6 : doublons | Au plus 5 % | 15 % sur le test | Non atteint |
| ENF1 : vitesse sur le Pi | Au moins 3 images/s | 6,1 images/s sur le processeur Kaggle | À mesurer |
| §9 : vote pondéré et statut incertain | Règle appliquée | Codée et réglée en validation croisée | Atteint |

Les doublons viennent surtout du dataset : ses images sont espacées de 0,4 s, si bien que le suivi perd des motards et compte deux passages au lieu d’un. Ils sont à remesurer à la cadence réelle du Pi.

## Limites et perspectives

La principale limite est que le modèle n’a jamais vu le campus : il a appris sur des caméras de circulation indiennes, et ses performances sur notre site restent à mesurer.

### Limites

- **Changement de domaine.** Angle de vue, distance, casques, vêtements et lumière diffèrent entre l’Inde et le campus. Les chiffres de ce chapitre ne garantissent pas ceux du site réel.
- **Test de petite taille.** Avec 14 passages sans casque, le taux d’alerte de 64 % a un intervalle de confiance de 39 à 84 %. La validation croisée (94 passages) donne une estimation plus prudente : 52 %.
- **Environ un motard sans casque sur deux reste sans alerte**, et environ 3 alertes sur 10 sont fausses en validation croisée. Le système convient à de la sensibilisation, pas à de la sanction.
- **Cas visuellement ambigus** : cheveux foncés vus de dos, têtes de moins de 60 px, images floues ou brumeuses.
- **Doublons à 15 %**, au-dessus de la cible de 5 % (EF6).
- **Vitesse sur le Pi non mesurée** à ce jour.

### Perspectives

1. Mesurer la vitesse sur le Raspberry Pi 4 et passer au détecteur 384×640 si la cible de 3 images/s n’est pas atteinte.
2. Filmer quelques heures sur le campus, annoter un échantillon de passages et mesurer le taux d’alerte et les fausses alertes sur place.
3. Affiner le classifieur de tête sur ces images du campus : c’est le moyen le plus direct de réduire le changement de domaine, et il ne demande que des recadrages de tête.
4. Régler le suivi à la cadence réelle du Pi (`config/bytetrack_pi.yaml`) pour ramener les doublons sous 5 %.
5. Réessayer le détecteur à une seule classe « personne », qui manquait moins de passages (14,7 % contre 17,5 %) mais n’atteignait pas le critère de précision.

## Références

1. Agorku G. et al. (2023). [Real-Time Helmet Violation Detection Using YOLOv5 and Ensemble Learning](https://arxiv.org/abs/2304.09246). arXiv:2304.09246.
2. Dahiya K., Singh D., Mohan C. K. (2016). [Automatic detection of bike-riders without helmet using surveillance videos in real-time](https://raiithold.iith.ac.in/2987). IJCNN 2016.
3. Khanam R., Hussain M. (2024). [YOLOv11: An Overview of the Key Architectural Enhancements](https://arxiv.org/abs/2410.17725). arXiv:2410.17725.
4. Naphade M. et al. (2023). [The 7th AI City Challenge](https://arxiv.org/abs/2304.07500). CVPR Workshops 2023.
5. Siebert F. W., Lin H. (2019). [Detecting motorcycle helmet use with deep learning](https://arxiv.org/abs/1910.13232). Accident Analysis & Prevention.
6. Tencent. [ncnn : framework d’inférence pour mobile et embarqué](https://github.com/Tencent/ncnn). Dépôt GitHub.
7. Tsai C.-M. et al. (2023). [Video Analytics for Detecting Motorcyclist Helmet Rule Violations](https://openaccess.thecvf.com/content/CVPR2023W/AICity/papers/Tsai_Video_Analytics_for_Detecting_Motorcyclist_Helmet_Rule_Violations_CVPRW_2023_paper.pdf). CVPR Workshops 2023.
8. Van Luong T. et al. (2024). [Motorcyclist Helmet Violation Detection Framework by Leveraging Robust Ensemble and Augmentation Methods](https://openaccess.thecvf.com/content/CVPR2024W/AICity/papers/Van_Luong_Motorcyclist_Helmet_Violation_Detection_Framework_by_Leveraging_Robust_Ensemble_and_CVPRW_2024_paper.pdf). CVPR Workshops 2024.
9. Zhang H., Cui Z., Su F. (2024). [A Coarse-to-fine Two-stage Helmet Detection Method for Motorcyclists](https://openaccess.thecvf.com/content/CVPR2024W/AICity/html/Zhang_A_Coarse-to-fine_Two-stage_Helmet_Detection_Method_for_Motorcyclists_CVPRW_2024_paper.html). CVPR Workshops 2024.
10. Zhang Y. et al. (2021). [ByteTrack: Multi-Object Tracking by Associating Every Detection Box](https://arxiv.org/abs/2110.06864). arXiv:2110.06864.
11. Jeu de données : [AI City Challenge, copie Roboflow, version 1](https://universe.roboflow.com/thesis-dataset-dxaoy/ai-city-challenge/dataset/1), issu de la piste 5 de l’[AI City Challenge](https://www.aicitychallenge.org/). Usage académique.
12. Dépôt du projet : [detection\_de\_casque\_PFS](https://github.com/kossibihaho/detection_de_casque_PFS) (dossier `model/`, `docs/resultats.md`, Release `modele-v2`).
