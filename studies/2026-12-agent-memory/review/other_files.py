"""Stream a hypothetical file index in first-parent order. No target or message enters it."""

from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations

if __package__:
    from .file_calendar import ORDINARY, decode
else:
    from file_calendar import ORDINARY, decode

WIDTH = 1024
LIMIT = 20
PLANS = ("base", "one", "five", "read")


def affected(changes):
    return {n // 25 for n in changes}


class Window:
    """Previous 1024 positions, including positions contributing no relationships."""

    def __init__(self):
        self.samples = {}
        self.history = defaultdict(set)
        self.index = 0

    def advance(self, size, current):
        i = self.index
        for path in self.samples.pop(i - WIDTH, ()):
            self.history[path].remove(i - WIDTH)
        if i and size <= LIMIT:
            self.samples[i] = tuple(current)
            for path in current:
                self.history[path].add(i)
        self.index += 1

    def choose(self, seeds, live):
        # Path IDs are in byte-hash order. The relative order does not depend on later paths.
        best = {}
        for p in seeds:
            past = self.history.get(p, ())
            if len(past) < 2:
                continue
            common = Counter(q for i in past for q in self.samples[i])
            for q, count in common.items():
                if count >= 2 and q not in seeds and q in live:
                    union = len(past) + len(self.history[q]) - count
                    score = (Fraction(count, union), count, -q)
                    if q not in best or score > best[q]:
                        best[q] = score
        return tuple(sorted(best, key=best.get, reverse=True)[:5])


class Office:
    """Postings for previously offered records only. Expire on the first non-file state."""

    def __init__(self):
        self.window = Window()
        self.starts = {}
        self.index = defaultdict(lambda: [[], [], []])

    def before(self, updated):
        sources = updated & self.starts.keys()
        neighbors = self.window.choose(sources, self.starts)
        a, b, c = set(), set(), set()
        for p in sources:
            if p in self.index:
                existing, first, more = self.index[p]
                a.update(existing)
                b.update(first)
                c.update(more)
        d = set(a)
        for p in neighbors:
            if p in self.index:
                d.update(self.index[p][0])
        b.update(a)
        c.update(b)
        return neighbors, {k: sorted(v, reverse=True) for k, v in zip(PLANS, (a, b, c, d))}

    def commit(self, transitions, offer, inspect=False):
        w = self.window
        touched = set()
        for p, old, new in map(decode, transitions):
            assert (old in ORDINARY) == (p in self.starts)
            if new in ORDINARY:
                self.starts.setdefault(p, w.index)
                touched.add(p)
            else:
                self.starts.pop(p, None)
                self.index.pop(p, None)
        others = w.choose(touched, self.starts) if offer or inspect else ()
        if offer:
            for j, group in enumerate((touched, others[:1], others[1:])):
                for path in group:
                    self.index[path][j].append(w.index)
        w.advance(len(transitions), touched)
        return tuple(sorted(touched)), others


def intervals(changes):
    """For retrospective ceilings only. Never passed to Office or Window."""
    spans = defaultdict(list)
    first = {}
    for i, actions in enumerate(changes):
        for p, lhs, rhs in map(decode, actions):
            first.setdefault(p, i)
            if rhs in ORDINARY and lhs not in ORDINARY:
                spans[p].append([i, len(changes)])
            elif lhs in ORDINARY and rhs not in ORDINARY:
                spans[p][-1][1] = i
    return first, spans


def ceiling(i, j, paths, interval, starts):
    first, spans = interval
    assert j < i
    seen = {p for p in paths if first[p] <= j}
    active = {p for p in seen if any(start <= j < end for start, end in spans[p])}
    steady = {p for p in active if any(start <= j and end >= i for start, end in spans[p])}
    assert steady == {p for p in paths if p in starts and starts[p] <= j}
    return seen, active, steady


def brute(window, live, origins):
    # Independent set-based enumeration for the fixture tests.
    seen = Counter()
    pairs = Counter()
    for i, files in window:
        if i == 0 or len(files) > LIMIT:
            continue
        seen.update(files)
        pairs.update(combinations(sorted(files), 2))
    scores = {}
    for x in origins:
        for y in set(live) - origins:
            n = pairs[tuple(sorted((x, y)))]
            if n >= 2:
                k = (Fraction(n, seen[x] + seen[y] - n), n, -y)
                scores[y] = max(scores.get(y, k), k)
    return tuple(sorted(scores, key=scores.get, reverse=True)[:5])


def tests():
    # A previous pair, a single occurrence, same path deletion, and reopening.
    def event(add=(), edit=(), remove=()):
        return sorted(
            [25 * p + 1 for p in add] + [25 * p + 6 for p in edit] + [25 * p + 5 for p in remove]
        )

    b = Office()
    changes = [
        event((1, 2, 3)),
        event(edit=(1, 2, 3)),
        event(edit=(1, 2)),
        event(edit=(1,)),
        event(remove=(2,)),
        event((2,)),
        event(edit=(2,)),
    ]
    for i, x in enumerate(changes):
        if i == 2:
            assert b.window.choose({1}, b.starts) == ()  # the root never votes
        if i == 4:
            assert b.before({2}) == ((1,), dict(base=[], one=[3], five=[3], read=[3]))
            assert ceiling(i, 3, {2}, intervals(changes), b.starts) == ({2}, {2}, {2})
        if i == 6:
            assert b.before({2})[1] == dict(base=[], one=[], five=[], read=[3])
            assert ceiling(i, 3, {2}, intervals(changes), b.starts) == ({2}, {2}, set())
        b.commit(x, i == 3)

    window = Window()
    samples = []
    for i in range(2049):
        c = set(range(25)) if i % 5 == 0 else {(i * i + j * 11) % 43 for j in range(i % 14)}
        if i in (27, 115, 1023, 1024, 1025, 1026, 1119, 2048):
            surface = set(range(i % 11 + 1))
            assert window.choose(surface, range(43)) == brute(samples[-WIDTH:], range(43), surface)
        window.advance(len(c), c)
        samples.append((i, c))
    # First association falls outside the window exactly after processing 1025.
    w = Window()
    w.advance(0, ())
    w.advance(2, (0, 1))
    w.advance(2, (0, 1))
    for _ in range(1022):
        w.advance(0, ())
    assert w.index == 1025 and w.choose({1}, {0, 1}) == (0,)
    w.advance(0, ())
    assert w.choose({1}, {0, 1}) == ()


if __name__ == "__main__":
    tests()
    print("Checked prefix, association, removal and reappearance")
