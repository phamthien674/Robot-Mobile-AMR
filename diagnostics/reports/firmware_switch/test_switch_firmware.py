"""Offline tests for tools/switch_firmware.py with a file-backed fake esptool. No device access."""
import importlib.util
import os
import shutil
from pathlib import Path
import sys
import tempfile
import time
import textwrap
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("switch_firmware", ROOT / "tools/switch_firmware.py")
sf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sf)

FAKE_ESPTOOL = textwrap.dedent('''
    import os, sys
    from pathlib import Path
    flash = Path(os.environ["FAKE_FLASH"])
    args = sys.argv[1:]
    i = 0
    while args[i].startswith("--"):
        i += 1 if args[i] == "--no-stub" else 2
    cmd, rest = args[i], args[i + 1:]
    with open(os.environ["FAKE_LOG"], "a") as log:
        log.write(" ".join([cmd] + rest) + "\\n")
    if os.environ.get("FAKE_HANG") == cmd:
        import time
        time.sleep(30)
    print("MAC: " + os.environ.get("FAKE_MAC", "90:70:69:f6:d6:50"))
    data = bytearray(flash.read_bytes())
    if cmd == "get_security_info":
        print("Chip is ESP32-S3 (revision v0.2)\\nFlags: 0x00000000 (0b0)\\nFlash_Crypt_Cnt: 0x0")
    elif cmd == "flash_id":
        print("Detected flash size: 16MB")
    elif cmd == "read_flash":
        off, size = int(rest[0], 16), int(rest[1], 16)
        Path(rest[2]).write_bytes(bytes(data[off:off + size]))
    elif cmd in ("write_flash", "verify_flash"):
        for a, p in zip(rest[::2], rest[1::2]):
            off, blob = int(a, 16), Path(p).read_bytes()
            if cmd == "write_flash":
                data[off:off + len(blob)] = blob
            elif bytes(data[off:off + len(blob)]) != blob:
                print("verify FAILED"); sys.exit(2)
        flash.write_bytes(bytes(data))
''')

FW = ROOT / "diagnostics"
IOT_APP = FW / "backups/stage_03B1_hw_test/firmware/a2.Ylg7fL/old_app.bin"
NVS_IOT = FW / "backups/stage_03B1_hw_test/firmware/nvs.20261205_164546/nvs_0x9000_0x5000_read1.bin"
ROBOT_203 = FW / "backups/stage_03B1_hw_test/firmware/pre_mpu_fixture.2azJ84/robot_app0.bin"


def build_flash(app0, *, boot=None, otadata=None, nvs=None):
    ref = sf.LAYOUT_REF
    data = bytearray(b"\xff" * 0x150000)
    data[0:0x8000] = boot or (ref / "boot_region.bin").read_bytes()
    data[0x8000:0x9000] = (ref / "partition_table.bin").read_bytes()
    data[0x9000:0xe000] = nvs or NVS_IOT.read_bytes()
    data[0xe000:0x10000] = otadata or (ref / "otadata_live.bin").read_bytes()
    data[0x10000:0x10000 + len(app0)] = app0
    return bytes(data)


class SwitchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        tool = self.tmp / "fake_esptool.py"
        tool.write_text(FAKE_ESPTOOL)
        self.flash = self.tmp / "flash.bin"
        self.log = self.tmp / "esptool.log"
        self.env = mock.patch.dict(os.environ, FAKE_FLASH=str(self.flash), FAKE_LOG=str(self.log))
        self.env.start()
        self.patches = [mock.patch.object(sf, "ESPTOOL", tool),
                        mock.patch.object(sf, "BACKUPS", self.tmp / "backups"),
                        mock.patch.object(sf, "check_port", lambda: Path("/dev/ttyFAKE0"))]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.env.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def commands(self):
        return self.log.read_text().split() if self.log.exists() else []

    def run_switch(self, target, answer, **kw):
        with mock.patch.object(sf, "ask", lambda _p: answer):
            return sf.switch(target, **kw)

    def app0(self):
        return self.flash.read_bytes()[0x10000:0x150000]

    def test_iot_to_robot_backs_up_then_writes_robot(self):
        self.flash.write_bytes(build_flash(IOT_APP.read_bytes()))
        out = self.run_switch("robot", "NAP ROBOT")
        robot = sf.ROBOT_IMAGE.read_bytes()
        self.assertEqual(self.app0()[:len(robot)], robot)
        self.assertEqual(self.flash.read_bytes()[0x9000:0xe000], NVS_IOT.read_bytes())  # NVS untouched
        meta = (out / "metadata.json").read_text()
        self.assertIn('"current": "iot"', meta)
        self.assertIn("PASS_WRITE_VERIFIED", meta)
        self.assertEqual((out / "app0.bin").read_bytes(), IOT_APP.read_bytes())
        self.assertEqual(sf.classify(self.app0()), sf.ROBOT_LABEL)

    def test_round_trip_restores_exact_iot_app_and_nvs(self):
        original = build_flash(IOT_APP.read_bytes())
        self.flash.write_bytes(original)
        self.run_switch("robot", "NAP ROBOT")
        robot_nvs = b"\x00" * 0x5000  # Robot boot may rewrite NVS.
        data = bytearray(self.flash.read_bytes())
        data[0x9000:0xe000] = robot_nvs
        self.flash.write_bytes(bytes(data))
        with mock.patch.object(sf.datetime, "datetime", wraps=sf.datetime.datetime) as clock:
            clock.now.return_value = sf.datetime.datetime(2099, 1, 1)
            self.run_switch("iot", "NAP IOT")
        self.assertEqual(self.flash.read_bytes(), original)

    def test_keep_nvs_leaves_current_nvs(self):
        self.flash.write_bytes(build_flash(IOT_APP.read_bytes()))
        self.run_switch("robot", "NAP ROBOT")
        data = bytearray(self.flash.read_bytes())
        data[0x9000:0xe000] = b"\x11" * 0x5000
        self.flash.write_bytes(bytes(data))
        with mock.patch.object(sf.datetime, "datetime", wraps=sf.datetime.datetime) as clock:
            clock.now.return_value = sf.datetime.datetime(2099, 1, 1)
            self.run_switch("iot", "NAP IOT", keep_nvs=True)
        self.assertEqual(self.flash.read_bytes()[0x9000:0xe000], b"\x11" * 0x5000)
        self.assertEqual(sf.classify(self.app0()), "iot")

    def test_already_robot_does_not_write(self):
        self.flash.write_bytes(build_flash(sf.ROBOT_IMAGE.read_bytes()))
        out = self.run_switch("robot", "NAP ROBOT")
        self.assertNotIn("write_flash", self.commands())
        self.assertIn("ALREADY_TARGET", (out / "metadata.json").read_text())

    def test_wrong_phrase_cancels_without_write(self):
        self.flash.write_bytes(build_flash(IOT_APP.read_bytes()))
        before = self.flash.read_bytes()
        out = self.run_switch("robot", "nap robot")
        self.assertEqual(self.flash.read_bytes(), before)
        self.assertNotIn("write_flash", self.commands())
        self.assertIn("CANCELLED", (out / "metadata.json").read_text())

    def test_old_robot_is_replaced_by_current_robot(self):
        self.flash.write_bytes(build_flash(ROBOT_203.read_bytes()))
        self.run_switch("robot", "NAP ROBOT")
        self.assertEqual(sf.classify(self.app0()), sf.ROBOT_LABEL)

    def test_robot_2_0_4_is_recognised_and_replaced(self):
        old = FW / "results/stage_03B1_hw_test/mpu6500_fix.seFVA2/firmware/robot_drive.ino.bin"
        self.flash.write_bytes(build_flash(old.read_bytes()))
        self.assertEqual(sf.classify(self.app0()), "robot-2.0.4")
        out = self.run_switch("robot", "NAP ROBOT")
        self.assertIn('"current": "robot-2.0.4"', (out / "metadata.json").read_text())
        self.assertIn("write_flash", self.commands())
        self.assertEqual(sf.classify(self.app0()), sf.ROBOT_LABEL)
        self.assertEqual(sf.ROBOT_LABEL, "robot-2.0.9")

    def test_changed_bootloader_blocks_unless_restore_layout(self):
        boot = b"\x00" * 0x8000
        self.flash.write_bytes(build_flash(IOT_APP.read_bytes(), boot=boot))
        with self.assertRaisesRegex(sf.Blocked, "restore-layout"):
            self.run_switch("robot", "NAP ROBOT")
        self.assertNotIn("write_flash", self.commands())
        self.run_switch("robot", "NAP ROBOT", restore_layout=True)
        self.assertEqual(self.flash.read_bytes()[:0x8000], (sf.LAYOUT_REF / "boot_region.bin").read_bytes())
        self.assertEqual(sf.classify(self.app0()), sf.ROBOT_LABEL)

    def test_blank_otadata_is_accepted(self):
        self.flash.write_bytes(build_flash(IOT_APP.read_bytes(), otadata=b"\xff" * 0x2000))
        self.run_switch("robot", "NAP ROBOT")
        self.assertEqual(sf.classify(self.app0()), sf.ROBOT_LABEL)

    def test_unknown_otadata_blocks(self):
        self.flash.write_bytes(build_flash(IOT_APP.read_bytes(), otadata=b"\x01" * 0x2000))
        with self.assertRaises(sf.Blocked):
            self.run_switch("robot", "NAP ROBOT")
        self.assertNotIn("write_flash", self.commands())

    def test_wrong_mac_blocks_before_reading(self):
        self.flash.write_bytes(build_flash(IOT_APP.read_bytes()))
        with mock.patch.dict(os.environ, FAKE_MAC="aa:bb:cc:dd:ee:ff"):
            with self.assertRaisesRegex(sf.Blocked, "MAC"):
                self.run_switch("robot", "NAP ROBOT")
        self.assertNotIn("read_flash", self.commands())

    def test_iot_without_snapshot_blocks_before_device(self):
        self.flash.write_bytes(build_flash(ROBOT_203.read_bytes()))
        with self.assertRaisesRegex(sf.Blocked, "sao lưu IoT"):
            self.run_switch("iot", "NAP IOT")
        self.assertEqual(self.commands(), [])

    def test_robot_hash_mismatch_blocks_before_device(self):
        bad = self.tmp / "bad.bin"
        bad.write_bytes(b"\x00" * sf.ROBOT_BYTES)
        with mock.patch.object(sf, "ROBOT_IMAGE", bad):
            with self.assertRaisesRegex(sf.Blocked, "SHA256"):
                self.run_switch("robot", "NAP ROBOT")
        self.assertEqual(self.commands(), [])

    def test_cli_requires_motor_power_off(self):
        self.assertEqual(sf.main(["robot"]), 1)
        self.assertEqual(self.commands(), [])

    def test_iot_to_merged_robot_iot(self):
        self.flash.write_bytes(build_flash(IOT_APP.read_bytes()))
        out = self.run_switch("robot-iot", "NAP ROBOT-IOT")
        merged = sf.ROBOT_IOT_IMAGE.read_bytes()
        self.assertEqual(self.app0()[:len(merged)], merged)
        self.assertEqual(sf.classify(self.app0()), "robot-iot")
        meta = (out / "metadata.json").read_text()
        self.assertIn('"current": "iot"', meta)
        self.assertIn("PASS_WRITE_VERIFIED", meta)
        self.assertEqual(self.flash.read_bytes()[0x9000:0xe000], NVS_IOT.read_bytes())

    def test_merged_needs_its_own_phrase_and_skips_when_present(self):
        self.flash.write_bytes(build_flash(IOT_APP.read_bytes()))
        self.run_switch("robot-iot", "NAP ROBOT")
        self.assertNotIn("write_flash", self.commands())
        self.flash.write_bytes(build_flash(sf.ROBOT_IOT_IMAGE.read_bytes()))
        out = self.run_switch("robot-iot", "NAP ROBOT-IOT")
        self.assertIn("ALREADY_TARGET", (out / "metadata.json").read_text())
        self.assertNotIn("write_flash", self.commands())

    def test_merged_hash_mismatch_blocks_before_device(self):
        bad = self.tmp / "bad_merged.bin"
        bad.write_bytes(b"\x00" * sf.ROBOT_IOT_BYTES)
        with mock.patch.object(sf, "ROBOT_IOT_IMAGE", bad):
            with self.assertRaisesRegex(sf.Blocked, "SHA256"):
                self.run_switch("robot-iot", "NAP ROBOT-IOT")
        self.assertEqual(self.commands(), [])

    def test_hung_esptool_is_bounded_and_blocks_before_write(self):
        self.flash.write_bytes(build_flash(IOT_APP.read_bytes()))
        os.environ["FAKE_HANG"] = "get_security_info"
        try:
            with mock.patch.object(sf, "DEFAULT_STEP_TIMEOUT", 1):
                started = time.monotonic()
                with self.assertRaisesRegex(sf.Blocked, "không trả lời.*usbipd"):
                    self.run_switch("robot", "NAP ROBOT")
                self.assertLess(time.monotonic() - started, 15)
        finally:
            del os.environ["FAKE_HANG"]
        self.assertNotIn("write_flash", self.commands())
        self.assertEqual(self.flash.read_bytes(), build_flash(IOT_APP.read_bytes()))

    def test_classify_saved_images(self):
        self.assertEqual(sf.classify(IOT_APP.read_bytes()), "iot")
        self.assertEqual(sf.classify(ROBOT_203.read_bytes()), "robot")
        self.assertEqual(sf.classify(sf.ROBOT_IMAGE.read_bytes()), sf.ROBOT_LABEL)
        fixture = FW / "results/stage_03B1_hw_test/mpu_fixture.2uw3RM/firmware/robot_io_check.ino.bin"
        self.assertEqual(sf.classify(fixture.read_bytes()), "robot_io_check")
        self.assertEqual(sf.classify(sf.ROBOT_IOT_IMAGE.read_bytes()), "robot-iot")
        self.assertEqual(sf.classify(b"\xff" * 1000), "unknown")

    def test_port_check_rejects_lidar_and_missing(self):
        tmp = self.tmp / "dev"
        tmp.mkdir()
        with self.assertRaisesRegex(sf.Blocked, "Không thấy"):
            sf_check_port()(tmp / "missing", tmp / "lidar")
        target = Path("/dev/null")
        (tmp / "esp").symlink_to(target)
        (tmp / "lidar").symlink_to(target)
        with self.assertRaisesRegex(sf.Blocked, "LiDAR"):
            sf_check_port()(tmp / "esp", tmp / "lidar")


def sf_check_port():
    # Real implementation, bypassing the setUp patch.
    fresh = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fresh)
    def call(esp, lidar):
        try:
            return fresh.check_port(esp, lidar)
        except fresh.Blocked as error:
            raise sf.Blocked(str(error)) from None
    return call


if __name__ == "__main__":
    unittest.main(verbosity=2)
