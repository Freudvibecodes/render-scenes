"""Render the short on every GPU of this machine, then encode one silent video.
Needs next to it: scene.py, anim_sd.py, lips_sd.json, plus decrypted private files (tl_sd.json, board_sd.py, phone_sd.py, fonts)"""
import os, subprocess, sys, time, json, glob
HERE = os.path.dirname(os.path.abspath(__file__)); W = '/workspace'
PY = f'{W}/py13/bin/python'
if not os.path.exists(PY):
    subprocess.run('pip install -q uv && uv venv -p 3.13 /workspace/py13 && uv pip install -q --python /workspace/py13/bin/python bpy zstandard pillow numpy imageio-ffmpeg', shell=True, check=True)
ng = int(subprocess.run('nvidia-smi -L | wc -l', shell=True, capture_output=True, text=True).stdout.strip() or 1)
N = int(json.load(open(os.path.join(HERE, 'tl_sd.json')))['total'] * 24)
OUT = f'{W}/fr'; os.makedirs(OUT, exist_ok=True)
done = {int(os.path.basename(p)[2:7]) for p in glob.glob(f'{OUT}/f_*.png')}
todo = [f for f in range(N) if f not in done]
chunks = [todo[i::ng] for i in range(ng)]
print(f'GPUs {ng}, frames {N}, to do {len(todo)}', flush=True)
procs = []
for i, ch in enumerate(chunks):
    if not ch: continue
    env = dict(os.environ, ENGINE='CYCLES_GPU', GPU_INDEX=str(i), SCALE='1', SAMPLES='16', FPS='24', OUTDIR=OUT,
               BOARD_PNG=f'{W}/board_{i}.png', PHONE_PNG=f'{W}/phone_{i}.png', FRAMES=','.join(map(str, ch)))
    procs.append(subprocess.Popen([PY, os.path.join(HERE, 'anim_sd.py')], env=env, stdout=open(f'{W}/log_{i}.txt', 'w'), stderr=subprocess.STDOUT))
t0 = time.time()
while any(p.poll() is None for p in procs):
    time.sleep(30); n = len(glob.glob(f'{OUT}/f_*.png'))
    print(f'{n}/{N} frames  {(time.time() - t0) / 60:.1f} min', flush=True)
print('exit codes', [p.returncode for p in procs], flush=True)
missing = [f for f in range(N) if not os.path.exists(f'{OUT}/f_{f:05d}.png')]
if missing: print('MISSING', len(missing), missing[:20]); sys.exit(1)
ff = subprocess.run([PY, '-c', 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'], capture_output=True, text=True).stdout.strip()
subprocess.run([ff, '-y', '-framerate', '24', '-i', f'{OUT}/f_%05d.png', '-c:v', 'libx264', '-crf', '16', '-preset', 'medium', '-pix_fmt', 'yuv420p', f'{W}/sd_silent.mp4'], check=True)
print('VIDEO_DONE', f'{W}/sd_silent.mp4', flush=True)
