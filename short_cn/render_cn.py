"""Render frames START..END-1 (default: the whole film, 2,500 frames) on every GPU, plus the 126-frame end card unless NOEND=1; encode cn_part.mp4 / cn_end.mp4."""
import os, subprocess, time, glob, json
HERE = os.path.dirname(os.path.abspath(__file__)); W = '/workspace'; PY = f'{W}/py13/bin/python'
if not os.path.exists(PY):
    subprocess.run('pip install -q uv && uv venv -p 3.13 /workspace/py13 && uv pip install -q --python /workspace/py13/bin/python bpy zstandard pillow numpy imageio-ffmpeg', shell=True, check=True)
NG = max(1, len(subprocess.run('nvidia-smi -L', shell=True, capture_output=True, text=True).stdout.strip().splitlines()))
TOT = int((json.load(open(os.path.join(HERE, 'tl_cn.json')))['total'] + .75) * 24)
A, B = int(os.environ.get('START', '0')), int(os.environ.get('END', str(TOT))); SMP = os.environ.get('SMP', '40')
FR = [int(x) for x in os.environ['FRAMES'].split(',')] if os.environ.get('FRAMES') else list(range(A, B))
def launch(i, frames, out, extra={}):
    os.makedirs(out, exist_ok=True)
    env = dict(os.environ, ENGINE='CYCLES_GPU', GPU_INDEX=str(i % NG), SCALE='1', SAMPLES=SMP, FPS='24', OUTDIR=out, BOARD_PNG=f'{W}/pb_{i}_{len(extra)}/board.png',
               FRAMES=','.join(map(str, frames)), ASSETS=os.path.join(HERE, '..', 'assets'), MIXAMO=os.path.join(HERE, 'mixamo'), **extra)
    env.pop('START', None); env.pop('END', None)
    return subprocess.Popen([PY, os.path.join(HERE, 'anim_cn.py')], env=env, stdout=open(f'{W}/plog_{i}_{len(extra)}.txt', 'w'), stderr=subprocess.STDOUT)
t0 = time.time(); NP = NG * int(os.environ.get('PER', '3'))
P = [launch(j, FR[j::NP], f'{W}/pfr') for j in range(NP)]
while any(p.poll() is None for p in P):
    time.sleep(30); print(f'{len(glob.glob(W + "/pfr/f_*.png"))}/{len(FR)} frames {(time.time() - t0) / 60:.1f} min', flush=True)
NOEND = os.environ.get('NOEND') == '1'                       # end card: 126 frames (5.25 s)
P = [] if NOEND else [launch(j, list(range(j, 126, NP)), f'{W}/endf', {'END_MODE': '1'}) for j in range(NP)]
for p in P: p.wait()
if os.environ.get('FRAMES'): print('ALL_DONE stills', (time.time() - t0) / 60, flush=True); raise SystemExit
ff = subprocess.run([PY, '-c', 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'], capture_output=True, text=True).stdout.strip()
print('missing', [f for f in FR if not os.path.exists(f'{W}/pfr/f_{f:05d}.png')][:20], flush=True)
subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', '24', '-start_number', str(A), '-i', f'{W}/pfr/f_%05d.png', '-frames:v', str(B - A), '-c:v', 'libx264', '-crf', '14', '-preset', 'medium', '-pix_fmt', 'yuv420p', f'{W}/cn_part.mp4'], check=True)
if not NOEND: subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', '24', '-i', f'{W}/endf/f_%05d.png', '-c:v', 'libx264', '-crf', '14', '-preset', 'medium', '-pix_fmt', 'yuv420p', f'{W}/cn_end.mp4'], check=True)
subprocess.run(f'cd {W} && tar cf cn_part.tar cn_part.mp4' + ('' if NOEND else ' cn_end.mp4'), shell=True)
print('ALL_DONE', (time.time() - t0) / 60, flush=True)
