"""Halaman Streamlit yang memuat layar IRIS sebagai satu komponen penuh. Dijalankan lewat app.py."""

from pathlib import Path

import streamlit as st

HERE = Path(__file__).resolve().parent

st.set_page_config(page_title="IRIS", page_icon=str(HERE / "static" / "favicon.png"), layout="wide",
                   initial_sidebar_state="collapsed")

# Seluruh lebar layar dipakai komponen; bilah atas dan penanda "Running" milik Streamlit tidak dipakai
st.html("""<style>
header.stAppHeader, [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] { display: none; }
.stMainBlockContainer { padding: 0; max-width: none; }
.stMainBlockContainer > .stVerticalBlock { gap: 0; }
.stElementContainer:has(> .stHtml style) { display: none; }
</style>""")

screen = st.components.v2.component("iris_screen", html='<div class="iris"></div>\n', js="""
export default function ({ parentElement }) {
  const host = parentElement.querySelector(".iris");
  if (!host.ready) {  // Streamlit memanggil fungsi ini lagi tiap halaman digambar ulang; layarnya cukup dibuat sekali
    host.ready = import(location.origin + "/iris/ui/main.js").then((ui) => ui.mount(host));
  }
  return () => host.ready.then((unmount) => { unmount(); host.ready = null; });
}
""")
screen(key="iris")
