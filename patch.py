# patch.py FRAMES_DIR PATCH_DIR : paste re-rendered mouth patches into finished frames with a soft edge
import json, sys, os, numpy as np
from PIL import Image
FD, PD = sys.argv[1], sys.argv[2]; OUT = sys.argv[3] if len(sys.argv) > 3 else FD
B = json.load(open(f'{PD}/boxes.json')); n = 0
for f, boxes in B.items():
    fp = f'{FD}/f_{int(f):05d}.png'
    if not os.path.exists(fp): continue
    im = np.asarray(Image.open(fp).convert('RGBA')).astype(np.float32)
    for k, x0, y0, x1, y1 in boxes:
        p = np.asarray(Image.open(f'{PD}/p_{int(f):05d}_{k}.png').convert('RGBA')).astype(np.float32)
        h, w = p.shape[:2]; h, w = min(h, y1 - y0), min(w, x1 - x0); p = p[:h, :w]
        fe = max(3, int(min(h, w) * .12))           # feather width
        ry = np.minimum(np.arange(h), np.arange(h)[::-1]); rx = np.minimum(np.arange(w), np.arange(w)[::-1])
        a = np.clip(np.minimum.outer(ry, rx) / fe, 0, 1)[..., None]
        im[y0:y0 + h, x0:x0 + w] = p * a + im[y0:y0 + h, x0:x0 + w] * (1 - a)
    Image.fromarray(im.clip(0, 255).astype(np.uint8)).save(f'{OUT}/f_{int(f):05d}.png'); n += 1
print('patched', n)
