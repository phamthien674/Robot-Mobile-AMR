#!/usr/bin/env bash
# Mở giao diện ĐIỀU KHIỂN (động cơ được phép ARM với firmware đã duyệt).
# python3 app.py vẫn là chế độ chỉ giám sát.
exec python3 "$(dirname "$(readlink -f "$0")")/app.py" --control
