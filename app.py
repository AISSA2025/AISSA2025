"""Streamlit UI: upload a product photo and find the Telegram channels that posted it.

Run with:  streamlit run app.py   (or: python main.py app)
"""
from pathlib import Path

import streamlit as st
from PIL import Image

import config

st.set_page_config(page_title="Telegram Product Finder", page_icon="🔎", layout="wide")


@st.cache_resource(show_spinner="Loading CLIP model...")
def get_searcher():
    from searcher import Searcher
    return Searcher()


def update_data(limit: int) -> None:
    from embedder import build_index
    from scraper import run_scrape

    with st.status("Updating data...", expanded=True) as status:
        st.write("Downloading new photos from Telegram...")
        new = run_scrape(limit=limit)
        st.write(f"{new} new photos downloaded. Computing embeddings...")
        added = build_index()
        st.write(f"{added} images added to the index.")
        status.update(label="Update finished", state="complete")
    get_searcher().reload()


searcher = get_searcher()

# ---------------------------------------------------------------- Sidebar
with st.sidebar:
    st.header("Settings")
    threshold = st.slider("Minimum similarity (%)", 50, 100, int(config.SIMILARITY_THRESHOLD * 100), 1) / 100
    top_k = st.slider("Max results", 1, 100, config.TOP_K)
    one_per_channel = st.checkbox("Best match per channel only", value=True)

    st.divider()
    st.metric("Indexed images", searcher.size)
    st.caption(f"Channels: {len(config.CHANNELS)} · Model: {config.CLIP_MODEL}")
    with st.expander("Update data from Telegram"):
        if not config.SESSION_STRING:
            st.info("Needs SESSION_STRING in .env (run `python main.py login` once).")
        limit = st.number_input("Messages per channel", 10, 10000, config.MESSAGES_PER_CHANNEL, 50)
        if st.button("Scrape + index", disabled=not config.SESSION_STRING, use_container_width=True):
            try:
                update_data(int(limit))
            except Exception as exc:
                st.error(f"Update failed: {exc}")

# ---------------------------------------------------------------- Main
st.title("🔎 Telegram Product Finder")
st.caption("Upload a product photo to find the wholesale channels that posted the same or a very similar product.")

uploaded = st.file_uploader("Product image", type=["jpg", "jpeg", "png", "webp", "bmp"])
col_img, col_btn = st.columns([1, 3])
query_img = None
if uploaded:
    query_img = Image.open(uploaded)
    col_img.image(query_img, caption="Query", use_container_width=True)

search_clicked = col_btn.button("Search", type="primary", disabled=query_img is None)

if search_clicked and query_img is not None:
    if searcher.size == 0:
        st.warning("The index is empty. Run `python main.py update` first.")
    else:
        with st.spinner("Searching..."):
            results = searcher.search(query_img, top_k=top_k, threshold=threshold, one_per_channel=one_per_channel)
        if not results:
            st.info("No matches above the similarity threshold. Try lowering it in the sidebar.")
        else:
            channels = len({r["channel"] for r in results})
            st.success(f"{len(results)} matches in {channels} channel(s)")
            cols_per_row = 4
            for row_start in range(0, len(results), cols_per_row):
                cols = st.columns(cols_per_row)
                for col, res in zip(cols, results[row_start:row_start + cols_per_row]):
                    with col.container(border=True):
                        if Path(res["image_path"]).exists():
                            st.image(res["image_path"], use_container_width=True)
                        st.markdown(f"**{res['channel_title']}**  \n@{res['channel']}")
                        st.progress(res["similarity"], text=f"Similarity: {res['percent']}%")
                        if res.get("date"):
                            st.caption(res["date"][:10])
                        if res.get("caption"):
                            with st.expander("Caption"):
                                st.write(res["caption"])
                        st.link_button("Open message", res["link"], use_container_width=True)
