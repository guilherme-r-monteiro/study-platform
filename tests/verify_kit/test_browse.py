import functools
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent / "site"
ALL_PROFILES = ["desktop", "phone360", "pixel7", "iphone14"]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def site_port():
    handler = functools.partial(QuietHandler, directory=str(SITE))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1]
    server.shutdown()


def browse(kit_dir: Path, env: dict[str, str], port: int, val: str, profiles: list[str], *actions: str):
    command = [str(kit_dir / "browse.py"), "--val", val, "--profiles", ",".join(profiles)]
    for action in actions:
        command += ["--do", action]
    return subprocess.run(
        command, env=dict(env, ORGANON_PORT=str(port)), capture_output=True, text=True, check=False
    )


def test_fits_width_fails_on_wide_page(kit_dir, kit_env, site_port):
    result = browse(kit_dir, kit_env, site_port, "V_WIDE", ["phone360"], "goto:/wide.html", "check:fits-width")

    assert result.returncode == 1, result.stdout + result.stderr
    assert "fail check:fits-width" in result.stdout


def test_fits_width_passes_on_desktop_for_wide_page(kit_dir, kit_env, site_port):
    result = browse(kit_dir, kit_env, site_port, "V_WIDE_D", ["desktop"], "goto:/wide.html", "check:fits-width")

    assert result.returncode == 0, result.stdout + result.stderr


def test_touch_targets_fail_on_small_button(kit_dir, kit_env, site_port):
    on_pixel = browse(kit_dir, kit_env, site_port, "V_SMALL_P", ["pixel7"], "goto:/small-target.html", "check:touch-targets")
    on_desktop = browse(kit_dir, kit_env, site_port, "V_SMALL_D", ["desktop"], "goto:/small-target.html", "check:touch-targets")

    assert on_pixel.returncode == 1, on_pixel.stdout + on_pixel.stderr
    assert on_desktop.returncode == 0, on_desktop.stdout + on_desktop.stderr


def test_no_external_fails_on_external_request(kit_dir, kit_env, site_port):
    result = browse(kit_dir, kit_env, site_port, "V_EXT", ["desktop"], "goto:/external.html", "wait-ms:500", "check:no-external")

    assert result.returncode == 1, result.stdout + result.stderr
    assert "example.org" in result.stdout


def test_axe_passes_on_clean_page(kit_dir, kit_env, site_port):
    result = browse(
        kit_dir, kit_env, site_port, "V_AXE", ALL_PROFILES, "goto:/index.html", "check:axe", "check:console-clean"
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_file_page_with_linked_stylesheet_passes_axe_and_console_clean(kit_dir, kit_env, site_port):
    page = (SITE / "linked.html").as_uri()

    result = browse(
        kit_dir, kit_env, site_port, "V_FILE", ["desktop", "iphone14"], f"goto:{page}", "check:axe", "check:console-clean"
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_file_page_with_a_real_console_error_still_fails(kit_dir, kit_env, site_port):
    page = (SITE / "console-error.html").as_uri()

    result = browse(kit_dir, kit_env, site_port, "V_FILE_ERR", ["desktop"], f"goto:{page}", "check:console-clean")

    assert result.returncode == 1, result.stdout + result.stderr
    assert "real console error" in result.stdout


def test_shot_writes_one_file_per_profile(kit_dir, kit_env, site_port, evidence):
    result = browse(kit_dir, kit_env, site_port, "V_SHOT", ALL_PROFILES, "goto:/index.html", "shot:index")

    assert result.returncode == 0, result.stdout + result.stderr
    names = sorted(path.name for path in (evidence / "V_SHOT").glob("*.png"))
    assert names == [f"index-{profile}.png" for profile in sorted(ALL_PROFILES)]
    assert (evidence / "V_SHOT" / "browse.json").exists()


def test_click_and_expect_actions(kit_dir, kit_env, site_port):
    result = browse(
        kit_dir, kit_env, site_port, "V_ACT", ["desktop", "pixel7"], "goto:/index.html",
        "expect-visible:#go", "expect-count:button=1", "expect-text:h1=Kit test", "tap:#go",
        "expect-visible-within:h1=5000", "eval:document.title=\"Verification kit test page\"",
        "expect-hidden:#nothing", "expect-text:[id=go]=Go",
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_fake_mic_refuses_webkit(kit_dir, kit_env, site_port, tmp_path):
    wav = tmp_path / "mic.wav"
    wav.write_bytes(b"RIFF")
    command = [str(kit_dir / "browse.py"), "--val", "V_MIC", "--profiles", "iphone14", "--fake-mic", str(wav), "--do", "wait-ms:1"]

    result = subprocess.run(command, env=kit_env, capture_output=True, text=True, check=False)

    assert result.returncode == 2
