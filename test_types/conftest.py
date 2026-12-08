# -*- coding: utf-8 -*-
"""
test_types/conftest.py
Shared synthetic multi-screen MockAppDriver and AppModel fixtures for universal offline testing.
Represents a generic Android app (e.g. com.demo.universalapp) with Auth, Dashboard, Form,
Scrollable List, and Settings screens — zero app-specific hardcoding.
"""

import pytest
from core.input_collector import InteractiveInputCollector
from core.app_explorer import AppExplorer


MOCK_SCREENS_XML = {
    "auth": """<hierarchy rotation="0">
      <android.widget.FrameLayout package="com.demo.universalapp" bounds="[0,0][720,1600]">
        <android.widget.TextView text="Welcome Sign In" bounds="[48,120][672,190]" />
        <android.widget.EditText resource-id="com.demo.universalapp:id/input_mobile" hint="Mobile number" bounds="[48,300][672,400]" focusable="true" enabled="true" clickable="true" />
        <android.widget.Button resource-id="com.demo.universalapp:id/btn_continue" text="Continue" bounds="[48,450][672,540]" clickable="true" enabled="true" />
      </android.widget.FrameLayout>
    </hierarchy>""",
    "dashboard": """<hierarchy rotation="0">
      <android.widget.FrameLayout package="com.demo.universalapp" bounds="[0,0][720,1600]">
        <android.widget.TextView text="Main Dashboard Overview" bounds="[48,80][672,150]" />
        <android.widget.Button resource-id="com.demo.universalapp:id/btn_new_entry" text="Add Record" content-desc="Add Record" bounds="[48,300][340,400]" clickable="true" enabled="true" />
        <android.widget.Button resource-id="com.demo.universalapp:id/btn_settings" text="Settings" content-desc="Settings" bounds="[380,300][672,400]" clickable="true" enabled="true" />
        <android.widget.Button resource-id="com.demo.universalapp:id/btn_delete_account" text="Delete Account" content-desc="Delete Account" bounds="[48,460][672,540]" clickable="true" enabled="true" />
      </android.widget.FrameLayout>
    </hierarchy>""",
    "form": """<hierarchy rotation="0">
      <android.widget.FrameLayout package="com.demo.universalapp" bounds="[0,0][720,1600]">
        <android.widget.TextView text="Create Entry" bounds="[48,80][672,150]" />
        <android.widget.EditText resource-id="com.demo.universalapp:id/input_amount" hint="Amount" bounds="[48,240][672,340]" focusable="true" enabled="true" clickable="true" />
        <android.widget.EditText resource-id="com.demo.universalapp:id/input_note" hint="Description" bounds="[48,370][672,470]" focusable="true" enabled="true" clickable="true" />
        <android.widget.Button resource-id="com.demo.universalapp:id/btn_save" text="Save" content-desc="Save" bounds="[48,520][672,610]" clickable="true" enabled="true" />
      </android.widget.FrameLayout>
    </hierarchy>""",
    "settings": """<hierarchy rotation="0">
      <android.widget.FrameLayout package="com.demo.universalapp" bounds="[0,0][720,1600]">
        <android.widget.TextView text="Settings &amp; Preferences" bounds="[48,80][672,150]" />
        <android.widget.ScrollView resource-id="com.demo.universalapp:id/scroll_settings" scrollable="true" bounds="[0,180][720,1450]">
          <android.widget.Switch resource-id="com.demo.universalapp:id/switch_notif" text="Notifications" content-desc="Toggle notifications" checkable="true" clickable="true" bounds="[48,220][672,310]" enabled="true" />
          <android.widget.Button resource-id="com.demo.universalapp:id/btn_logout" text="Log Out" content-desc="Log Out" bounds="[48,360][672,450]" clickable="true" enabled="true" />
        </android.widget.ScrollView>
      </android.widget.FrameLayout>
    </hierarchy>""",
}


class MockElement:
    def __init__(self, attrib):
        self.attrib = attrib
        self.text = attrib.get("text", "")
        self._driver = None
        self._screen_target = None

    def is_displayed(self):
        return True

    def get_attribute(self, name):
        return self.attrib.get(name, "")

    def clear(self):
        pass

    def send_keys(self, value):
        pass

    def click(self):
        if self._driver:
            rid = self.attrib.get("resource-id", "")
            txt = self.attrib.get("text", "")
            if "btn_continue" in rid or txt == "Continue":
                self._driver.push_screen("dashboard")
            elif "btn_new_entry" in rid or txt == "Add Record":
                self._driver.push_screen("form")
            elif "btn_settings" in rid or txt == "Settings":
                self._driver.push_screen("settings")


class MockAppDriver:
    """In-memory mock Appium driver simulating navigation stacks across any app screens."""

    def __init__(self, initial_screen: str = "auth"):
        self.stack = [initial_screen]
        self.current_package = "com.demo.universalapp"

    @property
    def page_source(self) -> str:
        return MOCK_SCREENS_XML[self.stack[-1]]

    def push_screen(self, name: str) -> None:
        if name in MOCK_SCREENS_XML:
            self.stack.append(name)

    def back(self) -> None:
        if len(self.stack) > 1:
            self.stack.pop()

    def swipe(self, *args, **kwargs) -> None:
        pass

    def get_window_size(self):
        return {"width": 720, "height": 1600}

    def save_screenshot(self, path: str) -> bool:
        return False

    def find_elements(self, by, value):
        import xml.etree.ElementTree as ET

        root = ET.fromstring(self.page_source)
        matches = []
        val_low = value.lower()
        for node in root.iter():
            rid = node.attrib.get("resource-id", "")
            cd = node.attrib.get("content-desc", "")
            txt = node.attrib.get("text", "")
            hint = node.attrib.get("hint", "")
            if (
                value == rid
                or value == cd
                or value == txt
                or (rid and rid in value)
                or (txt and txt.lower() in val_low and ("contains" in val_low or value == txt))
                or (cd and cd.lower() in val_low and "contains" in val_low)
                or (hint and hint.lower() in val_low and "contains" in val_low)
            ):
                el = MockElement(node.attrib)
                el._driver = self
                matches.append(el)
        return matches


@pytest.fixture
def mock_driver():
    return MockAppDriver(initial_screen="auth")


@pytest.fixture
def synthetic_app_model(tmp_path):
    drv = MockAppDriver(initial_screen="auth")
    collector = InteractiveInputCollector(preconfigured={"mobile_number": "9998887776"}, interactive=False)
    explorer = AppExplorer(
        package_name="com.demo.universalapp",
        driver=drv,
        input_collector=collector,
        evidence_root=tmp_path / "ev",
        max_screens=10,
        max_depth=3,
    )
    return explorer.explore(use_mock_walk=True)
