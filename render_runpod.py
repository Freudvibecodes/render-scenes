# RunPod launcher: Python 3.13 via uv (bpy needs it), all GPUs on the pod, encodes a silent mp4 in /workspace.
import subprocess, os, sys, json, time, shutil, urllib.request
R = os.path.dirname(os.path.abspath(__file__)); W = '/workspace/orw'; OUT = '/workspace/anx_final_silent.mp4'
os.makedirs(W, exist_ok=True)
for n in ('scene.py', 'anim.py', 'board.py', 'tl.json', 'lips.json'): shutil.copy(f'{R}/{n}', W)
os.chdir(W); CFG = json.load(open(f'{R}/render.json')); t0 = time.time()
sh = lambda c: subprocess.run(c, shell=True, check=True)
PY = '/workspace/py13/bin/python'
if not os.path.exists(PY):
    sh(f'{sys.executable} -m pip install -q uv && {sys.executable} -m uv venv -q -p 3.13 /workspace/py13')
    sh(f'{sys.executable} -m uv pip install -q --python {PY} bpy zstandard pillow numpy imageio-ffmpeg')
if not os.path.exists('PatrickHand-Regular.ttf'): urllib.request.urlretrieve('https://github.com/google/fonts/raw/main/ofl/patrickhand/PatrickHand-Regular.ttf', 'PatrickHand-Regular.ttf')
FF = shutil.which('ffmpeg') or subprocess.run([PY, '-c', 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'], capture_output=True, text=True).stdout.strip()
print('setup', round(time.time() - t0), 's | config', CFG, '| ffmpeg', FF, flush=True)
FPS = CFG['fps']; N = int(json.load(open('tl.json'))['total'] * FPS)
shutil.rmtree(W + '/frames', ignore_errors=True)
NG = len([l for l in subprocess.run(['nvidia-smi', '-L'], capture_output=True, text=True).stdout.splitlines() if l.startswith('GPU')]) or 1
print('gpus', NG, flush=True)
procs = []
for gi in range(NG):
    env = dict(os.environ, ENGINE='CYCLES_GPU', GPU_INDEX=str(gi), SCALE=str(CFG['scale']), SAMPLES=str(CFG['samples']), FPS=str(FPS),
               FRAMES=','.join(str(f) for f in range(gi, N, NG)), OUTDIR=W + '/frames', BOARD_PNG=W + f'/board{gi}.png')
    procs.append(subprocess.Popen([PY, '-W', 'ignore', 'anim.py'], env=env, stdout=open(f'log{gi}.txt', 'w'), stderr=subprocess.STDOUT))
t1 = time.time()
while any(p.poll() is None for p in procs):
    time.sleep(20); done = len([f for f in os.listdir(W + '/frames') if f.startswith('f_')]) if os.path.exists(W + '/frames') else 0
    el = time.time() - t1; print(f'progress {done}/{N}  {el/60:.1f} min  eta {(N-done)*el/max(done,1)/60:.0f} min', flush=True)
for gi in range(NG): print(open(f'log{gi}.txt').read()[-400:], flush=True)
r = subprocess.run([FF, '-y', '-v', 'error', '-framerate', str(FPS), '-i', W + '/frames/f_%05d.png', '-c:v', 'libx264', '-crf', str(CFG['crf']), '-preset', 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', OUT], capture_output=True, text=True)
print('mp4', r.returncode, r.stderr[-300:], OUT, 'ALLDONE', round((time.time() - t0) / 60, 1), 'min', flush=True)
