"""在独立 Blender 后台进程对 Cycles 场景做单变量光影对照。不保存源工程。"""
import argparse
import json
import math
from pathlib import Path
import sys
import tempfile
import time

import bpy
import numpy as np


def arguments():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--list', action='store_true', help="只列出当前场景的集合和灯名")
    p.add_argument('--out', type=Path, help="新建的诊断目录")
    g = p.add_mutually_exclusive_group()
    g.add_argument('--collection', help="目标集合的精确名称，包含子集合")
    g.add_argument('--object', action='append', help="目标物体的精确名称，允许重复传入")
    p.add_argument('--light', help="可选，增加单灯关闭和单灯交互对照")
    p.add_argument('--scale', type=int, default=40, help="相对原始像素尺寸的百分比")
    p.add_argument('--frame', type=int)
    p.add_argument('--samples', type=int, default=16)
    p.add_argument('--exr', action='store_true', help="同时保留每组线性 EXR")
    p.add_argument('--range', dest="peak", type=float, default=.12, help="所有差图共用的线性亮度显示上限")
    a = p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    if a.list:
        return a
    if not a.out or not (a.collection or a.object):
        p.error("需要 --out 和 --collection 或 --object")
    if not 1 <= a.scale <= 100 or a.samples < 1 or not (math.isfinite(a.peak) and a.peak > 0):
        p.error("请检查缩放、采样数与亮度显示上限")
    return a


def targets(scene, view, args):
    if args.collection:
        col = scene.collection.children_recursive
        found = [c for c in col if c.name == args.collection]
        if len(found) != 1:
            raise ValueError("在当前场景未找到唯一同名集合，请使用 --list 核对")
        items = list(found[0].all_objects)
    else:
        items = []
        for name in dict.fromkeys(args.object):
            if name not in scene.objects:
                raise ValueError("当前场景中没有该物体 " + name)
            items.append(scene.objects[name])
    eligible, skipped = [], []
    for ob in items:
        if ob.instance_type != 'NONE':
            raise ValueError("实例的可见性受实例源和父级影响。请在副本中实例化为独立对象后检查")
        if ob.hide_render or ob.name not in view.objects or ob.type not in {'MESH','FONT','CURVE','SURFACE','META','VOLUME','CURVES','POINTCLOUD'}:
            skipped.append(ob.name)
        else:
            eligible.append(ob)
    if not eligible or not any(o.visible_shadow for o in eligible) or not any(o.visible_glossy for o in eligible):
        raise ValueError("目标为空或阴影 / 光泽射线可见性已全部关闭，无法建立两组有效对照")
    lamp = scene.objects.get(args.light) if args.light else None
    if args.light and (lamp is None or lamp.type != 'LIGHT' or lamp.hide_render or lamp.name not in view.objects):
        raise ValueError("请指定当前视图层中启用渲染的 LIGHT 对象名")
    return eligible, skipped, lamp


def read_luminance(path):
    """Blender EXR 读取后的像素以左下为原点。此处采用默认线性 Rec.709 权重。"""
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        w,h = image.size
        pixels = np.empty(w*h*4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        rgb = pixels.reshape(h,w,4)[:,:,:3]
        if not np.all(np.isfinite(rgb)):
            raise ValueError("EXR 含非法像素，请先检查源渲染")
        return np.einsum("ijk,k->ij", rgb, np.array([.2126,.7152,.0722], dtype=np.float32))
    finally:
        bpy.data.images.remove(image)


def difference(out, name, delta, peak):
    """将正、负差值映射为暖橙和蓝色。所有比较共用同一上限。"""
    h, w = delta.shape
    strength = np.sqrt(np.clip(np.abs(delta)/peak,0,1))
    rgba = np.empty((h,w,4), dtype=np.float32)
    for i, (plus, minus) in enumerate(zip((1,.58,.14), (.13,.66,1))):
        rgba[:,:,i] = np.where(delta >= 0, plus, minus)*strength
    rgba[:,:,3] = 1
    im = bpy.data.images.new("Difference", width=w, height=h, alpha=False, float_buffer=True)
    try:
        im.colorspace_settings.name = 'Non-Color'
        im.pixels.foreach_set(rgba.ravel())
        im.file_format = 'PNG'
        im.filepath_raw = str(out/("diff_"+name+".png"))
        im.save()
    finally:
        bpy.data.images.remove(im)
    return {"mean_abs":float(np.mean(np.abs(delta))), "min":float(delta.min()), "max":float(delta.max())}


def main():
    args = arguments()
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("请在后台加载要检查的 .blend 后执行本脚本")
    s = bpy.context.scene
    view = bpy.context.view_layer
    if args.frame is not None:
        s.frame_set(args.frame)
    if args.list:
        print(json.dumps(dict(scene=s.name, frame=s.frame_current,
                              collections=[c.name for c in s.collection.children_recursive],
                              lights=[o.name for o in s.objects if o.type=='LIGHT']),
                         ensure_ascii=False,indent=2))
        return
    r = s.render
    if r.engine != 'CYCLES' or not s.camera:
        raise RuntimeError("需要已有相机的 Cycles 场景。若采用其他引擎，请按原引擎分别测试")
    if len(s.view_layers) != 1 or r.use_multiview:
        raise RuntimeError("仅支持单视图层、非立体渲染。请先在副本中隔离目标层")
    objects, skipped, lamp = targets(s, view, args)
    out = args.out.resolve()
    out.mkdir(exist_ok=False, parents=True)
    r.resolution_percentage = args.scale
    r.use_compositing = r.use_sequencer = r.use_border = r.use_crop_to_border = False
    r.use_motion_blur = False
    r.use_stamp = False
    r.use_stamp_filename = r.use_stamp_hostname = r.use_stamp_note = False
    r.use_stamp_sequencer_strip = False
    r.use_file_extension = True
    r.film_transparent = False
    view.samples = 0
    s.cycles.samples = args.samples
    s.cycles.seed = 37
    s.cycles.use_animated_seed = False
    s.cycles.use_adaptive_sampling = s.cycles.use_denoising = False
    s.cycles.time_limit = 0
    s.cycles.device = 'CPU'
    if hasattr(s.cycles, 'use_sample_subset'):
        s.cycles.use_sample_subset = False
    original = [(o, o.visible_shadow, o.visible_glossy) for o in objects]
    version = bpy.app.version_string
    report = dict(blender=version, source=Path(bpy.data.filepath).name, scene=s.name,
                  frame=s.frame_current, camera=s.camera.name, samples=args.samples,
                  scale=args.scale, seed=s.cycles.seed, engine=r.engine, device=s.cycles.device,
                  exposure=s.view_settings.exposure, view_transform=s.view_settings.view_transform,
                  look=s.view_settings.look, light=args.light, skipped=skipped,
                  targets=[dict(name=o.name,shadow=sh,glossy=gl) for o,sh,gl in original],
                  diff_range=args.peak, colors="orange = positive, blue = negative",
                  renders={}, differences={})
    def variant(folder, name, shadow=True, glossy=True, light=True):
        start = time.perf_counter()
        for obj, sh, gl in original:
            obj.visible_shadow = sh and shadow
            obj.visible_glossy = gl and glossy
        if lamp:
            lamp.hide_render = not light
        def verify():
            view.update()
            if lamp and lamp.hide_render == light:
                raise RuntimeError("灯的渲染开关被动画或驱动覆盖，本次比较无效")
            if any(o.visible_shadow != (sh and shadow) or o.visible_glossy != (gl and glossy)
                   for o,sh,gl in original):
                raise RuntimeError("目标开关被覆盖，本次比较无效")
        verify()
        r.image_settings.file_format = 'OPEN_EXR'
        r.image_settings.color_mode = 'RGB'
        r.image_settings.color_depth = '32'
        r.image_settings.exr_codec = 'ZIP'
        path = folder/(name+'.exr')
        r.filepath = str(path)
        if 'FINISHED' not in bpy.ops.render.render(write_still=True):
            raise RuntimeError("渲染未完成 " + name)
        verify()
        r.image_settings.file_format = 'PNG'
        r.image_settings.color_mode = 'RGB'
        r.image_settings.color_depth = '8'
        bpy.data.images['Render Result'].save_render(str(out/(name+'.png')),scene=s)
        y = read_luminance(path)
        report['renders'][name] = dict(seconds=round(time.perf_counter()-start,3),
                                      pixels=list(y.shape[::-1]), shadow=shadow, glossy=glossy, light=light)
        return y
    try:
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            folder = out if args.exr else Path(tmp)
            base = variant(folder,'base')
            shadow = variant(folder,'no_shadow',shadow=False) - base
            diffs = report['differences']
            diffs['shadow'] = difference(out,'shadow',shadow,args.peak)
            glossy = variant(folder,'no_glossy',glossy=False) - base
            diffs['glossy'] = difference(out,'glossy',glossy,args.peak)
            del glossy
            if lamp:
                dark = variant(folder,'no_light',light=False)
                diffs['light'] = difference(out,'light',base-dark,args.peak)
                both = variant(folder,'no_light_no_shadow',shadow=False,light=False)
                diffs['interaction'] = difference(out,'interaction',shadow-(both-dark),args.peak)
    finally:
        for obj, sh, gl in original:
            obj.visible_shadow, obj.visible_glossy = sh, gl
        if lamp:
            lamp.hide_render = False
        view.update()
    (out/'probe.json').write_text(json.dumps(report, ensure_ascii=False, indent=2),encoding='utf-8')
    print("PROBE FINISHED", len(original), "targets", len(report['renders']), "renders", out)


if __name__ == "__main__":
    main()
