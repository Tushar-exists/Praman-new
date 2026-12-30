import os

import uvicorn

uvicorn.run(
    "praman.server:app_from_env",
    factory=True,
    host=os.environ.get("PRAMAN_HOST", "127.0.0.1"),
    port=int(os.environ.get("PRAMAN_PORT", "8000")),
)
