import json
import math
import re
import shutil
import tempfile
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlparse

import numpy as np
import yaml
from PIL import Image
from scipy import ndimage

MAX_PIXELS = 2_000_000


class Maps:
    def __init__(self, root, profile):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.profile = profile

    def inside(self, path):
        path = path.resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("Tệp nằm ngoài thư mục bản đồ")
        return path

    def list(self):
        return sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*.yaml")
                      if self.valid(p))

    def valid(self, path):
        try:
            self.metadata(str(path.relative_to(self.root)))
            return True
        except (OSError, ValueError, TypeError, KeyError, yaml.YAMLError):
            return False

    def metadata(self, name):
        path = self.inside(self.root / name)
        meta = yaml.safe_load(path.read_text())
        if not isinstance(meta, dict):
            raise ValueError("YAML bản đồ không hợp lệ")
        resolution = float(meta["resolution"])
        origin = [float(v) for v in meta["origin"]]
        if not math.isfinite(resolution) or resolution <= 0 or len(origin) != 3 or not all(map(math.isfinite, origin)):
            raise ValueError("Resolution hoặc origin không hợp lệ")
        image = self.inside(path.parent / meta["image"])
        if image.suffix.lower() != ".pgm" or not image.is_file():
            raise ValueError("Thiếu ảnh PGM")
        if meta.get("mode", "trinary") != "trinary":
            raise ValueError("Editor hỗ trợ bản đồ trinary")
        return meta, image, resolution, origin

    def load(self, name):
        meta, image, resolution, origin = self.metadata(name)
        with Image.open(image) as source:
            if source.width * source.height > MAX_PIXELS:
                raise ValueError("Bản đồ quá lớn")
            pixels = np.asarray(source.convert("L"), dtype=float)
        occupied = float(meta.get("occupied_thresh", .65))
        free = float(meta.get("free_thresh", .25))
        if not 0 <= free < occupied <= 1:
            raise ValueError("Ngưỡng occupancy không hợp lệ")
        probability = pixels / 255 if int(meta.get("negate", 0)) else (255 - pixels) / 255
        grid = np.where(probability > occupied, 100, np.where(probability < free, 0, -1))
        return grid, resolution, origin

    def edit(self, payload):
        original, resolution, origin = self.load(payload["map"])
        values = np.array(payload["cells"])
        mask = np.array(payload["keepout"])
        if (values.shape != (original.size,) or mask.shape != values.shape
                or not np.isin(values, [-1, 0, 100]).all() or not np.isin(mask, [0, 1]).all()):
            raise ValueError("Dữ liệu ô không hợp lệ")
        return original, values.astype(np.int8).reshape(original.shape), mask.astype(bool).reshape(original.shape), resolution, origin

    def clean(self, grid, resolution):
        # Remove only tiny isolated occupied islands enclosed entirely by known free cells.
        labels, _ = ndimage.label(grid == 100, structure=np.ones((3, 3)))
        counts = np.bincount(labels.ravel())
        result = grid.copy()
        for index, box in enumerate(ndimage.find_objects(labels), 1):
            if box is None or counts[index] * resolution**2 > .003:
                continue
            if any(s.start == 0 or s.stop == n for s, n in zip(box, grid.shape)):
                continue
            padded = tuple(slice(s.start - 1, s.stop + 1) for s in box)
            island = labels[padded] == index
            ring = ndimage.binary_dilation(island, structure=np.ones((3, 3))) & ~island
            if np.all(grid[padded][ring] == 0):
                result[padded][island] = 0
        return result

    def compare(self, original, grid, resolution):
        def width(data):
            free = data == 0
            distance = ndimage.distance_transform_edt(np.pad(free, 1))[1:-1, 1:-1]
            return 2 * distance * resolution

        before, after = width(original), width(grid)
        narrow = (original == 0) & (grid == 0) & (after < .30) & (before - after > .05)
        return {
            "free_change_pct": float(100 * ((grid == 0).sum() - (original == 0).sum()) / max(1, (original == 0).sum())),
            "occupied_change_pct": float(100 * ((grid == 100).sum() - (original == 100).sum()) / max(1, (original == 100).sum())),
            "narrowed_cells": int(narrow.sum()),
        }

    def preview(self, grid, resolution):
        obstacle = grid == 100
        cost = np.zeros(grid.shape, dtype=np.uint8)
        if obstacle.any():
            distance = ndimage.distance_transform_edt(~obstacle) * resolution
            radius = self.profile["inflation_radius"]
            inscribed = self.profile["inscribed_radius"]
            inside = distance <= radius
            cost[inside] = np.clip(252 * np.exp(-self.profile["cost_scaling_factor"] *
                                                np.maximum(0, distance[inside] - inscribed)), 1, 252)
            cost[distance <= inscribed] = 253
        cost[grid == -1] = 255
        cost[obstacle] = 254
        return cost

    def save(self, source, original, grid, mask, resolution, origin):
        merged = np.where(mask, 100, grid)
        report = self.compare(original, merged, resolution)
        name = re.sub(r"[^\w-]", "_", Path(source).stem)[:60] or "map"
        target = self.root / f"{name}_pre_nav_{datetime.now():%Y%m%d_%H%M%S_%f}"
        temp = Path(tempfile.mkdtemp(prefix=".map-", dir=self.root))
        meta = dict(image="map.pgm", mode="trinary", resolution=resolution, origin=origin,
                    negate=0, occupied_thresh=.65, free_thresh=.25)
        shapes = {"keepout_pixel_indices": np.flatnonzero(mask).tolist(),
                  "width": grid.shape[1], "height": grid.shape[0]}
        try:
            image = np.where(merged == 100, 0, np.where(merged == 0, 254, 127)).astype(np.uint8)
            Image.fromarray(image).save(temp / "map.pgm")
            for filename, content in {
                "map.yaml": meta, "virtual_layer_forms.yaml": {"policy": "baked_into_map"},
                "nav2_cost_profiles.yaml": self.profile,
            }.items():
                (temp / filename).write_text(yaml.safe_dump(content, sort_keys=False))
            for filename, content in {
                "virtual_shapes.json": shapes,
                "project.sasmap.json": {"source": source, "width": grid.shape[1], "height": grid.shape[0],
                                        "cells": grid.ravel().tolist(), "keepout": mask.astype(int).ravel().tolist()},
                "map_manifest.json": {"source": source, "map": "map.yaml", "image": "map.pgm"},
                "validation_report.json": report,
            }.items():
                (temp / filename).write_text(json.dumps(content))
            temp.rename(target)
        finally:
            if temp.exists():
                shutil.rmtree(temp)
        return target / "map.yaml"


def make_server(maps, assets, saved):
    class Handler(BaseHTTPRequestHandler):
        def send(self, body, content_type, code=200):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def data(self, value, code=200):
            self.send(json.dumps(value).encode(), "application/json", code)

        def do_GET(self):
            if self.headers.get("Host") != "127.0.0.1:8765":
                self.data({"error": "Host không hợp lệ"}, 403)
                return
            url = urlparse(self.path)
            try:
                if url.path == "/api/maps":
                    self.data(maps.list())
                elif url.path == "/api/map-file":
                    name = parse_qs(url.query)["map"][0]
                    grid, resolution, origin = maps.load(name)
                    project = maps.inside((maps.root / name).parent / "project.sasmap.json")
                    keepout = [0] * grid.size
                    if project.is_file():
                        saved_project = json.loads(project.read_text())
                        if (saved_project["width"], saved_project["height"]) == (grid.shape[1], grid.shape[0]):
                            grid = np.array(saved_project["cells"]).reshape(grid.shape)
                            keepout = saved_project["keepout"]
                    self.data(dict(width=grid.shape[1], height=grid.shape[0], resolution=resolution,
                                   origin=origin, cells=grid.ravel().tolist(), keepout=keepout))
                elif url.path in ("/", "/editor.js"):
                    name = "index.html" if url.path == "/" else "editor.js"
                    mime = "text/html" if url.path == "/" else "text/javascript"
                    self.send((assets / name).read_bytes(), mime + "; charset=utf-8")
                else:
                    self.data({"error": "Không tìm thấy"}, 404)
            except (OSError, KeyError, ValueError, TypeError, yaml.YAMLError) as error:
                self.data({"error": str(error)}, 400)

        def do_POST(self):
            if (self.headers.get("Host") != "127.0.0.1:8765" or
                    self.headers.get("Origin") != "http://127.0.0.1:8765" or
                    self.headers.get_content_type() != "application/json"):
                self.data({"error": "Chỉ cho phép yêu cầu cùng nguồn"}, 403)
                return
            try:
                size = int(self.headers["Content-Length"])
                if not 0 < size <= 18_000_000:
                    raise ValueError("Yêu cầu quá lớn")
                body = json.loads(self.rfile.read(size))
                original, grid, mask, resolution, origin = maps.edit(body)
                if self.path == "/api/clean":
                    clean = maps.clean(grid, resolution)
                    report = maps.compare(grid, clean, resolution)
                    if abs(report["free_change_pct"]) > 8 or report["narrowed_cells"]:
                        raise ValueError("Dọn map vượt giới hạn thay đổi")
                    self.data({"cells": clean.ravel().tolist(), "report": report})
                elif self.path == "/api/validate":
                    merged = np.where(mask, 100, grid)
                    self.data({"cost": maps.preview(merged, resolution).ravel().tolist(),
                               "report": maps.compare(original, merged, resolution)})
                elif self.path == "/api/save-all":
                    target = maps.save(body["map"], original, grid, mask, resolution, origin)
                    if body.get("select") is True:
                        saved(str(target))
                    self.data({"map": str(target)})
                else:
                    self.data({"error": "Không tìm thấy"}, 404)
            except (OSError, KeyError, ValueError, TypeError, yaml.YAMLError) as error:
                self.data({"error": str(error)}, 400)

    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    return server
