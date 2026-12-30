# One-shot display server

A single saved layout (freeform text or a structured coffee card), rendered for an 800 × 480 black/white screen. No polling, auto-cycle, authentication, image uploads, or automatic remote content. The editor is for a **trusted local network only**; do not expose port 8000 to the Internet. A device fetches the saved frame when it wakes; the server does not push updates or schedule device wakeups.

The backend supports additional registered display types without changing the device or frame endpoints. See [how to add a display type](DISPLAY_TYPES.md); the built-in browser editor remains limited to Text and Coffee until new controls are added.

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

Open `http://localhost:8000/` on the host (or `http://<server-LAN-IP>:8000/` after explicitly setting `BIND_HOST=0.0.0.0`). Changes in the editor's preview are **not** available to the device until saved. Persistent state is `./data/layout.json`, bind-mounted to `/app/data/layout.json`; back up this file if needed. The first launch shows a built-in default layout without writing a file. The server requires write permission on `./data` **and read permission on an existing layout file** for UID 10001; if you need another ownership scheme, adapt the Compose user and file/directory permissions together.

If the saved file is corrupt or unreadable, the frame and layout endpoints return 503 rather than serving an unexpected default image. Inspect the server logs for the path/error type, restore `data/layout.json` from a valid backup, and fix its ownership if necessary. If no valid backup exists, preserve the damaged file under a different name outside `data/`, then restart or refresh the editor to get the built-in default; saving it will create a new layout. Never delete the only copy before checking it.

## Coffee card

In the editor, choose **Coffee**, then **Load Klatch example**. This loads public bag facts for the confirmed [Klatch Guatemala Huehuetenango Rio Azul SHB EP](https://www.klatchcoffee.com/products/guatemala-huehuetenango-rio-azul-shb-ep) into an *unsaved* preview. Klatch describes it as a Guatemala regional blend featuring Huehuetenango and Chimaltenango, washed, with caramel, apricot, and baking-spice notes. The product page does **not** identify a specific producer, variety, roast level, or the roast date on your bag; those fields start blank instead of guessing. Edit them only if the bag provides the facts. The roaster notes are not your own tasting-wheel scores.

Alternatively, use **Search coffees** to look up a bag across roasters through [Best Coffee Roaster](https://bestcoffeeroaster.com/). Search is explicit: your query is sent from the server to its public catalogue only when you press Search; no key/account is required. The server requests at most eight matches and caches provider responses in memory for roughly five minutes (nothing is cached to disk). Pick a listing to load an **unsaved** editable preview. Verify the roaster's source page and your bag before saving. Catalogue records can be incomplete, duplicated, or differ from the bag you bought. Producer, variety, roast level, your roast date, and your brew method remain blank rather than importing unconfirmed or bag-specific values. Roaster tasting notes are not personal tasting-wheel observations. The confirmed Klatch example keeps its separately verified blend regions and notes if you select that exact product in search.

Choose a brew method or enter the actual roast date if known, then **Save display**. The device continues showing its previous image until manually reset/booted; it does not fetch on every browser save. Lookup is not a live feed: the saved layout is your editable local snapshot in ignored `data/layout.json`, and neither panel fetches nor previews make catalogue requests. Use **Text** to return to the original freeform layout. Only one layout is saved at a time, so switching and saving replaces the previously displayed content.

## Local development / tests

Use Python 3.13 with DejaVu Sans font available at `/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf` (installed in the Docker image).

```sh
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt pytest==9.0.2 httpx==0.28.1
.venv/bin/python -m pytest server/tests -q
DATA_DIR=./data .venv/bin/uvicorn server.app:app --host 127.0.0.1 --port 8000
```

## API / wire contract

- `GET /api/layout` — currently saved JSON: legacy text (`title`, `body`, `footer`, `alignment`) or coffee (`display_type: "coffee"` plus bag fields). Defaults to text until first save.
- `GET /api/coffee-example` — public Klatch Rio Azul bag template, **not saved**; unknown facts are empty strings.
- `GET /api/coffee-search?q=Rio%20Azul` — explicit catalogue search (2–80 characters, 8 results at most); returns normalized result summaries and safe source links without writing a layout. Sends the search query to Best Coffee Roaster over HTTPS; a provider outage returns 502, not a changed display.
- `GET /api/coffee-lookup/{uuid}` — loads one catalogue listing into a bounded, editable **unsaved** coffee layout plus a `source_url` and `source_kind` (`roaster` for the verified Klatch example, `product` for other unverified HTTPS product links, `catalogue` for a fallback record). Unknown owner/bag fields remain blank; an invalid ID returns 422 and a missing listing 404. Catalogue content is not displayed on the panel until you explicitly save it.
- `PUT /api/layout` — replaces the sole saved JSON atomically; `Content-Type: application/json`, at most 8192 bytes. Legacy text bounds are 120/2000/120 characters and alignment `left` or `center`. Coffee fields (`coffee_name`, `roaster`, `origin`, `producer`, `variety`, `process`, `roast_level`, `tasting_notes`, `roast_date`, `brew_method`) are editable, bounded strings; empty optional values do not render. Unexpected fields and control characters are rejected (422). There is no upload endpoint.
- `POST /api/preview.png` — preview a layout without saving it, under the same validation limits.
- `GET /api/frame.png` — saved frame, PNG, exactly 800 × 480 pixels, mode 1.
- `GET /api/frame.raw` — saved frame, **exactly 48000 bytes**, no header. Each row is 800 pixels / 100 bytes; rows go top to bottom, bytes left to right. Within each byte, **MSB is the leftmost pixel, 1 means black and 0 means white**. Pixel `(x,y)` is `raw[y*100+x//8] & (0x80 >> (x%8))`. No dithering, grayscale, or row padding. Response has `Cache-Control: no-store`.

The freeform layout can contain more text than fits in its reserved title/body/footer bands; overflow is clipped. The coffee card marks overlong bag names, detail values, and roaster notes with an ellipsis in the preview while preserving the full saved strings. Blank unknown coffee fields are omitted from the panel. Device-side panel drivers may have their own polarity/orientation requirements; verify against actual hardware before wiring this byte stream directly to a controller.
