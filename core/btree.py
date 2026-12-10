"""Genuine B-Tree of minimum degree t (CLRS).

Every node except the root holds t-1 .. 2t-1 sorted keys; a full node is
split on the way down during insertion, so the tree stays balanced.
Search uses a hand-written binary search inside each node so that key
comparisons can be counted the same way as in the BST.
"""
from bisect import bisect_left


class Node:
    __slots__ = ("keys", "values", "children")

    def __init__(self):
        self.keys, self.values, self.children = [], [], []


class BTree:
    def __init__(self, t=3):
        if t < 2:
            raise ValueError("minimum degree t must be at least 2")
        self.t, self.root, self.size = t, Node(), 0

    def _find(self, node, key):
        """Binary search in one node: (index, found, comparisons)."""
        lo, hi, comparisons = 0, len(node.keys), 0
        while lo < hi:
            mid = (lo + hi) // 2
            comparisons += 1
            if key == node.keys[mid]:
                return mid, True, comparisons
            if key < node.keys[mid]:
                hi = mid
            else:
                lo = mid + 1
        return lo, False, comparisons

    def search(self, key):
        """Return (value or None, comparisons)."""
        node, total = self.root, 0
        while True:
            i, found, comparisons = self._find(node, key)
            total += comparisons
            if found:
                return node.values[i], total
            if not node.children:
                return None, total
            node = node.children[i]

    def search_path(self, key):
        """Return ([(node, child index taken or found index)], found)."""
        node, path = self.root, []
        while True:
            i, found, _ = self._find(node, key)
            path.append((node, i))
            if found or not node.children:
                return path, found
            node = node.children[i]

    def insert(self, key, value):
        if len(self.root.keys) == 2 * self.t - 1:
            new_root = Node()
            new_root.children = [self.root]
            self._split(new_root, 0)
            self.root = new_root
        node = self.root
        while True:
            i = bisect_left(node.keys, key)
            if i < len(node.keys) and node.keys[i] == key:
                node.values[i] = value
                return
            if not node.children:
                node.keys.insert(i, key)
                node.values.insert(i, value)
                self.size += 1
                return
            if len(node.children[i].keys) == 2 * self.t - 1:
                self._split(node, i)
                if key == node.keys[i]:
                    node.values[i] = value
                    return
                if key > node.keys[i]:
                    i += 1
            node = node.children[i]

    def _split(self, parent, i):
        """Split full child i; its median key moves up into parent."""
        t, full, right = self.t, parent.children[i], Node()
        parent.keys.insert(i, full.keys[t - 1])
        parent.values.insert(i, full.values[t - 1])
        parent.children.insert(i + 1, right)
        right.keys, full.keys = full.keys[t:], full.keys[:t - 1]
        right.values, full.values = full.values[t:], full.values[:t - 1]
        if full.children:
            right.children = full.children[t:]
            full.children = full.children[:t]

    def height(self):
        node, height = self.root, 1
        while node.children:
            node, height = node.children[0], height + 1
        return height

    def node_count(self):
        stack, count = [self.root], 0
        while stack:
            node = stack.pop()
            count += 1
            stack.extend(node.children)
        return count
