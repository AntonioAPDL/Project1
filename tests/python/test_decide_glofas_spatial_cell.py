"""Only new geographic decision logic; native map decoders are unchanged."""
import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[2]/'scripts/decide_glofas_spatial_cell.py'
spec = importlib.util.spec_from_file_location('cell_decision', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SpatialDecisionTests(unittest.TestCase):
    def test_reverse_links_and_pit(self):
        values = [[2, 1, None], [5, 4, None], [None, None, None]]
        cells, edge, missing = module.contributors(values, (1, 0))
        self.assertEqual(cells, [(0, 0), (0, 1), (1, 0), (1, 1)])
        self.assertTrue(edge)
        self.assertTrue(missing)  # Unknown coastal support is not certified closed.

    def test_cycle_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'cycle'):
            module.contributors([[6, 4]], (0, 0))

    def test_area_alone_cannot_choose(self):
        rows = [dict(boundary_case='base', cell_id='area_match', relative_area_error=0,
                     known_support_IoU=.1),
                dict(boundary_case='base', cell_id='basin_match', relative_area_error=.1,
                     known_support_IoU=.6)]
        self.assertIsNone(module.unanimous_candidate(rows))

    def test_boundary_disagreement_cannot_choose(self):
        rows = [dict(boundary_case='base', cell_id='A', relative_area_error=.1, known_support_IoU=.6),
                dict(boundary_case='base', cell_id='B', relative_area_error=.3, known_support_IoU=.2),
                dict(boundary_case='alternative', cell_id='A', relative_area_error=.3, known_support_IoU=.2),
                dict(boundary_case='alternative', cell_id='B', relative_area_error=.1, known_support_IoU=.6)]
        self.assertIsNone(module.unanimous_candidate(rows))
        rows[2].update(relative_area_error=.1, known_support_IoU=.6)
        rows[3].update(relative_area_error=.3, known_support_IoU=.2)
        self.assertEqual(module.unanimous_candidate(rows), 'A')


if __name__ == '__main__':
    unittest.main()
