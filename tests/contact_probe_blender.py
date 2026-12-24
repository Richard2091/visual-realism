"""仅在 Blender 后台空场景中运行的合成测试，不读取外部工程。"""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.dont_write_bytecode = True
from contact_probe import main, plane, probe


class ContactTest(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.scene = bpy.context.scene
        bpy.ops.mesh.primitive_plane_add(size=6)
        self.floor = bpy.context.object
        self.floor.name = '桌面'
        bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 1))
        self.obj = bpy.context.object
        self.obj.name = '方块'

    def read(self, frames=(1,), up=(0, 0, 1)):
        return probe('方块', '桌面', frames, up)['测量']

    def test_animation_and_restore(self):
        self.scene.frame_set(6, subframe=0.25)
        for f, h in enumerate((1.25, 1, 0.875, -2), 1):
            self.obj.location.z = h
            self.obj.keyframe_insert(data_path='location', frame=f)
        rows = self.read((1, 2, 3, 4))
        self.assertEqual([r['最小有符号距离_场景单位'] for r in rows], [.25, 0, -.125, -3])
        self.assertEqual(rows[-1]['最大有符号距离_场景单位'], -1)
        self.assertEqual(self.scene.frame_current_final, 6.25)

    def test_metric(self):
        self.scene.unit_settings.system = 'METRIC'
        self.scene.unit_settings.scale_length = .064
        self.obj.location.z = 1.125
        self.assertAlmostEqual(self.read()[0]['最小有符号距离_毫米'], 8, places=5)

    def test_no_units(self):
        self.scene.unit_settings.system = 'NONE'
        self.assertNotIn('最小有符号距离_毫米', self.read()[0])

    def test_tilt_negative_scale(self):
        self.floor.scale = (-2, 1.2, 1)
        self.floor.location = (5, -1, 3)
        self.obj.rotation_euler = self.floor.rotation_euler = (.47, .13, .09)
        self.obj.location = self.floor.location + self.floor.rotation_euler.to_matrix() @ Vector((0, 0, 1.2))
        row = self.read()[0]
        self.assertAlmostEqual(row['最小有符号距离_场景单位'], .2, places=5)
        self.assertEqual(row['越界顶点数'], 0)

    def test_modifier(self):
        mod = self.obj.modifiers.new('阵列', 'ARRAY')
        mod.use_relative_offset = False
        mod.use_constant_offset = True
        mod.constant_offset_displace = (0, 0, -.2)
        row = self.read()[0]
        self.assertEqual(row['参与顶点数'], 16)
        self.assertAlmostEqual(row['最小有符号距离_场景单位'], -.2, places=5)

    def test_boundary(self):
        self.obj.location.x = 2
        self.assertEqual(self.read()[0]['越界顶点数'], 0)
        self.obj.location.x = 2.5
        self.assertEqual(self.read()[0]['越界顶点数'], 4)

    def test_invalid_direction(self):
        self.scene.frame_set(7)
        with self.assertRaises(ValueError):
            self.read(up=(1, 0, 0))
        self.assertEqual(self.scene.frame_current, 7)

    def test_nonplanar(self):
        self.floor.data.vertices[0].co.z = .1
        self.floor.data.update()
        with self.assertRaisesRegex(ValueError, '不共面'):
            self.read()

    def test_concave(self):
        with self.assertRaisesRegex(ValueError, '非凸'):
            plane([Vector((x, y, 0)) for x, y in [(0, 0), (3, 0), (1, 1), (3, 3), (0, 3)]],
                  Vector((0, 0, 1)))

    def test_existing_output(self):
        with TemporaryDirectory() as root, redirect_stdout(StringIO()):
            path = Path(root) / '测试.json'
            args = ['--主体', '方块', '--承托面', '桌面', '--输出', str(path)]
            main(args)
            data = path.read_text(encoding='utf-8')
            self.assertEqual(json.loads(data)['主体'], '方块')
            with self.assertRaises(FileExistsError):
                main(args)
            self.assertEqual(data, path.read_text(encoding='utf-8'))


if __name__ == '__main__':
    if bpy.data.filepath or not bpy.app.background:
        raise RuntimeError('只允许在独立后台空场景中运行')
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(ContactTest))
    if not result.wasSuccessful():
        raise RuntimeError('接触测量测试未通过')
