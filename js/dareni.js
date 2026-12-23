/* だれに会いますか(トップと場面ページ・2026-12-22)
   掟: 再生は見る人が押したときだけ始める(自動で次へ進めない)。場面が終わっても動画は止めず、「つぎへ」を目立たせる。
       YouTubeの枠は1ページに1つだけ作り、場面を替えても使い回す。
   場面のデータは js/scenes.js(scripts/build_bamen.py が作る)
   解析(GA4)に数える出来事: scene_play(再生)・scene_half(半分)・scene_end(終わり)・next_click(つぎへ)・face_select(顔) */
(() => {
  "use strict";
  const S = window.SCENES, ALBUM = window.ALBUM, byId = Object.fromEntries(S.map(x => [x.id, x]));
  Object.values(ALBUM).flat().forEach(x => { byId[x.id] = x; });
  const SLUG = { 楓浜: "fuuhin", 良浜: "rauhin", 結浜: "yuihin", 彩浜: "saihin", 桜浜: "ouhin", 桃浜: "touhin", 永明: "eimei" };
  const nameOf = slug => Object.keys(SLUG).find(n => SLUG[n] === slug) || "";
  const call = n => n === "永明" ? "永明さん" : n;
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const jd = d => { const [y, m, a] = d.split("-").map(Number); return `${y}年${m}月${a}日`; };
  const md = d => { const [, m, a] = d.split("-").map(Number); return `${m}月${a}日`; };
  const len = x => { const s = x.e - x.s; return s < 60 ? `${s}秒` : `${Math.floor(s / 60)}分${s % 60 ? (s % 60) + "秒" : ""}`; };
  const meta = x => `<span class="nowrap">${x.ym ? jd(x.d).replace(/月.*/, "月") : jd(x.d)}${x.pub ? "公開" : ""}・</span><span class="nowrap">${x.whole ? "動画まるごと " : ""}${len(x)}</span>`;
  const up = document.body.dataset.up || "", q = new URLSearchParams(location.search);
  const src = x => x.whole ? `https://i.ytimg.com/vi/${x.v}/hqdefault.jpg` : `${up}img/bamen/${x.id}.jpg`;
  const photo = (x, eager) => `<span class="ph${x.c ? " ph-crop" : ""}"><img src="${src(x)}" alt="${esc(x.alt)}" width="640" height="360"${eager ? "" : ' loading="lazy"'}></span>`;
  const ytUrl = x => `https://www.youtube.com/watch?v=${x.v}${x.s ? `&t=${x.s}s` : ""}`;
  const count = (name, data) => { if (window.gtag) window.gtag("event", name, data); };
  const newTab = e => e.metaKey || e.ctrlKey || e.shiftKey;

  // YouTubeの部品は、ページが出そろってから1回だけ読む(先に押されたら、その時に読む)
  let api = null;
  const loadApi = () => api || (api = new Promise((ok, ng) => {
    window.onYouTubeIframeAPIReady = () => ok(window.YT);
    const s = document.createElement("script"); s.src = "https://www.youtube.com/iframe_api"; s.async = true; s.onerror = ng; document.head.append(s);
  }));

  function player(box, { onEnd } = {}) {
    // 枠は押される前に用意しておき、押した瞬間に動かす。始まらない端末では2.5秒で写真を外し、YouTubeの再生ボタンを出す
    let yt = null, ready = false, making = false, cur = null, on = false, seen = false, done = false, half = false, broken = false, failed = false;
    box.innerHTML = '<div class="yt-box" inert><div></div></div><div class="cover"></div>';
    box.tabIndex = -1; box.setAttribute("role", "region");
    const cover = box.querySelector(".cover"), ytBox = box.querySelector(".yt-box");
    const uncover = x => { if (cur === x && on) cover.innerHTML = ""; };
    const fail = () => { failed = true; cover.innerHTML = `<p class="yt-err">ここでは再生できませんでした。<a href="${ytUrl(cur)}" target="_blank" rel="noopener">YouTubeでこの場面から見る</a></p>`; };
    const arg = () => ({ videoId: cur.v, startSeconds: cur.s });
    const name = () => { yt.getIframe().title = cur.t; };
    function load() { failed = false; yt.loadVideoById(arg()); name(); setTimeout(x => { if (!failed) uncover(x); }, 2500, cur); }   // 再生できない時の案内は、外さずに残す
    function make() {
      if (making) return; making = true;
      loadApi().then(YT => {
        yt = new YT.Player(ytBox.firstElementChild, {
          videoId: cur.v, width: "100%", height: "100%", playerVars: { start: cur.s, rel: 0, playsinline: 1 },
          events: {
            onReady: () => { ready = true; name(); if (on) load(); else yt.cueVideoById(arg()); },
            onStateChange: e => { if (e.data === 1) uncover(cur); if (e.data === 0 && on && cur.whole) end(); },
            onError: () => { if (on) fail(); }
          }
        });
      }).catch(() => { broken = true; if (on) fail(); });
    }
    function show(x, start) {
      cur = x; seen = done = half = on = failed = false; ytBox.inert = true; box.setAttribute("aria-label", `再生画面: ${x.t}`);
      if (ready && !start) { yt.cueVideoById(arg()); name(); }
      cover.innerHTML = `<button class="poster${x.r ? " poster-r" : ""}" type="button" aria-label="再生: ${esc(x.t)}">${photo(x, true)}<span class="play"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.2v13.6L19 12z"/></svg><span>再生 ${len(x)}</span></span></button>`;
      cover.firstElementChild.addEventListener("click", () => run("poster"));
      if (start) run(start);
    }
    function run(from) {
      const x = cur; on = true; ytBox.inert = false; count("scene_play", { scene_id: x.id, from });
      cover.innerHTML = `<div class="hold${x.r ? " poster-r" : ""}">${photo(x, true)}<span class="play">映しています…</span></div>`;
      box.focus({ preventScroll: true });
      if (ready) load(); else if (broken) fail(); else { make(); setTimeout(() => { if (!ready && on && cur === x) fail(); }, 10000); }
    }
    function end() { if (done) return; done = true; count("scene_end", { scene_id: cur.id }); onEnd && onEnd(cur); }
    if (document.readyState === "complete") setTimeout(make, 300); else addEventListener("load", () => setTimeout(make, 300));
    setInterval(() => {
      if (!ready || !on || done || !cur) return;
      const t = yt.getCurrentTime(), v = ((yt.getVideoData && yt.getVideoData()) || {}).video_id;
      if (v !== cur.v) return;
      if (t >= cur.s - 3 && t < cur.e) seen = true;          // 前の動画の秒で「終わり」と間違えない
      if (seen && !half && t >= (cur.s + cur.e) / 2) { half = true; count("scene_half", { scene_id: cur.id }); }
      if (seen && !cur.whole && t >= cur.e) end();
    }, 400);
    return { show };
  }

  const card = (x, href) => `<a class="card" href="${href}" data-id="${x.id}">${photo(x)}<span class="card-t">${esc(x.t)}</span><span class="card-m">${meta(x)}</span></a>`;

  /* ---------- トップ ---------- */
  function top() {
    const KIND = [["", "すべて"], ["shiiku", "飼育員さんと"], ["mama", "ママと子で"], ["dakko", "飼育員さんの抱っこ"], ["koro", "ころん"], ["nene", "ねんね"], ["mogu", "もぐもぐ"]];
    // ?today=2026-12-25 で日付を試せる(読めない日付や、2月31日のような無い日は無視して、本当の今日を使う)
    const tryDay = /^\d{4}-\d\d-\d\d$/.test(q.get("today") || "") ? new Date(q.get("today") + "T12:00:00Z") : null;
    const now = tryDay && !isNaN(tryDay) && tryDay.toISOString().slice(0, 10) === q.get("today") ? new Date(tryDay.getUTCFullYear(), tryDay.getUTCMonth(), tryDay.getUTCDate(), 12) : new Date();
    const key = `${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
    const day = k => (Date.UTC(2024, +k.slice(0, 2) - 1, +k.slice(3)) - Date.UTC(2024, 0, 1)) / 864e5;
    const far = k => { const a = Math.abs(day(k) - day(key)); return Math.min(a, 366 - a); };
    // 今日の1枚: 場面のある日を1年の順に並べ、今日にいちばん近い日から始める(同じ近さなら、1月から数えて先に来る日)
    const year = S.slice().sort((a, b) => a.d.slice(5).localeCompare(b.d.slice(5)) || a.d.localeCompare(b.d));
    const near = year.reduce((m, x) => far(x.d.slice(5)) < far(m.d.slice(5)) ? x : m).d.slice(5);
    const at = year.findIndex(x => x.d.slice(5) === near), DAYS = year.slice(at).concat(year.slice(0, at));

    let who = "", kind = "", list = [], i = 0, first = 0, shown = 8, ended = false;
    const P = player($("player"), { onEnd: () => { ended = true; button(); } });
    const has = (x, k) => !k || (x.g || []).includes(k) || (x.g || []).includes(k + ":" + who);
    const keep = () => { try { sessionStorage.setItem("dareni", JSON.stringify([who, kind, list[i].id])); } catch (e) {} };

    function choose(w, k, id) {
      who = w; kind = k; shown = 8;
      const mine = S.filter(x => x.p.includes(who));
      list = who ? mine.filter(x => has(x, kind)).concat(kind ? [] : ALBUM[who] || []) : DAYS;
      i = Math.max(0, list.findIndex(x => x.id === (id || (who && !kind && window.FIRST[who]))));
      first = i;      // ひとめぐりしたら「はじめの場面にもどる」と出すための目印
      document.querySelectorAll("[data-p]").forEach(b => b.setAttribute("aria-pressed", b.dataset.p === who));
      const chips = who ? KIND.map(([c, n]) => [c, n, mine.filter(x => has(x, c)).length]).filter(a => a[2]) : [];
      $("chips").innerHTML = chips.map(([c, n, m]) => `<button type="button" data-g="${c}" aria-pressed="${c === kind}">${n}<span>${m}</span></button>`).join("");
      $("chips").hidden = mine.length < 9 || chips.length < 3;
      draw();
    }
    function button() {
      const n = list[(i + 1) % list.length], last = (i + 1) % list.length === first, b = $("next");
      const small = !who ? (n.d.slice(5) === list[i].d.slice(5) ? "同じ日を、もう1場面" : `つぎは、${md(n.d)}の白浜`) : last ? "はじめの場面にもどる" : `${call(who)}に、もう1場面会う`;
      b.hidden = false; b.classList.toggle("is-now", ended);
      b.innerHTML = `<b>つぎへ</b><span>${ended ? "この場面はここまで。" : ""}${small}</span>`;
    }
    function draw(start) {
      const x = list[i]; ended = false; $("yard").classList.add("is-on");
      const two = s => `<span class="nowrap">今日は${md("0-" + key)}。</span><span class="nowrap">${s}</span>`;
      $("cap").innerHTML = who ? "" : x.d.slice(5) === key ? two(`${now.getFullYear() - +x.d.slice(0, 4)}年前の今日の白浜です。`)
        : x.d.slice(5) === near ? two(`いちばん近い、${md(x.d)}の場面です。`) : `${md(x.d)}の白浜です。`;
      const t = $("t"); t.textContent = x.t; t.href = x.whole ? ytUrl(x) : href(x);
      if (x.whole) { t.target = "_blank"; t.rel = "noopener"; } else { t.removeAttribute("target"); t.removeAttribute("rel"); }
      $("mm").innerHTML = meta(x); $("ph").textContent = who ? `${call(who)}の名場面` : "このあとの日の白浜";
      button(); cards(); keep(); P.show(x, start);
    }
    const href = x => `bamen/${x.id}.html${who ? "?p=" + SLUG[who] : ""}`;
    function cards(focus) {
      const r = Array.from({ length: list.length - 1 }, (_, k) => list[(i + 1 + k) % list.length]);
      $("cards").innerHTML = r.slice(0, shown).map(y => card(y, y.whole ? ytUrl(y) : href(y))).join("");
      $("pm").innerHTML = (r.length > shown ? '<button type="button" class="btn btn-2" id="mb">もっと見る</button>' : "") + (who ? `<a class="btn btn-2" href="panda/${SLUG[who]}.html">${call(who)}の動画アルバムへ</a>` : `<a class="btn btn-2" href="kinenbi-calendar.html">記念日カレンダーへ</a>`);
      if ($("mb")) $("mb").onclick = () => { const a = shown; shown += 12; cards(a); };
      if (focus) $("cards").children[focus].focus();
    }
    // 場面の少ない子の「動画まるごと」は、カードを押すと上の画面で再生する
    $("cards").addEventListener("click", e => {
      const a = e.target.closest("a[data-id]"); if (!a || newTab(e)) return;
      const k = list.findIndex(x => x.id === a.dataset.id); if (!list[k].whole) return;
      e.preventDefault(); i = k; draw("card"); $("yard").scrollIntoView({ block: "start" });
    });
    document.querySelectorAll("[data-p]").forEach(b => {
      b.setAttribute("role", "button");
      const go = e => { if (newTab(e)) return; e.preventDefault(); choose(b.dataset.p, ""); count("face_select", { panda: who || "今日の1枚" }); };
      b.addEventListener("click", go); b.addEventListener("keydown", e => { if (e.key === " ") go(e); });
    });
    $("chips").addEventListener("click", e => {
      const b = e.target.closest("button"); if (!b) return;
      choose(who, b.dataset.g); $("chips").querySelector('[aria-pressed="true"]').focus({ preventScroll: true });
    });
    $("next").addEventListener("click", () => { count("next_click", { scene_id: list[i].id, page: "top" }); i = (i + 1) % list.length; draw("next"); });
    $("day").innerHTML = `<i>${now.getMonth() + 1}月</i><b>${now.getDate()}</b>`;
    // 場面ページから「戻る」で帰ってきたら、見ていた子のまま出す
    let k = [nameOf(q.get("p")), "", ""];
    if ((performance.getEntriesByType("navigation")[0] || {}).type === "back_forward") try { k = JSON.parse(sessionStorage.getItem("dareni")) || k; } catch (e) {}
    choose(...k);
  }

  /* ---------- 場面ページ ---------- */
  function scene() {
    const idOf = path => decodeURIComponent(path.split("/").pop().replace(/\.html$/, ""));
    let x = byId[document.body.dataset.scene], ended = false, turn = 0;
    const P = player($("player"), { onEnd: () => { ended = true; mark(); } });
    function mark() {      // 場面が終わったら「つぎへ」を目立たせる(本文の差し替え中に終わっても消えない)
      const n = $("next"); if (!n || !ended || n.classList.contains("is-now")) return;
      n.classList.add("is-now"); const l = n.querySelector(".next-l"); l.textContent = "この場面はここまで。" + l.textContent;
    }
    // トップで顔を選んで来たとき(?p=fuuhin)は、「つぎへ」と下の並びを、その子の場面だけにする
    function dress() {
      const slug = new URLSearchParams(location.search).get("p"), who = nameOf(slug), L = who ? S.filter(y => y.p.includes(who)) : [], i = L.indexOf(x);
      if (i < 0) return;
      const tail = `?p=${slug}`, n = L[i + 1], nx = $("next");
      $("home").href = `../index.html${tail}`; $("home").textContent = `${call(who)}のページにもどる`;
      if (n) {
        nx.href = `${n.id}.html${tail}`; nx.dataset.id = n.id;
        nx.innerHTML = `${photo(n, true)}<span class="next-b"><span class="next-l">${call(who)}に、もう1場面会う</span><span class="next-t">${esc(n.t)}</span><span class="next-m">${meta(n)}</span></span><span class="next-go" aria-hidden="true">つぎへ</span>`;
      }       // 最後の場面のつぎは、もとの「つぎへ」のまま(となりの欄の子に会える)
      const pv = $("prev"), b = L[i - 1];
      if (pv && b) { pv.href = `${b.id}.html${tail}`; pv.dataset.id = b.id; } else if (pv) pv.remove();
      const more = L.slice(i + 2).concat(L.slice(0, i)).slice(0, 8);
      if (more.length) { $("more-t").textContent = `${call(who)}のほかの場面`; $("more").innerHTML = more.map(y => card(y, `${y.id}.html${tail}`)).join(""); }
    }
    // 「つぎへ」を押したら、枠はそのままで場面だけ替えて、すぐ再生する。文章は次のページから読みこむ
    async function go(id, url, start) {
      const my = ++turn, rest = $("rest"); x = byId[id]; ended = false; P.show(x, start); rest.classList.add("is-changing");
      try {
        const res = await fetch(url.split("?")[0]); if (!res.ok) throw 0;
        const doc = new DOMParser().parseFromString(await res.text(), "text/html"); if (my !== turn) return;
        document.title = doc.title;
        for (const s of ['link[rel="canonical"]', 'meta[name="description"]']) document.querySelector(s).replaceWith(doc.querySelector(s));
        rest.innerHTML = doc.getElementById("rest").innerHTML; rest.classList.remove("is-changing");
        if (start) history.pushState(null, "", url);
        dress(); mark();
      } catch (e) { if (my === turn) location.href = url; }
    }
    $("rest").addEventListener("click", e => {
      const a = e.target.closest("a[data-id]"); if (!a || !byId[a.dataset.id] || newTab(e)) return;
      if (a.id === "next") count("next_click", { scene_id: x.id, page: "scene" });
      e.preventDefault(); go(a.dataset.id, a.getAttribute("href"), a.id || "card"); scrollTo({ top: 0, behavior: "instant" });
    });
    addEventListener("popstate", () => { const id = idOf(location.pathname); if (byId[id]) go(id, location.href, ""); });
    dress(); P.show(x);
  }

  if (document.body.dataset.scene) scene(); else top();
})();
