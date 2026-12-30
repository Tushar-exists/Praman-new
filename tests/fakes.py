import numpy as np

from praman.data import Passage
from praman.index import Index
from praman.models import Span
from praman.pipeline import Praman, Settings

PASSAGES = [
    Passage("a", "Delhi Metro", "The Delhi Metro opened in 2002 and carries millions of people."),
    Passage("b", "Mumbai", "Mumbai local trains began running in 1853."),
    Passage("c", "Chai", "Chai is tea boiled with milk, sugar and spices."),
]
TOPICS = (("metro", "मेट्रो"), ("mumbai", "मुंबई"), ("chai", "चाय"))


class FakeEmbedder:
    def passages(self, texts):
        return np.stack([self.question(t) for t in texts])

    def question(self, text):
        vector = np.array([any(w in text.lower() for w in t) for t in TOPICS], dtype="float32")
        return vector / max(1, np.linalg.norm(vector))


class FakeReranker:
    def __init__(self):
        self.batches = []

    def scores(self, question, texts):
        self.batches.append(len(texts))
        wanted = FakeEmbedder().question(question)
        return [float(wanted @ FakeEmbedder().question(t)) for t in texts]


class FakeReader:
    def read(self, question, texts):
        spans = []
        for text in texts:
            at = text.find("2002") if "etro" in question else -1
            spans.append(Span(at - 1, at + 4, 5.0) if at >= 0 else Span(0, 3, -5.0))
        return spans


def make_praman(**settings) -> Praman:
    index = Index.build(PASSAGES, FakeEmbedder())
    return Praman(index, FakeEmbedder(), FakeReranker(), FakeReader(), Settings(**settings))


class FakeWriter:
    def answer(self, question, passages):
        return "It costs 2002 rupees [1]." if "etro" in question else None

    def questions(self, passages):
        return []
