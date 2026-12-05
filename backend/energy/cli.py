"""Start the application: python -m energy.cli serve [--port 8000] [--open]"""
from __future__ import annotations

import argparse
import socket
import threading
import webbrowser


def main() -> None:
    parser = argparse.ArgumentParser(description="Powerfull")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="start the web app on this computer")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--open", action="store_true", help="open the app in the browser")
    args = parser.parse_args()

    import uvicorn

    from .api import create_app

    url = f"http://127.0.0.1:{args.port}"
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", args.port)) == 0:
            print(f"Port {args.port} is already in use. The app is probably already running at {url}", flush=True)
            if args.open:
                webbrowser.open(url)
            return
    app = create_app()
    print(f"Powerfull is running at {url} (stop with Ctrl+C)", flush=True)
    if args.open:
        threading.Timer(1.5, webbrowser.open, [url]).start()
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
