# Adding another display type

The server has one saved layout at a time, but its validation and rendering are selected by a `DisplayRegistry` (`server/displays.py`). The built-in, untagged text layout remains compatible with existing `data/layout.json` files; coffee uses `"display_type": "coffee"` (older full coffee payloads without the tag are also accepted). The ESP32-C3 always fetches the same `/api/frame.raw` protocol, regardless of layout type. Do not change the device firmware for a new card.

To add a card:

1. Define a strict Pydantic model with `display_type: Literal["your_name"]` and bounded fields. Keep the JSON body under 8192 bytes. Reject unexpected fields and unsafe data; follow the existing coffee/text validators for user-visible strings.
2. Write a renderer taking that model and returning a **Pillow mode `1`, 800 × 480** image. Use `server.render` helpers for text and `server.render.encode_raw` only at the existing frame endpoint. The registry verifies image mode and size, and a failing renderer cannot replace the saved layout.
3. Create a registry from `default_displays()`, register the model and renderer, and pass it to `create_app(displays=...)`. Point Uvicorn at your custom app module (including the Docker `CMD` if deploying in the container). Register the type on **every** server startup; removing it while its layout is saved returns 503 rather than silently changing the frame. Back up `data/layout.json` before changing or removing layouts.
4. Add editor controls/serialization in `server/static/index.html` if the type needs a browser UI. The built-in editor currently supports **Text and Coffee only**; it does not auto-generate forms for registered types. If a different type is saved via the API, the editor shows its saved frame but disables Save until the user explicitly chooses Text or Coffee to replace it. If the saved type cannot be loaded (for example, its extension is missing), the editor also disables Save and reports the error rather than overwriting it by default. Add regression tests for the model, form, preview, save/restart, PNG and raw frame.

Minimal server-side example (save as `server/quote_app.py` alongside an implementation of the two referenced objects):

```python
from server.app import create_app
from server.displays import default_displays
from server.quote import QuoteCard, render_quote

displays = default_displays()
displays.register("quote", QuoteCard, render_quote)
app = create_app(displays=displays)
```

`QuoteCard` must define `display_type: Literal["quote"] = "quote"` and reject extra fields. `render_quote` must return a monochrome image of the required dimensions. Run `uvicorn server.quote_app:app --host 127.0.0.1 --port 8000` during development. For Docker, update the image's Uvicorn module from `server.app:app` to `server.quote_app:app`, rebuild it, and keep all private configuration in ignored `.env`/device secrets rather than source files. The working quote example and its end-to-end assertions live in `server/tests/test_display_extensions.py`.

The existing endpoints (`PUT /api/layout`, `POST /api/preview.png`, `GET /api/frame.png`, `GET /api/frame.raw`) work for a registered type without new routes. For a coffee-like external lookup, make it opt-in and separate from frame generation; fetching a frame must remain deterministic and offline. This extension point does **not** add multiple saved designs, timed wakeups, a playlist, or a generic form builder. Those would need their own storage/editor and, for automatic device cycling, firmware changes.
