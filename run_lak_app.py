# -*- coding: utf-8 -*-
"""
1-Click Launcher for LAK Pattern Scanner Studio (2000x1000mm Optical CNC Digitizer)
Usage:
  python run_lak_app.py                 # Starts LAK server on port 8080 and opens browser
  python run_lak_app.py --no-browser    # Headless / server-only mode (ideal for Raspberry Pi 4B)
  python run_lak_app.py --port 8090
"""

import argparse
import threading
import webbrowser
import time
import uvicorn


def main():
    parser = argparse.ArgumentParser(description="LAK Pattern Scanner Studio Launcher")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (0.0.0.0 allows LAN access from PC/Tablet)")
    parser.add_argument("--port", type=int, default=8080, help="HTTP & WebSocket port (default: 8080)")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open local web browser")
    args = parser.parse_args()

    url = f"http://127.0.0.1:{args.port}"
    print("=" * 72)
    print("  LAK PATTERN SCANNER STUDIO (LAK-CNC-2010 | Full-2020 2000x1000mm)")
    print(f"  Local Studio URL : {url}")
    print(f"  LAN / Pi URL     : http://<IP-May-Hoac-Pi>:{args.port}")
    print("=" * 72)

    if not args.no_browser:
        def _open_browser():
            time.sleep(1.2)
            webbrowser.open(url)
        threading.Thread(target=_open_browser, daemon=True).start()

    uvicorn.run("lak_app.lak_server:app", host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
