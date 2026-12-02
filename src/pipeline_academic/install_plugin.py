"""Install the Study loop plugin into your Obsidian vault, ready to switch on.

    python scripts/install_plugin.py                  into VAULT_PATH (your vault)
    python scripts/install_plugin.py --vault D:\\notes  into another vault

Copies manifest.json, main.js and styles.css from obsidian-plugin/ (build main.js first: `npm run build` there, or
use a release) into <vault>/.obsidian/plugins/study-loop/, and fills in the plugin's two settings: this pipeline's
folder and the Python running this command (so a conda environment is found). Settings you have already changed are
kept. It doesn't switch the plugin on: in Obsidian, Settings, Community plugins, turn on Study loop.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from pipeline_academic.paths import REPO, VAULT

PLUGIN_ID = "study-loop"
SOURCE = REPO / "obsidian-plugin"
FILES = ("manifest.json", "main.js", "styles.css")


def install(vault: Path, python: str = sys.executable, source: Path = SOURCE) -> Path:
    """Copies the plugin into the vault and fills in missing settings; -> the plugin folder."""
    if not (vault / ".obsidian").is_dir():
        raise SystemExit(f"{vault} isn't an Obsidian vault (no .obsidian folder): open it in Obsidian once, or pass "
                         "--vault with the right folder")
    missing = [f for f in FILES if not (source / f).exists()]
    if missing:
        raise SystemExit(f"{', '.join(missing)} not found in {source}: build the plugin first "
                         "(cd obsidian-plugin, npm install, npm run build)")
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
    a = ap.parse_args()
    dest = install(Path(a.vault) if a.vault else VAULT)
    version = json.loads((dest / "manifest.json").read_text("utf-8"))["version"]
    print(f"  installed Study loop {version} in your vault's .obsidian/plugins/{PLUGIN_ID}/")
    print("  Next: in Obsidian, Settings, Community plugins: turn on Study loop (reload Obsidian if it isn't listed),")
    print("  then click the graduation cap in the left ribbon. The panel's Get started list shows anything left "
          "to set up.")


if __name__ == "__main__":
    main()
