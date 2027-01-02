from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import numpy as np
import pytest

from praman.models import Embedder
from praman.search.meaning import nearest


def some_vectors(count: int) -> np.ndarray:
    rows = np.random.default_rng(0).normal(size=(count, 384)).astype("float32")
    return rows / np.linalg.norm(rows, axis=1, keepdims=True)


def test_the_closest_passage_comes_first():
    vectors = np.array([[1, 0], [0, 1], [0.6, 0.8]], dtype="float32")
    assert nearest(vectors, np.array([0, 1], dtype="float32"), 2) == [1, 2]


def test_an_empty_library_finds_nothing():
    assert nearest(np.array([]), np.ones(384, dtype="float32"), 5) == []


def test_copies_of_a_passage_stay_in_the_order_of_the_documents():
    vectors = some_vectors(1003)
    vectors[::7] = vectors[0]
    copies = list(range(0, 1003, 7))
    for question in vectors[1:20]:
        found = nearest(vectors, question, len(vectors))
        assert [i for i in found if i % 7 == 0] == copies


@pytest.mark.parametrize("damage", [np.nan, np.inf, -np.inf])
def test_a_damaged_vector_is_never_found_and_hides_nothing(damage):
    vectors = some_vectors(20)
    question = vectors[3].copy()
    vectors[5] = damage
    found = nearest(vectors, question, 20)
    assert found[0] == 3 and sorted(found) == [i for i in range(20) if i != 5]


def test_a_damaged_question_finds_nothing():
    assert nearest(some_vectors(5), np.full(384, np.nan, dtype="float32"), 5) == []


def test_vectors_of_another_size_are_an_error():
    with pytest.raises(ValueError):
        nearest(some_vectors(5), np.ones(768, dtype="float32"), 5)


def test_requests_at_the_same_time_get_their_own_answers():
    vectors = some_vectors(10_000)
    with ThreadPoolExecutor(8) as pool:
        found = list(pool.map(lambda i: nearest(vectors, vectors[i], 100)[0], range(200)))
    assert found == list(range(200))


def embedder(value: float) -> tuple[Embedder, list[str]]:
    """The real class on a stand-in network: each text has two tokens and one filled-up place."""
    seen = []

    def run(texts):
        seen.extend(texts)
        for i in reversed(range(len(texts))):  # a network sorts by length, so not in order
            tokens = np.array([[3, i], [3, i], [99, 99]], dtype="float32") * value
            yield i, SimpleNamespace(attention_mask=[1, 1, 0]), (tokens,)

    made = Embedder.__new__(Embedder)
    made._network = SimpleNamespace(run=run)  # pyright: ignore
    return made, seen


def test_the_model_gets_its_prefixes_and_gives_vectors_of_length_one():
    model, seen = embedder(1)
    vectors = model.passages(["a", "b"])
    assert np.allclose(vectors, [[1, 0], np.array([3, 1]) / np.sqrt(10)])
    model.question("c")
    assert seen == ["passage: a", "passage: b", "query: c"]


@pytest.mark.parametrize("value", [np.nan, np.inf, 0])
def test_a_vector_that_cannot_be_used_is_never_saved(value):
    model, _ = embedder(value)
    with pytest.raises(ValueError, match="can't be used"):
        model.passages(["a"])
