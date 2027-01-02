"""The switches of a key, and the rules they must follow."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Switches(BaseModel):
    """What the owner can change. Unknown names are refused, so nobody sets a switch that does
    nothing."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    words: bool = True
    meaning: bool = True
    graph: bool = False
    graph_steps: Literal[1, 2] = 2
    rerank: bool = True
    compare: int = Field(default=20, ge=10, le=50)  # passages the reranker reads
    second_look: bool = True
    limit: Literal[5, 10, 20] | None = None  # the most answers that may be wrong, in percent

    @model_validator(mode="after")
    def rules(self):
        if not (self.words or self.meaning or self.graph):
            raise ValueError("Turn on at least one search: words, meaning or graph.")
        if self.second_look and not self.rerank:
            raise ValueError("Second look needs reranking. Turn reranking on, or second look off.")
        return self


class Settings(Switches):
    """What a version saves. The thresholds are part of it, so changing the defaults later can't
    change how an old version behaves. A new switch must default to off for the same reason."""

    # How the searches are joined, and how the confidence is worked out. 1: every list counts the
    # same, and three signs. 2: a rare shared word counts for more, and a fourth sign.
    format: Literal[1, 2] = 2
    weak_below: float = 0.65  # best rerank score that triggers a second look
    look_further: int = 30  # passages that a second look adds
    read: int = 3  # passages that the reader sees after reranking
    answer_above: float = 0.5  # the chance of being right: more likely right than wrong

    @model_validator(mode="before")
    @classmethod
    def saved_by_0_3_0(cls, saved):
        """That release had one more search, by headings. A version that used only that one gets
        meaning search, its nearest relative, or it could not be opened any more."""
        if isinstance(saved, dict) and "outline" in saved:
            saved = dict(saved)
            if saved.pop("outline") and not any(map(saved.get, ("words", "meaning", "graph"))):
                saved["meaning"] = True
        return saved

    def without_limit(self) -> Switches:
        """Two versions that differ only in the limit find the same passages."""
        switches = self.model_dump(include=set(Switches.model_fields))
        return Switches.model_validate(switches | {"limit": None})
