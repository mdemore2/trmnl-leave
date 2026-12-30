"""The panel firmware must be a reproducible PlatformIO project."""

from configparser import ConfigParser
from pathlib import Path


FIRMWARE = Path(__file__).resolve().parents[1]


def test_panel_is_a_platformio_project_not_an_arduino_ide_sketch():
    config = ConfigParser(interpolation=None)
    assert config.read(FIRMWARE / "platformio.ini")
    env = config["env:seeed_xiao_esp32c3"]
    assert env["platform"] == "platformio/espressif32@9.0.0"
    assert env["board"] == "seeed_xiao_esp32c3"
    assert env["framework"] == "arduino"
    assert env["lib_deps"].strip() == "https://github.com/Seeed-Studio/Seeed_GFX.git#0dfdd7135425be82b5bb4b4b58d74dd51ab29a59"
    assert (FIRMWARE / "src/main.cpp").is_file()
    assert (FIRMWARE / "include/driver.h").is_file()
    driver = (FIRMWARE / "include/driver.h").read_text()
    assert "#define BOARD_SCREEN_COMBO 502" in driver
    assert "#define USE_XIAO_EPAPER_DRIVER_BOARD" in driver
    assert (FIRMWARE / "include/frame_protocol.h").is_file()
    assert (FIRMWARE / "include/secrets.example.h").is_file()
    assert not list((FIRMWARE / "src").rglob("*.ino"))
    assert not (FIRMWARE / "OneShotPanel/OneShotPanel.ino").exists()


def test_platformio_secrets_and_build_artifacts_are_ignored():
    import subprocess

    for filename in ("firmware/include/secrets.h", "firmware/OneShotPanel/secrets.h", "firmware/.pio/build/firmware.bin"):
        result = subprocess.run(["git", "check-ignore", "-q", filename], cwd=FIRMWARE.parent)
        assert result.returncode == 0, filename
