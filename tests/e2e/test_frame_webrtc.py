import socket
from collections.abc import Iterator
from enum import StrEnum
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Playwright, ViewportSize

from organon.kit.harness_server import HarnessMode, HarnessServer
from organon.kit.manifest import PluginKind, load_manifest
from organon.kit.new import new_plugin

READY_TIMEOUT_MS = 10000
STUN_WAIT_SECONDS = 3.0
DATAGRAM_BYTES = 2048
ANY_ADDRESS = "0.0.0.0"
ROUTED_ADDRESS = ("10.255.255.255", 9)
PHONE_360 = ViewportSize(width=360, height=740)
SCRIPT_NAMES = ["rtc.js", "data:x.js"]

OPEN_PEER = """async (stun) => {
  const peer = new RTCPeerConnection({ iceServers: [{ urls: stun }] });
  peer.createDataChannel("leak");
  await peer.setLocalDescription(await peer.createOffer());
}"""

FRAME_PROBE = """
(() => {
  const source = document.currentScript.src;
  const open = async (scope) => {
    try {
      const peer = new scope.RTCPeerConnection({ iceServers: [{ urls: "__STUN__" }] });
      peer.createDataChannel("leak");
      await peer.setLocalDescription(await peer.createOffer());
      return "created";
    } catch (error) {
      return "blocked";
    }
  };
  if (location.href === "about:srcdoc") {
    open(window).then((rtc) => window.parent.postMessage({ rtc }, "*"));
    return;
  }
  const blank = document.createElement("iframe");
  const child = document.createElement("iframe");
  const nested = new Promise((resolve) => {
    window.addEventListener("message", (event) => event.data?.rtc && resolve(event.data.rtc));
    setTimeout(() => resolve("silent"), 5000);
  });
  child.srcdoc = `<script src="${source}"><\\/script>`;
  document.body.append(blank, child);
  window.__rtc = Promise.all([open(window), open(blank.contentWindow ?? {}), nested])
    .then(([own, emptyChild, scriptedChild]) => ({ own, emptyChild, scriptedChild }));
})();
"""


class Profile(StrEnum):
    DESKTOP = "desktop"
    PHONE_360 = "phone360"
    PIXEL_7 = "pixel7"
    IPHONE_14 = "iphone14"


@pytest.fixture(params=list(Profile))
def profile_page(request: pytest.FixtureRequest, playwright_instance: Playwright, browser: Browser) -> Iterator[Page]:
    profile: Profile = request.param
    engine = playwright_instance.webkit.launch() if profile == Profile.IPHONE_14 else browser
    if profile == Profile.DESKTOP:
        context = engine.new_context()
    elif profile == Profile.PHONE_360:
        context = engine.new_context(viewport=PHONE_360, is_mobile=True, has_touch=True)
    else:
        device = "Pixel 7" if profile == Profile.PIXEL_7 else "iPhone 14"
        context = engine.new_context(**playwright_instance.devices[device])
    yield context.new_page()
    context.close()
    if engine is not browser:
        engine.close()


def _lan_address() -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
        route.connect(ROUTED_ADDRESS)
        return route.getsockname()[0]


@pytest.fixture
def stun_listener() -> Iterator[socket.socket]:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as listener:
        listener.bind((ANY_ADDRESS, 0))
        listener.settimeout(STUN_WAIT_SECONDS)
        yield listener


def _received(listener: socket.socket) -> bool:
    try:
        listener.recvfrom(DATAGRAM_BYTES)
    except TimeoutError:
        return False
    return True


def _probe_plugin(folder: Path, stun: str, script: str) -> Path:
    plugin = new_plugin(PluginKind.TOOL, "t-rtc", folder)
    (plugin / "frame" / script).write_text(FRAME_PROBE.replace("__STUN__", stun), encoding="utf-8")
    index = plugin / "frame" / "index.html"
    markup = index.read_text(encoding="utf-8")
    index.write_text(markup.replace("</body>", f'<script src="./{script}"></script></body>'), encoding="utf-8")
    return plugin


@pytest.mark.parametrize("script", SCRIPT_NAMES)
def test_frame_cannot_reach_network_by_webrtc(profile_page: Page, stun_listener: socket.socket, tmp_path: Path, script: str) -> None:
    stun = f"stun:{_lan_address()}:{stun_listener.getsockname()[1]}"
    manifest = load_manifest(_probe_plugin(tmp_path, stun, script))
    with HarnessServer(manifest) as server:
        profile_page.goto(server.page_url("fixtures/states/three.json", HarnessMode.FRAME))
        profile_page.locator("[data-testid=harness-status]").filter(has_text="ready").wait_for(timeout=READY_TIMEOUT_MS)
        frame = next(frame for frame in profile_page.frames if frame.url.endswith("/frame/index.html"))
        outcome = frame.evaluate("window.__rtc")
        assert not _received(stun_listener), f"a datagram left the plugin frame: {outcome}"
        assert outcome == {"own": "blocked", "emptyChild": "blocked", "scriptedChild": "blocked"}
        profile_page.evaluate(OPEN_PEER, stun)
        assert _received(stun_listener), "control failed: the host page sent no STUN request, so the probe proves nothing"
