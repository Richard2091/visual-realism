"""复开 Blender 文件，读取当前视图层求值后的网格，不回存工程。详见 references/tools.md。"""
import argparse
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np


def arguments():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path, help="新的 JSON 文件，拒绝覆盖")
    p.add_argument("--collection", help="只查指定集合及其子集合内的网格")
    p.add_argument("--frame", type=int, help="需要检查的帧，默认使用工程当前帧")
    p.add_argument("--solid", action="append", default=[], help="要求封闭的网格名，可重复")
    p.add_argument("--root", help="指定应为所有目标网格祖先的对象名")
    p.add_argument("--contact", action="append", default=[], help="应接触水平面的网格名，可重复")
    p.add_argument("--plane-z-mm", type=float, help="接触平面的世界 Z 高度，单位 mm")
    p.add_argument("--size-mm", type=float, nargs=3, metavar=("X", "Y", "Z"), help="期望的世界轴对齐包围尺寸")
    p.add_argument("--tolerance-mm", type=float, default=.05, help="接触与尺寸比较的数值容差，单位 mm")
    p.add_argument("--strict", action="store_true", help="报告有疑点时，写完 JSON 后返回失败")
    a = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if bool(a.contact) != (a.plane_z_mm is not None):
        p.error("--contact 与 --plane-z-mm 需要一起指定")
    if a.plane_z_mm is not None and not math.isfinite(a.plane_z_mm):
        p.error("平面高度必须是有限数值")
    if not math.isfinite(a.tolerance_mm) or a.tolerance_mm < 0:
        p.error("数值容差必须非负且有限")
    if a.size_mm and any(n < 0 or not math.isfinite(n) for n in a.size_mm):
        p.error("目标尺寸必须非负且有限")
    return a


def under(obj, root):
    while obj is not None:
        if obj == root:
            return True
        obj = obj.parent
    return False


def inspect_mesh(obj, scale):
    data = obj.data
    co = np.empty(3*len(data.vertices), dtype=np.float32)
    data.vertices.foreach_get("co", co)
    world = np.array(obj.matrix_world, dtype=np.float64)
    points = (co.reshape(-1,3) @ world[:3,:3].T + world[:3,3]) * scale
    if not points.size or not np.isfinite(points).all():
        return None
    low, high = points.min(axis=0), points.max(axis=0)
    bm = bmesh.new()
    try:
        bm.from_mesh(data)
        bm.transform(obj.matrix_world)
        bm.normal_update()
        boundary = sum(e.is_boundary for e in bm.edges)
        irregular = sum(not e.is_manifold and not e.is_boundary for e in bm.edges)
        inconsistent = sum(e.is_manifold and not e.is_contiguous for e in bm.edges)
        loose = sum(not v.link_faces for v in bm.verts)
        bad_faces = sum(f.calc_area() <= 0 for f in bm.faces)
        closed = bool(bm.faces) and all(v.is_manifold for v in bm.verts) and not (
            boundary or irregular or inconsistent or loose or bad_faces)
        volume = float(bm.calc_volume(signed=True)) * scale**3 if closed else None
    finally:
        bm.free()
    stats = dict(vertices=len(data.vertices), faces=len(data.polygons),
                 bounds_mm=[low.round(6).tolist(), high.round(6).tolist()],
                 boundary_edges=boundary, irregular_edges=irregular, winding_conflicts=inconsistent,
                 loose_vertices=loose, zero_area_faces=bad_faces, closed_candidate=closed,
                 signed_volume_mm3=round(volume,8) if volume is not None else None)
    return stats, low, high, points[:,2]


def main():
    a = arguments()
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("请用独立的后台进程打开已保存的 .blend，再执行检查")
    out = a.out.resolve()
    if out.suffix.lower() != ".json" or out.exists():
        raise ValueError("请提供尚不存在的 .json 报告文件")
    scene, layer = bpy.context.scene, bpy.context.view_layer
    if a.frame is not None:
        scene.frame_set(a.frame)
    layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    scale = 1000 * scene.unit_settings.scale_length
    if a.collection:
        collections = [c for c in scene.collection.children_recursive if c.name == a.collection]
        if len(collections) != 1:
            raise ValueError("当前场景内找不到唯一的目标集合")
        targets = list(collections[0].all_objects)
    else:
        targets = list(scene.objects)
    root = scene.objects.get(a.root) if a.root else None
    if a.root and root is None:
        raise ValueError("当前场景没有指定的父级对象")
    meshes, skipped, issues, lows, highs = {}, [], [], [], []
    for ob in sorted(targets, key=lambda o: o.name):
        if ob.type != 'MESH' or ob.hide_render or ob.name not in layer.objects:
            skipped.append(ob.name)
            continue
        if ob.instance_type != 'NONE' or any(m.type == 'NODES' for m in ob.modifiers):
            issues.append([ob.name, "可能含未展开实例，需单独复核"])
        evaluated = inspect_mesh(ob.evaluated_get(deps), scale)
        if evaluated is None:
            issues.append([ob.name, "网格为空或坐标无效"])
            continue
        info, lo, hi, z = evaluated
        meshes[ob.name] = info
        lows.append(lo)
        highs.append(hi)
        if any(info[k] for k in ("irregular_edges","winding_conflicts","loose_vertices","zero_area_faces")):
            issues.append([ob.name, "检查非流形边、绕序、孤立点或零面积面"])
        if ob.name in a.solid and not (info["closed_candidate"] and info["signed_volume_mm3"] > 0):
            issues.append([ob.name, "未满足封闭且总有向体积为正的条件，请复核拓扑和镜像缩放"])
        if ob.name in a.contact:
            gap = float(lo[2] - a.plane_z_mm)
            info.update(gap_mm=round(gap,6), near_plane_vertices=int(np.count_nonzero(
                        np.abs(z-a.plane_z_mm) <= a.tolerance_mm)))
            if abs(gap) > a.tolerance_mm:
                issues.append([ob.name, "最低顶点与指定平面有间隙或穿透"])
        if root and not under(ob,root):
            issues.append([ob.name, "未挂在指定父级下"])
        if ob.matrix_world.to_3x3().determinant() == 0:
            issues.append([ob.name, "世界变换退化"])
    for name in sorted(set(a.solid + a.contact) - meshes.keys()):
        issues.append([name, "指定的网格不在有效检查范围"])
    size = None
    if lows:
        size = np.max(highs, axis=0) - np.min(lows, axis=0)
        if a.size_mm and np.any(np.abs(size - np.array(a.size_mm)) > a.tolerance_mm):
            issues.append(["scene", "世界轴对齐包围尺寸超出给定容差"])
    else:
        issues.append(["scene", "没有可检查的目标网格"])
    images = []
    for image in bpy.data.images:
        if not image.users or image.packed_file or image.source not in {"FILE","SEQUENCE","MOVIE","TILED"}:
            continue
        single = image.source == "FILE"
        exists = Path(bpy.path.abspath(image.filepath,library=image.library)).is_file() if single else None
        images.append(dict(name=image.name, source=image.source, present=exists))
        if exists is False:
            issues.append([image.name, "工程内引用的外部图片不存在"])
    checks = {k:v for k,v in vars(a).items() if k not in {"out", "strict"}}
    report = dict(file=Path(bpy.data.filepath).name, blender=bpy.app.version_string,
                  scene=scene.name, frame=scene.frame_current, mm_per_unit=scale,
                  checks=checks, meshes=meshes, skipped=skipped,
                  dimensions_mm=None if size is None else size.round(5).tolist(),
                  external_images_in_file=images, issues=issues)
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("x",encoding="utf-8") as fp:
        json.dump(report,fp,ensure_ascii=False,indent=2,allow_nan=False)
    print("MESH CHECK", len(meshes), "meshes", report["dimensions_mm"], "mm", len(issues), "issues")
    if issues and a.strict:
        raise RuntimeError("检查发现疑点，请查看 JSON 报告")


if __name__ == "__main__":
    main()
