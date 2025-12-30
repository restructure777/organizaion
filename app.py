from flask import Flask, send_from_directory
from pathlib import Path

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent
MAP_HTML = "aichi_organization_map.html"

@app.get("/")
def index():
    # 生成済みのHTMLをそのまま配信
    return send_from_directory(BASE_DIR, MAP_HTML)

# （任意）/map でも見られるように
@app.get("/map")
def map_page():
    return send_from_directory(BASE_DIR, MAP_HTML)
