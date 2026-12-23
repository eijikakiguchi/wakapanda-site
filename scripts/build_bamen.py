#!/usr/bin/env python3
"""
data/bamen.json と data/tokushu.json から、名場面ページ(bamen/<id>.html)・名場面の一覧(bamen/index.html)・
特集ページ(tokushu/<key>.html)・sitemap.xml を作る。(2026-11-24 名場面サイト・軍配の方針書どおり)

掟:
- 載せるのは YouTube で公開済みの場面だけ。映像は YouTube の埋め込み(クリックして再生)で見せる
- 広告・アフィリエイトは載せない
- 埋め込みには end を付けない(場面のあとも続けて見てもらう)
- 場面IDは「撮影日-ひとこと」で一度決めたら変えない(動画を上げ直しても URL が残るように)
- 1場面1ページ。同じ場面が入っている動画が複数あれば videos に並べる(先頭が埋め込みに使う動画)
- 個体が確定していない場面は載せない(data 側で pandas に確定名だけ入れる)
- 歌の動画(MV)は場面ページにしない。元の場面の songs に {id,title,start,publish} を入れ、公開日時を過ぎたものだけ
  「この場面が出てくる歌」として出す(予約中のMVは公開日に作り直すと出る)
- 年齢・撮影日の表記・場面の長さ・関連場面・特集の期間はここで計算する(手で二重に持たない)
- 2026-12-22 「だれに会いますか」: 全ページを css/hamake.css(白と黒と芝生)に。トップは7頭の顔が入口+今日の1枚+つぎへ。
  再生は js/dareni.js(押したときだけ始める・自動で次へ進めない・YouTubeの枠は1ページに1つ)。js/scenes.js もここで作る。
  見せ方の設定(再生ボタンの左右・写真の拡大・場面が少ない子に足す動画など)は data/dareni.json。
  新しい場面を足したら、再生ボタンが顔にかからないか見て、かかるなら right に足す。
  前のトップ(モザイク・手紙・年表・アルバム)は omoide.html に引っ越し。index.html#nenpyo などは omoide.html へ送る
- 2026-12-04 健診の直し5〜7: 歌の行をボタンに・一覧の「パンダで選ぶ」の下に名場面のないパンダの案内・特集を章立て(tokushu.json の chapters)・
  メニューの「特集」(特集ページでは aria-current を「特集」に)
"""
import datetime as dt
import html
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))
from site_parts import site_header, site_footer, stamp

BASE = Path(__file__).parent.parent
BAMEN = BASE / "data" / "bamen.json"
TOKUSHU = BASE / "data" / "tokushu.json"
LOOK = json.loads((BASE / "data" / "dareni.json").read_text(encoding="utf-8"))
ARCHIVE = BASE / "data" / "archive.json"
SITE = "https://wakapanda.com"
CHANNEL = "https://www.youtube.com/channel/UCfALH0tKUgs-XsL-Xhwvj6A"

# 個体: 読み・誕生日・個体ページ
PANDAS = {
    "良浜": ("らうひん", "2000-09-06", "rauhin"),
    "永明": ("えいめい", "1992-09-14", "eimei"),
    "結浜": ("ゆいひん", "2016-09-18", "yuihin"),
    "彩浜": ("さいひん", "2018-08-14", "saihin"),
    "桜浜": ("おうひん", "2014-12-02", "ouhin"),
    "桃浜": ("とうひん", "2014-12-02", "touhin"),
    "楓浜": ("ふうひん", "2020-11-22", "fuuhin"),
}

e = html.escape


# ---------- 計算 ----------
def d(s):
    return dt.date.fromisoformat(s)


def date_label(s):
    x = d(s)
    return f"{x.year}年{x.month}月{x.day}日"


def month_label(s):
    x = d(s)
    return f"{x.year}年{x.month}月"


def months_old(name, shot):
    b, x = d(PANDAS[name][1]), d(shot)
    m = (x.year - b.year) * 12 + (x.month - b.month) - (1 if x.day < b.day else 0)
    return m


def age_label(name, shot):
    m = months_old(name, shot)
    if m < 12:
        return f"生後{m}か月"
    y, r = divmod(m, 12)
    return f"{y}歳" if r == 0 else f"{y}歳{r}か月"


def length_label(sec):
    sec = int(round(sec))
    if sec < 60:
        return f"約{max(10, round(sec / 10) * 10)}秒"
    m, s = divmod(sec, 60)
    return f"約{m}分" if s < 15 else (f"約{m}分30秒" if s < 45 else f"約{m + 1}分")


def mmss(sec):
    m, s = divmod(int(sec), 60)
    return f"{m}:{s:02d}"


def main_video(s):
    return s["videos"][0]


def is_public(g):
    """歌(MV)の公開日時を過ぎているか。予約中のMVへのリンクは出さない"""
    return dt.datetime.fromisoformat(g["publish"]) <= dt.datetime.now(dt.timezone.utc)


def has_photo(s):
    return (BASE / "img" / "bamen" / f"{s['id']}.jpg").exists()


def thumb(s, up):
    if has_photo(s):
        return f"{up}img/bamen/{s['id']}.jpg"
    return f"https://i.ytimg.com/vi/{main_video(s)['id']}/hqdefault.jpg"


def thumb_abs(s):
    if has_photo(s):
        return f"{SITE}/img/bamen/{s['id']}.jpg"
    return f"https://i.ytimg.com/vi/{main_video(s)['id']}/hqdefault.jpg"


def order_key(s):
    """一覧・前後の場面の並び: 撮影日の古い順。同じ日は同じ動画の中の秒の順(同じ日の場面が時間の順に並ぶ)"""
    v = main_video(s)
    return (s["date"], v["id"], v["start"], s["id"])


# 名場面のないパンダを一覧で案内するときの呼び方(永明=えいめいさん)
CALL = {"永明": "永明さん"}


def panda_groups(scenes):
    """一覧の欄の分け方(2026-11-25 えいじさん裁定): 楓浜→良浜ママと楓浜(親子)→ほかの子は生まれた順。
    返り値: [(key, 見出し, 短い名前, 顔の写真, 場面のリスト(並び済み))]・場面のない欄は除く"""
    groups = [("fuuhin", "楓浜(ふうひん)の名場面", "楓浜", ["fuuhin"], [x for x in scenes if x["pandas"] == ["楓浜"]])]
    groups.append(("oyako", "良浜(らうひん)ママと楓浜(ふうひん)", "良浜ママと楓浜", ["rauhin", "fuuhin"],
                   [x for x in scenes if set(x["pandas"]) == {"良浜", "楓浜"}]))
    for name in PANDAS:
        if name == "楓浜":
            continue
        g = [x for x in scenes if x["pandas"] == [name]]
        groups.append((PANDAS[name][2], f"{name}({PANDAS[name][0]})の名場面", name, [PANDAS[name][2]], g))
    # 双子の桜浜・桃浜が2頭いっしょの場面(どちらがどちらかは書かない・2026-12-06 追加)
    groups.append(("ouhin-touhin", "桜浜(おうひん)と桃浜(とうひん)の名場面", "桜浜と桃浜", ["ouhin", "touhin"],
                   [x for x in scenes if set(x["pandas"]) == {"桜浜", "桃浜"}]))
    placed = sum(len(g[4]) for g in groups)
    assert placed == len(scenes), f"欄に入らない場面がある: {placed}/{len(scenes)}"
    return [(k, t, l, f, sorted(g, key=order_key)) for k, t, l, f, g in groups if g]


def no_yomi(t):
    """楓浜(ふうひん) → 楓浜(上映のボタンや番組表は短く。読みは場面ページの見出しと文章に出る)"""
    for name, (yomi, _, _) in PANDAS.items():
        t = t.replace(f"{name}({yomi})", name)
    return t


def exact_length(s):
    v = main_video(s)
    n = int(v["end"]) - int(v["start"])
    return f"{n}秒" if n < 60 else f"{n // 60}分" + (f"{n % 60}秒" if n % 60 else "")


def ph(s, up, eager=False):
    crop = " ph-crop" if s["id"] in LOOK["crop"] else ""
    lazy = "" if eager else ' loading="lazy"'
    return (f'<span class="ph{crop}"><img src="{thumb(s, up)}" alt="{e(s["photoAlt"])}" width="640" height="360"{lazy}></span>')


def small_card(s, base="", up="../"):
    return (f'<a class="card" href="{base}{s["id"]}.html" data-id="{s["id"]}">{ph(s, up)}<span class="card-t">{e(no_yomi(s["title"]))}</span>'
            f'<span class="card-m"><span class="nowrap">{e(date_label(s["date"]))}・</span><span class="nowrap">{exact_length(s)}</span></span></a>')


def next_html(s, nav):
    """動画のすぐ下の大きな「つぎへ」。一覧と同じ並びで、欄の最後はとなりの欄の1つめへ(全部の場面がひとつながり)"""
    o, word = nav["next"]
    return (f'<a class="next" id="next" href="{o["id"]}.html" data-id="{o["id"]}" rel="next">{ph(o, "../", True)}<span class="next-b"><span class="next-l">{e(word)}</span>'
            f'<span class="next-t">{e(no_yomi(o["title"]))}</span><span class="next-m">{e(date_label(o["date"]))}・{exact_length(o)}</span></span><span class="next-go" aria-hidden="true">つぎへ</span></a>')


def chain(groups):
    """場面ID → いる欄・前の場面・つぎの場面"""
    out = {}
    for gi, (key, _, label, _, g) in enumerate(groups):
        nk = groups[(gi + 1) % len(groups)]
        for i, x in enumerate(g):
            last = i == len(g) - 1
            out[x["id"]] = {"key": key, "label": label, "n": len(g), "prev": g[i - 1] if i else None,
                            "next": (nk[4][0], f"つぎは、{nk[2]}") if last else (g[i + 1], "つぎの場面")}
    return out


def kinds(s):
    """トップの「場面の種類」の札。飼育員さん・ママと子は自動、抱っこ・ころんは題から、ねんね・もぐもぐは dareni.json の pick から"""
    import re
    t, g = s["title"], []
    if s.get("shiikuin"):
        g.append("shiiku")
        if re.search("抱っこ|抱き上げ|抱きかかえ", t):
            g.append("dakko")
    if {"楓浜", "良浜"} <= set(s["pandas"]):
        g.append("mama")
    if re.search("ころ|ごろ|転が|転げ|ずり|なだれ|落ち", re.sub("寝落ち|ところ|寝ころ|ねころ", "", t)):
        for w in s["pandas"]:
            if (w == "良浜" and "楓浜" in s["pandas"] and s["id"] not in LOOK["koroMama"]) or (w == "楓浜" and s["id"] == "2021-12-31-mama-koron"):
                continue
            g.append("koro:" + w)
    for k, who in LOOK["pick"].items():
        g += [f"{k}:{w}" for w, ids in who.items() if s["id"] in ids]
    return g


def scenes_js(scenes):
    """トップと場面ページのプログラムが使う場面の表(js/scenes.js)"""
    ids = {s["id"] for s in scenes}
    used = LOOK["right"] + LOOK["crop"] + LOOK["koroMama"] + list(LOOK["first"].values()) + [i for w in LOOK["pick"].values() for g in w.values() for i in g]
    for i in used:
        assert i in ids, f"dareni.json: 場面がない → {i}"
    out = []
    for s in sorted(scenes, key=order_key):
        v = main_video(s)
        x = dict(id=s["id"], d=s["date"], p=s["pandas"], t=no_yomi(s["title"]), alt=s["photoAlt"], v=v["id"], s=int(v["start"]), e=int(v["end"]))
        for key, val in (("g", kinds(s)), ("c", int(s["id"] in LOOK["crop"])), ("r", int(s["id"] in LOOK["right"]))):
            if val:
                x[key] = val
        out.append(x)
    # 場面が少ない子に足す動画(まるごと1本)。日付と長さは動画リストから
    arc = {a["id"]: a for a in json.loads(ARCHIVE.read_text(encoding="utf-8"))}
    album = {}
    for who, vs in LOOK["album"].items():
        album[who] = []
        for a in vs:
            b = arc[a["id"]]
            assert not (b["shootDate"] and b["shootDate"] < "2020-02-11"), f"撮影日が古い動画は載せない → {a['id']}"
            album[who].append(dict(id="v-" + a["id"], v=a["id"], t=a["title"], alt="", d=b["publishDate"] if a.get("koukai") else b["shootDate"] or b["publishDate"], pub=int(bool(a.get("koukai")) or not b["shootDate"]), **({"ym": 1} if a.get("koukai") else {}), s=0, e=int(b["durationSec"]), p=[who], whole=1))
    dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    (BASE / "js" / "scenes.js").write_text(f"// scripts/build_bamen.py が作る(手で直さない)\nwindow.FIRST={dump(LOOK['first'])};\nwindow.ALBUM={dump(album)};\nwindow.SCENES={dump(out)};\n", encoding="utf-8")


def related_of(s, scenes, tokushu_of):
    """同じ特集 → 同じ個体 → 撮影日が近い順に4つ"""
    tk = tokushu_of.get(s["id"])
    same_tk = set(tk["scenes"]) if tk else set()

    def score(o):
        return (
            0 if o["id"] in same_tk else 1,
            0 if set(o["pandas"]) & set(s["pandas"]) else 1,
            abs((d(o["date"]) - d(s["date"])).days),
        )

    return sorted((o for o in scenes if o["id"] != s["id"]), key=score)[:4]


def jsonld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False) + "</script>\n"


def breadcrumb(items):
    return jsonld({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": f"{SITE}/{u}"} for i, (n, u) in enumerate(items)
        ],
    })


# ---------- 共通の枠 ----------
def head(title, desc, url, depth, extra="", current="名場面"):
    up = "../" * depth
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{SITE}/{url}">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>&#128060;</text></svg>">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Mochiy+Pop+One&family=M+PLUS+Rounded+1c:wght@500;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{up}css/hamake.css">
<script src="{up}js/phrase.js" defer></script>
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{SITE}/{url}">
<meta name="twitter:card" content="summary_large_image">
{extra}</head>
<body>

{site_header(up, current)}

<main>
"""


def foot(depth):
    up = "../" * depth
    return f"""</main>

{site_footer(up)}
</body>
</html>
"""


def play_head(title, desc, url, depth, extra="", current="", body_attr=""):
    """再生のしくみ(js/dareni.js)を使うページ=トップと場面ページの枠"""
    up = "../" * depth
    return head(title, desc, url, depth, extra, current).replace("<body>", f'<body class="dareni" data-up="{up}"{body_attr}>')


def play_foot(depth):
    up = "../" * depth
    return foot(depth).replace("</body>", f'<script src="{up}js/scenes.js"></script>\n<script src="{up}js/dareni.js"></script>\n</body>')


def poster(s, up, href, attr=""):
    """再生ボタンつきの写真。プログラムが動かない環境では、ふつうのリンクとして働く(js/dareni.js が本物のボタンに替える)"""
    right = " poster-r" if s["id"] in LOOK["right"] else ""
    return (f'<a class="poster{right}" href="{href}"{attr}>{ph(s, up, True)}<span class="play"><svg viewBox="0 0 24 24" aria-hidden="true">'
            f'<path d="M8 5.2v13.6L19 12z"/></svg><span>再生 {exact_length(s)}</span></span></a>')


def scene_card(s, depth):
    up = "../" * depth
    # 親子の場面は楓浜を先に(表記と月齢をそろえる・2026-11-25)
    ps = sorted(s["pandas"], key=lambda p: p != "楓浜")
    name = "・".join(ps)
    return (
        f'      <a class="video-card bamen-card" href="{up}bamen/{s["id"]}.html">'
        f'<span class="ph{" ph-crop" if s["id"] in LOOK["crop"] else ""}"><img src="{thumb(s, up)}" alt="" loading="lazy" width="320" height="180"></span>'
        f'<div class="video-body"><h3>{e(s["title"])}</h3>'
        f'<p class="video-meta"><span>{e(date_label(s["date"]))}</span><span>{e(name)} {e(age_label(ps[0], s["date"]))}</span></p>'
        f"</div></a>"
    )


# ---------- ページ ----------
def scene_page(s, scenes, tokushu_of, nav):
    v = main_video(s)
    url = f"bamen/{s['id']}.html"
    first = s["pandas"][0]
    yomi, _, slug = PANDAS[first]
    watch = f"https://www.youtube.com/watch?v={v['id']}&t={int(v['start'])}s"
    embed = f"https://www.youtube.com/embed/{v['id']}?start={int(v['start'])}&rel=0"
    page_title = f"{s['title']}|{month_label(s['date'])} 白浜のパンダ | 和歌ぱんだ"
    tk = tokushu_of.get(s["id"])

    ld = jsonld({
        "@context": "https://schema.org",
        "@type": "VideoObject",
        "name": s["title"],
        "description": s["lead"],
        "thumbnailUrl": thumb_abs(s),
        "uploadDate": v["uploadDate"],
        "embedUrl": embed,
    })
    crumbs = [("トップ", "index.html"), ("名場面", "bamen/")]
    if tk:
        crumbs.append((tk["short"], f"tokushu/{tk['key']}.html"))
    crumbs.append((s["title"], url))
    ld += breadcrumb(crumbs)
    og = f'<meta property="og:image" content="{thumb_abs(s)}">\n'

    panda_links = "・".join(f'<a href="../panda/{PANDAS[p][2]}.html">{e(p)}</a>' for p in s["pandas"])
    facts = [
        ("パンダ", panda_links),
        ("年齢", e("・".join(f"{p} {age_label(p, s['date'])}" for p in s["pandas"]) if len(s["pandas"]) > 1 else age_label(first, s["date"]))),
    ]
    if s.get("shiikuin"):
        facts.append(("飼育員さん", "登場します"))
    if tk:
        facts.append(("特集", f'<a href="../tokushu/{tk["key"]}.html">{e(tk["short"])}</a>'))
    facts.append(("入っている動画", "".join(
        f'<p><a href="https://www.youtube.com/watch?v={o["id"]}&t={int(o["start"])}s" target="_blank" rel="noopener">{e(o["title"])}</a></p>' for o in s["videos"])))
    facts_html = "".join(f"<li><span>{k}</span><div>{val}</div></li>" for k, val in facts)

    # この場面が出てくる歌(MVは場面ページにしない・公開日を過ぎた歌だけ出す・2026-11-26)
    # 2026-12-04: 文字リンクに埋もれていた(健診R4)→動画のすぐ下のボタンに。歌の行が無い場面は何も出さない
    songs = [g for g in s.get("songs", []) if is_public(g)]
    songs_html = "".join(
        f'<a class="btn btn-2" href="https://www.youtube.com/watch?v={g["id"]}&t={int(g["start"])}s" target="_blank" rel="noopener">'
        f'&#9835; この場面が出てくる歌を聞く<span class="nowrap">({mmss(g["start"])}から)</span></a>'
        for g in songs)

    rel = related_of(s, scenes, tokushu_of)
    key, label, n = nav["key"], nav["label"], nav["n"]
    prev = f'<a class="btn btn-2" id="prev" href="{nav["prev"]["id"]}.html" data-id="{nav["prev"]["id"]}" rel="prev">前の場面</a>' if nav["prev"] else ""
    body = f"""  <article class="scene">
    <div class="stage"><div class="ears"><div class="player" id="player">{poster(s, "../", watch)}</div></div></div>
    <div id="rest">
    {next_html(s, nav)}
    <div class="about">
      <p class="when">{e(date_label(s["date"]))}<span>{e("楓浜 " + age_label("楓浜", s["date"]) if "楓浜" in s["pandas"] else first + " " + age_label(first, s["date"]))}</span></p>
      <h1>{e(s["title"])}</h1>
      <div class="desc no-ph">
        <p>{e(s["lead"])}</p>
{chr(10).join("        <p>" + e(p) + "</p>" for p in s["desc"].split(chr(10)))}
      </div>
      <p class="acts"><a class="btn" href="{watch}" target="_blank" rel="noopener">YouTubeで続きも見る</a>{prev}{songs_html}</p>
      <ul class="facts">{facts_html}</ul>
    </div>
    <section class="also">
      <h2 id="more-t">あわせて見たい場面</h2>
      <div class="cards" id="more">{"".join(small_card(r) for r in rel)}</div>
      <p class="acts"><a class="btn btn-2" href="./#{key}">{e(label)}の名場面 {n}場面の一覧</a><a class="btn btn-2" id="home" href="../index.html">だれに会うか選ぶ</a></p>
    </section>
    </div>
  </article>
"""
    return play_head(page_title, s["lead"], url, 1, og + ld, "名場面", f' data-scene="{s["id"]}"') + body + play_foot(1)


def period_text(scenes):
    """特集の場面の撮影期間と年齢の幅(先頭の個体で計算)"""
    ds = sorted(s["date"] for s in scenes)
    p = scenes[0]["pandas"][0]
    a, b = ds[0], ds[-1]
    return f"{month_label(a)}〜{month_label(b)}({age_label(p, a)}〜{age_label(p, b)})"


def span_text(scenes):
    """章の見出しに添える時期(1日だけなら日付、そうでなければ月の幅)と年齢(先頭の個体で計算)"""
    ds = sorted(s["date"] for s in scenes)
    p = scenes[0]["pandas"][0]
    a, b = ds[0], ds[-1]
    if a == b:
        return f"{date_label(a)}・{age_label(p, a)}"
    ages = age_label(p, a) if age_label(p, a) == age_label(p, b) else f"{age_label(p, a)}〜{age_label(p, b)}"
    if a[:7] == b[:7]:
        return f"{month_label(a)}・{ages}"
    right = f"{d(b).month}月" if a[:4] == b[:4] else month_label(b)
    return f"{month_label(a)}〜{right}・{ages}"


def tokushu_page(t, by_id):
    url = f"tokushu/{t['key']}.html"
    scenes = [by_id[i] for i in t["scenes"]]
    period = period_text(scenes)
    qa = [{"q": q["q"], "a": q["a"].replace("{期間}", period)} for q in t.get("qa", [])]
    ld = jsonld({
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": t["h1"],
        "itemListElement": [
            {"@type": "ListItem", "position": n + 1, "url": f"{SITE}/bamen/{s['id']}.html", "name": s["title"]}
            for n, s in enumerate(scenes)
        ],
    })
    if qa:
        ld += jsonld({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"].replace("\n", "")}}
                for q in qa
            ],
        })
    ld += breadcrumb([("トップ", "index.html"), ("名場面", "bamen/"), (t["short"], url)])
    og = f'<meta property="og:image" content="{thumb_abs(scenes[0])}">\n'
    qa_html = "".join(
        f'    <section class="tokushu-qa">\n      <h2>{e(q["q"])}</h2>\n'
        + "".join(f"      <p>{e(p)}</p>\n" for p in q["a"].split("\n"))
        + "    </section>\n"
        for q in qa
    )
    if t.get("chapters"):  # 章立て(2026-12-04): 章の見出し+「何が起きたか」の短い説明+カード
        toc = "".join(f'<a href="#sho{n + 1}">{e(c["h"])}<small>{len(c["scenes"])}</small></a>' for n, c in enumerate(t["chapters"]))
        grid = f'    <nav class="tokushu-toc" aria-label="章">{toc}</nav>\n'
        for n, c in enumerate(t["chapters"]):
            cs = [by_id[i] for i in c["scenes"]]
            grid += (f'    <h3 class="tokushu-chapter" id="sho{n + 1}">{e(c["h"])}<small>{e(span_text(cs))}・{len(cs)}場面</small></h3>\n'
                     f'    <p class="tokushu-chapter-text">{e(c["text"])}</p>\n'
                     '    <div class="video-grid">\n' + "\n".join(scene_card(s, 1) for s in cs) + "\n    </div>\n")
    else:
        grid = '    <div class="video-grid">\n' + "\n".join(scene_card(s, 1) for s in scenes) + "\n    </div>\n"
    body = f"""  <section class="hero hero-compact">
    <div class="hero-inner">
      <p class="hero-eyebrow">特集・{e(t["eyebrow"])}</p>
      <h1 class="hero-title">{e(t["h1"])}</h1>
      <p class="hero-lead">{e(t["lead"])}</p>
    </div>
  </section>
  <section class="section">
    <div class="section-head"><h2>{e(t["listHeading"])}</h2><p>{len(scenes)}場面・{e(period)}。カードを押すと、その場面から再生できるページが開きます。</p></div>
{grid}  </section>
  <article class="section section-fur tokushu-body">
{qa_html}  </article>
"""
    return head(f"{t['h1']} | 和歌ぱんだ", t["metaDesc"], url, 1, og + ld, "特集") + body + foot(1)


def index_page(scenes, tokushu, by_id):
    tk_links = "".join(
        f'      <a class="hamake-card" href="../tokushu/{t["key"]}.html"><span class="hamake-year">特集</span><h3>{e(t["short"])}</h3><p>{e(t["cardText"])}</p></a>\n'
        for t in tokushu
    )
    groups = panda_groups(scenes)
    # 名場面がまだないパンダは、個体別アルバムへ案内する(健診R5・2026-12-04)。場面ができれば自動で消える
    has = {p for x in scenes for p in x["pandas"]}
    missing = [n for n in PANDAS if n not in has]
    note = ""
    if missing:
        names = "・".join(f'<a href="../panda/{PANDAS[n][2]}.html">{e(CALL.get(n, n))}</a>' for n in missing)
        note = f'    <p class="bamen-jump-note">{names}の動画は、<span class="nowrap"><a href="../omoide.html#album">個体別アルバム</a>へ</span></p>\n'
    jump = "".join(
        f'      <a class="bamen-jump-btn" href="#{key}"><span class="bamen-jump-faces">'
        + "".join(f'<img src="../img/top/peek/{f}.jpg" alt="" width="44" height="44">' for f in faces)
        + f'</span><span class="bamen-jump-name">{e(label)}</span></a>\n'
        for key, _, label, faces, g in groups
    )
    sections = ""
    for key, title, _, _, g in groups:
        years = sorted({x["date"][:4] for x in g})
        inner = ""
        for y in years:
            gy = [x for x in g if x["date"][:4] == y]
            if len(years) > 1:
                inner += f'    <h3 class="bamen-year">{y}年<small>{len(gy)}場面</small></h3>\n'
            inner += '    <div class="video-grid">\n' + "\n".join(scene_card(x, 1) for x in gy) + "\n    </div>\n"
        if len(g) < 10 and key in {v[2] for v in PANDAS.values()}:  # 場面の少ない子は、動画のアルバムへもつなぐ
            name = next(n for n, v in PANDAS.items() if v[2] == key)
            inner += f'    <p class="acts"><a class="btn btn-2" href="../panda/{key}.html">{CALL.get(name, name)}の動画アルバムへ</a></p>\n'
        sections += (
            f'  <section class="section section-fur bamen-group" id="{key}">\n    <div class="section-head"><h2>{e(title)}</h2><p>{len(g)}場面・撮影日の古い順。</p></div>\n'
            + inner + "  </section>\n"
        )
    og = f'<meta property="og:image" content="{thumb_abs(scenes[0])}">\n'
    ld = breadcrumb([("トップ", "index.html"), ("名場面", "bamen/")])
    body = f"""  <section class="hero hero-compact">
    <div class="hero-inner">
      <p class="hero-eyebrow">名場面</p>
      <h1 class="hero-title">白浜のパンダ 浜家の名場面</h1>
      <p class="hero-lead">YouTubeで公開した動画から、1場面ずつ取り出しました。押すと、その場面の秒から再生できます。</p>
    </div>
  </section>
  <nav class="section bamen-jump" aria-label="パンダで選ぶ">
    <p class="bamen-jump-title">パンダで選ぶ</p>
    <div class="bamen-jump-list">
{jump}    </div>
{note}  </nav>
  <section class="section" id="tokushu">
    <div class="section-head"><h2>特集</h2></div>
    <div class="hamake-grid">
{tk_links}    </div>
  </section>
{sections}"""
    return head("白浜のパンダ 浜家の名場面 | 和歌ぱんだ", "和歌山・白浜で撮った浜家のパンダの名場面を、1場面ずつその秒から見られるページです。", "bamen/", 1, og + ld) + body + foot(1)


def sitemap():
    # 検索に出さないページ(noindex: 家族あてのあけおめページなど)は載せない
    pages = sorted(p.relative_to(BASE).as_posix() for p in BASE.rglob("*.html") if 'content="noindex' not in p.read_text(encoding="utf-8")
                   and not any(part.startswith((".", "_")) for part in p.relative_to(BASE).parts))
    today = dt.date.today().isoformat()
    urls = []
    for p in pages:
        loc = f"{SITE}/" if p == "index.html" else f"{SITE}/{p[:-len('index.html')]}" if p.endswith("/index.html") else f"{SITE}/{p}"
        urls.append(f"  <url><loc>{loc}</loc><lastmod>{today}</lastmod></url>")
    (BASE / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls) + "\n</urlset>\n", encoding="utf-8")
    return len(urls)


FACES = ["楓浜", "良浜", "結浜", "彩浜", "桜浜", "桃浜", "永明"]


def top_page(scenes):
    """トップ=だれに会いますか。7頭の顔が入口+今日の1枚+つぎへ。動きは js/dareni.js(日付で変わるのも見る人の端末の中だけ)。
    プログラムが動かなくても、顔→その子の名場面の一覧、写真→場面ページ、で場面へ行ける"""
    groups = panda_groups(scenes)
    alone = {k for k, *_ in groups}
    key_of = {n: PANDAS[n][2] if PANDAS[n][2] in alone else next(k for k, _, _, _, g in groups if n in g[0]["pandas"]) for n in FACES}
    faces = "".join(
        f'<li><a class="face" data-p="{n}" href="bamen/#{key_of[n]}"><img src="img/top/peek/{PANDAS[n][2]}.jpg" alt="" width="360" height="360"><span>{n}</span></a></li>'
        for n in FACES)
    faces += '<li><a class="face face-day no-ph" data-p="" href="kinenbi-calendar.html"><span class="day" id="day" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M7 2v4M17 2v4M3.5 9.5h17M5 4h14a1.5 1.5 0 0 1 1.5 1.5v14A1.5 1.5 0 0 1 19 21H5a1.5 1.5 0 0 1-1.5-1.5v-14A1.5 1.5 0 0 1 5 4z"/></svg></span><span class="no-ph">今日の1枚</span></a></li>'
    by_id = {s["id"]: s for s in scenes}
    x = by_id[LOOK["first"]["楓浜"]]
    fu = sorted((s for s in scenes if "楓浜" in s["pandas"] and s["id"] != x["id"]), key=lambda s: abs((d(s["date"]) - d(x["date"])).days))[:8]
    cards = "".join(small_card(s, "bamen/", "") for s in fu)
    links = [("bamen/", "名場面をぜんぶ見る", f"{len(scenes)}場面"), ("bamen/#tokushu", "特集", "帰宅劇、親子、赤ちゃん楓浜"),
             ("fuuhin-monogatari.html", "楓浜ものがたり", "誕生から旅立ちまで"), ("omoide.html#nenpyo", "白浜の日々の年表", "2020年から2025年"),
             ("kinenbi-calendar.html", "記念日カレンダー", "何年前のこの日"), ("omoide.html#album", "個体別アルバム", "浜家7頭"),
             ("meiba-shu.html", "テーマ別に見る", "落ち芸、寝顔など"), ("omoide.html", "2,000本のサムネでできた楓浜", "思い出のページ")]
    links_html = "".join(f'<li><a href="{u}"><b>{e(t)}</b><span>{e(m)}</span></a></li>' for u, t, m in links)
    title = "浜家の思い出、ぜんぶここに。白浜のパンダの名場面 | 和歌ぱんだ"
    desc = f"和歌山・白浜のアドベンチャーワールドで暮らした浜家(楓浜・良浜・結浜・彩浜・桜浜・桃浜・永明)の名場面{len(scenes)}場面。会いたい子の顔を押すと、その子の場面をその秒から見られます。個人が運営するファンのサイトです。"
    # 前のトップの中の場所(年表・アルバムなど)へのリンクは、引っ越し先へ送る
    extra = f"""<meta property="og:image" content="{SITE}/img/og.jpg">
<script>document.documentElement.classList.add("js");if(/^#(tegami|nenpyo|y20\\d\\d|videos|shinsaku|panda|album)$/.test(location.hash))location.replace("omoide.html"+location.hash);</script>
""" + jsonld({"@context": "https://schema.org", "@type": "WebSite", "name": "和歌ぱんだ", "url": f"{SITE}/", "description": desc})
    body = f"""  <section class="meet" id="top">
    <div class="who"><p class="kicker">白浜のパンダ 浜家の名場面</p><h1>だれに会いますか</h1>
      <ul class="faces" id="faces">{faces}</ul></div>
    <div class="yard" id="yard">
      <p class="cap no-ph" id="cap" role="status"></p>
      <div class="ears"><div class="player" id="player">{poster(x, "", f'bamen/{x["id"]}.html')}</div></div>
      <p class="t"><a id="t" href="bamen/{x["id"]}.html">{e(no_yomi(x["title"]))}</a></p><p class="mm" id="mm">{e(date_label(x["date"]))}・{exact_length(x)}</p>
      <button type="button" class="btn btn-next" id="next" hidden></button>
    </div>
  </section>
  <section class="pick"><div class="wrap"><h2 id="ph">楓浜の名場面</h2><div class="chips" id="chips" role="group" aria-label="場面の種類" hidden></div>
    <div class="cards" id="cards">{cards}</div><p class="acts" id="pm"><a class="btn btn-2" href="bamen/">名場面 {len(scenes)}場面の一覧へ</a></p></div></section>
  <section class="letter"><div class="wrap"><h2>和歌ぱんだからの手紙</h2>
    <p>2020年11月22日、白浜で楓浜(ふうひん)が生まれました。ころころ転がって、飼育員さんのあとを追いかけて。その日々を、カメラ越しに見せてもらいました。</p>
    <p>いま、白浜にパンダはいません。それでも、あの日々は動画の中に残っています。</p>
    <p>中国で暮らす浜家のみんなの健康を祈りながら、白浜に、またパンダがやってくる日を願って。</p>
    <p class="sign">和歌ぱんだ</p>
    <p><a href="omoide.html#tegami">手紙の全文を読む</a></p></div></section>
  <section class="doors"><div class="wrap"><h2>もっと浜家を</h2><ul class="links">{links_html}</ul>
    <p class="note no-ph">個人が運営するファンのサイトです。<span class="nowrap">アドベンチャーワールドの</span><span class="nowrap">公式サイトではありません。</span></p></div></section>
"""
    return play_head(title, desc, "", 0, extra) + body + play_foot(0)


def omoide_count(n):
    """思い出ページのボタン「名場面 ◯場面を見る」の数を、いまの場面数に書き換える"""
    import re
    p = BASE / "omoide.html"
    s = p.read_text(encoding="utf-8")
    s2, k = re.subn(r'(<span class="bamen-count">)\d+(</span>)', rf"\g<1>{n}\g<2>", s)
    assert k == 1, "思い出ページのボタンの数の場所が見つからない"
    if s2 != s:
        p.write_text(s2, encoding="utf-8")


def main():
    scenes = json.loads(BAMEN.read_text(encoding="utf-8"))
    tokushu = json.loads(TOKUSHU.read_text(encoding="utf-8"))
    for t in tokushu:  # 章立ての特集は、章の場面をつなげたものを場面の一覧にする(二重に持たない)
        if t.get("chapters"):
            assert "scenes" not in t, f"{t['key']}: chapters と scenes を両方書かない"
            t["scenes"] = [i for c in t["chapters"] for i in c["scenes"]]
    for s in scenes:  # 確定していない個体名は載せない
        for p in s["pandas"]:
            assert p in PANDAS, f"{s['id']}: 個体名が確定していない → {p}"
    ids = [s["id"] for s in scenes]
    assert len(ids) == len(set(ids)), "場面IDが重複している"
    by_id = {s["id"]: s for s in scenes}
    for t in tokushu:
        assert len(t["scenes"]) == len(set(t["scenes"])), f"{t['key']}: 特集の中で場面が重複している"
        for i in t["scenes"]:
            assert i in by_id, f"{t['key']}: 場面がない → {i}"
        if t.get("needShiikuin"):  # 飼育員さんの特集: 札(shiikuin)の場面だけ・入れ忘れを知らせる
            for i in t["scenes"]:
                assert by_id[i].get("shiikuin"), f"{t['key']}: 飼育員さんの札がない場面 → {i}"
            left = [s["id"] for s in scenes if s.get("shiikuin") and s["id"] not in t["scenes"] and s["id"] not in t.get("leftOut", {})]
            if left:
                print(f"※ {t['key']}: 飼育員さんの札があるのに特集に入っていない場面(入れるか leftOut に理由を書く): {', '.join(left)}")
    nav_of = chain(panda_groups(scenes))
    tokushu_of = {}
    for t in tokushu:
        for i in t["scenes"]:
            tokushu_of.setdefault(i, t)
    (BASE / "bamen").mkdir(exist_ok=True)
    (BASE / "tokushu").mkdir(exist_ok=True)
    for s in scenes:
        (BASE / "bamen" / f"{s['id']}.html").write_text(scene_page(s, scenes, tokushu_of, nav_of[s["id"]]), encoding="utf-8")
    for t in tokushu:
        (BASE / "tokushu" / f"{t['key']}.html").write_text(tokushu_page(t, by_id), encoding="utf-8")
    (BASE / "bamen" / "index.html").write_text(index_page(scenes, tokushu, by_id), encoding="utf-8")
    scenes_js(scenes)
    (BASE / "index.html").write_text(top_page(scenes), encoding="utf-8")
    omoide_count(len(scenes))
    n = sitemap()
    print(f"場面ページ {len(scenes)}枚・特集 {len(tokushu)}本・一覧1枚・トップ・sitemap {n}件を出力")


if __name__ == "__main__":
    main()
