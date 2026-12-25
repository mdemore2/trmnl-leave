# First-panel hardware validation checklist

Companion to [the one-shot server and firmware PR](https://github.com/mdemore2/trmnl-leave/pull/1). Run this against that implementation after checking it out or merging it; this checklist alone does not supply firmware. The target is Seeed's XIAO ESP32-C3 7.5-inch monochrome ePaper Panel (800 × 480), not a Pi/Inky display or a different XIAO kit.[1] Record *observations*, not assumptions. None of the physical checks below has been performed by the project yet.

**Goal:** prove one saved image downloads at boot, displays with correct polarity and orientation, then the device enters low-power sleep without refreshing again. A missing automatic refresh is expected: this firmware has no timer. Do not begin a timer/playlist feature on the assumption that compile tests prove the physical path.

## Before connecting or flashing

- [ ] Confirm the label/model of the actual panel and inspect cable, battery, and USB-C port for damage. Use stable USB power for programming; do not open the enclosure, short battery contacts, or insert a meter into the battery circuit for this smoke test. The product has a power switch and separate Boot/Reset buttons behind the stand.[2]
- [ ] On the Docker host, follow the server README to create a private `.env` and writable `data/`, then start the service. For panel access on a *trusted* LAN, set `BIND_HOST=0.0.0.0` and restrict port 8000 to that LAN. The editor has no authentication; never publish it to the Internet.
- [ ] From **another device on the same Wi-Fi/LAN**, open `http://<SERVER_LAN_IP>:8000/`. Set a distinguishable saved layout: title `TOP LEFT`, body `ONE SHOT`, footer `BOTTOM LEFT`, alignment `left`. Click **Save display**. Compare the saved `/api/frame.png` with the editor preview; unsaved previews are *not* sent to the panel. Do not put personal information into the test layout.
- [ ] On that other device, verify `GET /api/frame.raw` is HTTP 200, reports `Content-Length: 48000`, has no `Transfer-Encoding` or compressed `Content-Encoding`, and returns exactly 48,000 bytes. For a quick in-memory check (replace only the placeholder address; this does not save pixels to disk):

  ```sh
  FRAME_BASE_URL='http://<SERVER_LAN_IP>:8000' python3 - <<'PY'
  import os
  import urllib.request
  url = os.environ['FRAME_BASE_URL'].rstrip('/') + '/api/frame.raw'
  with urllib.request.urlopen(url, timeout=15) as response:
      body = response.read()
      print('status:', response.status)
      print('declared bytes:', response.headers.get('Content-Length'))
      print('transfer coding:', response.headers.get('Transfer-Encoding'))
      print('content coding:', response.headers.get('Content-Encoding'))
      print('received bytes:', len(body))
  PY
  ```

  Expected: `200`, `48000`, `None`, `None` (or `identity` for content coding), `48000`. A check on the *server host alone* does not prove the panel can reach it. The wire format is 1-bit, top-to-bottom rows, MSB first, with `1 = black` (see `server/README.md` in PR #1).
- [ ] Install Espressif's ESP32 board package and **Seeed_GFX**, not a conflicting `TFT_eSPI` installation. In Arduino IDE select **XIAO ESP32C3**; the sketch's `driver.h` selects `BOARD_SCREEN_COMBO 502` and `USE_XIAO_EPAPER_DRIVER_BOARD` for this panel.[1]
- [ ] Copy `firmware/OneShotPanel/secrets.example.h` to the ignored `firmware/OneShotPanel/secrets.h` on your own machine. Supply a 2.4 GHz Wi-Fi SSID/password and `http://<SERVER_LAN_IP>:8000/api/frame.raw` reachable from the panel. `localhost` or `127.0.0.1` in the device URL points at the *device*, not the Docker host. Never post `secrets.h`, Wi-Fi names/passwords, a private IP, or unredacted serial/network logs to an issue or PR.

## First boot: record what actually happens

- [ ] Turn on the panel, connect USB, upload `firmware/OneShotPanel/OneShotPanel.ino`, and arrange the serial monitor at **115200 baud** before pressing Reset if available. Seeed documents selecting the XIAO ESP32C3 board/port for upload; if the sleeping board will not upload, follow its Boot+Reset recovery instructions rather than repeatedly unplugging cables at random.[1][2]
- [ ] Press Reset **once** and record the time. Observe one fetch and one full ePaper refresh. Compare the physical result with the saved PNG: `TOP LEFT` is at the expected top/left, footer at bottom/left, black text on white background, no horizontal/vertical mirror, clipping, missing rows, or inversion. Take a photo if useful, but do not include identifying surroundings in a public report.
- [ ] If serial output is available, look for `Frame displayed; sleeping until manual reset`. The code calls `epaper.sleep()` and `esp_deep_sleep_start()` after refresh; that message and a still image do **not** by themselves prove low current. Note if serial disappears on sleep.
- [ ] Wait at least 10 minutes without touching the panel. Record whether there is any second refresh or spontaneous reboot (expected: **none**). Then unplug USB; record whether the image remains visible on battery. If appropriate, turn the device's switch OFF and verify that the last image still remains; ePaper retains an image without continuous refresh power.[2]

## Controlled failure and recovery

Only after a successful image is visible: this briefly interrupts the server for other LAN clients. Tell anyone using it first. If stopping the service is inconvenient, defer this test rather than disrupting it.

- [ ] Temporarily stop the Docker service, press the panel's **Reset once**, and record the outcome. Expected: Wi-Fi may connect but the HTTP fetch fails; there is **no display refresh**, the previous image stays visible, and the device sleeps again. A serial `Frame rejected (...)` message is useful but not required. Do not infer a passed failure test merely because no serial port appears.
- [ ] Restart the Docker service. Confirm the raw endpoint returns HTTP 200/48,000 bytes again. Save a changed test title (for example `RECOVERED`), press Reset once, and verify exactly one refresh to the new saved content. This distinguishes a fresh fetch from retention of an old image.
- [ ] Restore the intended non-sensitive display layout after testing. Avoid repeated unnecessary full ePaper refreshes.

## Power and sign-off

- [ ] **Optional, with suitable equipment and expertise:** measure current in the intended battery-powered state during active fetch/refresh and after sleep; record meter, connection point, USB attached/detached, battery charging state, and observed values. A USB power meter may include charging and board overhead and cannot be treated as battery deep-sleep current. Do not alter Li-ion wiring or short contacts just to complete this checkbox. Without a valid measurement, mark battery-life claims **unverified** rather than estimating them.
- [ ] Record the actual firmware commit, ESP32 board-package version, Seeed_GFX version, server commit/container version, power source, test duration, and redacted serial observations. Keep private URLs, credentials, and location out of published evidence.
- [ ] **Gate for the next PR:** mark each required item above Pass/Fail/Not run. Fix polarity/orientation, networking, failure preservation, or unexpected wakeups before adding periodic wakes. A future timer changes firmware wake configuration and server selection behavior; it is not enabled by server-side scheduling alone. If current was not measured, continue to label power savings/battery life unverified.

### Results (fill in locally; redact before sharing)

- Date / firmware commit / server commit: _not tested_
- Panel model and firmware/library versions: _not tested_
- Network + 48,000-byte response: _not tested_
- First boot image, polarity, orientation, refresh duration: _not tested_
- Ten-minute idle / image persistence without USB: _not tested_
- Server-down reset preserves image / recovery refreshes: _not tested_
- Sleep current and measurement setup (or `not measured`): _not tested_
- Blockers / next action: _not tested_

## Sources

[1] https://wiki.seeedstudio.com/xiao_075inch_epaper_panel_arduino — Seeed XIAO 7.5-inch ePaper Panel Arduino guide
[2] https://wiki.seeedstudio.com/xiao_075inch_epaper_panel — Seeed XIAO 7.5-inch ePaper Panel introduction
