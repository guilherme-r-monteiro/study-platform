import time

from playwright.sync_api import Browser

from tests.e2e.study_seed import READY_FRAME, Study, corpus_url, study  # noqa: F401

BUDGET_MS = 2000
MS_PER_SECOND = 1000
CPU_SLOWDOWN = 4
DOWN_BYTES_PER_SECOND = 1_600_000 // 8
UP_BYTES_PER_SECOND = 750_000 // 8
LATENCY_MS = 150
TIMING_SCRIPT = (
    "performance.getEntriesByType('resource').map("
    "(e) => `${Math.round(e.startTime)}-${Math.round(e.responseEnd)} ${e.name.split('/').slice(-2).join('/')}`)"
)
PHONE = {"viewport": {"width": 360, "height": 740}, "is_mobile": True, "has_touch": True, "device_scale_factor": 3}


def test_first_item_ready_under_2_s_throttled(browser: Browser, study: Study) -> None:  # noqa: F811
    context = browser.new_context(**PHONE)
    try:
        page = context.new_page()
        cdp = context.new_cdp_session(page)
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": CPU_SLOWDOWN})
        cdp.send("Network.enable")
        cdp.send(
            "Network.emulateNetworkConditions",
            {"offline": False, "latency": LATENCY_MS, "downloadThroughput": DOWN_BYTES_PER_SECOND, "uploadThroughput": UP_BYTES_PER_SECOND},
        )
        started = time.monotonic()
        page.goto(f"{study.url}/#/today", wait_until="commit")
        page.wait_for_selector(READY_FRAME, timeout=BUDGET_MS * 3)
        elapsed_ms = (time.monotonic() - started) * MS_PER_SECOND
        timings = [line for frame in page.frames for line in frame.evaluate(TIMING_SCRIPT)]
    finally:
        context.close()

    assert elapsed_ms <= BUDGET_MS, f"first item ready after {elapsed_ms:.0f} ms: {timings}"
