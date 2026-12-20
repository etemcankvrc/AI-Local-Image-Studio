import sys
import unittest
from contextlib import nullcontext
from unittest.mock import Mock, patch

import ails_core as core


class WindowsGraphicsTests(unittest.TestCase):
    def detect(self, values, drivers):
        video = r"HARDWARE\DEVICEMAP\VIDEO"
        registry = Mock()
        registry.OpenKey.side_effect = lambda root, key: nullcontext(key)
        registry.QueryInfoKey.return_value = (0, len(values), 0)
        registry.EnumValue.side_effect = values
        registry.QueryValueEx.side_effect = lambda key, name: (drivers[key], 1)
        with patch.dict(sys.modules, {"winreg": registry}), \
                patch.object(sys, "platform", "win32"), \
                patch.object(core, "IS_WIN", True), \
                patch.object(core, "_query_nvidia_smi", return_value=[]), \
                patch.object(core, "ram_total_gb", return_value=32), \
                patch.object(core, "pagefile_gb", return_value=16):
            hw = core.detect_hardware()
        self.assertEqual([call.args[1] for call in registry.OpenKey.call_args_list], [video, *drivers])
        return hw

    def test_mixed_values_before_and_after_arc(self):
        name = "Intel(R) Arc(TM) B580 Graphics"
        hw = self.detect([
            ("MaxObjectNumber", 4, 4),
            (r"\Device\Video0", r"\Registry\Machine\System\Arc", 1),
            ("ObjectNumberList", b"\x01", 3),
        ], {r"System\Arc": name})
        self.assertEqual((hw.vendor, hw.gpu_name), ("intel", name))

    def test_unreadable_entry_before_radeon(self):
        name = "AMD Radeon RX 7800 XT"
        hw = self.detect([
            OSError("missing value"),
            (r"\Device\Video1", r"\REGISTRY\MACHINE\SYSTEM\Radeon", 1),
        ], {r"SYSTEM\Radeon": name})
        self.assertEqual((hw.vendor, hw.gpu_name), ("amd", name))

    def test_no_device_paths(self):
        hw = self.detect([
            ("MaxObjectNumber", 0, 4),
            ("ObjectNumberList", b"", 3),
            ("Empty", "", 1),
            ("Other", "unrelated", 1),
        ], {})
        self.assertEqual((hw.vendor, hw.gpu_name), ("none", ""))
