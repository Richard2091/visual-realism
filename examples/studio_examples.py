"""从空场景创建可编辑的产品试拍工程。仅在 Blender 独立后台进程中调用。"""
import argparse
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

PI = math.pi


def material(name, color, rough=.35, metal=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    for key, value in [('Base Color', m.diffuse_color), ('Roughness', rough), ('Metallic', metal)]:
        p.inputs[key].default_value = value
    return m


def grain(m, dark, light, scale, stretch, depth, detail=3):
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    p = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    def node(kind, x, y):
        n = nodes.new('ShaderNode' + kind)
        n.location = (x, y)
        return n
    uv = node('TexCoord', -1110, 220)
    mapping = node('VectorMath', -910, 220)
    mapping.operation = 'MULTIPLY'
    mapping.inputs[1].default_value = stretch
    link(uv.outputs['Generated'], mapping.inputs[0])
    noise = node('TexNoise', -700, 220)
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = detail
    noise.inputs['Roughness'].default_value = .64
    link(mapping.outputs[0], noise.inputs['Vector'])
    ramp = node('ValToRGB', -465, 230)
    for e, pos, c in zip(ramp.color_ramp.elements, (.26, .74), (dark, light)):
        e.position, e.color = pos, (*c, 1)
    link(noise.outputs['Fac'], ramp.inputs[0])
    link(ramp.outputs[0], p.inputs['Base Color'])
    bump = node('Bump', -410, -100)
    bump.inputs['Strength'].default_value = .28
    bump.inputs['Distance'].default_value = depth
    link(noise.outputs['Fac'], bump.inputs['Height'])
    link(bump.outputs[0], p.inputs['Normal'])
    return m


def finish(obj, name, mat, bevel=0):
    obj.name = name
    obj.data.materials.append(mat)
    if bevel:
        b = obj.modifiers.new('加工圆角', 'BEVEL')
        b.width, b.segments, b.harden_normals = bevel, 6, True
        obj.modifiers.new('平面法线', 'WEIGHTED_NORMAL')
    return obj


def bowl():
    jade = grain(material('雨青釉', (.15, .43, .36), .25),
                 (.084, .246, .204), (.175, .408, .336), 6, (1, 1, 1.3), .000038)
    p = next(n for n in jade.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    p.inputs['Coat Weight'].default_value = .56
    p.inputs['Coat Roughness'].default_value = .115
    gold = material('窄口金线', (.82, .48, .14), .24, .93)
    clay = grain(material('露胎', (.46, .32, .18), .62),
                 (.29, .18, .08), (.62, .52, .36), 100, (1, 1, 1), .00012)
    # 毫米截面从底心向外，沿外壁越过唇口，再沿内壁回到内底。
    profile = [(0, 4), (17, 4), (22, 3.6), (23, 2.9), (23.3, .6),
               (23.7, 0), (26, 0), (26.4, .5), (26.5, 3.8), (27, 4.5),
               (28, 4.8), (35, 6.5), (43, 9.5), (51, 14), (58, 20),
               (64, 27), (69, 35), (73, 44), (75.5, 51), (77, 54.4),
               (77.4, 55.3), (77.55, 55.8), (77.55, 56.2), (77.3, 56.6),
               (76.9, 56.83), (76.2, 56.88), (75.6, 56.65), (75.2, 56.3),
               (75, 55.9), (74.8, 55.4), (73, 51), (70.2, 44), (66, 35.8),
               (61, 28), (55, 21.6), (48, 16.7), (40, 13.1), (31, 10.8),
               (24, 10), (18, 9.7), (9, 9.5), (0, 9.48)]
    count = 288
    vertices, rings, faces, tags = [], [], [], []
    for i, (r, z) in enumerate(profile):
        ring = []
        for j in range(count if r else 1):
            a = 2 * PI * j / count
            flute = (.5 + .5 * math.cos(24 * a)) ** 1.45
            amount = min(1, max(0, (r - 27) / 40)) ** 2
            radius = r + (1.32 if i < 22 else 1.08) * amount * (flute - .5)
            h = z + .38 * amount * flute * (z / 57) ** 3
            ring.append(len(vertices))
            vertices.append((radius * math.cos(a) / 1000, radius * math.sin(a) / 1000, h / 1000))
        rings.append(ring)
        if i:
            prev = rings[-2]
            for j in range(count):
                k = (j + 1) % count
                face = [prev[j % len(prev)], ring[j % len(ring)], ring[k % len(ring)], prev[k % len(prev)]]
                faces.append(tuple(dict.fromkeys(reversed(face))))
                tags.append(1 if 22 <= i <= 27 else 2 if 4 <= i <= 8 else 0)
    mesh = bpy.data.meshes.new('莲瓣截面旋转体')
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    body = bpy.data.objects.new('雨青碗', mesh)
    bpy.context.collection.objects.link(body)
    for m in (jade, gold, clay):
        mesh.materials.append(m)
    for poly, idx in zip(mesh.polygons, tags):
        poly.use_smooth, poly.material_index = True, idx
    sub = body.modifiers.new('釉面细分', 'SUBSURF')
    sub.levels = sub.render_levels = 1


def speaker():
    def block(name, pos, size, bevel, mat):
        bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
        obj = bpy.context.object
        obj.dimensions = size
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        return finish(obj, name, mat, bevel)

    def dial(name, pos, radius, depth, mat, bevel=.0006):
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=radius, depth=depth,
                                           location=pos, rotation=(PI / 2, 0, 0))
        obj = bpy.context.object
        for f in obj.data.polygons:
            f.use_smooth = len(f.vertices) == 4
        return finish(obj, name, mat, bevel)

    wood = grain(material('胡桃木饰面', (.19, .068, .02), .32),
                 (.048, .012, .004), (.31, .113, .034), 3.8, (1.7, 14, 22), .00009, 5)
    black = material('炭黑橡胶', (.009, .008, .007), .58)
    brass = material('香槟黄铜', (.74, .48, .22), .27, .95)
    enamel = material('墨绿烤漆', (.012, .052, .052), .28)
    cloth = grain(material('暖灰编织网布', (.23, .17, .10), .78),
                  (.028, .02, .012), (.46, .35, .22), 162, (1.4, 1, .48), .00055)
    nodes, link = cloth.node_tree.nodes, cloth.node_tree.links.new
    uv = next(n for n in nodes if n.type == 'TEX_COORD')
    bump = next(n for n in nodes if n.type == 'BUMP')
    mix = nodes.new('ShaderNodeMath')
    mix.operation, mix.location = 'MULTIPLY', (-660, -370)
    for i, axis in enumerate(('X', 'Z')):
        wave = nodes.new('ShaderNodeTexWave')
        wave.location, wave.bands_direction = (-920, -280 - i * 390), axis
        wave.inputs['Scale'].default_value = (47, 28)[i]
        wave.inputs['Distortion'].default_value = .32
        link(uv.outputs['Generated'], wave.inputs[0])
        link(wave.outputs['Fac'], mix.inputs[i])
    link(mix.outputs[0], bump.inputs['Height'])
    block('胡桃木箱体', (0, 0, .083), (.255, .124, .146), .014, wood)
    block('前板嵌缝', (0, -.061, .083), (.234, .006, .125), .0028, black)
    block('前板', (0, -.064, .083), (.231, .003, .122), .0014, enamel)
    block('网罩包边', (-.024, -.066, .083), (.175, .004, .113), .0019, brass)
    block('扬声器网罩', (-.024, -.068, .083), (.172, .006, .110), .0028, cloth)
    for i, z in enumerate((.106, .055)):
        r = (.019, .012)[i]
        dial('旋钮底座', (.089, -.0665, z), r + .002, .004, black)
        dial('黄铜旋钮', (.089, -.073, z), r, .012, brass)
        dial('旋钮端面', (.089, -.079, z), r - .002, .001, enamel, .0003)
        block('旋钮刻线', (.089, -.07965, z + r * .6), (.0011, .0004, r * .46), .00015, brass)
    for j in range(11):
        a = j * PI * .145 - PI * .225
        dial('音量刻度', (.089 + .024 * math.cos(a), -.0657, .106 + .024 * math.sin(a)),
             .00072 if j % 5 == 0 else .0004, .00055, brass, .0001)
    for x in (-.094, .094):
        for y in (-.04, .04):
            block('防滑脚垫', (x, y, .005), (.032, .024, .010), .003, black)


def studio(scene, objects):
    """按已求值的世界包围盒布置相机与灯，原物体保持原位。"""
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    points = []
    floor_z = math.inf
    for obj in objects:
        if obj.type == 'MESH' and not obj.hide_render:
            ev = obj.evaluated_get(graph)
            if ev.data.polygons:
                matrix = ev.matrix_world.copy()
                points.extend(matrix @ Vector(p) for p in ev.bound_box)
                # 细分与旋转后的包围盒可能低于实体，只用真实面的顶点定位地台。
                mesh = ev.to_mesh()
                try:
                    ids = {loop.vertex_index for loop in mesh.loops}
                    if ids:
                        floor_z = min(floor_z, min((matrix @ mesh.vertices[i].co).z for i in ids))
                finally:
                    ev.to_mesh_clear()
    if not points or not math.isfinite(floor_z):
        raise ValueError('场景没有可拍摄网格')
    lo = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    hi = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    size = max(hi - lo)
    if size < 1e-6 or not math.isfinite(size):
        raise ValueError('请检查模型尺度')
    mid = (hi + lo) / 2
    def aim(obj, offset):
        obj.location = mid + Vector(offset) * size
        obj.rotation_euler = (mid - obj.location).to_track_quat('-Z', 'Y').to_euler()

    bpy.ops.mesh.primitive_plane_add(size=size * 160, location=(mid.x, mid.y, floor_z))
    floor = grain(material('暖灰石台', (.28, .25, .20), .58),
                  (.15, .135, .115), (.24, .215, .19), 720, (1, 1, 1), .0006 * size, 6)
    finish(bpy.context.object, '试拍承影面', floor)
    scene.world = bpy.data.worlds.new('环境补光')
    scene.world.use_nodes = True
    bg = next(n for n in scene.world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.68, .78, 1, 1)
    bg.inputs[1].default_value = .29
    lights = [('左窗', (-1.25, -.76, 1.62), 65, 1.16, 1.78, (1, .9, .77)),
              ('轮廓光', (.45, 1.01, 1.18), 44, 1.25, .32, (.8, .92, 1)),
              ('侧面反射条', (1.65, -.66, .54), 9, .28, 1.42, (1, .91, .78))]
    for name, offset, power, width, height, color in lights:
        bpy.ops.object.light_add(type='AREA')
        light = bpy.context.object
        light.name = name
        aim(light, offset)
        light.data.shape = 'RECTANGLE'
        light.data.size, light.data.size_y = width * size, height * size
        light.data.energy, light.data.color = power * size ** 2, color

    def camera(name, direction):
        bpy.ops.object.camera_add()
        cam = bpy.context.object
        cam.name = name
        cam.data.lens = 68
        cam.data.clip_start, cam.data.clip_end = size * .005, size * 200
        aim(cam, direction)
        rot = cam.rotation_euler.to_matrix().transposed()
        local = [rot @ (p - mid) for p in points]
        aspect = scene.render.resolution_x / scene.render.resolution_y
        d = max(v.z + max(abs(v.x), abs(v.y) * aspect) * 2 * cam.data.lens / 36 * 1.16
                for v in local)
        cam.location = mid + Vector(direction).normalized() * d
        return cam
    hero = camera('主视角', (.58, -1, .59))
    other = camera('复核视角', (-.74, -1, .335))
    scene.camera = hero
    return hero, other


def run(args, builder=None):
    parser = argparse.ArgumentParser(description=__doc__, add_help=False)
    parser.add_argument('--帮助', action='help')
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--示例', choices=['青瓷碗', '桌面音箱'])
    source.add_argument('--模型', type=Path)
    parser.add_argument('--输出目录', type=Path, required=True)
    parser.add_argument('--宽度', type=int, default=960)
    parser.add_argument('--采样', type=int, default=20)
    parser.add_argument('--模式', choices=['工程', '快看', '对照'], default='对照')
    parser.add_argument('--显卡', action='store_true')
    opt = parser.parse_args(args)
    if builder is None and not (opt.示例 or opt.模型):
        parser.error('请用 --示例 或 --模型 指定输入')
    if builder is not None and (opt.示例 or opt.模型):
        parser.error('已提供构造函数，不能同时指定 --示例 或 --模型')
    if bpy.data.filepath or not bpy.app.background:
        raise ValueError('仅在 Blender 独立后台出厂场景中运行，不能传入已打开的工程')
    if not 320 <= opt.宽度 <= 8192 or not 1 <= opt.采样 <= 4096:
        raise ValueError('宽度应为 320 到 8192，采样应为 1 到 4096')
    if opt.模型 and (not opt.模型.is_file() or opt.模型.suffix.lower() != '.glb'):
        raise ValueError('请选择可读取的单文件 GLB 模型')
    out = opt.输出目录.resolve()
    out.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.use_stamp_filename = scene.render.use_stamp_hostname = False
    scene.unit_settings.system = 'METRIC'
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = opt.采样
    scene.cycles.use_denoising = True
    if opt.显卡:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for backend in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
            try:
                prefs.compute_device_type = backend
                prefs.refresh_devices()
                if any(d.type == backend for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = d.type == backend
                    scene.cycles.device = 'GPU'
                    print('使用显卡', backend)
                    break
            except (TypeError, RuntimeError):
                continue
        else:
            print('未发现可用显卡，使用处理器')
    scene.render.resolution_x = opt.宽度
    scene.render.resolution_y = round(opt.宽度 * .8)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    if builder is not None:
        builder()
    elif opt.模型:
        bpy.ops.import_scene.gltf(filepath=str(opt.模型.resolve()))
        for obj in scene.objects:
            if obj.type in {'LIGHT', 'CAMERA'}:
                obj.hide_render = True
    elif opt.示例 == '桌面音箱':
        speaker()
    else:
        bowl()
    subjects = list(scene.objects)
    hero, other = studio(scene, subjects)
    grey = material('形体验证灰模', (.38, .38, .38), .5)
    grey.use_fake_user = True
    bpy.ops.object.select_all(action='DESELECT')
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.region_3d.view_perspective = 'CAMERA'
            area.spaces.active.overlay.show_overlays = False
    scene.render.filepath = '//试渲染.png'
    bpy.ops.file.pack_all()
    # 默认把工程留在处理器模式，便于没有同型号显卡的接收方重新打开。
    device = scene.cycles.device
    scene.cycles.device = 'CPU'
    bpy.ops.wm.save_as_mainfile(filepath=str(out / '可编辑工程.blend'), relative_remap=True, compress=True)
    scene.cycles.device = device
    if opt.模式 == '工程':
        return
    def render(name, cam):
        scene.camera = cam
        scene.render.filepath = str(out / (name + '.png'))
        bpy.ops.render.render(write_still=True)
    render('主视角', hero)
    if opt.模式 == '对照':
        render('复核视角', other)
        for obj in subjects:
            if obj.type == 'MESH':
                if not obj.material_slots:
                    obj.data.materials.append(grey)
                for slot in obj.material_slots:
                    slot.link = 'OBJECT'
                    slot.material = grey
        render('同机位灰模', hero)


if __name__ == '__main__':
    run(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
