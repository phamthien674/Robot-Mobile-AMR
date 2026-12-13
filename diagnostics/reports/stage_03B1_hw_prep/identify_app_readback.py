"""Match a local app partition dump against verified Robot image artifacts."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ARTIFACT_DIRS = {
    "doan-drive-2.0": "diagnostics/results/stage_03/firmware",
    "doan-drive-2.0.1": "diagnostics/results/stage_03/03b1_fix/firmware",
    "doan-drive-2.0.2": "diagnostics/results/stage_03B1_verify/run.YFwjYR/firmware",
    "doan-drive-2.0.3": "diagnostics/results/stage_03B1_hw_test/main_imu_2_0_3/firmware",
    "doan-drive-2.0.4": "diagnostics/results/stage_03B1_hw_test/mpu6500_fix.seFVA2/firmware",
}
APP_IMAGE = "robot_drive.ino.bin"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def verified_images():
    for version, directory in ARTIFACT_DIRS.items():
        directory = ROOT / directory
        digests = {name: digest for digest, name in
                   (line.split(maxsplit=1) for line in (directory / "SHA256SUMS").read_text().splitlines())}
        image = (directory / APP_IMAGE).read_bytes()
        digest = sha256(image)
        if digest != digests.get(APP_IMAGE):
            raise ValueError(f"Artifact checksum mismatch: {version}")
        yield version, image, digest


def identify(dump, slot_size):
    if not 0 < slot_size <= 16 * 1024 * 1024 or dump.stat().st_size != slot_size:
        raise ValueError("Readback must be one complete app slot of the declared size")
    raw = dump.read_bytes()
    result = {"status": "UNKNOWN_IMAGE", "slot_bytes": len(raw), "slot_sha256": sha256(raw)}
    for version, image, digest in verified_images():
        if raw.startswith(image):
            result.update(status="KNOWN_IMAGE_PREFIX", firmware=version,
                          app_bytes=len(image), app_sha256=digest,
                          slot_tail_bytes=len(raw) - len(image))
            break
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dump", type=Path)
    parser.add_argument("--slot-size", required=True, type=lambda value: int(value, 0))
    args = parser.parse_args()
    try:
        result = identify(args.dump, args.slot_size)
    except (OSError, ValueError) as error:
        parser.exit(2, f"BLOCKED: {error}\n")
    print(json.dumps(result, indent=2))
    parser.exit(0 if result["status"] == "KNOWN_IMAGE_PREFIX" else 1)
