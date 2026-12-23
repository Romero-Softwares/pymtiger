import unittest

from pymtiger.ui import Label, Row


class ResponsiveWeightedGridTests(unittest.TestCase):
    def arrange(self, width):
        row = Row(Label("A"), Label("B"), min_width=160, gap=12, weights=(1, 2))
        boxes = []
        row.arrange(0, 0, width, boxes)
        return boxes

    def test_grid_stacks_when_columns_fall_below_minimum_width(self):
        narrow = self.arrange(331)
        wide = self.arrange(332)

        self.assertEqual([box[2] for box in narrow], [0, 50])
        self.assertEqual([box[2] for box in wide], [0, 0])
        self.assertEqual([box[3] for box in wide], [160, 160])

    def test_weights_share_only_the_width_above_the_minimum(self):
        boxes = self.arrange(500)

        self.assertEqual([(box[1], box[3]) for box in boxes], [(0, 216), (228, 272)])
        self.assertEqual(boxes[0][1] + boxes[0][3] + 12, boxes[1][1])
        self.assertEqual(boxes[-1][1] + boxes[-1][3], 500)


if __name__ == "__main__":
    unittest.main()
