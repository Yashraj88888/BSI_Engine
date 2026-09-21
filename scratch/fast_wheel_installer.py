import json
import os
import sys
import urllib.request
import zipfile

SITE_PACKAGES = os.path.abspath(".venv/lib/python3.12/site-packages")
WHEELS_DIR = os.path.abspath("scratch/wheels")
os.makedirs(WHEELS_DIR, exist_ok=True)

PACKAGES = [
    "pyparsing",
    "cycler",
    "fonttools",
    "kiwisolver",
    "contourpy",
    "pillow",
    "matplotlib"
]

def find_best_wheel(urls):
    # Priority 1: cp312 macosx universal2 or arm64
    for u in urls:
        fn = u['filename']
        if fn.endswith('.whl') and 'cp312' in fn and 'macosx' in fn and ('arm64' in fn or 'universal2' in fn):
            return u['url'], fn
    # Priority 2: py3-none-any or py2.py3-none-any
    for u in urls:
        fn = u['filename']
        if fn.endswith('.whl') and ('py3-none-any' in fn or 'py2.py3-none-any' in fn):
            return u['url'], fn
    # Priority 3: any cp312 macosx
    for u in urls:
        fn = u['filename']
        if fn.endswith('.whl') and 'cp312' in fn and 'macosx' in fn:
            return u['url'], fn
    return None, None

def install_pkg(name):
    print(f"Fetching metadata for {name}...")
    req = urllib.request.Request(
        f"https://pypi.org/pypi/{name}/json",
        headers={"User-Agent": "FastWheelInstaller/1.0"}
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.load(resp)
    
    url, filename = find_best_wheel(data['urls'])
    if not url:
        print(f"ERROR: Could not find wheel for {name}")
        return False
    
    dest_whl = os.path.join(WHEELS_DIR, filename)
    if not os.path.exists(dest_whl):
        print(f"Downloading {filename}...")
        req = urllib.request.Request(url, headers={"User-Agent": "FastWheelInstaller/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r, open(dest_whl, 'wb') as f:
            f.write(r.read())
    else:
        print(f"Already downloaded {filename}")
        
    print(f"Unzipping {filename} into site-packages...")
    with zipfile.ZipFile(dest_whl, 'r') as zf:
        zf.extractall(SITE_PACKAGES)
    print(f"Installed {name} successfully.")
    return True

if __name__ == "__main__":
    for pkg in PACKAGES:
        try:
            install_pkg(pkg)
        except Exception as e:
            print(f"Failed {pkg}: {e}")
