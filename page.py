"""Building the HTML page that shows the collection in the browser.

The page is a single file with the data inside it. The template lives in this
module, and not in a separate .html file, so that PyInstaller bundles it in the
.exe without extra options.
"""

from __future__ import annotations

import json


def build_page(document: dict) -> str:
    """Return the HTML page for a document made by `build_document`."""
    data = json.dumps(document, ensure_ascii=False, separators=(",", ":"))
    # Game names come from PSN: escaped, so that none can close the <script> element.
    data = data.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return _TEMPLATE.replace("__DATA__", data)


# The text is in English and is translated in the browser when its language is Portuguese.
# Everything that comes from the data is written with textContent, never as HTML.
_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src https: http: data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>PSN games</title>
<style>
:root {
  color-scheme: light dark;
  --bg: light-dark(#ffffff, #101216);
  --ink: light-dark(#14171c, #f1f3f6);
  --soft: light-dark(#59616d, #a7afbb);
  --field: light-dark(#eef0f3, #1e2229);
  --line: light-dark(#8a919c, #69717d);
  --blue: light-dark(#0a4fc4, #7fb0ff);
  --band: light-dark(#0a4fc4, #0b3a8c);
  --coral: #ffc2b8;
  --gutter: max(5vw, 16px);
}
* { box-sizing: border-box; min-width: 0; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 16px/1.5 "Segoe UI", system-ui, -apple-system, Roboto, sans-serif; }
button, input, select { font: inherit; color: inherit; }
:focus-visible { outline: 3px solid var(--blue); outline-offset: 2px; }
[hidden] { display: none !important; }

header { position: relative; overflow: hidden; background: var(--band); color: #fff; padding: clamp(24px, 4vw, 48px) var(--gutter); }
header > svg { position: absolute; right: -20px; top: 50%; width: min(46vw, 760px); transform: translateY(-50%); fill: none; stroke: #fff; stroke-width: 9; opacity: .13; }
header > :not(svg) { position: relative; }
h1 { margin: 0; font-size: clamp(32px, 5vw, 50px); line-height: 1.05; font-weight: 700; overflow-wrap: anywhere; }
header p { margin: 8px 0 0; }
.totals { display: flex; flex-wrap: wrap; gap: 16px clamp(24px, 5vw, 64px); margin: 28px 0 0; }
.totals div { display: flex; flex-direction: column-reverse; }
.totals dt { font-size: 15px; }
.totals dd { margin: 0; font-size: clamp(28px, 4vw, 44px); line-height: 1.1; font-weight: 700; }
.totals div:last-child dd { color: var(--coral); }

.tools { display: flex; flex-wrap: wrap; align-items: end; gap: 12px; padding: 20px var(--gutter) 0; }
.tools label { display: grid; gap: 4px; font-size: 14px; color: var(--soft); }
.tools .search { flex: 1 1 260px; }
.tools input, .tools select, .tools button { min-height: 44px; border: 1px solid var(--line); border-radius: 8px; background: var(--bg); color: var(--ink); font-size: 16px; padding: 0 12px; max-width: 100%; }
.tools input { width: 100%; }
.tools button { flex: none; white-space: nowrap; cursor: pointer; }
.sort { display: flex; align-items: end; gap: 6px; }
#count { margin: 0; padding: 16px var(--gutter); color: var(--soft); }

#games { list-style: none; margin: 0; padding: 0 var(--gutter) 56px; display: grid; grid-template-columns: repeat(auto-fill, minmax(min(190px, 42vw), 1fr)); gap: 28px 20px; }
#games li { content-visibility: auto; contain-intrinsic-size: auto 330px; }
.card { display: flex; flex-direction: column; width: 100%; height: 100%; padding: 0; border: 0; background: none; text-align: start; cursor: pointer; border-radius: 10px; }
.cover { position: relative; display: block; width: 100%; aspect-ratio: 1; border-radius: 10px; overflow: hidden; background: var(--field); }
.cover img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; background: var(--field); }
.cover svg { position: absolute; inset: 0; width: 100%; height: 100%; fill: none; stroke: #fff; stroke-width: 9; }
.badge { position: absolute; left: 8px; bottom: 8px; padding: 2px 9px; border-radius: 6px; background: #14171c; color: #fff; font-size: 13px; font-weight: 600; }
.name { margin-top: 10px; font-weight: 600; line-height: 1.3; overflow-wrap: anywhere; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.card:hover .name { text-decoration: underline; }
.meta { font-size: 14px; color: var(--soft); }
.meta b { color: var(--ink); font-size: 16px; }
.trophies { margin-top: auto; padding-top: 6px; display: flex; justify-content: space-between; gap: 8px; font-size: 14px; }
.bar { display: block; width: 100%; height: 6px; margin-top: 4px; border-radius: 3px; background: var(--field); overflow: hidden; }
.bar i { display: block; height: 100%; background: var(--blue); }
#empty { padding: 32px var(--gutter) 72px; }
#empty button { min-height: 44px; padding: 0 16px; border: 0; border-radius: 8px; background: #0a4fc4; color: #fff; cursor: pointer; }

dialog { width: min(680px, calc(100vw - 32px)); max-height: calc(100vh - 32px); overflow: auto; border: 0; border-radius: 14px; padding: 24px; background: var(--bg); color: var(--ink); }
dialog::backdrop { background: rgb(0 0 0 / .6); }
#d-trophies { margin: 4px 0 20px; border-top: 1px solid var(--field); padding-top: 18px; }
#d-trophies p { margin: 0; color: var(--soft); }
.tabs { display: flex; gap: 8px; margin-bottom: 8px; }
.tabs button, .again { min-height: 40px; padding: 0 16px; border: 1px solid var(--line); border-radius: 8px; background: none; cursor: pointer; }
.tabs [aria-pressed="true"] { background: #0a4fc4; border-color: #0a4fc4; color: #fff; font-weight: 600; }
.again { margin-top: 10px; }
.list { list-style: none; margin: 0; padding: 0; }
.list li { display: grid; grid-template-columns: 48px 1fr auto; gap: 14px; align-items: center; padding: 10px 0; border-bottom: 1px solid var(--field); }
.list img, .list i { width: 48px; height: 48px; border-radius: 8px; background: var(--field); object-fit: cover; }
.list b { display: block; line-height: 1.3; overflow-wrap: anywhere; }
.list span { display: block; font-size: 14px; line-height: 1.4; color: var(--soft); overflow-wrap: anywhere; }
.list .side { text-align: end; }
.list .side b { font-size: 14px; }
.reveal { padding: 0; border: 0; background: none; font-size: 14px; color: var(--blue); text-decoration: underline; cursor: pointer; }
.detail { display: grid; grid-template-columns: 220px 1fr; gap: 24px; }
dialog h2 { margin: 0; font-size: 26px; line-height: 1.15; overflow-wrap: anywhere; }
dialog dl { display: grid; grid-template-columns: auto 1fr; gap: 6px 20px; margin: 16px 0; }
dialog dt { color: var(--soft); }
dialog dd { margin: 0; text-align: end; font-weight: 600; }
dialog form button { display: block; margin-inline-start: auto; min-height: 44px; padding: 0 20px; border: 1px solid var(--line); border-radius: 8px; background: none; cursor: pointer; }
@media (max-width: 600px) {
  header > svg { display: none; }
  .detail { grid-template-columns: 1fr; }
  .detail .cover { width: 150px; }
  .tools label, .sort { flex: 1 1 100%; }
  .tools select { width: 100%; }
}
</style>
</head>
<body>
<header>
  <svg viewBox="0 0 460 110" aria-hidden="true"><path d="M55 12 100 92H10Z"/><circle cx="170" cy="55" r="42"/><path d="m248 15 80 80m0-80-80 80"/><path d="M365 15h80v80h-80z"/></svg>
  <h1 id="owner"></h1>
  <p id="date"></p>
  <dl class="totals">
    <div><dt data-t="games">games</dt><dd id="t-games"></dd></div>
    <div><dt data-t="hours">hours played</dt><dd id="t-hours"></dd></div>
    <div><dt data-t="trophies">trophies</dt><dd id="t-trophies"></dd></div>
    <div><dt data-t="platinums">platinums</dt><dd id="t-platinums"></dd></div>
  </dl>
</header>
<main>
  <div class="tools">
    <label class="search"><span data-t="search">Search by name</span><input id="search" type="search" autocomplete="off"></label>
    <label><span data-t="platform">Platform</span><select id="platform"><option value="" data-t="allPlatforms">All</option></select></label>
    <label><span data-t="status">Trophies</span><select id="status">
      <option value="" data-t="all">All</option>
      <option value="platinum" data-t="withPlatinum">With platinum</option>
      <option value="complete" data-t="complete">100% complete</option>
      <option value="progress" data-t="inProgress">In progress</option>
      <option value="zero" data-t="zero">No trophies earned</option>
      <option value="none" data-t="noData">No trophy data</option>
    </select></label>
    <div class="sort">
      <label><span data-t="sort">Sort by</span><select id="sort">
        <option value="hours_played" data-t="sHours">Hours played</option>
        <option value="name" data-t="sName">Name</option>
        <option value="last_played" data-t="sLast">Last played</option>
        <option value="first_played" data-t="sFirst">First played</option>
        <option value="trophy_progress_pct" data-t="sProgress">Trophy progress</option>
        <option value="trophies_earned" data-t="sEarned">Trophies earned</option>
      </select></label>
      <button id="direction" type="button"></button>
    </div>
  </div>
  <p id="count" role="status"></p>
  <ul id="games"></ul>
  <div id="empty" hidden><p data-t="empty">No games match these filters.</p><button id="clear" type="button" data-t="clear">Clear filters</button></div>
</main>
<dialog id="dialog" aria-labelledby="d-name">
  <div class="detail"><div id="d-cover"></div><div><h2 id="d-name"></h2><dl id="d-list"></dl></div></div>
  <section id="d-trophies" aria-live="polite" hidden></section>
  <form method="dialog"><button data-t="close">Close</button></form>
</dialog>
<script type="application/json" id="data">__DATA__</script>
<script>
"use strict";
{
  const EN = {
    title: "PSN games of", exported: "Exported on", of: "of", trophies: "trophies", shown: "games shown", oneShown: "game shown",
    noHours: "No play time data", noTrophies: "No trophy data", platinum: "Platinum", gold: "Gold", silver: "Silver", bronze: "Bronze",
    dHours: "Hours played", times: "Times played", first: "First played", last: "Last played",
    dTrophies: "Trophies", dProgress: "Trophy progress", dPlatform: "Platform",
    asc: "Ascending", desc: "Descending",
    missing: "Missing", owned: "Earned", loading: "Loading the trophies...", retry: "Try again",
    waiting: "Waiting for PlayStation's request limit:", minutes: "min",
    hiddenTrophy: "Hidden trophy", reveal: "Show it", earnedOn: "Earned on", players: "of players have it", done: "done",
    notLoaded: "To see here which trophies are missing, open this game in the program before exporting the report.",
  };
  const PT = {
    title: "Jogos PSN de", exported: "Exportado em", of: "de", shown: "jogos na lista", oneShown: "jogo na lista",
    noHours: "Sem dados de horas", noTrophies: "Sem dados de troféus", platinum: "Platina", gold: "Ouro", silver: "Prata", bronze: "Bronze",
    dHours: "Horas jogadas", times: "Vezes jogado", first: "Jogado pela primeira vez", last: "Jogado pela última vez",
    dTrophies: "Troféus", dProgress: "Progresso dos troféus", dPlatform: "Plataforma",
    asc: "Crescente", desc: "Decrescente",
    missing: "Faltam", owned: "Já ganhos", loading: "A carregar os troféus...", retry: "Tentar de novo",
    waiting: "À espera do limite de pedidos da PlayStation:", minutes: "min",
    hiddenTrophy: "Troféu secreto", reveal: "Mostrar", earnedOn: "Ganho em", players: "dos jogadores têm-no", done: "feito",
    notLoaded: "Para veres aqui os troféus que faltam, abre este jogo no programa antes de exportar o relatório.",
    games: "jogos", hours: "horas jogadas", trophies: "troféus", platinums: "platinas",
    search: "Pesquisar pelo nome", platform: "Plataforma", status: "Troféus", all: "Todos", allPlatforms: "Todas",
    withPlatinum: "Com platina", complete: "100% completo", inProgress: "Em progresso", zero: "Nenhum troféu ganho", noData: "Sem dados de troféus",
    sort: "Ordenar por", sHours: "Horas jogadas", sName: "Nome", sLast: "Última vez jogado", sFirst: "Primeira vez jogado",
    sProgress: "Progresso dos troféus", sEarned: "Troféus ganhos",
    empty: "Nenhum jogo corresponde a estes filtros.", clear: "Limpar filtros", close: "Fechar",
  };
  const $ = id => document.getElementById(id);
  const portuguese = /^pt\b/i.test(navigator.language || "");
  const T = portuguese ? PT : EN;
  const locale = portuguese ? navigator.language : "en";
  if (portuguese) {
    document.documentElement.lang = navigator.language;
    for (const e of document.querySelectorAll("[data-t]")) e.textContent = PT[e.dataset.t];
  }

  const doc = JSON.parse($("data").textContent);
  const number = n => n.toLocaleString(locale);
  const date = iso => new Date(iso).toLocaleDateString(locale, { day: "numeric", month: "short", year: "numeric" });
  const plain = s => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
  const el = (tag, className, text) => {
    const e = document.createElement(tag);
    if (className) e.className = className;
    if (text !== undefined) e.textContent = text;
    return e;
  };

  // Drawn cover for games without an image, or whose image does not load.
  const SHAPES = [
    ["#0b7a6b", "M55 18 98 92H12Z"],
    ["#c23b3b", "M55 13a42 42 0 1 0 .1 0Z"],
    ["#3f5fc4", "m18 18 74 74m0-74-74 74"],
    ["#a8447f", "M17 17h76v76H17z"],
  ];
  function cover(game) {
    const box = el("span", "cover");
    let hash = 0;
    for (const c of game.name) hash = (hash * 31 + c.codePointAt(0)) >>> 0;
    const [color, path] = SHAPES[hash % SHAPES.length];
    box.style.background = color;
    box.innerHTML = `<svg viewBox="-35 -35 180 180" aria-hidden="true"><path d="${path}"/></svg>`;
    if (/^https?:\/\//i.test(game.cover_url || "")) {
      const img = el("img");
      img.alt = "";
      img.loading = "lazy";
      img.decoding = "async";
      img.addEventListener("error", () => img.remove());
      img.src = game.cover_url;
      box.append(img);
    }
    return box;
  }

  function status(g) {
    if (g.trophies_earned === null) return ["none"];
    const list = [];
    if (g.has_platinum) list.push("platinum");
    if (g.trophy_progress_pct === 100) list.push("complete");
    if (!g.trophies_earned) list.push("zero");
    if (!list.length) list.push("progress");
    return list;
  }

  function card(g) {
    const li = el("li"), button = el("button", "card"), box = cover(g);
    button.type = "button";
    if (g.has_platinum) box.append(el("span", "badge", T.platinum));
    const meta = el("span", "meta");
    if (g.hours_played === null) meta.append(T.noHours);
    else meta.append(el("b", "", `${number(g.hours_played)} h`));
    if (g.platforms.length) meta.append(` · ${g.platforms.join(", ")}`);
    button.append(box, el("span", "name", g.name), meta);
    const line = el("span", "trophies");
    if (g.trophies_earned === null) {
      line.append(el("span", "meta", T.noTrophies));
      button.append(line);
    } else {
      const pct = g.trophy_progress_pct ?? 0, bar = el("span", "bar"), fill = el("i");
      line.append(el("span", "", `${g.trophies_earned} ${T.of} ${g.trophies_total} ${T.trophies}`), el("span", "", `${pct}%`));
      fill.style.width = `${pct}%`;
      bar.append(fill);
      button.append(line, bar);
    }
    button.addEventListener("click", () => open(g));
    li.append(button);
    return li;
  }

  // The trophies of each game are asked for when it is opened, and only inside the program.
  let host = false, opened = null;
  window.addEventListener("message", event => {
    if (event.source !== window.parent || window.parent === window) return;
    const { type, id, trophies, error, waiting } = event.data || {};
    if (type === "host") host = true;
    if (type !== "trophies") return;
    const g = doc.games.find(g => g.trophy_list_id === id);
    if (!g) return;
    if (trophies) g.trophies = trophies;
    g.waiting = waiting;
    g.error = error;
    g.asked = !trophies && !error;
    if (g === opened) showTrophies(g);
  });

  function trophyItem(t) {
    const li = el("li"), text = el("div"), side = el("div", "side");
    let icon = el("i");
    if (/^https?:\/\//i.test(t.icon_url || "") && (t.earned || !t.hidden)) {
      icon = el("img");
      icon.alt = "";
      icon.loading = "lazy";
      icon.addEventListener("error", () => icon.replaceWith(el("i")));
      icon.src = t.icon_url;
    }
    const describe = () => text.replaceChildren(el("b", "", t.name), el("span", "", t.detail));
    if (t.hidden && !t.earned) {
      const reveal = el("button", "reveal", T.reveal);
      reveal.type = "button";
      reveal.addEventListener("click", describe);
      text.append(el("b", "", T.hiddenTrophy), reveal);
    } else describe();
    if (t.earned && t.earned_at) side.append(el("span", "", `${T.earnedOn} ${date(t.earned_at)}`));
    if (!t.earned && t.progress_pct) side.append(el("span", "", `${t.progress_pct}% ${T.done}`));
    if (t.earned_by_pct !== null) side.append(el("span", "", `${number(t.earned_by_pct)}% ${T.players}`));
    side.prepend(el("b", "", T[t.type] || ""));
    li.append(icon, text, side);
    return li;
  }

  function showTrophies(g) {
    const box = $("d-trophies");
    box.hidden = !g.trophy_list_id;
    if (box.hidden) return;
    if (g.trophies) {
      const list = el("ul", "list"), tabs = el("div", "tabs");
      const groups = [[T.missing, g.trophies.filter(t => !t.earned)], [T.owned, g.trophies.filter(t => t.earned)]];
      const buttons = groups.map(([label, items]) => {
        const button = el("button", "", `${label} (${items.length})`);
        button.type = "button";
        button.addEventListener("click", () => {
          for (const b of buttons) b.setAttribute("aria-pressed", b === button);
          list.replaceChildren(...items.map(trophyItem));
        });
        return button;
      });
      tabs.append(...buttons);
      box.replaceChildren(tabs, list);
      buttons[groups[0][1].length ? 0 : 1].click();
    } else if (g.error) {
      const again = el("button", "again", T.retry);
      again.type = "button";
      again.addEventListener("click", () => { g.error = null; showTrophies(g); });
      box.replaceChildren(el("p", "", g.error), again);
    } else if (host) {
      const wait = g.waiting > 90 ? `${Math.ceil(g.waiting / 60)} ${T.minutes}` : `${g.waiting} s`;
      box.replaceChildren(el("p", "", g.waiting ? `${T.waiting} ${wait}` : T.loading));
      if (!g.asked) {
        g.asked = true;
        window.parent.postMessage({ type: "trophies", id: g.trophy_list_id }, "*");
      }
    } else box.replaceChildren(el("p", "", T.notLoaded));
  }

  function open(g) {
    opened = g;
    $("d-name").textContent = g.name;
    $("d-cover").replaceChildren(cover(g));
    const rows = [
      [T.dPlatform, g.platforms.join(", ")],
      [T.dHours, g.hours_played === null ? "" : `${number(g.hours_played)} h`],
      [T.times, g.times_played === null ? "" : number(g.times_played)],
      [T.first, g.first_played ? date(g.first_played) : ""],
      [T.last, g.last_played ? date(g.last_played) : ""],
    ];
    if (g.trophies_earned !== null) {
      rows.push([T.dTrophies, `${g.trophies_earned} ${T.of} ${g.trophies_total}`]);
      if (g.trophy_progress_pct !== null) rows.push([T.dProgress, `${g.trophy_progress_pct}%`]);
      for (const k of ["platinum", "gold", "silver", "bronze"]) rows.push([T[k], g.trophy_breakdown[k]]);
    }
    $("d-list").replaceChildren(...rows.flatMap(([k, v]) => [el("dt", "", k), el("dd", "", v === "" ? "–" : v)]));
    showTrophies(g);
    $("dialog").showModal();
    $("dialog").scrollTop = 0;
  }

  const games = doc.games.map(g => ({ ...g, key: plain(g.name), status: status(g), node: card(g) }));
  const collator = new Intl.Collator(locale, { numeric: true, sensitivity: "base" });
  let direction = -1;

  function show() {
    const words = plain($("search").value).split(/\s+/).filter(Boolean);
    const platform = $("platform").value, wanted = $("status").value, field = $("sort").value;
    const list = games.filter(g =>
      words.every(w => g.key.includes(w)) &&
      (!platform || g.platforms.includes(platform)) &&
      (!wanted || g.status.includes(wanted)));
    // Games without the value always go last, in either direction.
    list.sort((a, b) => {
      const x = a[field], y = b[field], byName = collator.compare(a.name, b.name);
      if (field === "name") return direction * byName;
      if (x === null || y === null) return (x === null) - (y === null) || byName;
      return direction * (x < y ? -1 : x > y ? 1 : 0) || byName;
    });
    $("games").replaceChildren(...list.map(g => g.node));
    $("count").textContent = list.length === 1 ? `1 ${T.oneShown}` : `${number(list.length)} ${T.shown}`;
    $("empty").hidden = list.length > 0;
    $("direction").textContent = direction > 0 ? `↑ ${T.asc}` : `↓ ${T.desc}`;
  }

  document.title = `${T.title} ${doc.psn_id}`;
  $("owner").textContent = doc.psn_id;
  $("date").textContent = `${T.exported} ${date(doc.generated_at)}`;
  $("t-games").textContent = number(doc.summary.total_games);
  $("t-hours").textContent = number(doc.summary.total_hours_played);
  $("t-trophies").textContent = number(doc.summary.total_trophies_earned);
  $("t-platinums").textContent = number(doc.summary.total_platinums);
  const known = ["PS5", "PS4", "PS3", "PS Vita", "PC"];
  const rank = p => known.includes(p) ? known.indexOf(p) : known.length;
  for (const p of [...new Set(games.flatMap(g => g.platforms))].sort((a, b) => rank(a) - rank(b))) $("platform").add(new Option(p, p));

  $("search").addEventListener("input", show);
  $("platform").addEventListener("change", show);
  $("status").addEventListener("change", show);
  $("sort").addEventListener("change", () => { direction = $("sort").value === "name" ? 1 : -1; show(); });
  $("direction").addEventListener("click", () => { direction = -direction; show(); });
  $("clear").addEventListener("click", () => {
    $("search").value = $("platform").value = $("status").value = "";
    show();
    $("search").focus();
  });
  $("dialog").addEventListener("click", e => { if (e.target === $("dialog")) $("dialog").close(); });
  show();
}
</script>
</body>
</html>
"""
