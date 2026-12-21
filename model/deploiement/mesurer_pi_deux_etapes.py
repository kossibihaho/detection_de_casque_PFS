# Usage sur le Pi : python mesurer_pi_deux_etapes.py <dossier_detecteur_ncnn> <dossier_classifieur_ncnn> <video.mp4>
import sys, time, statistics, cv2
from ultralytics import YOLO
det, cls = YOLO(sys.argv[1], task="detect"), YOLO(sys.argv[2], task="classify")
cap = cv2.VideoCapture(sys.argv[3]); temps, n = [], 0
while n < 200:
    ok, img = cap.read()
    if not ok: break
    t0 = time.perf_counter()
    r = det.predict(img, imgsz=[544, 960], conf=0.55, verbose=False)[0]
    for c, (x1, y1, x2, y2) in zip(r.boxes.cls.tolist(), r.boxes.xyxy.tolist()):
        if int(c) in (0, 1, 3):
            h = y2 - y1; cote = 0.4 * h; cx = (x1 + x2) / 2; haut = max(0, y1 - 0.05 * h)
            tete = img[int(haut):int(haut + cote), max(0, int(cx - cote / 2)):int(cx + cote / 2)]
            if tete.size: cls.predict(tete, imgsz=96, verbose=False)
    temps.append(time.perf_counter() - t0); n += 1
temps = temps[5:]
print(f"{len(temps)} images : {statistics.mean(temps)*1000:.0f} ms en moyenne, "
      f"{1/statistics.mean(temps):.2f} images/s, 95e centile {sorted(temps)[int(.95*len(temps))]*1000:.0f} ms")
