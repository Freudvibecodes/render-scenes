# After the full render: re-render only the mouths for the new voices, paste them in, and re-encode.
import subprocess, os, json, time, shutil
R = '/content/rs'; W = '/content/orw'; P = '/content/patch'
for n in ('scene.py', 'anim.py', 'board.py', 'tl.json', 'lips.json', 'patch.py'): shutil.copy(f'{R}/{n}', W)
os.chdir(W); CFG = json.load(open(f'{R}/render.json')); FPS = CFG['fps']
FR = json.load(open(f'{R}/rerender_frames.json')); shutil.rmtree(P, ignore_errors=True); os.makedirs(P)
env = dict(os.environ, ENGINE='CYCLES_GPU', GPU_INDEX='0', SCALE=str(CFG['scale']), SAMPLES=str(CFG['samples']), FPS=str(FPS), CROP='1',
           FRAMES=','.join(map(str, FR)), OUTDIR=P, BOARD_PNG=P + '/board.png')
t0 = time.time(); p = subprocess.Popen(['/content/py13/bin/python', '-W', 'ignore', 'anim.py'], env=env, stdout=open('logp.txt', 'w'), stderr=subprocess.STDOUT)
while p.poll() is None:
    time.sleep(30); done = len(json.load(open(P + '/boxes.json'))) if os.path.exists(P + '/boxes.json') else 0
    el = time.time() - t0; print(f'patch progress {done}/{len(FR)}  {el/60:.1f} min', flush=True)
print(open('logp.txt').read()[-400:], flush=True)
subprocess.run(['/content/py13/bin/python', 'patch.py', W + '/frames', P], check=True)
r = subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', str(FPS), '-i', W + '/frames/f_%05d.png', '-c:v', 'libx264', '-crf', str(CFG['crf']), '-preset', 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '/content/final_silent_lipsync.mp4'], capture_output=True, text=True)
print('mp4', r.returncode, r.stderr[-300:], 'PATCHDONE', round((time.time() - t0) / 60, 1), 'min', flush=True)
