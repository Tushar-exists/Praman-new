"""Everything that is kept, in one SQLite file. Each part looks after its own tables."""

from ..config import Config
from .db import Database
from .documents import Documents
from .keys import Keys
from .links import Links
from .requests import Requests
from .tests import Tests


class Store:
    def __init__(self, config: Config):
        db = Database(config.data / "praman.db")
        self.keys = Keys(db)
        self.documents = Documents(db, config.files, config.passages)
        self.requests = Requests(db)
        self.tests = Tests(db)
        self.links = Links(db)
