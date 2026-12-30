"""Django serves the built React app with WhiteNoise (one Render service).

Uses a temporary fake build, so it works without running `npm run build`.
"""
from django.test import Client, override_settings


def test_index_and_hashed_assets(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>Credit Action Planner</title>", encoding="utf-8")
    (tmp_path / "assets" / "index-AbC123.js").write_text("console.log(1)", encoding="utf-8")
    (tmp_path / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    with override_settings(WHITENOISE_ROOT=tmp_path):
        client = Client()  # new client -> middleware built with the fake build
        home = client.get("/")
        assert home.status_code == 200 and b"Credit Action Planner" in b"".join(home.streaming_content)
        assert "immutable" not in home.get("Cache-Control", "")  # index.html must pick up new deploys
        asset = client.get("/assets/index-AbC123.js")
        assert asset.status_code == 200 and "immutable" in asset["Cache-Control"]
        assert client.get("/favicon.svg").status_code == 200
        assert client.get("/api/profiles").status_code == 200  # the API still works next to it
