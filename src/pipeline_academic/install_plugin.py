"""Install the Study loop plugin into your Obsidian vault, ready to switch on.

    python scripts/install_plugin.py                  into VAULT_PATH (your vault)
    python scripts/install_plugin.py --vault D:\\notes  into another vault

Copies manifest.json, main.js and styles.css into <vault>/.obsidian/plugins/study-loop/ and fills in the plugin's
two settings: this pipeline's folder and the Python running this command (so a conda environment is found). Settings
you have already changed are kept. It doesn't switch the plugin on: in Obsidian, Settings, Community plugins, turn on
Study loop.

The files come from obsidian-plugin/ when you have built it there (`npm run build`). Otherwise, or with --release,
they are downloaded from the latest release of this repository on GitHub (found from the repo's git remote, or set
STUDY_LOOP_RELEASE_URL), so you don't need Node.js.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

from pipeline_academic.paths import REPO, STATE, VAULT

PLUGIN_ID = "study-loop"
SOURCE = REPO / "obsidian-plugin"
FILES = ("manifest.json", "main.js", "styles.css")


def release_url_from(remote: str) -> str | None:
    """The latest release's download folder for a GitHub remote URL (https or ssh), or None for another host."""
    m = re.search(r"github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?/?$", remote.strip())
    return f"https://github.com/{m.group(1)}/{m.group(2)}/releases/latest/download" if m else None


def release_url(repo: Path = REPO) -> str | None:
    """Where the released plugin is: STUDY_LOOP_RELEASE_URL, else this repository's own GitHub releases."""
    if os.environ.get("STUDY_LOOP_RELEASE_URL", "").strip():
        return os.environ["STUDY_LOOP_RELEASE_URL"].strip().rstrip("/")
    try:
        r = subprocess.run(["git", "-C", str(repo), "remote", "get-url", "origin"], capture_output=True, text=True,
                           timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return release_url_from(r.stdout) if r.returncode == 0 else None


def download(url: str, dest: Path = STATE / "plugin_release") -> Path:
    """The released plugin's files into `dest`; -> `dest`. Checks it is this plugin before anything is installed."""
    dest.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        with urllib.request.urlopen(f"{url}/{f}", timeout=60) as r:
            (dest / f).write_bytes(r.read())
    if json.loads((dest / "manifest.json").read_text("utf-8")).get("id") != PLUGIN_ID:
        raise SystemExit(f"the release at {url} isn't the Study loop plugin: nothing was installed")
    return dest


def install(vault: Path, python: str = sys.executable, source: Path = SOURCE, release: bool = False) -> Path:
    """Copies the plugin into the vault and fills in missing settings; -> the plugin folder."""
    if not (vault / ".obsidian").is_dir():
        raise SystemExit(f"{vault} isn't an Obsidian vault (no .obsidian folder): open it in Obsidian once, or pass "
                         "--vault with the right folder")
    missing = [f for f in FILES if not (source / f).exists()]
    if missing or release:
        url = release_url()
        if not url:
            raise SystemExit(f"{', '.join(missing) or 'the plugin'} not found in {source} and no release to download: "
                             "build the plugin first (cd obsidian-plugin, npm install, npm run build), or set "
                             "STUDY_LOOP_RELEASE_URL")
        print(f"  downloading the released plugin from {url}")
        try:
            source = download(url)
        except OSError as e:                  # offline, or no release yet
            raise SystemExit(f"couldn't download the plugin ({e}): build it instead (cd obsidian-plugin, npm install, "
                             "npm run build)") from None
    dest = vault / ".obsidian" / "plugins" / PLUGIN_ID
    dest.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        shutil.copyfile(source / f, dest / f)
    data_path = dest / "data.json"
    try:
        data = json.loads(data_path.read_text("utf-8")) if data_path.exists() else {}
    except ValueError:
        data = {}
    # your own settings win; an empty one (what the plugin saves when it is turned on before this runs) is filled
    for key, value in (("pipelineFolder", str(REPO)), ("pythonPath", python)):
        if not str(data.get(key) or "").strip():
            data[key] = value
    data_path.write_text(json.dumps(data, indent=2), "utf-8")
    return dest


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--vault", help="the Obsidian vault (default: VAULT_PATH)")
    ap.add_argument("--release", action="store_true", help="download the latest release even if you have a local build")
    a = ap.parse_args()
    dest = install(Path(a.vault) if a.vault else VAULT, release=a.release)
    version = json.loads((dest / "manifest.json").read_text("utf-8"))["version"]
    print(f"  installed Study loop {version} in your vault's .obsidian/plugins/{PLUGIN_ID}/")
    print("  Next: in Obsidian, Settings, Community plugins: turn on Study loop (reload Obsidian if it isn't listed),")
    print("  then click the graduation cap in the left ribbon. The panel's Get started list shows anything left "
          "to set up.")


if __name__ == "__main__":
    main()
