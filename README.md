# App store

A **Docker Apps** store: self-hosted apps for [Docker Apps](https://github.com/rosenkolev/home-assistant-docker-integration)
(Home Assistant), in English, German and Bulgarian. Versions of the apps listed in `auto_updated_apps.json` follow their releases automatically.

| | App | Description |
| - | - | - |
| <img src="Apps/bluetooth-to-speaker/icon.png" width="32"> | [Bluetooth to Speaker](https://github.com/rosenkolev/bluetooth-to-speaker) | Turn your server into a Bluetooth speaker, with DLNA playback and Home Assistant controls |
| <img src="Apps/bluetooth-to-hdmi-cec/icon.png" width="32"> | [HDMI-CEC](https://github.com/rosenkolev/hdmi-cec) | Control the TV, receiver and other HDMI devices over HDMI-CEC: from Home Assistant (MQTT), the web UI, phones over Bluetooth and other services |
| <img src="https://raw.githubusercontent.com/eclipse-mosquitto/mosquitto/master/logo/mosquitto-logo-only.svg" width="32"> | [Eclipse Mosquitto](https://mosquitto.org) | MQTT broker with a login, for Home Assistant and the apps above (they start after it when it is installed) |
| <img src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/immich.svg" width="32"> | [Immich](https://immich.app) | Photo and video backup; optional public share links, video shrinking and the RK3588 NPU |
| <img src="https://cdn.jsdelivr.net/gh/selfhst/icons/svg/opencloud.svg" width="32"> | [OpenCloud](https://opencloud.eu) | File sync and sharing on the NAS folders; optional Collabora Online editor |
| <img src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/jellyfin.svg" width="32"> | [Jellyfin](https://jellyfin.org) | Media server for movies, shows and music |
| <img src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/cloudflare.svg" width="32"> | [Cloudflare Tunnel](https://github.com/cloudflare/cloudflared) | Publish chosen services, such as Immich share links, on your domain without opening ports |
| <img src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/audiobookshelf.svg" width="32"> | [Audiobookshelf](https://www.audiobookshelf.org) | Audiobooks, ebooks and podcasts |
| <img src="https://www.eufy.com/favicon.ico" width="32"> | [Eufy Security](https://github.com/bropat/eufy-security-ws) | Eufy cameras and doorbells in Home Assistant, with go2rtc live streams (H.264, optionally with the RK3588 encoder) |
| <img src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/pi-hole.svg" width="32"> | [Pi-hole](https://pi-hole.net) | Network-wide ad blocking DNS |
| <img src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/radarr.svg" width="32"> | [Mediarr](https://wiki.servarr.com) | Prowlarr and qBittorrent, with Radarr, Sonarr and Listenarr to turn on or off |

## Add the store

**Settings > Devices & services > Docker Apps > Add app store repository**, URL
`https://github.com/rosenkolev/docker-apps-store`, format **Docker Apps**.

## Add an app

1. Add `Apps/<app>/docker-compose.yml` with `x-docker-apps` (texts in `en`, `de` and `bg`, and a
   `version`, the version numbers of the main image's tag (`2.1.4` for `2.1.4-alpine`, `v3.4.1` for
   `v3.4.1`), and `revision: 1`), an `icon.png`, and, for an update, `release_notes`, or a
   `release_url` to read them from (`https://api.github.com/repos/<owner>/<name>/releases/tags/{version}`, where `{version}` is the app's `version`). See [Create your own app repository](https://github.com/rosenkolev/home-assistant-docker-integration/blob/main/docs/create-a-repository.md).
2. Only to auto-update its version: add `{ "id": "<app>" }` to `auto_updated_apps.json`. The **Store**
   workflow then checks the GitHub repository in the app's `source` daily, and moves the main image,
   and every image tagged with the same version (Immich's machine learning next to its server), to
   the newest release whose images are published. A release waits first, so one that is pulled or
   fixed quickly never reaches users: a patch 1 day, a new minor or major version 3 days.
   `"same_major": true` keeps the app on its major version; `"wait": false` takes a release at once
   (this store's own apps); `"follow": ["<image>"]` makes the check fail when that image isn't on the
   main image's version.
3. When an app's compose file changes on `main`, the **Store** workflow raises its `revision`, and sets
   `version` to the main image's version when that image changed. A revision or version set by hand
   stays. It compares with the commit that last set the revision, so a run that failed is made up by
   the next one. Home Assistant offers an update when the revision goes up, never for an older version, and
   shows which services get a new image.
4. Open a pull request: the **Store** workflow checks it.

Revisions need a Docker Apps release that reads them: an older one shows a one-time package update
for every app when revisions are added.
