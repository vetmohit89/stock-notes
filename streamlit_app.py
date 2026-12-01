"""Stock Notes: reader app for blog posts written in the private stock-scorecard app.

This repo holds display code only. Posts stay in the private repo and are read with a read-only token.
Secrets (set in Streamlit, never in this repo):
  BLOG_PASSCODE  reader passcode. Without it the blog stays locked.
  GITHUB_TOKEN   fine-grained token with read-only Contents access to the private repo.
  POSTS_REPO     optional, default vetmohit89/stock-scorecard
"""

import base64
import hmac
import json

import requests
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Stock Notes", page_icon="📝", layout="centered")


def secret(name: str, default: str = "") -> str:
    try:
        return str(st.secrets.get(name, default))
    except Exception:  # noqa: BLE001
        return default


@st.cache_data(ttl=300, show_spinner=False)
def fetch(path: str) -> str:
    repo = secret("POSTS_REPO", "vetmohit89/stock-scorecard")
    r = requests.get(f"https://api.github.com/repos/{repo}/contents/data/blog/{path}",
                     headers={"Authorization": f"Bearer {secret('GITHUB_TOKEN')}",
                              "Accept": "application/vnd.github+json"}, timeout=20)
    if r.status_code in (401, 403):
        return "__NO_ACCESS__"
    if r.status_code != 200:
        return ""
    body = r.json()
    if body.get("content"):
        return base64.b64decode(body["content"]).decode()
    if body.get("download_url"):  # files over 1 MB
        return requests.get(body["download_url"], headers={"Authorization": f"Bearer {secret('GITHUB_TOKEN')}"},
                            timeout=30).text
    return ""


# ---------------------------------------------------------------- passcode gate
code = secret("BLOG_PASSCODE")
if not st.session_state.get("ok"):
    st.title("Stock Notes")
    if not code:
        st.info("This blog is locked.")
        st.stop()
    with st.form("gate"):
        typed = st.text_input("Reader passcode", type="password")
        if st.form_submit_button("Open"):
            if hmac.compare_digest(typed.strip(), code):
                st.session_state["ok"] = True
                st.rerun()
            st.error("That passcode is not right.")
    st.stop()

# ---------------------------------------------------------------- posts
listing = fetch("posts.json")
if listing == "__NO_ACCESS__":
    fetch.clear()
    st.error("The blog can't reach the posts. The owner needs to check GITHUB_TOKEN in this app's secrets.")
    st.stop()
try:
    posts = sorted(json.loads(listing or "[]"), key=lambda p: p["date"], reverse=True)
except Exception:  # noqa: BLE001
    posts = []
slug = st.query_params.get("post")
if slug and any(p["slug"] == slug for p in posts):
    if st.button("← All notes"):
        del st.query_params["post"]
        st.rerun()
    page = fetch(f"posts/{slug}.html").replace('<p class="meta"><a href="../index.html">← All notes</a></p>', "")
    components.html(page, height=3200, scrolling=True)
    st.stop()

st.title("Stock Notes")
st.caption("Plain-English notes on stock-market videos, checked against the numbers. Personal research, not "
           "investment advice.")
if not posts:
    st.info("No posts yet.")
for p in posts:
    with st.container(border=True):
        st.markdown(f"**{p['title']}**")
        st.caption(f"{p['date']} · {p.get('subtitle', '')}")
        if st.button("Read", key=f"r_{p['slug']}"):
            st.query_params["post"] = p["slug"]
            st.rerun()
