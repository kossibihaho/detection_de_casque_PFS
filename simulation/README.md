# Simulation de la caméra (flux RTSP)

Permet de tester le traitement embarqué sans la caméra Hikvision, à partir d'une vidéo diffusée en boucle sur un serveur RTSP local.

## Outils

- **MediaMTX** : serveur RTSP. Télécharger l'archive sur https://github.com/bluenviron/mediamtx/releases (`linux_amd64` sur PC, `linux_arm64` sur Raspberry Pi), la décompresser en dehors du dépôt.
- **FFmpeg** : `sudo apt install -y ffmpeg`

## Lancer la simulation

Lancer les trois terminaux dans cet ordre : serveur, diffusion, traitement.

Terminal 1, serveur RTSP (port 8554) :

```bash
./mediamtx
```

Terminal 2, diffusion de la vidéo en boucle, à vitesse réelle :

```bash
ffmpeg -re -stream_loop -1 -i simulation/sample.mp4 -vf scale=1280:-2 -r 25 -c:v libx264 -preset veryfast -tune zerolatency -g 25 -an -f rtsp -rtsp_transport tcp rtsp://localhost:8554/camera
```

Le flux est réduit à 1280x720 et 25 images/s pour simuler le sous-flux de la caméra, et publié en TCP (`-rtsp_transport tcp`) : en UDP, MediaMTX signale des paquets perdus (`RTP packets lost`) et le traitement reçoit des images abîmées (erreurs `h264 ... error while decoding`).

Terminal 3, traitement embarqué, avec dans `config/config.yaml` :

```yaml
camera:
  source: rtsp
  rtsp_url: rtsp://localhost:8554/camera
```

```bash
python -m edge.main --show
```

## Tester la reconnexion

Arrêter FFmpeg (Ctrl+C) pendant le traitement : le programme affiche `[RTSP] Flux interrompu` et réessaie toutes les `reconnect_delay` secondes sans s'arrêter. Relancer FFmpeg : le traitement reprend seul.

## Vidéos de test

Les vidéos ne sont pas dans Git (`*.mp4` ignoré). Vidéos utilisées pendant le développement (sources Pexels) :

| Fichier | Contenu | Résultat attendu |
|---|---|---|
| `sample.mp4` | Scooters arrêtés au feu puis démarrage, caméra fixe au sol | Comptage des départs au premier plan |
| `dense.mp4` | Trafic très dense, vue de face | Test de robustesse |

## La vraie caméra

Sous-flux de la Hikvision : `rtsp://UTILISATEUR:MOT_DE_PASSE@IP_CAMERA:554/Streaming/Channels/102` (`101` = flux principal, `102` = sous-flux en basse résolution, plus adapté au Raspberry Pi). Ne jamais commiter `config/config.yaml`, qui contient le mot de passe.
