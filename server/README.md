# One-shot display server

A single saved text layout, rendered for an 800 × 480 black/white screen. No polling, auto-cycle, authentication, image uploads, or remote content. The editor is for a **trusted local network only**; do not expose port 8000 to the Internet. A device fetches the saved frame when it wakes; the server does not push updates or schedule device wakeups.

## Docker Compose

From the repository root:

```sh
cp .env.example .env
mkdir -p data
sudo chown -R 10001:10001 data # container runs as UID/GID 10001; includes existing layout.json
# For access by another device on a trusted LAN, set BIND_HOST=0.0.0.0 in .env
# and firewall port 8000 so only that LAN can connect.
docker compose up --build -d
```

The Compose service runs as UID 10001 with a read-only root filesystem and all capabilities dropped. It does not set `no-new-privileges`: on the deployment host, that option prevents even `/usr/local/bin/python` from starting. After updating an existing checkout, recreate the container with `docker compose up -d --force-recreate` so it receives the revised security settings; the bind-mounted `./data` persists.

Open `http://localhost:8000/` on the host (or `http://<server-LAN-IP>:8000/` after explicitly setting `BIND_HOST=0.0.0.0`). Changes in the editor's preview are **not** available to the device until saved. Persistent state is `./data/layout.json`, bind-mounted to `/app/data/layout.json`; back up this file if needed. The first launch shows a built-in default layout without writing a file. The server requires write permission on `./data` **and read permission on an existing layout file** for UID 10001; if you need another ownership scheme, adapt the Compose user and file/directory permissions together.

If the saved file is corrupt or unreadable, the frame and layout endpoints return 503 rather than serving an unexpected default image. Inspect the server logs for the path/error type, restore `data/layout.json` from a valid backup, and fix its ownership if necessary. If no valid backup exists, preserve the damaged file under a different name outside `data/`, then restart or refresh the editor to get the built-in default; saving it will create a new layout. Never delete the only copy before checking it.

## Local development / tests

Use Python 3.13 with DejaVu Sans font available at `/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf` (installed in the Docker image).

```sh
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt pytest==9.0.2 httpx==0.28.1
.venv/bin/python -m pytest server/tests -q
DATA_DIR=./data .venv/bin/uvicorn server.app:app --host 127.0.0.1 --port 8000
```

## API / wire contract

- `GET /api/layout` — currently saved JSON (`title`, `body`, `footer`, `alignment`); defaults until first save.
- `PUT /api/layout` — replaces saved JSON atomically; `Content-Type: application/json`, at most 8192 bytes. Fields are strings, bounded to 120/2000/120 characters respectively; alignment is `left` or `center`. Unexpected fields and control characters are rejected (422). There is no upload endpoint.
- `POST /api/preview.png` — preview a layout without saving it, under the same validation limits.
- `GET /api/frame.png` — saved frame, PNG, exactly 800 × 480 pixels, mode 1.
- `GET /api/frame.raw` — saved frame, **exactly 48000 bytes**, no header. Each row is 800 pixels / 100 bytes; rows go top to bottom, bytes left to right. Within each byte, **MSB is the leftmost pixel, 1 means black and 0 means white**. Pixel `(x,y)` is `raw[y*100+x//8] & (0x80 >> (x%8))`. No dithering, grayscale, or row padding. Response has `Cache-Control: no-store`.

The layout can contain more text than fits in its reserved title/body/footer bands; overflow is clipped rather than rendered outside the display. Device-side panel drivers may have their own polarity/orientation requirements; verify against actual hardware before wiring this byte stream directly to a controller.
