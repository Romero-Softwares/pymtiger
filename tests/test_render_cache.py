import os
import unittest
from unittest.mock import patch

from pymtiger import compositor, raster


class RenderCacheTests(unittest.TestCase):
    def test_scene_rotation_keeps_shadow_in_static_prefix(self):
        from exemplos.mobile.galeria import app
        from pymtiger.native_ui import Window

        view = Window(app)
        view.session.submit("p1", view.session.values)
        view.refresh()
        before = view.frame
        cut = before.dynamic_start
        self.assertIn("shadow", [cmd.operation for cmd in before.commands[:cut]])
        view.rotate_scene(view.session.page.fields[0], 3, 0)
        view.refresh()
        after = view.frame
        self.assertIs(before.static_pixels, after.static_pixels)
        self.assertEqual(cut, after.dynamic_start)
        self.assertEqual(before.commands[:cut], after.commands[:cut])
        self.assertNotEqual(before.commands[cut:], after.commands[cut:])

    def test_glass_cache_includes_margin_and_radius(self):
        from pymtiger.effect_pixels import _glass_blur, _blur

        _glass_blur.cache_clear()
        self.addCleanup(_glass_blur.cache_clear)
        for edge, radius in ((0, 2), (0, 2), (255, 2), (255, 3)):
            background = bytes([edge]) + bytes(64*64*4-1)
            expected = bytearray(background)
            _blur(expected, 64, 64, radius)
            self.assertEqual(_glass_blur(background, 64, 64, radius), expected)
        self.assertEqual(_glass_blur.cache_info().hits, 1)

    def test_relief_reuses_commands_without_sharing_frame_lists(self):
        from pymtiger import Drawing, Icon3D
        from pymtiger.icons3d import _draw_relief, _relief_commands

        _relief_commands.cache_clear()
        self.addCleanup(_relief_commands.cache_clear)
        icon = Icon3D("list")
        for x, y, color, size in [(2, 3, "#112233", 20), (2, 3, "#112233", 20),
                                  (4, 3, "#112233", 20), (4, 5, "#112233", 20),
                                  (4, 5, "#445566", 20), (4, 5, "#445566", 25)]:
            actual, expected = Drawing(48, 48), Drawing(48, 48)
            actual.icon(x, y, icon, color, size)
            _draw_relief(expected, x, y, icon.name, icon.paths, color, size)
            self.assertEqual(actual.commands, expected.commands)
            actual.commands.clear()
        self.assertEqual(_relief_commands.cache_info().hits, 1)

    def test_polygon_and_dashed_outline_reuse_only_geometry(self):
        for cache in (raster._polygon_mask, raster._path_mask):
            cache.cache_clear()
            self.addCleanup(cache.cache_clear)
        points = [[-2, 2.25], [15, 12], [8, 5], [3, 14]]
        for width, color, bg, dash in [(16, "#ffeeaa", 0, 2), (16, "#332211", 80, 2),
                                       (16, "#332211", 80, 3), (12, "#332211", 80, 3)]:
            size = width, 16
            actual = bytearray([bg, 0, 0, 255]) * (width*16)
            expected = actual.copy()
            raster.polygon(actual, size, points, color)
            raster.line(actual, size, points, color, 1.5, dash)
            raster._paint_runs(expected, raster._polygon_runs(size, points), color)
            for offset, alpha in raster._line_coverage(size, points, 1.5, dash):
                raster._cover(expected, offset, raster._pixel(color), alpha)
            self.assertEqual(actual, expected)
        self.assertEqual(raster._polygon_mask.cache_info().hits, 2)
        self.assertEqual(raster._path_mask.cache_info().hits, 1)

    def test_large_shapes_bypass_masks(self):
        with patch.object(raster, "_polygon_mask") as polygon, patch.object(
                raster, "_path_mask") as path:
            raster.polygon(bytearray(1024), (16, 16), [(0, 0), (200, 200), (0, 200)],
                           "#abcdef", "#123456")
            polygon.assert_not_called()
            path.assert_not_called()

    @patch.dict(os.environ, PYMTIGER_GPU="0")
    def test_changed_background_invalidates_only_one_band(self):
        cache = compositor._cached_cpu
        cache.cache_clear()
        self.addCleanup(cache.cache_clear)
        size = (512, 129)
        source = bytearray.fromhex("20000080") * (512*129)
        background = bytearray.fromhex("000000ff") * (512*129)

        def check():
            expected = background.copy()
            compositor._cpu(expected, source, size, (*size, *size, 0, 0, 133, 0))
            actual = background.copy()
            compositor.blend(actual, size, (0, 0, *size), source, size, 133)
            self.assertEqual(actual, expected)

        check()
        background[65*512*4] = 255
        check()
        self.assertEqual(cache.cache_info().hits, 1)
        source[0] = 64
        check()
        self.assertEqual(cache.cache_info().hits, 2)

    def test_ellipse_reuses_coverage_with_new_colors(self):
        cache = raster._ellipse_mask
        cache.cache_clear()
        self.addCleanup(cache.cache_clear)
        for size, color, bg in [((30, 20), "#114455", 0),
                                ((30, 20), "#ffeeaa", 80),
                                ((24, 16), "#ffeeaa", 80)]:
            actual = bytearray([bg, 0, 0, 255]) * (size[0]*size[1])
            expected = actual.copy()
            args = size, 22.25, 10.5, 12.75, 8.5
            raster.ellipse(actual, *args, color)
            raster._paint_runs(expected, raster._ellipse_runs(*args), color)
            self.assertEqual(actual, expected)
        self.assertEqual(cache.cache_info().hits, 1)
