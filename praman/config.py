"""What an operator can change, from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path

SITE = Path(__file__).with_name("site")  # in the package that people install


@dataclass(frozen=True)
class Config:
    data: Path = Path("data")
    site: Path = SITE if SITE.exists() else Path("web/dist")
    public: bool = False  # open to strangers: limits visitors, and deletes unused keys
    contact: str = ""  # who runs this server: an email address or a link, shown on the site
    keep_days: int = 30  # how long an unused key lives on a public server
    keys_per_day: int = 10  # for one visitor of a public server
    waiting: int = 8  # questions and files that work or wait at once, for everybody together
    uploads_per_hour: int = 60  # for one visitor of a public server
    questions_per_minute: int = 60  # for one key, or one visitor of the sample
    tests_per_day: int = 30  # test runs, for one key
    files: int = 50
    passages: int = 2000
    test_questions: int = 200
    model_url: str = ""  # an OpenAI-style address, such as a local Ollama

    @classmethod
    def from_env(cls) -> "Config":
        def number(name: str, default: int) -> int:
            return int(os.environ.get(f"PRAMAN_{name}", default))

        return cls(
            data=Path(os.environ.get("PRAMAN_DATA", cls.data)),
            site=Path(os.environ.get("PRAMAN_SITE", cls.site)),
            public=os.environ.get("PRAMAN_PUBLIC", "0") == "1",
            contact=os.environ.get("PRAMAN_CONTACT", ""),
            waiting=number("WAITING", cls.waiting),
            keep_days=number("KEEP_DAYS", cls.keep_days),
            keys_per_day=number("KEYS_PER_DAY", cls.keys_per_day),
            uploads_per_hour=number("UPLOADS_PER_HOUR", cls.uploads_per_hour),
            questions_per_minute=number("QUESTIONS_PER_MINUTE", cls.questions_per_minute),
            tests_per_day=number("TESTS_PER_DAY", cls.tests_per_day),
            files=number("FILES", cls.files),
            passages=number("PASSAGES", cls.passages),
            test_questions=number("TEST_QUESTIONS", cls.test_questions),
            model_url=os.environ.get("PRAMAN_MODEL_URL", ""),
        )
