import pandas as pd
import numpy as np
import folium
import re, html
from folium import Element

# 入力（地図の元データ）
CSV_PATH = "aichi_organization_master_with_jupro5_4_3_2_1_v2_shinaichi_geocoded.csv"

# 出力
OUT_HTML = "aichi_organization_map.html"
OUT_CSV  = "aichi_organization_master_enriched.csv"


def to_int0(x) -> int:
    """空/NaNは0。'2'や2.0も2として扱う。変換できない値は0。"""
    if pd.isna(x):
        return 0
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return int(x) if not np.isnan(x) else 0
    s = str(x).strip()
    if s == "":
        return 0
    try:
        return int(float(s))
    except Exception:
        return 0


def color_by_count(n: int) -> str:
    # 「該当数（c列の合計）」に応じた色
    if n <= 0:
        return "gray"
    if n == 1:
        return "blue"
    if n == 2:
        return "orange"
    if n == 3:
        return "red"
    return "purple"


def add_legend(m: folium.Map):
    legend_html = """
    <div style="
      position: fixed;
      bottom: 20px; right: 20px;
      z-index: 9999;
      background: white;
      border: 1px solid #ccc;
      border-radius: 8px;
      padding: 10px 12px;
      font-size: 13px;
      box-shadow: 0 2px 6px rgba(0,0,0,0.15);
      ">
      <div style="font-weight: 700; margin-bottom: 6px;">凡例（該当数：重複は複数カウント）</div>
      <div><span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:blue;margin-right:6px;"></span>1</div>
      <div><span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:orange;margin-right:6px;"></span>2</div>
      <div><span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:red;margin-right:6px;"></span>3</div>
      <div><span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:purple;margin-right:6px;"></span>4以上</div>
      <div style="margin-top:6px;color:#666;">
        ※色は c列の合計（例：重プロ4期+5期=2 など）で決まります
      </div>
    </div>
    """
    m.get_root().html.add_child(Element(legend_html))


def build_popup_html(r, cats, count):
    name = html.escape(str(r.get("name", "")))
    org_type = html.escape(str(r.get("type", "")))
    addr = html.escape(str(r.get("address", "")))

    cat_html = "<br>".join([f"・{html.escape(c)}" for c in cats]) if cats else "（該当なし）"

    official_url = str(r.get("official_url", "")).strip()
    source_urls = str(r.get("source_urls", "")).strip()

    links = ""
    if official_url:
        links += f'<div>公式：<a href="{html.escape(official_url)}" target="_blank" rel="noopener">link</a></div>'
    if source_urls:
        parts = [u.strip() for u in source_urls.split(";") if u.strip()]
        if parts:
            links += "<div>根拠：</div>"
            links += "<ul>" + "".join(
                [f'<li><a href="{html.escape(u)}" target="_blank" rel="noopener">link</a></li>' for u in parts]
            ) + "</ul>"

    # 詳細列（該当時だけ表示）: “==1” ではなく “>0”
    extra_lines = []

    def add_if_present(flag_col, detail_col, label):
        if flag_col in r.index and detail_col in r.index and int(r[flag_col]) > 0:
            val = str(r[detail_col]).strip()
            if val:
                extra_lines.append(f"{html.escape(label)}：{html.escape(val)}")

    add_if_present("c1_知の拠点あいち重点研究プロジェクト（5期）", "重プロ参画期", "重プロ参画期")
    add_if_present("c2_新あいち創造研究開発補助金", "新あいち採択年度", "新あいち採択年度")
    add_if_present("c3_新あいち創造産業立地補助金", "立地補助金タイプ・採択年度", "立地補助金（タイプ・年度）")

    extra_html = ""
    if extra_lines:
        extra_html = "<div style='margin-top:6px;'><b>詳細</b><br>" + "<br>".join(extra_lines) + "</div>"

    return f"""
    <div style="font-size: 13px;">
      <b>{name}</b>（{org_type}）<br>
      <div style="margin-top:6px;">住所：{addr}</div>
      <div style="margin-top:6px;"><b>該当カテゴリ（{count}）</b><br>{cat_html}</div>
      {extra_html}
      <div style="margin-top:6px;">{links}</div>
    </div>
    """


def add_marker(layer, r, cats, count, color):
    popup_html = build_popup_html(r, cats, count)

    # FoliumはNaN不可なので、ここは必ず数値になっている前提（mainでdropna済）
    folium.CircleMarker(
        location=[float(r["lat"]), float(r["lon"])],
        radius=6,
        color=color,
        fill=True,
        fill_color=color,
        fill_opacity=0.85,
        weight=2,
        tooltip=f"{r.get('name','')}（{r.get('type','')}）",
        popup=folium.Popup(popup_html, max_width=420),
    ).add_to(layer)


def main():
    print("Reading:", CSV_PATH)
    df = pd.read_csv(CSV_PATH)

    # lat/lonを数値化し、欠損除外（FoliumのNaNエラー回避）
    df["lat"] = pd.to_numeric(df.get("lat"), errors="coerce")
    df["lon"] = pd.to_numeric(df.get("lon"), errors="coerce")

    print("df rows:", len(df))
    print("NaN lat:", df["lat"].isna().sum(), "NaN lon:", df["lon"].isna().sum())

    df = df.dropna(subset=["lat", "lon"]).copy()

    # c列（c1_, c2_...）を抽出
    c_cols = [c for c in df.columns if re.match(r"^c\d+_", str(c))]
    labels = {c: c.split("_", 1)[1] for c in c_cols}

    # ★表示順を制御（重プロは 5→4→3→2→1 を先頭にまとめる）
    def cat_sort_key(c: str):
        label = labels.get(c, "")
        # 「知の拠点あいち重点研究プロジェクト（N期）」を抽出
        m = re.search(r"知の拠点あいち重点研究プロジェクト（(\d+)期）", label)
        if m:
            phase = int(m.group(1))
            return (0, -phase)  # 5→1 にしたいので -phase
        # それ以外は c番号順（c2_, c3_...）
        m2 = re.match(r"^c(\d+)_", c)
        n = int(m2.group(1)) if m2 else 9999
        return (1, n, label)

    c_cols = sorted(c_cols, key=cat_sort_key)


    # 文字列系の整形
    for col in ["name", "type", "address", "official_url", "source_urls"]:
        if col in df.columns:
            df[col] = df[col].astype("string").fillna("").str.strip()

    # c列は「0/1」ではなく「0以上の整数」として扱う（2以上を保持）
    for c in c_cols:
        df[c] = df[c].map(to_int0)

    # 該当数（c列の合計。重複参加は加算される）
    df["category_count"] = df[c_cols].sum(axis=1).astype(int)

    # 表示用カテゴリは「>0なら該当」
    df["categories"] = df.apply(lambda r: [labels[c] for c in c_cols if int(r[c]) > 0], axis=1)
    df["categories_str"] = df["categories"].apply(lambda xs: ";".join(xs) if isinstance(xs, list) else "")

    # enrich版CSVを保存
    df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")

    # 地図作成
    m = folium.Map(
        location=[float(df["lat"].mean()), float(df["lon"].mean())],
        zoom_start=9,
        tiles="OpenStreetMap",
    )

    layer_all = folium.FeatureGroup(name="全体（すべて）", show=True).add_to(m)
    layer_by_cat = {c: folium.FeatureGroup(name=labels[c], show=False).add_to(m) for c in c_cols}

    for _, r in df.iterrows():
        cats = r["categories"]
        count = int(r["category_count"])
        color = color_by_count(count)

        # 全体
        add_marker(layer_all, r, cats, count, color)

        # カテゴリ別（>0なら該当レイヤーへ）
        for c in c_cols:
            if int(r[c]) > 0:
                add_marker(layer_by_cat[c], r, cats, count, color)

    add_legend(m)
    folium.LayerControl(collapsed=False).add_to(m)

    m.save(OUT_HTML)
    print(f"Saved HTML: {OUT_HTML}")
    print(f"Saved CSV : {OUT_CSV}")


if __name__ == "__main__":
    main()
