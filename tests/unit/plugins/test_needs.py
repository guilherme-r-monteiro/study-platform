from organon.plugins.needs import Device, can_run


def test_wide_screen_runs_on_computer_only() -> None:
    needs = {"devices": ["wide-screen"], "services": []}
    assert can_run(needs, Device.computer, set())
    assert not can_run(needs, Device.phone, set())


def test_missing_service_blocks() -> None:
    needs = {"devices": [], "services": ["proof-checker"]}
    assert not can_run(needs, Device.computer, set())
    assert can_run(needs, Device.computer, {"proof-checker"})
