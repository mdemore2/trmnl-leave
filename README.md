# trmnl-leave

An independent, self-hosted display pipeline for the [Seeed XIAO 7.5-inch ePaper Panel](https://wiki.seeedstudio.com/xiao_075inch_epaper_panel/) (ESP32-C3, 800 × 480 monochrome). No TRMNL account, license, or server is required. This first milestone serves **one** editable layout (freeform text or a coffee bag card) from a Dockerized web application, and fetches it **once per device boot**. After a successful refresh the panel driver sleeps and the ESP32-C3 enters deep sleep indefinitely; reset or power-cycle to fetch again. Wi-Fi/HTTP errors leave the previous display untouched. There is **no timed wake, playlist, image upload, automatic remote content, or multiple-display editor yet**.

## Architecture

- **Server (Docker host):** The browser editor offers a freeform message and a structured coffee card. Load the Klatch Rio Azul example or explicitly search [Best Coffee Roaster](https://bestcoffeeroaster.com/) for another bag, review/edit the returned facts, preview, then Save to persist the selected layout in `./data/layout.json`. Search needs no key and sends your search terms to the provider; nothing is fetched during frame requests. `GET /api/frame.png` shows the saved image, and `GET /api/frame.raw` returns the matching 48,000-byte, 1-bit frame. The server renders the image; the device does no text layout or PNG decoding.
- **Future layouts:** The server validates and renders through a display-type registry. New cards can share the preview/save/frame endpoints and the existing device protocol; add their model, renderer, registration, tests, and (if needed) editor controls. The current browser editor still offers only Text and Coffee. See [adding display types](server/DISPLAY_TYPES.md).
- **Device (Seeed XIAO ESP32-C3):** The Arduino sketch connects to 2.4 GHz Wi-Fi, downloads and validates the complete frame in RAM, disables Wi-Fi, refreshes the UC8179 panel with Seeed_GFX, and deep-sleeps without a timer. It does not run a background service. The image persists while asleep. See [firmware setup and hardware caveats](firmware/README.md).
- **Wire format:** 800 × 480 pixels; top-to-bottom rows of 100 bytes each, MSB first within each byte, **1 = black**. Exactly 48,000 bytes; no headers inside the binary body. The server sets `Content-Length`. The firmware rejects HTTP errors, incorrect length, and incomplete transfer before touching the display.

## Start the server

```sh
cp .env.example .env
mkdir -p data
sudo chown -R 10001:10001 data
# Edit .env: on a trusted LAN set BIND_HOST=0.0.0.0 so the panel can reach port 8000.
docker compose up --build -d
```

Then open `http://<SERVER_LAN_IP>:8000/` in your browser. Choose **Coffee** → **Load Klatch example** or search a bag, check the unsaved preview and source page, and **Save display**; producer, variety, roast level, roast date, and brew method stay blank until you supply verified details. Check the saved `http://<SERVER_LAN_IP>:8000/api/frame.png`. Put the same reachable host address in `firmware/OneShotPanel/secrets.h` (copied from `secrets.example.h`), with `/api/frame.raw` as the path. Reset the panel once to fetch the newly saved image; saving alone does not wake it. **Do not use `localhost` for the device URL.** Without a LAN bind, the default `127.0.0.1` permits only local browser access. Do not expose the unauthenticated editor or device endpoint to the public Internet; restrict access to your trusted LAN. See [server usage and API details](server/README.md).

`.env`, firmware `secrets.h`, and `data/` are Git-ignored, and `.dockerignore` excludes them from the image build. The server does not need your Wi-Fi credentials; those stay in the device's local ignored secrets file (and are embedded in the flashed firmware). The server's `.env` configures the Docker host bind/port; the public catalogue requires no API key. Do not enter personal data into a coffee search: terms leave the server for the provider.

## Local checks

```sh
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt pytest==9.0.2 httpx==0.28.1
.venv/bin/python -m pytest server/tests -q
g++ -std=c++17 -Wall -Wextra -Werror firmware/tests/frame_protocol_test.cpp -o /path/to/scratch/frame_protocol_test
/path/to/scratch/frame_protocol_test
```

A local HTTP smoke test can verify that the PNG preview and 48,000-byte frame agree. The host-side C++ test does **not** compile the Arduino firmware. The Docker image and real panel refresh must be checked in their respective environments; do not infer physical orientation, polarity, or battery draw from a simulated test.

## Relationship to TRMNL, `trmnl-cors`, and Inky

I inspected [`trmnl-cors`](https://github.com/mdemore2/trmnl-cors): its API-proxy and HTML-template ideas are useful context, but this milestone does not depend on Terminus or copy its code. The [TRMNL Framework](https://github.com/usetrmnl/trmnl-framework) is a candidate for a later HTML-template editor, subject to its asset licenses. [Pimoroni Inky](https://github.com/pimoroni/inky) targets Raspberry Pi SPI/GPIO, not this ESP32-C3 panel; Seeed's [Arduino cookbook](https://wiki.seeedstudio.com/xiao_075inch_epaper_panel_arduino/) specifies the matching Seeed_GFX driver selection. This project does not copy TRMNL firmware or implement its BYOS endpoints in the first milestone.

## Later milestones

Multiple saved designs, an authenticated editor, image/template widgets, a playlist, and periodic timer wakes can be added after the one-shot device path is tested on the real panel. A server-side timer alone cannot wake a deeply sleeping ESP32-C3; future cycling requires a firmware wake source and a selection protocol.
