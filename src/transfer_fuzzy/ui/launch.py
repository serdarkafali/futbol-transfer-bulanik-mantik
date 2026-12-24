"""Komut: uv run transfer-fuzzy-ui  →  arayüzü tarayıcıda açar."""

from __future__ import annotations

import sys
import threading
import webbrowser
from pathlib import Path

from streamlit.web import cli as streamlit_cli

APP = Path(__file__).with_name("app.py")
PORT = 8501


def main() -> None:
    """`streamlit run app.py` ile aynı şey; yolu ezberlemek zorunda kalmamak için.

    Streamlit ilk çalıştırmada terminalde e-posta soruyor (isteğe bağlı bülten).
    "headless" kipinde bu soru sorulmaz, ama tarayıcı da kendiliğinden açılmaz;
    bu yüzden tarayıcıyı birkaç saniye sonra biz açıyoruz.
    """
    url = f"http://localhost:{PORT}"
    threading.Timer(3.0, webbrowser.open, args=[url]).start()
    sys.argv = [
        "streamlit",
        "run",
        str(APP),
        "--server.headless",
        "true",
        "--server.port",
        str(PORT),
        *sys.argv[1:],
    ]
    sys.exit(streamlit_cli.main())
