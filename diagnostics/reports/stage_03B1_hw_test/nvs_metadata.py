"""Thống kê NVS readback — KHÔNG in nội dung/credential. Chỉ metadata."""

import hashlib
import sys
from pathlib import Path

path = Path(sys.argv[1])
data = path.read_bytes()
page = 4096
pages = [data[i:i + page] for i in range(0, len(data), page)]
print(f"file={path.name}")
print(f"bytes={len(data)}")
print(f"sha256={hashlib.sha256(data).hexdigest()}")
print(f"erased_bytes={data.count(0xff)}")
print(f"nonzero_ratio={(1 - data.count(0xff) / len(data)):.4f}")
print(f"pages={len(pages)} pages_non_erased={sum(1 for p in pages if p.count(0xff) != len(p))}"
      f" pages_fully_erased={sum(1 for p in pages if p.count(0xff) == len(p))}")
print("note=metadata only; no NVS content, keys or credentials printed")
