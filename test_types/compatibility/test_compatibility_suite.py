# -*- coding: utf-8 -*-
"""Universal Device Compatibility & Display Scaling Test Suite."""

from core.self_locator import SelfLocator


def test_coordinate_center_scales_independently_of_aspect_ratio():
    x1, y1, x2, y2 = SelfLocator.parse_bounds("[100,200][500,300]")
    cx, cy = SelfLocator.center_from_bounds("[100,200][500,300]")
    assert (x2 - x1, y2 - y1) == (400, 100)
    assert (cx, cy) == (300, 250)


def test_auto_serial_resolution_matches_device_check(monkeypatch):
    from core.device_manager import DeviceManager

    sample_out = "List of devices attached\n8e1c801\tdevice product:fog_in model:220333QBI device:fog transport_id:4"
    monkeypatch.setattr(DeviceManager, "run_raw_adb", staticmethod(lambda args, timeout_sec=20: (0, sample_out, "")))

    devices = DeviceManager.list_connected_devices()
    assert len(devices) == 1
    assert devices[0]["serial"] == "8e1c801"

    dm = DeviceManager(serial="auto")
    assert dm.resolve_serial() == "8e1c801"
