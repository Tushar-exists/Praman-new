"""The user's own language model: what it writes is checked, and its key goes nowhere."""

import json

import httpx
import pytest

from praman import engine as engine_module
from praman.search.graph import Graph
from praman.writer import ModelChoice, Writer

from .test_evals import finish

CHOICE = {"provider": "openai", "model": "any", "api_key": "sk-secret"}
CREW = "Ada Obi leads the Apollo team. The Apollo team works in Lagos."


@pytest.fixture
def language_model(monkeypatch):
    """Stands in for the provider. Set `reply` to a function from the message to an object."""

    class Provider:
        calls = []
        reply = staticmethod(lambda text: {})

        def answer(self, request):
            body = json.loads(request.content)
            self.calls.append((request, body))
            made = json.dumps(self.reply(body["messages"][-1]["content"]))
            if "anthropic" in str(request.url):
                return httpx.Response(200, json={"content": [{"type": "text", "text": made}]})
            return httpx.Response(200, json={"choices": [{"message": {"content": made}}]})

    provider = Provider()
    provider.calls = []
    monkeypatch.setattr(
        engine_module,
        "Writer",
        lambda choice, url: Writer(choice, url, httpx.MockTransport(provider.answer)),
    )
    return provider


@pytest.fixture
def key(new_key, upload):
    key = new_key()
    upload(key, "crew.md", CREW)
    return key


def links(*found):
    names = ("passage", "from", "relation", "to")
    return {"links": [dict(zip(names, link, strict=True)) for link in found]}


def test_a_graph_keeps_only_links_whose_ends_are_in_the_passage(client, key, language_model):
    language_model.reply = lambda text: links(
        (1, "Ada Obi", "leads", "Apollo team"),
        (1, "the APOLLO team", "works in", "Lagos"),
        (1, "Ada Obi", "born in", "Paris"),
        (9, "Ada Obi", "leads", "Lagos"),
        (1, "Lagos", "is", "Lagos"),
    )
    before = client.get("/v1/graph", headers=key).json()
    assert (before["things"], before["calls"]) == (0, 1)
    assert client.post("/v1/graph", json=CHOICE, headers=key).status_code == 202
    assert finish(client, key)["state"] == "done"
    graph = client.get("/v1/graph", headers=key).json()
    assert (graph["things"], graph["links"], graph["unread"]) == (4, 2, 0)
    ada = next(t for t in graph["shown"]["things"] if t["name"] == "Ada Obi")
    [link] = client.get(f"/v1/graph/things/{ada['id']}", headers=key).json()
    assert link["text"] == CREW and link["target"] == "Apollo team"


def test_the_graph_switch_works_only_with_a_graph(client, key, language_model):
    only_graph = {"words": False, "meaning": False, "graph": True}
    assert client.post("/v1/settings", json=only_graph, headers=key).status_code == 422
    language_model.reply = lambda text: links((1, "Ada Obi", "leads", "Apollo team"))
    client.post("/v1/graph", json=CHOICE, headers=key)
    finish(client, key)
    assert client.post("/v1/settings", json=only_graph, headers=key).status_code == 201
    reply = client.post("/v1/ask", json={"question": "Who is Ada Obi?"}, headers=key).json()
    assert "graph" in reply["timings_ms"] and reply["sources"][0]["ranks"]["graph"] == 1
    reply = client.post("/v1/ask", json={"question": "Who is Bob?"}, headers=key).json()
    assert reply["reason"] == "search_skipped" and "graph" in reply["skipped"]


def test_a_new_document_reads_only_its_own_passages(client, key, language_model, upload):
    language_model.reply = lambda text: links((1, "Ada Obi", "leads", "Apollo team"))
    client.post("/v1/graph", json=CHOICE, headers=key)
    finish(client, key)
    document = upload(key, "more.md", "Lagos is a city.").json()["id"]
    assert client.get("/v1/graph", headers=key).json()["unread"] == 1
    client.post("/v1/graph", json=CHOICE, headers=key)
    finish(client, key)
    assert "Ada Obi" not in language_model.calls[-1][1]["messages"][-1]["content"]
    client.delete(f"/v1/documents/{document}", headers=key)
    assert client.get("/v1/graph", headers=key).json()["links"] == 1


def test_deleting_a_document_deletes_its_names_too(client, key, language_model, engine):
    language_model.reply = lambda text: links((1, "Ada Obi", "leads", "Apollo team"))
    client.post("/v1/graph", json=CHOICE, headers=key)
    finish(client, key)
    names = "select count(*) from things"
    assert engine.store.links._db.number(names) == 2
    [document] = client.get("/v1/documents", headers=key).json()
    client.delete(f"/v1/documents/{document['id']}", headers=key)
    assert engine.store.links._db.number(names) == 0


def test_two_steps_reach_a_passage_that_one_step_does_not():
    graph = Graph({1: "Ada Obi", 2: "Apollo team", 3: "Lagos"}, [(1, 2, 0), (2, 3, 1)])
    ada = graph.named("Where does Ada Obi work?")
    assert ada == {1}
    assert graph.search(ada, 1, 10) == [0]
    assert graph.search(ada, 2, 10) == [0, 1]


def test_a_link_of_a_neighbour_counts_for_less_than_a_direct_one():
    """NASA has ten links. The last thing it links to has one more, in passage 0, and that once came
    before the passages that name NASA itself."""
    links = [(1, thing, thing) for thing in range(2, 12)] + [(11, 12, 0)]
    links += [(thing, 20 + extra, 50) for thing in range(2, 11) for extra in range(3)]
    graph = Graph({1: "NASA"} | {thing: f"thing {thing}" for thing in range(2, 30)}, links)
    found = graph.search(graph.named("What is NASA?"), 2, 100)
    assert all(found.index(direct) < found.index(0) for direct in range(2, 12))


def test_a_passage_that_two_named_things_share_comes_first():
    names = {1: "एडा", 2: "東京", 3: "x", 4: "y", 5: "z"}
    graph = Graph(names, [(1, 3, 0), (2, 4, 1), (1, 5, 2), (2, 5, 2)])
    things = graph.named("एडा 東京")
    assert things == {1, 2}
    assert graph.search(things, 1, 10)[0] == graph.search(things, 2, 10)[0] == 2


def test_links_in_a_circle_end():
    graph = Graph({1: "a", 2: "b", 3: "c"}, [(1, 2, 0), (2, 3, 1), (3, 1, 2)])
    assert sorted(graph.search({1}, 2, 10)) == [0, 1, 2]


def test_the_graph_page_counts_links_at_both_ends(client, key, language_model):
    language_model.reply = lambda text: links(
        (1, "Ada Obi", "leads", "Apollo team"), (1, "Apollo team", "works in", "Lagos")
    )
    client.post("/v1/graph", json=CHOICE, headers=key)
    finish(client, key)
    things = client.get("/v1/graph", headers=key).json()["shown"]["things"]
    assert [(t["name"], t["links"]) for t in things] == [
        ("Apollo team", 2),
        ("Ada Obi", 1),
        ("Lagos", 1),
    ]
    found = client.get("/v1/graph?search=LAGOS", headers=key).json()["shown"]["things"]
    assert [t["name"] for t in found] == ["Lagos"]


def test_written_questions_are_checked(client, key, language_model):
    language_model.reply = lambda text: {"question": "Who leads the team?", "answer": "Ada Obi"}
    client.post("/v1/questions/write", json=CHOICE, headers=key)
    assert finish(client, key)["state"] == "done"
    [made] = client.get("/v1/questions", headers=key).json()
    assert (made["answer"], made["written_by"]) == ("Ada Obi", "model")
    language_model.reply = lambda text: {"question": "Who leads?", "answer": "Bob"}
    client.post("/v1/questions/write", json=CHOICE, headers=key)
    assert "no question" in finish(client, key)["error"]


def test_the_model_key_is_never_kept(tmp_path, client, key, language_model, caplog):
    client.post("/v1/graph", json=CHOICE, headers=key)
    finish(client, key)
    request, _ = language_model.calls[0]
    assert request.headers["authorization"] == "Bearer sk-secret"
    kept = b"".join(file.read_bytes() for file in tmp_path.glob("praman.db*"))
    assert b"sk-secret" not in kept and "sk-secret" not in caplog.text
    assert "sk-secret" not in str(client.get("/v1/jobs", headers=key).json())


def test_claude_is_called_in_its_own_format(client, key, language_model):
    client.post("/v1/graph", json=CHOICE | {"provider": "anthropic"}, headers=key)
    assert finish(client, key)["state"] == "done"
    request, body = language_model.calls[0]
    assert request.url == "https://api.anthropic.com/v1/messages"
    assert request.headers["x-api-key"] == "sk-secret" and body["system"]


def test_only_known_addresses_are_called():
    with pytest.raises(Exception, match="Choose a provider"):
        Writer(ModelChoice(provider="http://10.0.0.1"))


def test_a_refused_model_key_is_explained():
    deny = httpx.MockTransport(lambda request: httpx.Response(401))
    with pytest.raises(Exception, match="did not accept"):
        Writer(ModelChoice(provider="openai", api_key="bad"), transport=deny).models()
