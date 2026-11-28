"""Uploads a release to the mod's Nexus Mods page through the v3 API.

The API key comes from $NEXUS_API_KEY, or from NEXUS_API_KEY=... in .env (gitignored). It is never
printed. Nexus has no API to create a mod page, so the page must exist first.

Usage:
  uv run python tools/nexus.py check                  show the mod page the API sees
  uv run python tools/nexus.py upload [--version X]   upload dist/HotbarSorter-v<version>.zip as the main file,
                                                      or as its new version when the file exists
  uv run python tools/nexus.py changelog [--version X]  post that version's CHANGELOG.md section
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pack

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.nexusmods.com/v3"
GAME = "baldursgate3"
MOD = 27039  # https://www.nexusmods.com/baldursgate3/mods/27039
FILE_NAME = "Hotbar Sorter"
FILE_DESCRIPTION = "Mod manager package (.pak inside). Needs Script Extender and Mod Configuration Menu."
USER_AGENT = "bg3-hotbar-sorter-release/1"


def api_key() -> str:
    key = os.environ.get("NEXUS_API_KEY", "").strip()
    env = ROOT / ".env"
    if not key and env.is_file():
        for line in env.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "NEXUS_API_KEY":
                key = value.strip().strip("'\"")
    if not key:
        sys.exit("error: set NEXUS_API_KEY in the environment or in .env")
    return key


def request(method: str, url: str, body=None, headers=None, key: str | None = None):
    data = None
    all_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if key:
        all_headers["apikey"] = key
    if isinstance(body, bytes):
        data = body
    elif body is not None:
        data = json.dumps(body).encode()
        all_headers["Content-Type"] = "application/json"
    all_headers.update(headers or {})
    req = urllib.request.Request(url, data=data, method=method, headers=all_headers)
    try:
        with urllib.request.urlopen(req, timeout=120) as response:
            text = response.read().decode() or "{}"
            return json.loads(text) if text.lstrip().startswith(("{", "[")) else {}
    except urllib.error.HTTPError as err:
        detail = err.read().decode(errors="replace")[:2000]
        # A presigned URL carries a signature; print only the host and path.
        shown = url.split("?", 1)[0]
        sys.exit(f"error: {method} {shown} returned {err.code}: {detail}")


def get_mod(key: str) -> dict:
    return request("GET", f"{API}/games/{GAME}/mods/{MOD}", key=key)["data"]


def check() -> None:
    mod = get_mod(api_key())
    fields = ("id", "game_scoped_id", "name", "version", "status", "main_file_version")
    for field in fields:
        print(f"{field}: {mod.get(field)}")


def upload(version: str) -> None:
    key = api_key()
    archive = ROOT / "dist" / f"HotbarSorter-v{version}.zip"
    if not archive.is_file():
        sys.exit(f"error: {archive.relative_to(ROOT)} is missing; run make pak or download the release")
    payload = archive.read_bytes()
    digest = hashlib.md5(payload, usedforsecurity=False).digest()  # Nexus checks uploads by MD5

    mod = get_mod(key)
    print(f"mod: {mod.get('name')} ({GAME}/{MOD}), page version {mod.get('version')}")

    session = request(
        "POST",
        f"{API}/uploads",
        {"size_bytes": len(payload), "filename": archive.name, "md5": digest.hex()},
        key=key,
    )["data"]
    upload_id = session["id"]
    print(f"upload session {upload_id}: sending {len(payload)} bytes")
    request(
        "PUT",
        session["presigned_url"],
        payload,
        headers={
            "Content-Type": "application/octet-stream",
            "Content-Disposition": f'attachment; filename="{archive.name}"',
            "Content-MD5": base64.b64encode(digest).decode(),
        },
    )
    request("POST", f"{API}/uploads/{upload_id}/finalise", key=key)

    for _ in range(60):
        state = request("GET", f"{API}/uploads/{upload_id}", key=key)["data"].get("state")
        if state == "available":
            break
        time.sleep(5)
    else:
        sys.exit(f"error: upload {upload_id} did not become available (last state: {state})")

    fields = {
        "upload_id": upload_id,
        "name": FILE_NAME,
        "version": version,
        "description": FILE_DESCRIPTION,
        "file_category": "main",
        "primary_mod_manager_download": True,
        "allow_mod_manager_download": True,
        "show_requirements_pop_up": True,
        "update_mod_version": True,
    }
    files = request("GET", f"{API}/mods/{mod['id']}/files", key=key)["data"].get("mod_files") or []
    existing = next((f for f in files if f.get("name") == FILE_NAME and f.get("is_active")), None)
    if existing:
        # A new version of the same file keeps one download entry and moves the old version to the archive.
        fields["archive_existing_file"] = True
        created = request("POST", f"{API}/mod-files/{existing['id']}/versions", fields, key=key)["data"]
        print(f"added version {version} to mod file {existing['id']}: {json.dumps(created)}")
    else:
        created = request("POST", f"{API}/mod-files", fields | {"mod_id": mod["id"]}, key=key)["data"]
        print(f"created mod file: {json.dumps(created)}")


def changelog_lines(version: str) -> list[str]:
    """The CHANGELOG.md bullets for a version, as plain text: Nexus shows changelog entries unformatted."""
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(rf"^## {re.escape(version)}\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    if not match:
        sys.exit(f"error: CHANGELOG.md has no section for {version}")
    lines = []
    for line in match.group(1).splitlines():
        if line.startswith("- "):
            lines.append(re.sub(r"\*\*|`", "", line[2:]).strip())
    if not lines:
        sys.exit(f"error: CHANGELOG.md has no entries for {version}")
    return lines


def post_changelog(version: str) -> None:
    key = api_key()
    mod = get_mod(key)
    existing = request("GET", f"{API}/mods/{mod['id']}/changelogs", key=key).get("data") or []
    if any(entry.get("version") == version for entry in existing):
        print(f"the changelog for {version} is already on Nexus")
        return
    body = {"version": version, "changelog": "\n".join(changelog_lines(version))}
    created = request("POST", f"{API}/mods/{mod['id']}/changelogs", body, key=key)["data"]
    print(f"posted the changelog for {created.get('version')}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["check", "upload", "changelog"])
    parser.add_argument("--version", default=None, help="release version (default: the meta.lsx version)")
    args = parser.parse_args()
    version = args.version or pack.version()
    if args.command == "check":
        check()
    elif args.command == "changelog":
        post_changelog(version)
    else:
        upload(version)


if __name__ == "__main__":
    main()
