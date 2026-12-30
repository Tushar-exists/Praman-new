"""Knowledge graph search: starts from the things a question names and follows their links."""

from collections import defaultdict

from .words import tokens


def same_as(name: str) -> str:
    """Two names that give the same string are the same thing."""
    return " ".join(tokens(name))


class Graph:
    def __init__(self, names: dict[int, str], links: list[tuple[int, int, int]]):
        """`links` holds (thing, thing, passage position)."""
        self._links = defaultdict(list)
        for source, target, passage in links:
            self._links[source].append((target, passage))
            self._links[target].append((source, passage))
        self._names = {tuple(tokens(names[thing])): thing for thing in self._links}
        self._longest = max(map(len, self._names), default=0)

    def __bool__(self) -> bool:
        return bool(self._links)

    def named(self, question: str) -> set[int]:
        """The things in a question. The longest name wins: "Apollo 11", not "Apollo"."""
        words, found, at = tokens(question), set(), 0
        while at < len(words):
            for size in range(self._longest, 0, -1):
                thing = self._names.get(tuple(words[at : at + size]))
                if thing is not None:
                    found.add(thing)
                    at += size - 1
                    break
            at += 1
        return found

    def search(self, things: set[int], steps: int, k: int) -> list[int]:
        """The passages behind the links, best first. A link counts for less when it is further
        away, or when its thing has many others: "NASA" links to everything and says little."""
        scores: dict[int, float] = defaultdict(float)
        near, seen = things, set(things)
        for step in range(1, steps + 1):
            reached = set()
            for thing in near:
                for other, passage in self._links[thing]:
                    scores[passage] += 1 / (step * len(self._links[thing]))
                    reached.add(other)
            near = reached - seen
            seen |= reached
        return sorted(scores, key=lambda passage: (-scores[passage], passage))[:k]
