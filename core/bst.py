"""Genuine (unbalanced) Binary Search Tree: one key per node.

Comparisons are counted as three-way key comparisons, one per node
visited. Iterative code, so a degenerate tree cannot hit the recursion
limit.
"""


class Node:
    __slots__ = ("key", "value", "left", "right")

    def __init__(self, key, value):
        self.key, self.value = key, value
        self.left = self.right = None


class BST:
    def __init__(self):
        self.root, self.size = None, 0

    def insert(self, key, value):
        if self.root is None:
            self.root, self.size = Node(key, value), 1
            return
        node = self.root
        while True:
            if key == node.key:
                node.value = value
                return
            side = "left" if key < node.key else "right"
            child = getattr(node, side)
            if child is None:
                setattr(node, side, Node(key, value))
                self.size += 1
                return
            node = child

    def search(self, key):
        """Return (value or None, comparisons)."""
        node, comparisons = self.root, 0
        while node is not None:
            comparisons += 1
            if key == node.key:
                return node.value, comparisons
            node = node.left if key < node.key else node.right
        return None, comparisons

    def search_path(self, key):
        """Return ([visited nodes], found)."""
        node, path = self.root, []
        while node is not None:
            path.append(node)
            if key == node.key:
                return path, True
            node = node.left if key < node.key else node.right
        return path, False

    def height(self):
        level, height = ([self.root] if self.root else []), 0
        while level:
            height += 1
            level = [c for n in level for c in (n.left, n.right) if c]
        return height
