import sys

import yaml

p = sys.argv[1]
d = yaml.safe_load(open(p, encoding="utf-8"))
print("YAML_OK revision", d["revision"])
print("evidence_time", d["evidence_time"])
print("preflight", d["preflight_report"])
print("blockers", d["checkpoint"]["blockers"])
print("flash", d["checkpoint"]["flash"], "| movement", d["checkpoint"]["movement"])
print("nvs", d["nvs_backup"]["status"], d["nvs_backup"]["sha256"][:12], d["nvs_backup"]["size_bytes"])
print("approval", d["recovery_review"]["additional_readback_approval"])
print("hardware.live_verification", d["hardware"]["live_verification"])
