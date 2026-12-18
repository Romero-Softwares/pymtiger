"""Ensaio opcional, sem credenciais ou serviços externos."""
from pathlib import Path
from tempfile import TemporaryDirectory

import mitsuba as mi
import numpy as np
import pandas as pd
import trimesh
from openpyxl import Workbook, load_workbook
from reportlab.pdfgen.canvas import Canvas

from pymtiger import Scene3D, Sample
from pymtiger.insights import array, dataframe, report
from pymtiger.offline import load_mesh, render


def main():
    mi.set_variant("scalar_rgb")
    with TemporaryDirectory() as folder:
        root = Path(folder)
        samples = [Sample(i, i, "=A1") for i in range(3)]
        assert array(samples, np).shape == (3, 2)
        assert dataframe(samples, pd).value.mean() == 1
        book = Workbook()
        pdf = root / "report.pdf"
        report(samples, workbook=book, canvas=Canvas(str(pdf)))
        book.save(root / "report.xlsx")
        assert load_workbook(root / "report.xlsx").active["A2"].data_type == "s"
        assert pdf.read_bytes().startswith(b"%PDF")
        mesh = trimesh.creation.box()
        for ext in ("obj", "glb", "gltf"):
            path = root / ("box." + ext)
            mesh.export(path)
            shape = load_mesh(path, trimesh)
            assert len(shape.faces) == 12
        scene = Scene3D(distance=3)
        scene.add(shape)
        sky = root / "sky.exr"
        mi.Bitmap(np.ones((8, 16, 3), dtype=np.float32)).write(str(sky))
        img = root / "color.png"
        mi.Bitmap(np.full((8, 8, 3), 150, dtype=np.uint8)).write(str(img))
        frame = np.array(render(scene, mi, width=32, height=24, spp=4, hdri=sky, textures={0: img}))
        assert frame.shape == (24, 32, 3) and np.isfinite(frame).all() and frame.std() > 0
        print("PDF XLSX NumPy Pandas OBJ GLB glTF HDRI PBR OK")


if __name__ == "__main__":
    main()
