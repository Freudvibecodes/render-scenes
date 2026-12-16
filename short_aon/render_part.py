"""Render a frame range (START..END-1) on all GPUs + the end card; encode part.mp4 and end.mp4."""
import os, subprocess, time, glob, json
HERE = os.path.dirname(os.path.abspath(__file__)); W = '/workspace'; PY = f'{W}/py13/bin/python'
if not os.path.exists(PY):
    subprocess.run('pip install -q uv && uv venv -p 3.13 /workspace/py13 && uv pip install -q --python /workspace/py13/bin/python bpy zstandard pillow numpy imageio-ffmpeg', shell=True, check=True)
NG = max(1, len(subprocess.run('nvidia-smi -L', shell=True, capture_output=True, text=True).stdout.strip().splitlines()))
A, B = int(os.environ['START']), int(os.environ['END']); SMP = os.environ.get('SMP', '24')
def launch(i, frames, out, extra={}):
    os.makedirs(out, exist_ok=True)
    env = dict(os.environ, ENGINE='CYCLES_GPU', GPU_INDEX=str(i % NG), SCALE='1', SAMPLES=SMP, FPS='24', OUTDIR=out, BOARD_PNG=f'{W}/pboard_{i}{len(extra)}.png',
               FRAMES=','.join(map(str, frames)), ASSETS=os.path.join(HERE, '..', 'assets'), MIXAMO=os.path.join(HERE, 'mixamo'), **extra)
    return subprocess.Popen([PY, os.path.join(HERE, 'anim_aon.py')], env=env, stdout=open(f'{W}/plog_{i}_{len(extra)}.txt', 'w'), stderr=subprocess.STDOUT)
END = dict(STAGE_OVR='{"END": [300.0, 303.6]}', CUTS_OVR='[[0, "MEDC"], [300.0, "E_DIM"], [303.6, "MEDC"]]', TSHIFT='-300')
t0 = time.time(); NP = max(2, NG); fr = list(range(A, B))
P = [launch(j, fr[j::NP], f'{W}/pfr') for j in range(NP)]
while any(p.poll() is None for p in P):
    time.sleep(30); print(f'{len(glob.glob(W + "/pfr/f_*.png"))}/{len(fr)} frames {(time.time() - t0) / 60:.1f} min', flush=True)
NOEND = os.environ.get('NOEND') == '1'
P = [] if NOEND else [launch(j, list(range(j, 87, NP)), f'{W}/endf', END) for j in range(NP)]
for p in P: p.wait()
ff = subprocess.run([PY, '-c', 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'], capture_output=True, text=True).stdout.strip()
print('missing', [f for f in fr if not os.path.exists(f'{W}/pfr/f_{f:05d}.png')][:20], flush=True)
subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', '24', '-start_number', str(A), '-i', f'{W}/pfr/f_%05d.png', '-frames:v', str(B - A), '-c:v', 'libx264', '-crf', '14', '-preset', 'medium', '-pix_fmt', 'yuv420p', f'{W}/aon_part.mp4'], check=True)
if not NOEND: subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', '24', '-i', f'{W}/endf/f_%05d.png', '-c:v', 'libx264', '-crf', '14', '-preset', 'medium', '-pix_fmt', 'yuv420p', f'{W}/aon_end.mp4'], check=True)
subprocess.run(f'cd {W} && tar cf aon_part.tar aon_part.mp4' + ('' if NOEND else ' aon_end.mp4'), shell=True)
print('ALL_DONE', (time.time() - t0) / 60, flush=True)
