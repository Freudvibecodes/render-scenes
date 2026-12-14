"""Render the Short (2 GPUs) + its end card, encode both."""
import os, subprocess, time, glob, json
HERE = os.path.dirname(os.path.abspath(__file__)); W = '/workspace'; PY = f'{W}/py13/bin/python'
if not os.path.exists(PY):
    subprocess.run('pip install -q uv && uv venv -p 3.13 /workspace/py13 && uv pip install -q --python /workspace/py13/bin/python bpy zstandard pillow numpy imageio-ffmpeg', shell=True, check=True)
NG = max(1, len(subprocess.run('nvidia-smi -L', shell=True, capture_output=True, text=True).stdout.strip().splitlines()))
N = int(json.load(open(os.path.join(HERE, 'tl_cp.json')))['total'] * 24)
def launch(i, frames, out, extra={}):
    os.makedirs(out, exist_ok=True)
    env = dict(os.environ, ENGINE='CYCLES_GPU', GPU_INDEX=str(i % NG), SCALE='1', SAMPLES='16', FPS='24', OUTDIR=out, BOARD_PNG=f'{W}/board_{i}{len(extra)}.png', FRAMES=','.join(map(str, frames)), **extra)
    return subprocess.Popen([PY, os.path.join(HERE, 'anim_cp.py')], env=env, stdout=open(f'{W}/log_{i}_{len(extra)}.txt', 'w'), stderr=subprocess.STDOUT)
END = dict(STAGE_OVR='{"END": [300.0, 303.6]}', CUTS_OVR='[[0, "MEDC"], [300.0, "E_LIST"], [303.6, "MEDC"]]', TSHIFT='-300')
t0 = time.time(); half = N // 2
P = [launch(0, list(range(0, half)) , f'{W}/fr'), launch(1, list(range(half, N)), f'{W}/fr')]
while any(p.poll() is None for p in P):
    time.sleep(30); print(f'{len(glob.glob(W + "/fr/f_*.png"))}/{N} frames {(time.time() - t0) / 60:.1f} min', flush=True)
P = [launch(0, list(range(0, 44)), f'{W}/endf', END), launch(1, list(range(44, 87)), f'{W}/endf', END)]
for p in P: p.wait()
print('render done', (time.time() - t0) / 60, flush=True)
ff = subprocess.run([PY, '-c', 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'], capture_output=True, text=True).stdout.strip()
for d, out, n in ((f'{W}/fr', f'{W}/cp_silent.mp4', N), (f'{W}/endf', f'{W}/cp_end.mp4', 87)):
    miss = [f for f in range(n) if not os.path.exists(f'{d}/f_{f:05d}.png')]
    print('missing', d, miss[:20], flush=True)
    subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', '24', '-i', f'{d}/f_%05d.png', '-c:v', 'libx264', '-crf', '14', '-preset', 'medium', '-pix_fmt', 'yuv420p', out], check=True)
subprocess.run(f'cd {W} && tar cf cp_out.tar cp_silent.mp4 cp_end.mp4', shell=True)
print('ALL_DONE', flush=True)
