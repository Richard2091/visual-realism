"""后台读取 Blender 当前视图层的求值网格。仅支持单个凸平面。"""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def mesh_points(obj, graph, support=False):
    evaluated = obj.evaluated_get(graph)
    if evaluated.type != 'MESH' or evaluated.is_instancer:
        raise ValueError(f'{obj.name} 需要可直接求值的网格，请先在副本中实现实例')
    mesh = evaluated.to_mesh()
    try:
        if mesh is None or not mesh.polygons:
            raise ValueError(f'{obj.name} 没有可测量的面')
        matrix = evaluated.matrix_world.copy()
        if support:
            if len(mesh.polygons) != 1:
                raise ValueError('承托物必须只有一个凸平面，可另建代理面')
            ids = mesh.polygons[0].vertices[:]
        else:
            ids = {loop.vertex_index for loop in mesh.loops}
        points = [matrix @ mesh.vertices[i].co for i in ids]
        if not all(math.isfinite(x) for p in points for x in p):
            raise ValueError('网格坐标含非有限值')
        return points
    finally:
        evaluated.to_mesh_clear()


def plane(points, direction):
    origin = points[0]
    offsets = [p - origin for p in points]
    span = max(v.length for v in offsets)
    eps = span * 1e-6  # 仅用于判别平面有效性与边界，不是接触公差
    cross = max((a.cross(b) for a, b in zip(offsets, offsets[1:])),
                key=lambda v: v.length)
    if cross.length <= eps * span:
        raise ValueError('承托面退化')
    normal = cross.normalized()
    facing = normal.dot(direction.normalized())
    if not math.isfinite(facing) or abs(facing) < 1e-5:
        raise ValueError('正向与平面平行或无效，请指定指向承托面外侧的正向')
    if facing < 0:
        normal.negate()
    if any(abs(v.dot(normal)) > eps for v in offsets):
        raise ValueError('承托面不共面')
    edges = []
    for a, b in zip(offsets, offsets[1:] + offsets[:1]):
        if (b - a).length <= eps:
            raise ValueError('承托面含退化边')
        inward = normal.cross(b - a).normalized()
        if normal.dot(cross) < 0:
            inward.negate()
        if any((v - a).dot(inward) < -eps for v in offsets):
            raise ValueError('承托面非凸或边界自交')
        edges.append((a, inward))
    return origin, normal, edges, eps


def measure(scene, subject, support, direction):
    graph = bpy.context.evaluated_depsgraph_get()
    origin, normal, edges, eps = plane(mesh_points(support, graph, True), direction)
    points = mesh_points(subject, graph)
    distances = [(p - origin).dot(normal) for p in points]
    low = min(distances)
    outside = sum(any((p - origin - a).dot(n) < -eps for a, n in edges)
                  for p in points)
    unit = scene.unit_settings
    result = {
        '帧': scene.frame_current, '参与顶点数': len(points),
        '世界法向': list(normal), '最低点之一_世界坐标': list(points[distances.index(low)]),
        '最小有符号距离_场景单位': low, '最大有符号距离_场景单位': max(distances),
        '越界顶点数': outside, '边界数值容差_场景单位': eps,
        '范围': '仅供参考，投影越界，不能判定支撑' if outside else '投影在面内，几何距离可用',
        '单位制': unit.system,
    }
    if unit.system != 'NONE':
        result['每场景单位米数'] = unit.scale_length
        result['最小有符号距离_毫米'] = low * unit.scale_length * 1000
    return result


def probe(subject, support, frames, direction):
    scene = bpy.context.scene
    objects = bpy.context.view_layer.objects
    if subject == support or subject not in objects or support not in objects:
        raise ValueError('主体和承托面应为当前视图层中两个不同的网格对象')
    if not bpy.app.background:
        raise ValueError('请在后台独立运行，避免干扰当前编辑')
    start, subframe = scene.frame_current, scene.frame_subframe
    rows = []
    try:
        for frame in frames:
            scene.frame_set(frame)
            if scene.frame_current != frame:
                raise ValueError(f'无法定位到第 {frame} 帧')
            rows.append(measure(scene, objects[subject], objects[support], Vector(direction)))
    finally:
        scene.frame_set(start, subframe=subframe)
    return {'主体': subject, '承托面': support, '正向提示': direction,
            '说明': '正值表示沿法向有间隙，负值表示有顶点在平面背侧。只测已求值网格，不判断视觉质量或受力稳定性。',
            '测量': rows}


def main(args):
    parser = argparse.ArgumentParser(description=__doc__, add_help=False)
    parser.add_argument('--帮助', action='help')
    parser.add_argument('--主体', required=True)
    parser.add_argument('--承托面', required=True)
    parser.add_argument('--帧', type=int, nargs='+', default=[bpy.context.scene.frame_current])
    parser.add_argument('--正向', nargs=3, type=float, default=[0, 0, 1])
    parser.add_argument('--输出', type=Path)
    options = parser.parse_args(args)
    if options.输出 and options.输出.suffix.lower() != '.json':
        raise ValueError('输出文件应使用 .json 扩展名')
    report = probe(options.主体, options.承托面, options.帧, options.正向)
    data = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    if options.输出:
        with options.输出.open('x', encoding='utf-8') as stream:
            stream.write(data + '\n')
    print(data)


if __name__ == '__main__':
    main(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
