import random

from core.btree import BTree


def _check(node, t, is_root, depth, leaf_depths):
    assert node.keys == sorted(node.keys)
    if not is_root:
        assert t - 1 <= len(node.keys) <= 2 * t - 1
    if node.children:
        assert len(node.children) == len(node.keys) + 1
        for child in node.children:
            _check(child, t, False, depth + 1, leaf_depths)
    else:
        leaf_depths.add(depth)


def test_btree_invariants_and_search():
    for t in (2, 3, 5):
        words = [f"w{i:04d}" for i in range(1000)]
        random.Random(t).shuffle(words)
        tree = BTree(t)
        for w in words:
            tree.insert(w, w.upper())
        depths = set()
        _check(tree.root, t, True, 1, depths)
        assert len(depths) == 1          # balanced: all leaves same depth
        assert tree.size == 1000
        assert tree.search("w0999")[0] == "W0999"
        assert tree.search("nope")[0] is None
