#!/usr/bin/env python3
"""Convert the RobotUDRF SolidWorks assembly with cadquery-ocp."""
import argparse
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label, TDF_LabelSequence
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ShapeTool
import yaml


def components(path):
    document = TDocStd_Document(TCollection_ExtendedString("XmlXCAF"))
    tool = XCAFDoc_DocumentTool.ShapeTool_s(document.Main())
    reader = STEPCAFControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone or not reader.Transfer(document):
        raise ValueError(f"Không đọc được STEP: {path}")

    def visit(label, location, names):
        definition = TDF_Label()
        if XCAFDoc_ShapeTool.GetReferredShape_s(label, definition):
            location = location.Multiplied(XCAFDoc_ShapeTool.GetLocation_s(label))
            label = definition
        name = TDataStd_Name()
        if label.FindAttribute(TDataStd_Name.GetID_s(), name):
            names = (*names, name.Get().ToExtString().casefold())
        children = TDF_LabelSequence()
        XCAFDoc_ShapeTool.GetComponents_s(label, children)
        if children.Length():
            for index in range(1, children.Length() + 1):
                yield from visit(children.Value(index), location, names)
        else:
            shape = XCAFDoc_ShapeTool.GetShape_s(label)
            if not shape.IsNull():
                yield names, shape.Moved(location)

    roots = TDF_LabelSequence()
    tool.GetFreeShapes(roots)
    if roots.Length() != 1:
        raise ValueError("Cần một cụm lắp RobotUDRF")
    yield from visit(roots.Value(1), TopLoc_Location(), ())


def triangles(shape):
    BRepMesh_IncrementalMesh(shape, 0.2, False, 0.35, False)
    faces = TopExp_Explorer(shape, TopAbs_FACE)
    while faces.More():
        face = TopoDS.Face_s(faces.Current())
        location = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face, location)
        if mesh is None:
            raise ValueError("Một mặt CAD không tạo được mesh")
        transform = location.Transformation()
        for index in range(1, mesh.NbTriangles() + 1):
            a, b, c = mesh.Triangle(index).Get()
            if face.Orientation() == TopAbs_REVERSED:
                b, c = c, b
            yield tuple(mesh.Node(i).Transformed(transform).Coord() for i in (a, b, c))
        faces.Next()


def bounds(mesh):
    low = [float("inf")] * 3
    high = [float("-inf")] * 3
    for triangle in mesh:
        for point in triangle:
            for i, value in enumerate(point):
                low[i] = min(low[i], value)
                high[i] = max(high[i], value)
    if not mesh:
        raise ValueError("Mesh rỗng")
    return low, high


def center(mesh):
    low, high = bounds(mesh)
    return tuple((a + b) / 2 for a, b in zip(low, high))


def relative(point, origin):
    dx, dy, dz = (a - b for a, b in zip(point, origin))
    # RobotUDRF assembly axes: -CAD Z forward, -CAD X left, +CAD Y up.
    return -dz / 1000, -dx / 1000, dy / 1000


def xyz(values):
    return " ".join(f"{value:.9g}" for value in values)


def write_mesh(path, mesh, origin):
    with path.open("wb") as stream:
        stream.write(struct.pack("<80sI", b"RobotUDRF", len(mesh)))
        for triangle in mesh:
            vertices = [v for point in triangle for v in relative(point, origin)]
            stream.write(struct.pack("<12fH", 0, 0, 0, *vertices, 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", type=Path)
    parser.add_argument("--laser-center-mm", nargs=3, type=float, metavar=("X", "Y", "Z"),
                        help="Tâm quét đã đo trong hệ tọa độ CAD")
    parser.add_argument("--imu-center-mm", nargs=3, type=float, metavar=("X", "Y", "Z"),
                        help="Tâm chip đã đo trong hệ tọa độ CAD")
    args = parser.parse_args()
    package = Path(__file__).resolve().parents[1] / "src" / "robot_bringup"
    calibration_path = package / "config" / "robot.yaml"
    parts = {name: [] for name in ("body", "caster", "caster_mount", "caster_fork", "lidar", "lidar_mount", "imu")}
    wheel_parts = []
    for names, shape in components(args.step):
        mesh = list(triangles(shape))
        if any(name.startswith("65mm rubber wheel") for name in names):
            wheel_parts.append((names[-1], mesh))
        elif "wheel_40mm_pe.stp" in names:
            parts["caster"].extend(mesh)
        elif "castor_wheel_40mm_swivel.stp" in names:
            if names[-1] == "base.stp":
                parts["caster_mount"].extend(mesh)
                parts["body"].extend(mesh)
            else:
                parts["caster_fork"].extend(mesh)
        elif "rp-lidar-a1.iam" in names:
            parts["lidar"].extend(mesh)
        elif "lidar" in names:
            # The STEP product named Lidar is the mounting plate.
            parts["lidar_mount"].extend(mesh)
            parts["body"].extend(mesh)
        elif "mpu6050" in names:
            parts["imu"].extend(mesh)
        else:
            parts["body"].extend(mesh)

    tires = sorted((center(mesh) for name, mesh in wheel_parts if name.startswith("轮胎")),
                   key=lambda point: point[0])
    if len(tires) != 2:
        raise ValueError("Cần đúng hai lốp 65 mm")
    lc, rc = tires
    right, left = [], []
    for _, mesh in wheel_parts:
        x = center(mesh)[0]
        (right if abs(x - rc[0]) < abs(x - lc[0]) else left).extend(mesh)
    track = (rc[0] - lc[0]) / 1000
    tire_bounds = [bounds(mesh) for name, mesh in wheel_parts if name.startswith("轮胎")]
    for low, high in tire_bounds:
        width, height, depth = (b - a for a, b in zip(low, high))
        print(f"Kích thước lốp CAD: {width:.2f} × {height:.2f} × {depth:.2f} mm")
        if not (0 < width < height and 55 < height < 80 and abs(height - depth) < 2):
            raise ValueError("Mặt phẳng hoặc tỷ lệ bánh CAD khác dự kiến")
    if not (0.1 < track < 0.4 and abs(lc[1] - rc[1]) < 1 and abs(lc[2] - rc[2]) < 1):
        raise ValueError(f"Hai tâm bánh CAD không cùng trục ngang: {lc}, {rc}")
    floor = min(low[1] for low, _ in tire_bounds)
    origin = ((lc[0] + rc[0]) / 2, floor, (lc[2] + rc[2]) / 2)
    caster = center(parts["caster"])
    if caster[2] >= origin[2]:
        raise ValueError("Bánh tự do phải nằm phía trước trục bánh chủ động")
    pivot = center(parts["caster_mount"])
    laser = args.laser_center_mm or center(parts["lidar_mount"])
    imu = args.imu_center_mm or center(parts["imu"])
    model = ET.Element("robot", name="robot_udrf")

    for name, rgba in (("robot_gray", "0.55 0.55 0.55 1"),
                       ("matte_black", "0.04 0.04 0.04 1")):
        ET.SubElement(ET.SubElement(model, "material", name=name), "color", rgba=rgba)

    def add_link(name, mesh, at=origin, joint_type="fixed", material="robot_gray",
                 parent="base_link", parent_at=origin, axis="0 1 0"):
        link = ET.SubElement(model, "link", name=name)
        visual = ET.SubElement(link, "visual")
        geometry = ET.SubElement(visual, "geometry")
        ET.SubElement(geometry, "mesh", filename=f"{name}.stl")
        ET.SubElement(visual, "material", name=material)
        write_mesh(stage / f"{name}.stl", mesh, at)
        if name != "base_link":
            joint = ET.SubElement(model, "joint", name=name.removesuffix("_link") + "_joint", type=joint_type)
            ET.SubElement(joint, "parent", link=parent)
            ET.SubElement(joint, "child", link=name)
            ET.SubElement(joint, "origin", xyz=xyz(relative(at, parent_at)))
            if joint_type == "continuous":
                ET.SubElement(joint, "axis", xyz=axis)

    with TemporaryDirectory(dir=package / "urdf") as tmp:
        stage = Path(tmp)
        add_link("base_link", parts["body"])
        add_link("left_wheel_link", left, lc, "continuous", material="matte_black")
        add_link("right_wheel_link", right, rc, "continuous", material="matte_black")
        add_link("caster_swivel_link", parts["caster_fork"], pivot, "continuous", axis="0 0 1")
        add_link("caster_link", parts["caster"], caster, "continuous", material="matte_black",
                 parent="caster_swivel_link", parent_at=pivot)
        add_link("laser_frame", parts["lidar"], laser, material="matte_black")
        add_link("imu_link", parts["imu"], imu, material="matte_black")
        ET.indent(model)
        ET.ElementTree(model).write(stage / "robot_udrf.urdf", encoding="utf-8", xml_declaration=True)
        output = package / "urdf" / "robot_udrf"
        output.mkdir(exist_ok=True)
        for file in stage.iterdir():
            file.replace(output / file.name)

    calibration = yaml.safe_load(calibration_path.read_text())
    print(f"Khoảng cách tâm bánh CAD: {track:.6f} m (hiện tại: {calibration['wheels']['track']} m)")
    print(f"laser_frame (m): {xyz(relative(laser, origin))}")
    print(f"imu_link (m): {xyz(relative(imu, origin))}")
    if not args.laser_center_mm:
        print("laser_frame dùng tâm tấm đế LiDAR CAD. Cần đối chiếu với tâm quét X2 thực tế.")
    if not args.imu_center_mm:
        print("imu_link dùng tâm module CAD. Có thể nhập tọa độ tâm chip bằng --imu-center-mm.")
    print(f"URDF: {output / 'robot_udrf.urdf'}")


if __name__ == "__main__":
    main()
