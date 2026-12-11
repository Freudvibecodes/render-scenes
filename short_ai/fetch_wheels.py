"""Download wheels over IPv4 with curl (for pods whose pip/IPv6 path is broken), then install offline."""
import json, subprocess, os, sys
D = '/workspace/wh'; os.makedirs(D, exist_ok=True)
PK = ['bpy', 'cattrs', 'attrs', 'typing_extensions', 'cython', 'numpy', 'requests', 'idna', 'urllib3', 'certifi', 'charset_normalizer', 'zstandard', 'pillow', 'imageio-ffmpeg']
def ok(fn):
    if fn.endswith('none-any.whl'): return True
    return 'cp313' in fn and 'x86_64' in fn and 'manylinux' in fn and 'cp313t' not in fn
for p in PK:
    js = json.loads(subprocess.run(['curl', '-4', '-sL', '--max-time', '30', f'https://pypi.org/pypi/{p}/json'], capture_output=True, text=True).stdout)
    fs = [u for u in js['urls'] if u['filename'].endswith('.whl') and ok(u['filename'])]
    if not fs: print('NO WHEEL', p); continue
    f = sorted(fs, key=lambda u: ('manylinux_2_2' in u['filename'] or 'manylinux2014' in u['filename'], u['filename']))[-1]
    out = os.path.join(D, f['filename'])
    if not os.path.exists(out):
        subprocess.run(['curl', '-4', '-sL', '--retry', '3', '-o', out, f['url']], check=True)
    print('got', f['filename'], os.path.getsize(out) // 1000000, 'MB', flush=True)
subprocess.run('uv venv -p 3.13 /workspace/py13 && uv pip install --python /workspace/py13/bin/python --no-index --find-links /workspace/wh bpy zstandard pillow numpy imageio-ffmpeg', shell=True, check=True)
print('INSTALL_DONE', flush=True)
