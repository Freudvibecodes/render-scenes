"""Re-render two segments (one per GPU) and encode each to its own clip."""
import os, subprocess, time, glob, json
HERE = os.path.dirname(os.path.abspath(__file__)); W = '/workspace'; PY = f'{W}/py13/bin/python'
if not os.path.exists(PY):
    subprocess.run('pip install -q uv && uv venv -p 3.13 /workspace/py13 && uv pip install -q --python /workspace/py13/bin/python bpy zstandard pillow numpy imageio-ffmpeg', shell=True, check=True)
SEG = {
 'B': dict(frames=range(242, 442), TSHIFT='0', STAGE_OVR=json.dumps({"FROWN": [10.05, 12.78], "LAUGH": [12.78, 15.55], "AIR": [15.55, 18.4]}),
           CUTS_OVR=json.dumps([[0, "MEDC"], [10.05, "S_FROWN"], [12.78, "S_LAUGH"], [15.55, "S_AIR"], [18.4, "MEDT"]])),
 'D': dict(frames=range(1557, 1725), TSHIFT='3.0', STAGE_OVR=json.dumps({"SLOT": [41.55, 52.0], "DRIVE": [62.9, 64.39], "CHARGE": [64.39, 65.89], "SHOWER": [65.89, 67.38], "TYPE": [67.38, 68.88]}),
           CUTS_OVR=json.dumps([[0, "MEDC"], [61.85, "TWO2B"], [62.9, "M_DRIVE"], [64.39, "M_CHARGE"], [65.89, "M_SHOWER"], [67.38, "M_TYPE"], [68.88, "MEDC"]]))}
procs = []
for i, (name, sg) in enumerate(SEG.items()):
    out = f'{W}/seg{name}'; os.makedirs(out, exist_ok=True)
    env = dict(os.environ, ENGINE='CYCLES_GPU', GPU_INDEX=str(i), SCALE='1', SAMPLES='16', FPS='24', OUTDIR=out, BOARD_PNG=f'{W}/board_{i}.png',
               FRAMES=','.join(map(str, sg['frames'])), TSHIFT=sg['TSHIFT'], STAGE_OVR=sg['STAGE_OVR'], CUTS_OVR=sg['CUTS_OVR'])
    procs.append(subprocess.Popen([PY, os.path.join(HERE, 'anim_cr.py')], env=env, stdout=open(f'{W}/flog_{name}.txt', 'w'), stderr=subprocess.STDOUT))
t0 = time.time()
while any(p.poll() is None for p in procs):
    time.sleep(20); print(' '.join(f'{n}:{len(glob.glob(f"{W}/seg{n}/f_*.png"))}' for n in SEG), f'{(time.time() - t0) / 60:.1f} min', flush=True)
print('exit codes', [p.returncode for p in procs], flush=True)
ff = subprocess.run([PY, '-c', 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'], capture_output=True, text=True).stdout.strip()
for n, sg in SEG.items():
    st = sg['frames'][0]; miss = [f for f in sg['frames'] if not os.path.exists(f'{W}/seg{n}/f_{f:05d}.png')]
    if miss: print('MISSING', n, miss[:10]); continue
    subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', '24', '-start_number', str(st), '-i', f'{W}/seg{n}/f_%05d.png', '-frames:v', str(len(sg['frames'])),
                    '-c:v', 'libx264', '-crf', '12', '-preset', 'medium', '-pix_fmt', 'yuv420p', f'{W}/cr_seg{n}.mp4'], check=True)
subprocess.run(f'cd {W} && tar cf cr_segs.tar cr_segB.mp4 cr_segD.mp4', shell=True)
print('SEGS_DONE', flush=True)
