"""Blender 可选几何与材质函数。几何长度参数用 mm，内部使用米。"""
import bpy
import math
from mathutils import Vector

MM = 0.001


def meters(vec):
    return Vector(vec) * MM


def group(name, parent=None):
    """只组织集合。需要整体移动时，完成零件层级后调用 assembly。"""
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def link(collection, obj, xyz, material=None):
    obj.location = meters(xyz)
    collection.objects.link(obj)
    if material:
        obj.data.materials.append(material)
    return obj


def assembly(collection, name, xyz=(0, 0, 0), size=30):
    """给独立集合的顶层部件加总控，保留当前世界位置和已有子层级。单位 mm。"""
    parts = [ob for ob in collection.all_objects if ob.parent is None]
    if not parts:
        raise ValueError("集合没有可挂接的顶层零件，请先创建几何或检查已有父级")
    anchor = link(collection, bpy.data.objects.new(name, None), xyz)
    anchor.empty_display_size = size * MM
    bpy.context.view_layer.update()
    inverse = anchor.matrix_world.inverted()
    for ob in parts:
        ob.parent = anchor
        ob.matrix_parent_inverse = inverse
    bpy.context.view_layer.update()
    return anchor


def mesh(collection, name, vertices, faces, xyz, material, smooth=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata([meters(v) for v in vertices], [], faces)
    data.update()
    if smooth:
        for face in data.polygons:
            face.use_smooth = True
    return link(collection, bpy.data.objects.new(name, data), xyz, material)


def patch(c, name, xyz, rows, material, smooth=True, flip=False):
    """把等长的空间点列连接成开放四边面。输入 rows[v][u]=(x,y,z)，默认法线沿 du × dv。"""
    if len(rows) < 2 or len(rows[0]) < 2 or any(len(r) != len(rows[0]) for r in rows):
        raise ValueError("至少需要两行两列，且每行点数相同")
    width = len(rows[0])
    vertices = [p for row in rows for p in row]
    if any(len(p) != 3 or not all(math.isfinite(n) for n in p) for p in vertices):
        raise ValueError("每个点需要三个有限坐标")
    faces = []
    for row in range(len(rows)-1):
        for col in range(width-1):
            i = row*width + col
            face = (i, i+1, i+width+1, i+width)
            faces.append(face[::-1] if flip else face)
    return mesh(c, name, vertices, faces, xyz, material, smooth)


def soften(obj, radius, segments=4):
    """可编辑倒角。要求几何使用真实尺寸，物体缩放为 1。"""
    if radius > 0:
        mod = obj.modifiers.new("圆角 · mm", 'BEVEL')
        mod.width, mod.segments = radius * MM, segments
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(25)
        mod.harden_normals = True
        normal = obj.modifiers.new("平面法线", 'WEIGHTED_NORMAL')
        normal.keep_sharp = True
    return obj


def outline(width, height, radius, steps=14):
    if not 0 < radius < min(width, height) / 2:
        raise ValueError("外轮廓圆角必须大于零、小于短边的一半")
    dx, dz = width / 2 - radius, height / 2 - radius
    for i, (cx, cz) in enumerate(((dx, dz), (-dx, dz), (-dx, -dz), (dx, -dz))):
        for j in range(steps + 1):
            a = (i + j / steps) * math.pi / 2
            yield cx + radius * math.cos(a), cz + radius * math.sin(a)


def panel(c, name, xyz, width, depth, height, radius, edge, material, rim=0):
    """正面朝 -Y 的圆角板。rim > 0 时创建有真实内壁的通孔边框。"""
    if depth <= 0 or not 0 <= edge < depth / 2 or not 0 <= rim < radius:
        raise ValueError("请检查板厚、边缘倒角和边框宽度")
    if rim and 2 * edge >= rim:
        raise ValueError("倒角大于边框的可用空间")
    points = list(outline(width, height, radius))
    n = len(points)
    verts = [(x, y, z) for y in (-depth/2, depth/2) for x, z in points]
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, i+n, j+n, j))
    if rim:
        inside = list(outline(width-2*rim, height-2*rim, radius-rim))
        verts.extend((x, y, z) for y in (-depth/2, depth/2) for x, z in inside)
        for i in range(n):
            j = (i + 1) % n
            faces.extend(((i, j, j+2*n, i+2*n), (i+n, i+3*n, j+3*n, j+n),
                          (i+2*n, j+2*n, j+3*n, i+3*n)))
    else:
        faces.extend((tuple(range(n)), tuple(reversed(range(n, 2*n)))))
    return soften(mesh(c, name, verts, faces, xyz, material, True), edge)


def lathe(c, name, xyz, profile, material, steps=128, axis='Z', loop=False, sharp=40):
    """绕局部 Z 旋转 (半径, 轴向高度) 截面。axis='-Y' 时正高度朝世界 -Y。
    由底面中心向外、向上、向内依次描点。xyz 是轴上原点，不是包围盒中心。
    端点可以在轴上。空心环形截面用 loop=True，首尾不要添加重复点。
    """
    if axis not in {'Z', '-Y', 'Y', 'X'} or len(profile) < 3 or steps < 3:
        raise ValueError("请检查旋转轴、截面与分段数")
    if any(r < 0 for r, _ in profile) or any(r == 0 for r, _ in profile[1:-1]):
        raise ValueError("半径不能为负，只允许端点接触旋转轴")
    if any(not math.isfinite(x) for pair in profile for x in pair) or any(
            tuple(a) == tuple(b) for a, b in zip(profile, profile[1:])):
        raise ValueError("截面坐标需为有限数，相邻点不能重合")
    if loop and (not profile[0][0] or not profile[-1][0] or profile[0] == profile[-1]):
        raise ValueError("环形截面需要非零半径，且不重复首尾点")
    vertices, rings, faces = [], [], []
    for r, z in profile:
        count = steps if r else 1
        rings.append(list(range(len(vertices), len(vertices) + count)))
        for k in range(count):
            a = k * math.tau / steps
            vertices.append((r * math.cos(a), r * math.sin(a), z))
    for p, q in zip(rings, rings[1:] + rings[:int(loop)]):
        for i in range(steps):
            j = (i + 1) % steps
            if len(p) == 1:
                faces.append((p[0], q[j], q[i]))
            elif len(q) == 1:
                faces.append((p[i], p[j], q[0]))
            else:
                faces.append((p[i], p[j], q[j], q[i]))
    obj = mesh(c, name, vertices, faces, xyz, material, True)
    obj.rotation_euler = {'Z': (0,0,0), '-Y': (math.pi/2,0,0),
                          'Y': (-math.pi/2,0,0), 'X': (0,math.pi/2,0)}[axis]
    obj.data.set_sharp_from_angle(angle=math.radians(sharp))
    return obj


def disk(c, name, xyz, radius, depth, edge, material, axis='-Y', steps=96):
    """带圆角的圆盘。位置以厚度中心为原点。"""
    if not 0 <= edge < min(radius, depth/2):
        raise ValueError("圆盘倒角必须小于半径与半厚度")
    h = depth / 2
    prof = [(0, -h)]
    if edge:
        for theta, z in ((-math.pi/2, -h+edge), (0, h-edge)):
            for i in range(6):
                a = theta + math.pi/2*i/5
                prof.append((radius-edge+edge*math.cos(a), z+edge*math.sin(a)))
    else:
        prof.extend([(radius,-h), (radius,h)])
    prof.append((0, h))
    return lathe(c, name, xyz, prof, material, steps, axis)


def linear(code):
    """十六进制 sRGB 色值转场景线性 RGBA。"""
    code = code.removeprefix('#')
    if len(code) != 6 or any(ch not in '0123456789abcdefABCDEF' for ch in code):
        raise ValueError("颜色应为六位十六进制 sRGB 色值")
    rgb = [int(code[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4 for x in rgb) + (1,)


def surface(name, color, rough, metal=0, coat=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = linear(color)
    bs = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value = mat.diffuse_color
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    bs.inputs['Coat Weight'].default_value = coat
    bs.inputs['Coat Roughness'].default_value = .24
    return mat


def grain(mat, scale, colors=None, relief_mm=.02, strength=.16, roughness=None, distortion=.16):
    """按米设置三轴纹理频率。局部物体坐标让纹理跟随模型。"""
    if colors is not None and len(colors) < 2:
        raise ValueError("渐变需要至少两种颜色，单色请只用 surface 指定")
    tree = mat.node_tree
    bs = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    def node(kind, x, y):
        n = tree.nodes.new("ShaderNode" + kind)
        n.location = (bs.location.x + x, bs.location.y + y)
        return n
    uv = node('TexCoord', -1060, 20)
    mul = node('VectorMath', -850, 20)
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = scale
    noise = node('TexNoise', -630, 20)
    noise.inputs['Scale'].default_value = 1
    noise.inputs['Detail'].default_value = 4
    noise.inputs['Distortion'].default_value = distortion
    tree.links.new(uv.outputs['Object'], mul.inputs[0])
    tree.links.new(mul.outputs[0], noise.inputs['Vector'])
    if colors:
        ramp = node('ValToRGB', -340, 300)
        col = ramp.color_ramp
        col.elements[0].position, col.elements[1].position = .28, .72
        for i, value in enumerate(colors):
            t = .28 + i*.44/(len(colors)-1)
            el = col.elements[0] if i == 0 else col.elements[-1] if i == len(colors)-1 else col.elements.new(t)
            el.color = linear(value)
        tree.links.new(noise.outputs[0], ramp.inputs[0])
        tree.links.new(ramp.outputs[0], bs.inputs['Base Color'])
    if roughness:
        remap = node('MapRange', -305, -10)
        remap.inputs['To Min'].default_value, remap.inputs['To Max'].default_value = roughness
        tree.links.new(noise.outputs[0], remap.inputs[0])
        tree.links.new(remap.outputs[0], bs.inputs['Roughness'])
    if relief_mm:
        bump = node('Bump', -310, -365)
        bump.inputs['Distance'].default_value = relief_mm * MM
        bump.inputs['Strength'].default_value = strength
        tree.links.new(noise.outputs[0], bump.inputs['Height'])
        tree.links.new(bump.outputs[0], bs.inputs['Normal'])
    return mat
