#pragma once

// Copy to secrets.h in this folder; never commit the populated copy.
#define WIFI_SSID "your-2.4GHz-ssid"
#define WIFI_PASSWORD "your-wifi-password"
// Use the LAN address reachable from the panel, not localhost/127.0.0.1.
// Only plain HTTP on a trusted LAN is supported by this sketch.
#define FRAME_URL "http://192.168.1.100:8000/api/frame.raw"
