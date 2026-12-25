"""Dashboard IRIS. Jalankan dari root repo:

    .venv\\Scripts\\python -m streamlit run dashboard/console.py               # data asli dari MQTT
    .venv\\Scripts\\python -m streamlit run dashboard/console.py -- --sim      # simulasi, tanpa internet/ESP32/kamera

lalu buka http://localhost:8501. Pilihan lain ada di hub.py (--nodes, --preview-port).

Streamlit menyajikan halamannya (page.py) dan server HTTP-nya. Layarnya digambar ui/, datanya didorong api.py.
"""

import sys
from pathlib import Path

import streamlit as st

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from api import Api  # noqa: E402
from hub import Hub, options  # noqa: E402

hub = Hub(options())
app = st.App(HERE / "page.py", routes=Api(hub).routes())
