"""Launch the self-contained Windows classroom demo on loopback."""

import os
import secrets
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path


def main() -> None:
    import uvicorn
    from fastapi.staticfiles import StaticFiles
    from sqlalchemy.engine import URL

    data_dir = Path(os.environ["LOCALAPPDATA"]) / "SkillBridge"
    data_dir.mkdir(parents=True, exist_ok=True)
    os.environ["DATABASE_URL"] = str(URL.create("sqlite", database=str(data_dir / "demo.sqlite3")))
    os.environ["JWT_SECRET"] = secrets.token_urlsafe(48)

    from app.db import Base, engine
    from app.main import app
    from app.seed import seed

    Base.metadata.create_all(engine)
    seed()
    web_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).parent.parent / "frontend")) / "dist"
    app.mount("/", StaticFiles(directory=web_dir, html=True))

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, http="h11", ws="none", loop="asyncio"))
        print(f"SkillBridge is starting at {url}. Press Ctrl+C to stop.")

        def open_browser() -> None:
            while not server.started and not server.should_exit:
                time.sleep(0.1)
            if server.started:
                webbrowser.open(url)

        threading.Thread(target=open_browser, daemon=True).start()
        server.run(sockets=[listener])


if __name__ == "__main__":
    main()
