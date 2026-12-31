"""Render virtual frames START..END-1. film first, then the end card frames (timing_end.json) (film length comes from tl_as.json / timing_pl.json). Writes pl_A_B.mp4"""
import os, subprocess, time, glob, json
HERE = os.path.dirname(os.path.abspath(__file__)); W = '/workspace/lg'; PY = '/workspace/py13/bin/python'; os.makedirs(W, exist_ok=True)
if not os.path.exists(PY):
    subprocess.run('pip install -q uv && uv venv -p 3.13 /workspace/py13 && uv pip install -q --python /workspace/py13/bin/python bpy zstandard pillow numpy imageio-ffmpeg', shell=True, check=True)
NG = max(1, len(subprocess.run('nvidia-smi -L', shell=True, capture_output=True, text=True).stdout.strip().splitlines()))
NF = round(json.load(open(f'{HERE}/timing_pl.json'))['total'] * 24); NE = round(json.load(open(f'{HERE}/timing_end.json'))['total'] * 24); A, B = int(os.environ.get('START', '0')), int(os.environ.get('END', str(NF + NE))); SMP = os.environ.get('SMP', '40'); SEQ = [(0, NF, None), (NF, NF + NE, '300')]
def launch(i, frames, out, extra={}):
    os.makedirs(out, exist_ok=True)
    env = dict(os.environ, ENGINE='CYCLES_GPU', GPU_INDEX=str(i % NG), SCALE='1', SAMPLES=SMP, FPS='24', OUTDIR=out, BOARD_PNG=f'{W}/pb_{i}_{extra.get("MODE_T", 0)}/board.png', FRAMES=','.join(map(str, frames)), ASSETS=os.path.join(HERE, '..', 'assets'), MIXAMO=os.path.join(HERE, 'mixamo'), **extra)
    env.pop('START', None); env.pop('END', None)
    return subprocess.Popen([PY, os.path.join(HERE, 'anim_as.py')], env=env, stdout=open(f'{W}/plog_{i}_{extra.get("MODE_T", 0)}.txt', 'w'), stderr=subprocess.STDOUT)
t0 = time.time(); NP = NG * int(os.environ.get('PER', '3')); DIRS = []; T = []
for a, b, m in SEQ:
    lo, hi = max(a, A), min(b, B)
    if lo < hi: T.append((f'{W}/pfr' if m is None else f'{W}/m{m}', [x - a for x in range(lo, hi)], {} if m is None else {'END_MODE': '1', 'MODE_T': m}, NP if m is None else 2))
for tr in range(4):                                                        # film and end card load together; anything missing gets another go
    P = []
    for out, F, ex, n in T:
        L = [f for f in F if not os.path.exists(f'{out}/f_{f:05d}.png')]; n = min(n if tr < 2 else NG, max(1, len(L)))
        P += [launch(j if not ex else j + 1, L[j::n], out, ex) for j in range(n) if L[j::n]]
    if not P: break
    while any(p.poll() is None for p in P): time.sleep(20); print(' '.join(f'{len(glob.glob(o + "/f_*.png"))}/{len(F)}' for o, F, _, _ in T), f'{(time.time() - t0) / 60:.1f} min', flush=True)
for out, F, ex, n in T: DIRS += [f'{out}/f_{f:05d}.png' for f in F]
os.makedirs(f'{W}/seq', exist_ok=True); miss = [d for d in DIRS if not os.path.exists(d)]; print('missing', miss[:20], flush=True)
for i, d in enumerate(DIRS):
    q = f'{W}/seq/s_{i:05d}.png'
    if os.path.exists(d) and not os.path.exists(q): os.symlink(d, q)
ff = subprocess.run([PY, '-c', 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'], capture_output=True, text=True).stdout.strip()
subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', '24', '-i', f'{W}/seq/s_%05d.png', '-c:v', 'libx264', '-crf', '13', '-preset', 'medium', '-pix_fmt', 'yuv420p', f'{W}/lg_{A:04d}_{B:04d}.mp4'], check=True)
print('ALL_DONE', len(DIRS), (time.time() - t0) / 60, flush=True)
