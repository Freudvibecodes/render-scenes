"""Render virtual frames START..END-1. film first, then 122 end card frames (film length comes from tl_as.json / timing_pl.json). Writes pl_A_B.mp4"""
import os, subprocess, time, glob, json
HERE = os.path.dirname(os.path.abspath(__file__)); W = '/workspace/pl'; PY = '/workspace/py13/bin/python'; os.makedirs(W, exist_ok=True)
if not os.path.exists(PY):
    subprocess.run('pip install -q uv && uv venv -p 3.13 /workspace/py13 && uv pip install -q --python /workspace/py13/bin/python bpy zstandard pillow numpy imageio-ffmpeg', shell=True, check=True)
NG = max(1, len(subprocess.run('nvidia-smi -L', shell=True, capture_output=True, text=True).stdout.strip().splitlines()))
NF = round(json.load(open(f'{HERE}/timing_pl.json'))['total'] * 24); A, B = int(os.environ.get('START', '0')), int(os.environ.get('END', str(NF + 122))); SMP = os.environ.get('SMP', '40'); SEQ = [(0, NF, None), (NF, NF + 122, '300')]
def launch(i, frames, out, extra={}):
    os.makedirs(out, exist_ok=True)
    env = dict(os.environ, ENGINE='CYCLES_GPU', GPU_INDEX=str(i % NG), SCALE='1', SAMPLES=SMP, FPS='24', OUTDIR=out, BOARD_PNG=f'{W}/pb_{i}_{extra.get("MODE_T", 0)}/board.png', FRAMES=','.join(map(str, frames)), ASSETS=os.path.join(HERE, '..', 'assets'), MIXAMO=os.path.join(HERE, 'mixamo'), **extra)
    env.pop('START', None); env.pop('END', None)
    return subprocess.Popen([PY, os.path.join(HERE, 'anim_as.py')], env=env, stdout=open(f'{W}/plog_{i}_{extra.get("MODE_T", 0)}.txt', 'w'), stderr=subprocess.STDOUT)
t0 = time.time(); NP = NG * int(os.environ.get('PER', '3')); DIRS = []
for a, b, m in SEQ:
    lo, hi = max(a, A), min(b, B)
    if lo >= hi: continue
    out = f'{W}/pfr' if m is None else f'{W}/m{m}'; F = [x - a for x in range(lo, hi)]; ex = {} if m is None else {'END_MODE': '1', 'MODE_T': m}
    for tr in range(3):                                                    # anything missing gets another go
        L = [f for f in F if not os.path.exists(f'{out}/f_{f:05d}.png')]
        if not L: break
        P = [launch(j, L[j::NP], out, ex) for j in range(NP) if L[j::NP]]
        while any(p.poll() is None for p in P): time.sleep(20); print(f'{m}: {len(glob.glob(out + "/f_*.png"))}/{len(F)} {(time.time() - t0) / 60:.1f} min', flush=True)
    DIRS += [f'{out}/f_{f:05d}.png' for f in F]
os.makedirs(f'{W}/seq', exist_ok=True); miss = [d for d in DIRS if not os.path.exists(d)]; print('missing', miss[:20], flush=True)
for i, d in enumerate(DIRS):
    q = f'{W}/seq/s_{i:05d}.png'
    if os.path.exists(d) and not os.path.exists(q): os.symlink(d, q)
ff = subprocess.run([PY, '-c', 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'], capture_output=True, text=True).stdout.strip()
subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', '24', '-i', f'{W}/seq/s_%05d.png', '-c:v', 'libx264', '-crf', '13', '-preset', 'medium', '-pix_fmt', 'yuv420p', f'{W}/pl_{A:04d}_{B:04d}.mp4'], check=True)
print('ALL_DONE', len(DIRS), (time.time() - t0) / 60, flush=True)
