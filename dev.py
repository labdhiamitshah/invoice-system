"""Run the API on this computer with its own private Postgres in .data/. Docs: http://127.0.0.1:8000/docs"""
import os
from pathlib import Path

import pixeltable_pgserver
import uvicorn
from dotenv import load_dotenv

if __name__ == "__main__":
    load_dotenv(Path(__file__).resolve().parent / ".env.local")
    server = None
    if not os.environ.get("DATABASE_URL"):
        server = pixeltable_pgserver.get_server(Path(__file__).resolve().parent / ".data", cleanup_mode="stop")
        os.environ["DATABASE_URL"] = server.get_uri()
    try:
        # shortcut: no login, so this only listens on this computer. Add one before putting it online.
        uvicorn.run("app:app", host="127.0.0.1", port=8000)
    except KeyboardInterrupt:
        pass
    finally:
        if server:
            server.cleanup()
