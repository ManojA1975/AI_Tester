# -*- coding: utf-8 -*-
"""Universal Regression & Fingerprint Stability Test Suite."""

from core.app_explorer import AppExplorer
from core.self_locator import SelfLocator


def test_structural_fingerprint_ignores_volatile_numbers():
    xml_a = '<hierarchy><android.widget.FrameLayout package="com.any.app" bounds="[0,0][720,1600]"><android.widget.Button resource-id="btn_pay" text="Item 123" clickable="true" bounds="[10,10][200,80]" /></android.widget.FrameLayout></hierarchy>'
    xml_b = '<hierarchy><android.widget.FrameLayout package="com.any.app" bounds="[0,0][720,1600]"><android.widget.Button resource-id="btn_pay" text="Item 999" clickable="true" bounds="[10,10][200,80]" /></android.widget.FrameLayout></hierarchy>'

    c1 = SelfLocator.extract_controls_from_xml(xml_a, target_package="com.any.app")
    c2 = SelfLocator.extract_controls_from_xml(xml_b, target_package="com.any.app")
    assert AppExplorer.compute_fingerprint(c1, "com.any.app") == AppExplorer.compute_fingerprint(c2, "com.any.app")
