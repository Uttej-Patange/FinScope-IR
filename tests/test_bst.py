import random

from core.bst import BST


def test_bst_search_and_order_property():
    words = [f"w{i:04d}" for i in range(500)]
    random.Random(1).shuffle(words)
    tree = BST()
    for w in words:
        tree.insert(w, len(w))
    assert tree.size == 500
    assert tree.search("w0042")[0] == 5
    assert tree.search("missing")[0] is None
    stack = [tree.root]
    while stack:
        node = stack.pop()
        if node.left:
            assert node.left.key < node.key
            stack.append(node.left)
        if node.right:
            assert node.right.key > node.key
            stack.append(node.right)


def test_sorted_insertion_degenerates():
    tree = BST()
    for i in range(100):
        tree.insert(f"{i:03d}", None)
    assert tree.height() == 100
