"""Render the slot-machine end card (one GPU) and encode it."""
import os, subprocess
W = '/workspace'; PY = f'{W}/py13/bin/python'; HERE = os.path.dirname(os.path.abspath(__file__))
if not os.path.exists(PY):
    subprocess.run('pip install -q uv && uv venv -p 3.13 /workspace/py13 && uv pip install -q --python /workspace/py13/bin/python bpy zstandard pillow numpy imageio-ffmpeg', shell=True, check=True)
env = dict(os.environ, ENGINE='CYCLES_GPU', GPU_INDEX='0', SCALE='1', SAMPLES='16', FPS='24', OUTDIR=f'{W}/endf', BOARD_PNG=f'{W}/board_e.png', END_MODE='1',
           STAGE_OVR='{"SLOT": [200.0, 203.6]}', CUTS_OVR='[[0, "MEDC"], [200.0, "E_SLOT"], [203.6, "MEDC"]]', TSHIFT='-200', FRAMES=','.join(map(str, range(87))))
subprocess.run([PY, os.path.join(HERE, 'anim_cr.py')], env=env, stdout=open(f'{W}/elog.txt', 'w'), stderr=subprocess.STDOUT)
ff = subprocess.run([PY, '-c', 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'], capture_output=True, text=True).stdout.strip()
subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', '24', '-i', f'{W}/endf/f_%05d.png', '-c:v', 'libx264', '-crf', '12', '-pix_fmt', 'yuv420p', f'{W}/cr_end.mp4'], check=True)
print('END_DONE', flush=True)
