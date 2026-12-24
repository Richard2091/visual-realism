"""为静态 GLB 或项目自定义几何新建独立预览工程。运行方式见 references/tools.md。"""
import argparse
from functools import lru_cache
import itertools
import json
import math
from pathlib import Path
import runpy
import sys
import time

import bpy
import numpy as np
from mathutils import Vector


def arguments(has_builder):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True, help="新目录，拒绝覆盖")
    p.add_argument("--asset", type=Path, required=not has_builder, help="要预览的静态 GLB 文件")
    p.add_argument("--angle", type=float, default=23, help="从 -Y 朝 +X 的水平角，度")
    p.add_argument("--elevation", type=float, default=14, help="仰角，度")
    p.add_argument("--quality", choices=["draft", "standard", "final"], default="draft")
    p.add_argument("--check", action="store_true", help="另出同机位白模和背面复核图")
    p.add_argument("--model-only", action="store_true", help="只保存工程及清单")
    args = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if has_builder and args.asset:
        p.error("自定义构造函数与 --asset 二选一")
    if args.asset and (args.asset.suffix.lower() != ".glb" or not args.asset.is_file()):
        p.error("请提供存在的静态二进制 glTF (.glb) 文件")
    if not math.isfinite(args.angle) or not 1 <= args.elevation <= 85:
        p.error("水平角须为有限数，仰角须在 1 至 85 度之间")
    if args.check and args.model_only:
        p.error("--check 需要渲染，请移除 --model-only")
    return args


def bounds(objects):
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    pts = []
    for obj in objects:
        if obj.type not in {'MESH', 'CURVE', 'SURFACE', 'FONT'} or obj.hide_render:
            continue
        ob = obj.evaluated_get(deps)
        pts.extend(ob.matrix_world @ Vector(v) for v in ob.bound_box)
    if not pts or not all(math.isfinite(v) for p in pts for v in p):
        raise ValueError("未找到有界的可渲染几何")
    lo, hi = [Vector([op(p[i] for p in pts) for i in range(3)]) for op in (min, max)]
    # 旋转后的局部包围盒会把圆形底脚的最低点估得太低。
    # 只对可能触地的网格求真正的最低点，保留保守的横向构图范围。
    lowest = math.inf
    for obj in objects:
        if obj.hide_render or obj.type not in {'MESH', 'CURVE', 'SURFACE', 'FONT'}:
            continue
        ob = obj.evaluated_get(deps)
        if min((ob.matrix_world @ Vector(v)).z for v in ob.bound_box) >= lowest:
            continue
        temp = ob.type != 'MESH'
        data = ob.to_mesh() if temp else ob.data
        try:
            if data and len(data.vertices):
                xyz = np.empty(len(data.vertices)*3,dtype=np.float32)
                data.vertices.foreach_get('co',xyz)
                row = np.array(ob.matrix_world[2],dtype=np.float64)
                lowest = min(lowest, float((xyz.reshape(-1,3) @ row[:3]).min()+row[3]))
        finally:
            if temp:
                ob.to_mesh_clear()
    if not math.isfinite(lowest):
        raise ValueError("找不到有效顶点，请检查资产")
    lo.z = lowest
    if max(hi-lo) < 1e-6:
        raise ValueError("资产尺寸过小，请检查导出单位")
    return lo, hi


def look_at(ob, center):
    ob.rotation_euler = (center - ob.location).to_track_quat('-Z', 'Y').to_euler()


def fit(camera, lo, hi, angle, elevation, aspect=1.5):
    center = (lo + hi) / 2
    span = max(hi-lo)
    a, b = math.radians(angle), math.radians(elevation)
    direction = Vector((math.sin(a)*math.cos(b), -math.cos(a)*math.cos(b), math.sin(b)))
    camera.location = center + direction * span
    look_at(camera, center)
    rot = camera.rotation_euler.to_matrix().transposed()
    corners = [rot @ (Vector(v)-center) for v in itertools.product(*zip(lo, hi))]
    halfwidth = camera.data.sensor_width / (2 * camera.data.lens)
    distance = max(v.z + max(abs(v.x), aspect*abs(v.y)) / (.83*halfwidth) for v in corners)
    camera.location = center + direction * distance
    # 让透视后的外接框居中，下方略留空间。
    ndc = [(v.x/(distance-v.z)/halfwidth, v.y/(distance-v.z)*aspect/halfwidth) for v in corners]
    camera.data.shift_x = (min(x for x,y in ndc) + max(x for x,y in ndc))/4
    camera.data.shift_y = ((min(y for x,y in ndc) + max(y for x,y in ndc))/4 - .008)/aspect
    camera.data.clip_start = max(span*.002, 1e-6)
    camera.data.clip_end = max(span*200, 1.0)


def stage(scene, lo, hi, angle, elevation):
    center, s = (lo+hi)/2, max(hi-lo)
    rig = bpy.data.collections.new("90  /  Studio")
    scene.collection.children.link(rig)
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Preview  /  72 mm"))
    cam.data.lens, cam.data.sensor_fit = 72, 'HORIZONTAL'
    rig.objects.link(cam)
    scene.camera = cam
    def reach():
        v = cam.location - center
        return math.hypot(v.x,v.y)/s
    fit(cam, lo, hi, angle+145, 7)
    reverse_reach = reach()
    fit(cam, lo, hi, angle, elevation)
    radius = max(4.4, reverse_reach+.8, reach()+.8)

    # 360 度无缝弧幕，避免低机位拍到地平线。法线指向棚内。
    floor = bpy.data.meshes.new("Studio surface")
    profile = [(radius-2 + 2*math.sin(i*math.pi/48), 2*(1-math.cos(i*math.pi/48))) for i in range(25)]
    profile.append((radius,10))
    n = 144
    angles = [math.tau*i/n for i in range(n)]
    verts = [(s*r*math.cos(a),s*r*math.sin(a),s*z) for r,z in profile for a in angles]
    faces = [tuple(range(n))]
    for row in range(len(profile)-1):
        for j in range(n):
            k, l = row*n+j, row*n+(j+1)%n
            faces.append((k,k+n,l+n,l))
    floor.from_pydata(verts, [], faces)
    floor.update()
    for face in floor.polygons:
        face.use_smooth = True
    ground = bpy.data.objects.new("Ground", floor)
    rig.objects.link(ground)
    ground.location = (center.x, center.y, lo.z)
    paper = bpy.data.materials.new("Studio  /  Limestone")
    paper.use_nodes = True
    bs = next(n for n in paper.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value = (.32, .302, .27, 1)
    bs.inputs['Roughness'].default_value = .77
    ground.data.materials.append(paper)

    def light(name, pos, width, height, energy, color):
        data = bpy.data.lights.new(name, 'AREA')
        data.shape, data.size, data.size_y = 'RECTANGLE', s*width, s*height
        data.energy, data.color = energy * s*s, color
        obj = bpy.data.objects.new(name, data)
        rig.objects.link(obj)
        obj.location = center + Vector(pos) * s
        look_at(obj, center)
        return obj
    light("Key", (-1.4,-1.45,1.78), 1.22, 1.57, 168, (1,.91,.79))
    light("Fill", (1.55,-1.16,.78), .75, 1.65, 32, (.78,.90,1))
    light("Rim", (.15,1.65,1.6), 1.85, .48, 95, (1,.89,.76))
    world = scene.world = bpy.data.worlds.new("Studio world")
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.34,.39,.46,1)
    bg.inputs[1].default_value = .35
    return cam


def set_quality(scene, quality):
    width, samples = {'draft': (720, 8), 'standard': (1200, 24), 'final': (1800, 64)}[quality]
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.max_bounces = 6
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .018
    scene.render.resolution_x, scene.render.resolution_y = width, width * 2 // 3
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = -.55


def main(builder=None):
    start = time.perf_counter()
    args = arguments(builder is not None)
    if not bpy.app.background or bpy.data.filepath:
        raise SystemExit("请在独立的 Blender 后台空启动进程运行，不要载入已有 .blend")
    if bpy.app.version < (4, 5, 0):
        raise RuntimeError("示例工具需要 Blender 4.5 或更高版本，详见兼容性说明")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    # PNG 的 File 元数据默认会写入工程绝对路径。关闭它并清理启动文件浏览器路径。
    scene.render.use_stamp_filename = scene.render.use_stamp_hostname = False
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                if space.type == 'FILE_BROWSER' and space.params:
                    space.params.directory = b"//"
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.length_unit = 'MILLIMETERS'
    if builder is not None:
        builder()
        src = getattr(builder, "__name__", "custom")
    else:
        result = bpy.ops.import_scene.gltf(filepath=str(args.asset.resolve()),
                                            import_shading='NORMALS')
        if 'FINISHED' not in result:
            raise RuntimeError("GLB 导入未完成")
        for ob in list(scene.objects):
            if ob.type in {'LIGHT','CAMERA'}:
                bpy.data.objects.remove(ob, do_unlink=True)
        if any(ob.animation_data or ob.type == 'ARMATURE' or
               getattr(getattr(ob.data, "shape_keys", None), "animation_data", None)
               for ob in scene.objects):
            raise ValueError("该预览工具仅支持无骨骼、无动画的静态几何。请先在副本中导出静态帧")
        bpy.ops.file.pack_all()
        src = args.asset.name
    objects = list(scene.objects)
    lo, hi = bounds(objects)
    set_quality(scene, args.quality)
    cam = stage(scene, lo, hi, args.angle, args.elevation)
    bpy.context.view_layer.update()
    for area in bpy.context.screen.areas if bpy.context.screen else []:
        if area.type == 'VIEW_3D':
            view = area.spaces.active
            view.clip_start = cam.data.clip_start
            view.clip_end = cam.data.clip_end
            view.region_3d.view_distance = max(hi-lo)*2.7
            view.region_3d.view_location = (lo+hi)/2
            view.region_3d.view_perspective = 'CAMERA'
            view.shading.color_type = 'MATERIAL'
            view.overlay.show_overlays = False
    for ob in scene.objects:
        ob.select_set(False)
    scene.render.filepath = "//beauty.png"
    bpy.context.preferences.filepaths.save_version = 0
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(out/'model.blend'), compress=True):
        raise RuntimeError("保存失败")
    report = dict(blender=bpy.app.version_string, source=src, asset_objects=len(objects),
                  bounds_mm=[[round(v*1000,3) for v in xyz] for xyz in (lo,hi)],
                  dimensions_mm=[round(v*1000,3) for v in hi-lo],
                  angle=args.angle, elevation=args.elevation, quality=args.quality,
                  engine=scene.render.engine, samples=scene.cycles.samples, device=scene.cycles.device,
                  build_seconds=round(time.perf_counter()-start,2), renders={})
    def render(name):
        t = time.perf_counter()
        scene.render.filepath = str(out/(name+".png"))
        if 'FINISHED' not in bpy.ops.render.render(write_still=True):
            raise RuntimeError("渲染失败")
        # 只拦截空白或无效输出，非空仍需人工看图。
        image = bpy.data.images.load(scene.render.filepath, check_existing=False)
        try:
            data = np.empty(len(image.pixels),dtype=np.float32)
            image.pixels.foreach_get(data)
            rgb = data.reshape(-1,4)[:,:3]
            if not np.isfinite(rgb).all() or np.ptp(rgb,axis=0).max() < 1e-4:
                raise RuntimeError("画面为空或近乎纯色，请检查相机与遮挡")
        finally:
            bpy.data.images.remove(image)
        report['renders'][name] = dict(seconds=round(time.perf_counter()-t,2),
                                      pixels=[scene.render.resolution_x,scene.render.resolution_y],
                                      samples=scene.cycles.samples)
    if not args.model_only:
        render("beauty")
    if args.check:
        set_quality(scene, 'draft')
        clay = bpy.data.materials.new("Neutral clay")
        clay.use_nodes = True
        clay.diffuse_color = (.42,.42,.42,1)
        base = next(n for n in clay.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        base.inputs['Base Color'].default_value = clay.diffuse_color
        base.inputs['Roughness'].default_value = .62
        bpy.context.view_layer.material_override = clay
        render("clay")
        bpy.context.view_layer.material_override = None
        fit(cam, lo, hi, args.angle+145, 7)
        render("reverse")
    (out/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))


@lru_cache(maxsize=1)
def _legacy():
    """旧版中文命令和自定义构造脚本仅在完整仓库中按需加载示例。"""
    path = Path(__file__).resolve().parents[1] / "examples" / "studio_examples.py"
    if not path.is_file():
        raise RuntimeError("旧版接口需要完整仓库的 examples 目录。通用预览请用 --asset 与 --out")
    return runpy.run_path(str(path))


def __getattr__(name):
    # 兼容已按旧文档编写的项目，例如 import studio 后调用 studio.run。
    if name in {"run", "material", "grain", "finish", "studio", "PI", "bowl", "speaker"}:
        return _legacy()[name]
    raise AttributeError(name)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if any(arg.partition("=")[0] in {"--示例", "--模型", "--输出目录", "--帮助"} for arg in argv):
        _legacy()["run"](argv)
    else:
        main()
