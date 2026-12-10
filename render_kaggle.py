# Kaggle launcher: copies the scene from this repo, renders on both GPUs, encodes a silent mp4.
import subprocess, sys, os, json, time, urllib.request, shutil
R = '/kaggle/temp/rs'; W = '/kaggle/temp/orw'; os.makedirs(W, exist_ok=True)
for n in ('scene.py', 'anim.py', 'board.py', 'tl.json', 'lips.json'): shutil.copy(f'{R}/{n}', W)
os.chdir(W); CFG = json.load(open(f'{R}/render.json'))
t0 = time.time()
if not os.path.exists('/kaggle/temp/pyb/bpy'): subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--no-deps', '--target', '/kaggle/temp/pyb', 'bpy', 'zstandard'])
if not os.path.exists('PatrickHand-Regular.ttf'): urllib.request.urlretrieve('https://github.com/google/fonts/raw/main/ofl/patrickhand/PatrickHand-Regular.ttf', 'PatrickHand-Regular.ttf')
print('setup', round(time.time() - t0), 's | config', CFG, flush=True)
FPS = CFG['fps']; N = int(json.load(open('tl.json'))['total'] * FPS)
shutil.rmtree(W + '/frames', ignore_errors=True)
try: NG = len([l for l in subprocess.run(['nvidia-smi', '-L'], capture_output=True, text=True).stdout.splitlines() if l.startswith('GPU')])
except Exception: NG = 0
ENG = 'CYCLES_GPU' if NG else 'CYCLES_CPU'
print('gpus', NG, 'cpus', os.cpu_count(), ENG, flush=True)
NP = NG or 1
procs = []
for gi in range(NP):
    env = dict(os.environ, PYTHONPATH='/kaggle/temp/pyb', ENGINE=ENG, GPU_INDEX=str(gi), SCALE=str(CFG['scale']), SAMPLES=str(CFG['samples']), FPS=str(FPS),
               FRAMES=','.join(str(f) for f in range(gi, N, NP)), OUTDIR=W + '/frames', BOARD_PNG=W + f'/board{gi}.png')
    procs.append(subprocess.Popen([sys.executable, '-W', 'ignore', 'anim.py'], env=env, stdout=open(f'log{gi}.txt', 'w'), stderr=subprocess.STDOUT))
t1 = time.time()
while any(p.poll() is None for p in procs):
    time.sleep(60); done = len([f for f in os.listdir(W + '/frames') if f.startswith('f_')]) if os.path.exists(W + '/frames') else 0
    print('progress', done, '/', N, round(time.time() - t1), 's', flush=True)
for gi in range(NP): print(open(f'log{gi}.txt').read()[-500:], flush=True)
print('render', round(time.time() - t1), 's for', N, 'frames', flush=True)
ff = shutil.which('ffmpeg')
if not ff:
    subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--target', '/kaggle/temp/ff', 'imageio-ffmpeg']); sys.path.insert(0, '/kaggle/temp/ff'); import imageio_ffmpeg; ff = imageio_ffmpeg.get_ffmpeg_exe()
r = subprocess.run([ff, '-y', '-v', 'error', '-framerate', str(FPS), '-i', W + '/frames/f_%05d.png', '-c:v', 'libx264', '-crf', str(CFG['crf']), '-preset', 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '/kaggle/working/' + CFG['out']], capture_output=True, text=True)
print('mp4', r.returncode, r.stderr[-300:], flush=True)
print('ALLDONE', flush=True)
