import importlib.util
import unittest
from pathlib import Path

MODULE=Path(__file__).with_name("double_door_five_anchor.py")
spec=importlib.util.spec_from_file_location("door_model",MODULE)
door=importlib.util.module_from_spec(spec); spec.loader.exec_module(door)

HORIZONTAL={"P1":[0,0],"P2":[100,0],"P3":[200,0],"P4":[0,100],"P5":[200,100]}
VERTICAL={"P1":[0,0],"P2":[0,100],"P3":[0,200],"P4":[-100,0],"P5":[-100,200]}

class FiveAnchorDoorTests(unittest.TestCase):
    def test_horizontal_canonical_door(self):
        report=door.validate(HORIZONTAL)
        self.assertTrue(all(report["checks"].values()))
        self.assertAlmostEqual(report["measurements"]["leaf_length_px"],100)
        svg=door.svg_for(report)
        self.assertEqual(svg.count("<path"),2); self.assertEqual(svg.count("<line"),2)

    def test_vertical_orientation_is_valid(self):
        report=door.validate(VERTICAL)
        self.assertTrue(all(report["checks"].values()))
        self.assertAlmostEqual(report["measurements"]["leaf_length_px"],100)

    def test_rotation_and_uniform_scale(self):
        transformed={k:[-v[1]*2.5+37,v[0]*2.5-19] for k,v in HORIZONTAL.items()}
        report=door.validate(transformed)
        self.assertAlmostEqual(report["measurements"]["leaf_length_px"],250)

    def test_translation(self):
        transformed={k:[v[0]+37,v[1]-19] for k,v in HORIZONTAL.items()}
        self.assertTrue(all(door.validate(transformed)["checks"].values()))

    def test_bad_midpoint_rejected(self):
        bad={k:list(v) for k,v in HORIZONTAL.items()}; bad["P2"]=[101,0]
        with self.assertRaisesRegex(ValueError,"midpoint"): door.validate(bad)

    def test_mirror_symmetry_violation_rejected(self):
        bad={k:list(v) for k,v in HORIZONTAL.items()}; bad["P5"]=[199,100]
        with self.assertRaisesRegex(ValueError,"symmetry"): door.validate(bad)

    def test_arc_radius_mismatch_rejected(self):
        bad={k:list(v) for k,v in HORIZONTAL.items()}; bad["P4"]=[0,90]; bad["P5"]=[200,90]
        with self.assertRaisesRegex(ValueError,"radii"): door.validate(bad)

    def test_non_quarter_turn_rejected(self):
        bad={k:list(v) for k,v in HORIZONTAL.items()}
        bad["P4"]=[70.710678,70.710678]; bad["P5"]=[129.289322,70.710678]
        with self.assertRaisesRegex(ValueError,"quarter-turn"): door.validate(bad)

if __name__=="__main__": unittest.main(verbosity=2)

# Regression check: public-runner lifecycle writes one file per event.
