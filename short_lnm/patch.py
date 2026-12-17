"""Re-render frame ranges RANGES='a-b,c-d' on all GPUs; encode one mp4 per range (seg_a.mp4) and tar them."""
import os, subprocess, time, glob
HERE = os.path.dirname(os.path.abspath(__file__)); W = '/workspace'; PY = f'{W}/py13/bin/python'
if not os.path.exists(PY):
    subprocess.run('pip install -q uv && uv venv -p 3.13 /workspace/py13 && uv pip install -q --python /workspace/py13/bin/python bpy zstandard pillow numpy imageio-ffmpeg', shell=True, check=True)
NG = max(1, len(subprocess.run('nvidia-smi -L', shell=True, capture_output=True, text=True).stdout.strip().splitlines()))
R = [tuple(map(int, r.split('-'))) for r in os.environ['RANGES'].split(',')]
fr = [f for a, b in R for f in range(a, b)]; SMP = os.environ.get('SMP', '24'); NP = max(2, NG); out = f'{W}/patch'; os.makedirs(out, exist_ok=True)
env = lambda i, fs: dict(os.environ, ENGINE='CYCLES_GPU', GPU_INDEX=str(i % NG), SCALE='1', SAMPLES=SMP, FPS='24', OUTDIR=out, BOARD_PNG=f'{W}/xboard_{i}.png',
                         FRAMES=','.join(map(str, fs)), ASSETS=os.path.join(HERE, '..', 'assets'), MIXAMO=os.path.join(HERE, 'mixamo'))
t0 = time.time(); P = [subprocess.Popen([PY, os.path.join(HERE, 'anim_lnm.py')], env=env(j, fr[j::NP]), stdout=open(f'{W}/xlog_{j}.txt', 'w'), stderr=subprocess.STDOUT) for j in range(NP)]
while any(p.poll() is None for p in P):
    time.sleep(20); print(f'{len(glob.glob(out + "/f_*.png"))}/{len(fr)} frames {(time.time() - t0) / 60:.1f} min', flush=True)
ff = subprocess.run([PY, '-c', 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'], capture_output=True, text=True).stdout.strip()
print('missing', [f for f in fr if not os.path.exists(f'{out}/f_{f:05d}.png')][:20], flush=True)
for a, b in R: subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', '24', '-start_number', str(a), '-i', f'{out}/f_%05d.png', '-frames:v', str(b - a), '-c:v', 'libx264', '-crf', '14', '-preset', 'medium', '-pix_fmt', 'yuv420p', f'{W}/seg_{a}.mp4'], check=True)
subprocess.run(f'cd {W} && tar cf patch_out.tar seg_*.mp4', shell=True); print('ALL_DONE', (time.time() - t0) / 60, flush=True)
