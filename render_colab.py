# Colab launcher: Python 3.13 via uv (bpy needs it), renders on the GPU, encodes a silent mp4 in /content.
import subprocess, os, json, time, shutil, urllib.request
R = '/content/rs'; W = '/content/orw'; os.makedirs(W, exist_ok=True)
for n in ('scene.py', 'anim.py', 'board.py', 'tl.json', 'lips.json'): shutil.copy(f'{R}/{n}', W)
os.chdir(W); CFG = json.load(open(f'{R}/render.json')); t0 = time.time()
sh = lambda c: subprocess.run(c, shell=True, check=True)
if not os.path.exists('/content/py13/bin/python'):
    sh('pip -q install uv && uv venv -q -p 3.13 /content/py13')
if not os.path.exists('PatrickHand-Regular.ttf'): urllib.request.urlretrieve('https://github.com/google/fonts/raw/main/ofl/patrickhand/PatrickHand-Regular.ttf', 'PatrickHand-Regular.ttf')
sh('uv pip install -q --python /content/py13/bin/python bpy zstandard pillow numpy')
sh("/content/py13/bin/python -c 'import PIL, bpy; print(\"deps ok\", bpy.app.version_string)'")
print('setup', round(time.time() - t0), 's | config', CFG, flush=True)
FPS = CFG['fps']; N = int(json.load(open('tl.json'))['total'] * FPS)
shutil.rmtree(W + '/frames', ignore_errors=True)
NG = len([l for l in subprocess.run(['nvidia-smi', '-L'], capture_output=True, text=True).stdout.splitlines() if l.startswith('GPU')])
ENG = 'CYCLES_GPU' if NG else 'CYCLES_CPU'; print('gpus', NG, ENG, flush=True)
env = dict(os.environ, ENGINE=ENG, GPU_INDEX='0', SCALE=str(CFG['scale']), SAMPLES=str(CFG['samples']), FPS=str(FPS), START='0', END=str(N), OUTDIR=W + '/frames', BOARD_PNG=W + '/board0.png')
p = subprocess.Popen(['/content/py13/bin/python', '-W', 'ignore', 'anim.py'], env=env, stdout=open('log0.txt', 'w'), stderr=subprocess.STDOUT)
t1 = time.time()
while p.poll() is None:
    time.sleep(60); done = len([f for f in os.listdir(W + '/frames') if f.startswith('f_')]) if os.path.exists(W + '/frames') else 0
    el = time.time() - t1; print(f'progress {done}/{N}  {el/60:.1f} min  eta {(N-done)*el/max(done,1)/60:.0f} min', flush=True)
print(open('log0.txt').read()[-600:], flush=True)
r = subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', str(FPS), '-i', W + '/frames/f_%05d.png', '-c:v', 'libx264', '-crf', str(CFG['crf']), '-preset', 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '/content/' + CFG['out']], capture_output=True, text=True)
print('mp4', r.returncode, r.stderr[-300:], 'ALLDONE', flush=True)
