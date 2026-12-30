"""The loader and the self-contained model folders."""
import math
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

import mujoco as mj
import numpy as np

import orchestra_menagerie as om
from orchestra_menagerie._data import MODELS_DIR, ROOT
from orchestra_menagerie.generator.package import VIEWS, readme, scene
from helpers import assert_stable


class Packages(unittest.TestCase):
    def test_layout(self):
        folders = {d.name for d in MODELS_DIR.iterdir() if d.is_dir()}
        self.assertEqual(folders, set(om.names()))
        self.assertEqual(folders, set(VIEWS))
        license_text = (ROOT.parent/"LICENSE").read_text(encoding="utf8")
        for name in om.names():
            with self.subTest(name=name):
                folder = om.get(name).path
                self.assertEqual({p.name for p in folder.iterdir()},
                                 {"README.md", "LICENSE", "CHANGELOG.md", "scene.xml",
                                  f"{name}.xml", f"{name}.png"})
                self.assertEqual((folder/"README.md").read_text(encoding="utf8"), readme(name))
                self.assertEqual((folder/"scene.xml").read_text(encoding="utf8"), scene(name))
                self.assertEqual((folder/"LICENSE").read_text(encoding="utf8"), license_text)
                files = [e.attrib["file"] for e in ET.parse(folder/"scene.xml").iter() if "file" in e.attrib]
                self.assertEqual(files, [f"{name}.xml"])
                self.assertFalse(any("file" in e.attrib for e in ET.parse(folder/f"{name}.xml").iter()))

    def test_copied_folder(self):
        # The two XML files work on their own, outside the repository.
        with TemporaryDirectory() as scratch:
            for name in om.names():
                with self.subTest(name=name):
                    folder = Path(scratch)/name
                    folder.mkdir()
                    for entry in (name, "scene"):
                        shutil.copy(om.get(name).xml(entry), folder)
                    raw = mj.MjModel.from_xml_path(str(folder/f"{name}.xml"))
                    preview = mj.MjModel.from_xml_path(str(folder/"scene.xml"))
                    self.assertEqual(raw.joint("root").type[0], mj.mjtJoint.mjJNT_FREE)
                    self.assertEqual((raw.nu, raw.nlight), (0, 0))
                    self.assertLess(raw.opt.gravity[2], -9.)
                    self.assertEqual(preview.opt.timestep, raw.opt.timestep)
                    self.assertGreater(preview.nlight, 0)
                    np.testing.assert_array_equal(preview.body_mass, raw.body_mass)
                    np.testing.assert_array_equal(preview.opt.gravity, np.zeros(3))
                    d = mj.MjData(preview)
                    mj.mj_step(preview, d, nstep=math.ceil(.1/preview.opt.timestep))
                    assert_stable(d)

    def test_loader(self):
        for bad in (lambda: om.get("../catalog"), lambda: om.get("tuba").xml("../trumpet/trumpet")):
            with self.assertRaises(ValueError):
                bad()
        self.assertGreater(om.load("trumpet").nlight, 0)
        self.assertEqual(om.load("trumpet", "trumpet").nlight, 0)
        # Every spec is a fresh copy.
        spec = om.get("trumpet").spec()
        spec.option.gravity[:] = [0., 0., -1.]
        self.assertEqual(spec.compile().opt.gravity[2], -1.)
        self.assertLess(om.load("trumpet", "trumpet").opt.gravity[2], -9.)

    def test_browsing_needs_no_dependencies(self):
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import orchestra_menagerie as om; "
                "assert all(om.get(n).xml().is_file() for n in om.names()); "
                "assert not {'mujoco', 'numpy'} & sys.modules.keys()")
        subprocess.run([sys.executable, "-I", "-B", "-S", "-c", code, str(ROOT.parent)], check=True)
