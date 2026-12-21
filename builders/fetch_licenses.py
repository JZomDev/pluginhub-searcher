#!/usr/bin/env python3
"""Collect every plugin's license and write them all to one notices file.

Usage: python3 fetch_licenses.py <plugins-data-dir> <notices-file>

Licenses are saved to <plugins-data-dir>/<name>/LICENSE and only downloaded when
missing. fetch_plugin_sources.py recreates a plugin's folder when it updates, so
an updated plugin's license is downloaded again at its new commit.
"""

import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LICENSE_NAMES = ("LICENSE", "LICENSE.txt", "LICENSE.md", "license", "License", "LICENCE", "COPYING")
DOWNLOAD_WORKERS = 16
TIMEOUT_SECONDS = 30


def http_get(url):
    """Return the body, or None if the file doesn't exist."""
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def plugin_license(folder):
    """Return (name, repository, commit, license text), downloading the license if needed."""
    name = folder.name
    record = json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
    repository, commit = record["repository"].removesuffix(".git"), record["commit"]
    saved = folder / "LICENSE"
    if not saved.exists():
        raw = repository.replace("https://github.com/", "https://raw.githubusercontent.com/", 1)
        try:
            for file_name in LICENSE_NAMES:
                body = http_get(f"{raw}/{commit}/{file_name}")
                if body is not None:
                    saved.write_bytes(body)
                    break
        except OSError as error:  # Tried again on the next run.
            print(f"Could not download license for {name}: {error}", file=sys.stderr)
    text = saved.read_text(encoding="utf-8", errors="replace").strip() if saved.exists() else ""
    return name, repository, commit, text


def main(argv):
    if len(argv) != 3:
        print("Usage: python3 fetch_licenses.py <plugins-data-dir> <notices-file>", file=sys.stderr)
        return 2
    folders = sorted(path for path in Path(argv[1]).iterdir() if (path / f"{path.name}.json").is_file())
    with ThreadPoolExecutor(DOWNLOAD_WORKERS) as pool:
        plugins = list(pool.map(plugin_license, folders))

    sections = ["Plugin sources searched by PluginHub Searcher remain under their own licenses, listed below."]
    for name, repository, commit, text in plugins:
        sections.append(f"{'=' * 80}\n{name}\n{repository}/tree/{commit}\n\n"
                        + (text or "No license file found. See the repository above."))
    Path(argv[2]).write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    missing = [name for name, _, _, text in plugins if not text]
    print(f"Wrote licenses for {len(plugins) - len(missing)} of {len(plugins)} plugins")
    if missing:
        print("No license found: " + ", ".join(missing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
