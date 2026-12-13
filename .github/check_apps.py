"""Check every app of the store; run by .github/workflows/store.yml.

    check_apps.py   print the problems and fail, or the number of apps checked

An app needs the x-docker-apps keys of the store, its texts in English, German and
Bulgarian, release tags, and an icon. An app in auto_updated_apps.json also needs its
GitHub repository in `source`, and its `follow` images on the main image's version.
"""

import json
import re
import sys
from pathlib import Path

import yaml

problems = []
folders = sorted(p.name for p in Path("Apps").iterdir() if p.is_dir())
# the apps updated to their latest release; others keep the tag they have
auto = {
    a["id"]: a
    for a in json.loads(Path("auto_updated_apps.json").read_text(encoding="utf-8"))
}
for unknown in set(auto) - set(folders):
    problems.append(f"auto_updated_apps.json: no folder Apps/{unknown}")

for name in folders:
    app = auto.get(name, {"id": name})
    folder = Path("Apps") / name
    compose = yaml.safe_load(
        (folder / "docker-compose.yml").read_text(encoding="utf-8")
    )
    meta = compose.get("x-docker-apps") or {}
    # `port` only for apps with a web UI
    for key in (
        "id",
        "version",
        "revision",
        "architectures",
        "main",
        "title",
        "tagline",
        "description",
        "icon",
        "category",
    ):
        if key not in meta:
            problems.append(f"{app['id']}: x-docker-apps.{key} missing")

    # every text in English, German and Bulgarian
    for key in ("title", "tagline", "description", "tips"):
        if key in meta and set(meta[key] or {}) != {"en", "de", "bg"}:
            problems.append(f"{app['id']}: x-docker-apps.{key} needs en, de and bg")

    services = compose.get("services") or {}
    if meta.get("main") not in services:
        problems.append(f"{app['id']}: x-docker-apps.main is not a service")

    # an icon in this repository must be there; an app may use its project's logo
    if (
        "/rosenkolev/docker-apps-store/" in str(meta.get("icon"))
        and not (folder / "icon.png").is_file()
    ):
        problems.append(f"{app['id']}: icon.png missing")

    images = [s.get("image", "") for s in services.values()]
    if "revision" in meta and not isinstance(meta["revision"], int):
        problems.append(f"{app['id']}: x-docker-apps.revision must be a number")

    if name in auto and not str(meta.get("source", "")).startswith(
        "https://github.com/"
    ):
        problems.append(
            f"{app['id']}: x-docker-apps.source must be its GitHub repository"
        )

    # images that must have the main image's version (it moves them with it)
    main_tag = (
        str((services.get(meta.get("main")) or {}).get("image", ""))
        .split("@")[0]
        .rsplit(":", 1)[-1]
    )
    main_version = re.match(r"v?[\d.]*\d", main_tag)
    for image in app.get("follow", []):
        tags = [
            i.split("@")[0].rsplit(":", 1)[-1]
            for i in images
            if i.startswith(image + ":")
        ]
        if (
            not tags
            or not main_version
            or any(
                not t.startswith(main_version[0])
                or t[len(main_version[0]) :][:1].isdigit()
                for t in tags
            )
        ):
            problems.append(
                f"{app['id']}: {image} must have the version of the main image ({main_tag})"
            )

    if any(i.endswith((":latest", ":edge")) for i in images):
        problems.append(f"{app['id']}: images must use a release tag")

print("\n".join(problems) or f"{len(folders)} app(s) OK")
sys.exit(1 if problems else 0)
