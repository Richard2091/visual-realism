"""自定义示例。复制到工作目录后，将 ROOT 指向已安装的技能根目录。"""
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.dont_write_bytecode = True
import studio


def build():
    # 以米为单位。改直径或总高时，桌面、支架与脚垫一起更新。
    diameter, height, thickness = .46, .49, .024
    if height < .2 or diameter < .24:
        raise ValueError('此支架需要至少 24 厘米直径和 20 厘米总高')
    oak = studio.grain(studio.material('白橡木', (.52, .31, .15), .4),
                       (.23, .105, .041), (.59, .38, .17), 4, (1, 24, 2), .00013)
    steel = studio.material('松绿粉末涂层', (.019, .075, .06), .32)
    pad = studio.material('橡胶', (.009, .008, .008), .62)

    def rod(name, a, b, radius, mat, edge):
        delta = b - a
        bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=radius,
                                           depth=delta.length, location=(a + b) / 2)
        obj = bpy.context.object
        obj.rotation_euler = delta.to_track_quat('Z', 'Y').to_euler()
        for p in obj.data.polygons:
            p.use_smooth = len(p.vertices) == 4
        studio.finish(obj, name, mat, edge)

    def disc(name, xy, low, high, radius, mat, edge):
        rod(name, xy + Vector((0, 0, low)), xy + Vector((0, 0, high)), radius, mat, edge)

    top = height - thickness
    disc('圆桌面', Vector((0, 0, 0)), top, height, diameter / 2, oak, .006)
    disc('下托板', Vector((0, 0, 0)), top - .014, top, diameter * .39, steel, .003)
    for i in range(3):
        a = i * 2 * math.pi / 3
        axis = Vector((math.cos(a), math.sin(a), 0))
        foot, mount = axis * diameter * .42, axis * diameter * .30
        disc('脚垫', foot, 0, .009, .015, pad, .002)
        disc('安装座', mount, top - .026, top - .014, .022, steel, .002)
        rod('斜撑腿', foot + Vector((0, 0, .006)), mount + Vector((0, 0, top - .023)),
            .011, steel, .001)


if __name__ == '__main__':
    studio.run(sys.argv[sys.argv.index('--') + 1:], builder=build)
