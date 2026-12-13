"""Update the store's apps; run by .github/workflows/store.yml.

    update_apps.py latest  move each app in auto_updated_apps.json to its newest release
    update_apps.py bump    raise x-docker-apps.revision of each app whose compose changed
                           since its revision was last set; set x-docker-apps.version to
                           the main image's version when that image changed

An app in auto_updated_apps.json: `id` (its folder in Apps), `same_major` (true: stay
on the major version it has), `wait` (false: take a release at once) and `follow`
(images that must keep the main image's version; the workflow checks it). The rest
comes from its compose file:
* the project: the GitHub repository in x-docker-apps.source;
* the main image: the image of x-docker-apps.main. Every image tagged with the same
  version moves with it, in its own form (Immich's machine-learning v3.4.1-rknn).

A release is taken when it has been published for a day (a patch) or three (a new
minor or major version), and all its images are in their registry.

Prints the apps it changed, one per line ("id version"). An app that can't be updated
is reported as a GitHub warning; the others go on.
"""

import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

APPS = Path("Apps")
WAIT_PATCH, WAIT_LINE = timedelta(days=1), timedelta(days=3)
_RELEASE = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")
_TAG = re.compile(r"(v?)(\d+(?:\.\d+)*)(.*)")  # v3.4.1-rknn: v, 3.4.1, -rknn
_SOURCE = re.compile(r"https://github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?/?$")


def warn(message: str) -> None:
    """A warning on the workflow run's page."""
    print(f"::warning::{message}", file=sys.stderr)


def _run(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        args, capture_output=True, encoding="utf-8", check=check, timeout=60
    )


def _main(compose: dict) -> tuple[str, str]:
    """(name, tag) of the main service's image."""
    meta = compose.get("x-docker-apps") or {}
    image = str(
        ((compose.get("services") or {}).get(meta.get("main")) or {}).get("image") or ""
    )
    name = image.split("@")[0]
    if ":" not in name.rsplit("/", 1)[-1]:
        return name, "latest"

    return tuple(name.rsplit(":", 1))


# --- latest: follow the releases of an app's project ---


def releases(
    repository: str, wait: bool
) -> list[tuple[tuple[int, ...], datetime | None]]:
    """(version, published) of the project's releases. Without a wait every vX.Y.Z tag
    counts, also one whose release is still a draft."""
    if not wait:
        out = _run(
            "git", "ls-remote", "--tags", "--refs", f"https://github.com/{repository}"
        ).stdout
        tags = (line.rsplit("refs/tags/", 1)[-1] for line in out.splitlines())
        return [
            (tuple(map(int, m.groups())), None)
            for t in tags
            if (m := _RELEASE.fullmatch(t))
        ]

    headers = {"Accept": "application/vnd.github+json"}
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"  # more requests

    url = f"https://api.github.com/repos/{repository}/releases?per_page=50"
    with urllib.request.urlopen(
        urllib.request.Request(url, headers=headers), timeout=20
    ) as resp:
        return [
            (
                tuple(map(int, m.groups())),
                datetime.fromisoformat(r["published_at"]),
            )
            for r in json.load(resp)
            if not r.get("draft")
            and not r.get("prerelease")
            and r.get("published_at")
            and (m := _RELEASE.fullmatch(r.get("tag_name") or ""))
        ]


def newest(found, installed: tuple[int, ...], same_major: bool, now: datetime):
    """The newest release after the installed version that has waited long enough."""
    ready = [
        version
        for version, published in found
        if version > installed
        and not (same_major and version[0] != installed[0])
        and not (
            published
            and now - published
            < (WAIT_PATCH if version[:2] == installed[:2] else WAIT_LINE)
        )
    ]
    return max(ready, default=None)


def published(image: str) -> bool:
    """Whether the registry has the image: a tag is pushed before its image is built."""
    return _run("docker", "manifest", "inspect", image, check=False).returncode == 0


def _latest_app(app: dict, now: datetime) -> str | None:
    """Move one app to its newest release; its line for the output, or None."""
    path = APPS / app["id"] / "docker-compose.yml"
    text = path.read_text(encoding="utf-8")
    compose = yaml.safe_load(text)
    source = _SOURCE.match(str(compose["x-docker-apps"].get("source") or ""))
    current = _TAG.fullmatch(_main(compose)[1])
    installed = _RELEASE.fullmatch(current[1] + current[2]) if current else None
    if not source or not installed:
        warn(f"{app['id']}: needs a GitHub source link and a main image tag vX.Y.Z")
        return None

    found = releases(source[1], app.get("wait", True))
    version = newest(
        found, tuple(map(int, installed.groups())), app.get("same_major", False), now
    )
    if not version:
        return None

    # every image of the main image's version moves with it; a digest is of the old tag
    images = []

    def move(m: re.Match) -> str:
        images.append(f"{m[2]}:{m[3]}{'.'.join(map(str, version))}{m[4]}")
        return m[1] + images[-1]

    new = re.sub(
        rf"^(\s*image:\s*[\"']?)([^\s\"'#:@]+(?::\d+)?(?:/[^\s\"'#:@]+)*):(v?){re.escape(current[2])}"
        r"(?![.\d])([^\s\"'@#]*)(?:@sha256:[0-9a-f]+)?",
        move,
        text,
        flags=re.MULTILINE,
    )
    if waiting := [i for i in images if not published(i)]:
        print(f"{app['id']}: waits for {', '.join(waiting)}", file=sys.stderr)
        return None

    path.write_text(new, encoding="utf-8", newline="\n")
    return f"{app['id']} {'.'.join(map(str, version))}"


def latest() -> list[str]:
    changed, now = [], datetime.now(UTC)
    for app in json.loads(Path("auto_updated_apps.json").read_text(encoding="utf-8")):
        try:
            if line := _latest_app(app, now):
                changed.append(line)
        except Exception as err:  # noqa: BLE001
            # GitHub or a registry that is down stops only this app, until tomorrow
            warn(f"{app['id']}: {err}")

    return changed


# --- bump: a changed app gets a new revision ---


def _set(text: str, key: str, value: str) -> str:
    """Set a key of the top-level x-docker-apps block; a comment after it stays."""
    start = text.index("\nx-docker-apps:")
    end = re.compile(r"^[^\s#]", re.MULTILINE).search(text, start + 2)
    end = end.start() if end else len(text)
    block, count = re.subn(
        rf"^  {key}:[^#\n]*?(?=[ \t]*(?:#|$))",
        f"  {key}: {value}",
        text[start:end],
        count=1,
        flags=re.MULTILINE,
    )
    if not count:
        raise ValueError(f"x-docker-apps.{key} missing")

    return text[:start] + block + text[end:]


def _installed(compose: dict) -> dict:
    """The compose without revision and version: what is installed."""
    meta = {
        k: v
        for k, v in (compose.get("x-docker-apps") or {}).items()
        if k not in ("revision", "version")
    }
    return {**compose, "x-docker-apps": meta}


def bump() -> list[str]:
    changed = []
    for path in sorted(APPS.glob("*/docker-compose.yml")):
        # compared with the commit that last set the revision, not with the last run:
        # a run that failed, or whose push was refused, is made up by the next one
        base = _run(
            "git", "log", "-1", "--format=%H", "-G^  revision:", "--", path.as_posix()
        ).stdout.strip()
        if not base:
            continue  # no revision yet: the check asks for one

        text = path.read_text(encoding="utf-8")
        new = yaml.safe_load(text)
        old = yaml.safe_load(_run("git", "show", f"{base}:{path.as_posix()}").stdout)
        if _installed(new) == _installed(old):
            continue  # nothing to install, or only comments

        meta, old_meta = new["x-docker-apps"], old.get("x-docker-apps") or {}
        if meta.get("revision") == old_meta.get("revision"):
            text = _set(text, "revision", str(int(meta.get("revision") or 0) + 1))

        version, tag = meta.get("version"), _main(new)[1]
        if tag != _main(old)[1] and version == old_meta.get("version"):
            if match := _TAG.fullmatch(tag):
                version = match[1] + match[2]
                text = _set(text, "version", f'"{version}"')
            else:
                warn(
                    f"{path.parent.name}: main image tag {tag} has no version: set x-docker-apps.version"
                )

        path.write_text(text, encoding="utf-8", newline="\n")
        changed.append(f"{path.parent.name} {version}")

    return changed


if __name__ == "__main__":
    print("\n".join(latest() if sys.argv[1] == "latest" else bump()))
