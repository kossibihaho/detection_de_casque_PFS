# voir_undefined.py : dessine les boîtes d'une image YOLO pour inspection
import sys, cv2
from pathlib import Path

label_path = Path(sys.argv[1])  # fichier .txt passé en argument
# L'image a le même nom que le label, dans le dossier images/ voisin
image_path = label_path.parent.parent / "images" / (label_path.stem + ".jpg")

img = cv2.imread(str(image_path))
h, w = img.shape[:2]  # dimensions réelles, pour convertir les coordonnées relatives
noms = ["DHelmet", "DNoHelmet", "motorbike", "undefined"]

for ligne in label_path.read_text().splitlines():
    if not ligne.strip():
        continue  # ignore les lignes vides
    c, xc, yc, bw, bh = ligne.split()
    c = int(c)
    # Conversion du format YOLO (centre, taille relatifs) vers coins en pixels
    x1 = int((float(xc) - float(bw) / 2) * w)
    y1 = int((float(yc) - float(bh) / 2) * h)
    x2 = int((float(xc) + float(bw) / 2) * w)
    y2 = int((float(yc) + float(bh) / 2) * h)
    couleur = (0, 0, 255) if c == 3 else (0, 255, 0)  # rouge pour undefined (format BGR)
    cv2.rectangle(img, (x1, y1), (x2, y2), couleur, 2)
    cv2.putText(img, noms[c], (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, couleur, 1)

cv2.imwrite("inspection.jpg", img)  # image annotée enregistrée dans le dossier courant
print("Image enregistrée : inspection.jpg")
