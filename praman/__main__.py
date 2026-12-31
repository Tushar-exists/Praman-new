import os

import uvicorn

uvicorn.run(
    "praman.server:app_from_env",
    factory=True,
    host=os.environ.get("PRAMAN_HOST", "127.0.0.1"),
    port=int(os.environ.get("PRAMAN_PORT", "8000")),
    # The list of calls holds network addresses and names of files. Not for a server of strangers.
    access_log=os.environ.get("PRAMAN_PUBLIC") != "1",
)
