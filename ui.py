"""The page shown in the window.

It lives in this module, like the report in `page.py`, so that PyInstaller
bundles it in the .exe without extra options. It uses the report's colours.
"""

# The text is in English and is translated when the system's language is Portuguese.
# Everything that comes from the data is written with textContent, never as HTML.
# The report runs in a sandboxed frame, where it cannot call the program.
PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>psn-exporter</title>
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
  --bad: light-dark(#b3261e, #ff9d94);
}
* { box-sizing: border-box; min-width: 0; }
html, body { height: 100%; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 16px/1.5 "Segoe UI", system-ui, -apple-system, Roboto, sans-serif; }
button, input { font: inherit; color: inherit; }
:focus-visible { outline: 3px solid var(--blue); outline-offset: 2px; }
[hidden] { display: none !important; }

#home { display: grid; grid-template-columns: minmax(260px, 38%) 1fr; height: 100%; }
aside { position: relative; overflow: hidden; display: flex; flex-direction: column; justify-content: flex-end; padding: 40px; background: var(--band); color: #fff; }
aside svg { position: absolute; left: 40px; top: 40px; width: calc(100% - 80px); max-width: 300px; fill: none; stroke: #fff; stroke-width: 7; opacity: .3; }
h1 { margin: 0; font-size: clamp(30px, 3.6vw, 44px); line-height: 1.08; }
aside p { margin: 14px 0 0; max-width: 36ch; }
aside small { margin-top: 28px; font-size: 13px; opacity: .85; }
main { overflow: auto; display: grid; align-items: center; padding: 32px clamp(28px, 6vw, 88px); }
form, #progress { width: 100%; max-width: 520px; }

h2 { margin: 0 0 24px; font-size: 26px; line-height: 1.2; overflow-wrap: anywhere; }
h2:focus { outline: none; }
label { display: block; margin-bottom: 6px; font-weight: 600; }
input { width: 100%; min-height: 48px; padding: 0 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--bg); }
input[aria-invalid="true"] { border-color: var(--bad); box-shadow: 0 0 0 1px var(--bad); }
.help, .bad { margin: 6px 0 0; font-size: 14px; color: var(--soft); }
.bad { color: var(--bad); font-weight: 600; }
.group + .group { margin-top: 22px; }
details { margin-top: 10px; font-size: 15px; }
summary { width: fit-content; cursor: pointer; color: var(--blue); }
ol { margin: 8px 0 0; padding-inline-start: 22px; }
.link { padding: 0; border: 0; background: none; color: var(--blue); text-decoration: underline; cursor: pointer; }
.button { min-height: 48px; padding: 0 22px; border: 1px solid transparent; border-radius: 8px; background: #0a4fc4; color: #fff; font-weight: 600; white-space: nowrap; cursor: pointer; }
.button:hover { background: #083f9d; }
.button:disabled { opacity: .6; cursor: default; }
.plain, .plain:hover { background: none; border-color: var(--line); color: var(--ink); }
.plain:hover { background: var(--field); }
#submit { margin-top: 26px; }
#problem { margin: 0 0 22px; padding: 12px 14px; border-radius: 8px; border: 1px solid var(--bad); color: var(--bad); font-weight: 600; }

#bar { height: 10px; border-radius: 5px; background: var(--field); overflow: hidden; }
#fill { width: 0; height: 100%; border-radius: 5px; background: var(--blue); transition: width .3s; }
.numbers { display: flex; justify-content: space-between; gap: 16px; margin: 8px 0 24px; font-size: 14px; color: var(--soft); font-variant-numeric: tabular-nums; }
#steps { list-style: none; margin: 0 0 28px; padding: 0; }
#steps li { display: flex; align-items: center; gap: 12px; padding: 7px 0; color: var(--soft); }
#steps li::before { content: ""; flex: none; width: 20px; height: 20px; border: 2px solid var(--line); border-radius: 50%; }
#steps .now { color: var(--ink); font-weight: 600; }
#steps .now::before { border-color: var(--blue); border-right-color: transparent; animation: turn 1s linear infinite; }
#steps .done { color: var(--ink); }
#steps .done::before { content: "✓"; display: grid; place-items: center; border-color: var(--blue); background: var(--blue); color: var(--bg); font-size: 13px; font-weight: 700; line-height: 1; }
@keyframes turn { to { transform: rotate(1turn); } }
@media (prefers-reduced-motion: reduce) { #steps .now::before { animation-duration: 6s; } #fill { transition: none; } }

#result { display: flex; flex-direction: column; height: 100%; }
.actions { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 10px 20px; border-bottom: 1px solid var(--field); }
.actions .button { min-height: 42px; padding: 0 18px; }
#message { flex: 1 1 240px; margin: 0; font-size: 14px; line-height: 1.35; color: var(--soft); overflow-wrap: anywhere; }
iframe { flex: 1; width: 100%; border: 0; }
</style>
</head>
<body>
<div id="home">
  <aside>
    <svg viewBox="0 0 230 230" aria-hidden="true"><path d="M55 12 100 92H10Z"/><circle cx="172" cy="55" r="42"/><path d="m15 135 80 80m0-80-80 80"/><path d="M132 135h80v80h-80z"/></svg>
    <h1 data-t="heading">See the games of a PSN account</h1>
    <p data-t="intro">Hours, trophies and covers in one report.</p>
    <small data-t="unofficial">Unofficial program, not affiliated with Sony Interactive Entertainment.</small>
  </aside>
  <main>
    <form id="form" novalidate>
      <h2 data-t="formTitle">Account to look up</h2>
      <p id="problem" role="alert" hidden></p>
      <div class="group">
        <label for="online_id" data-t="onlineId">Online ID</label>
        <input id="online_id" type="text" maxlength="40" autocomplete="off" autocapitalize="none" spellcheck="false" aria-describedby="online_id-error online_id-help">
        <p id="online_id-error" class="bad" hidden></p>
        <p id="online_id-help" class="help" data-t="onlineIdHelp">Yours, or any account whose privacy settings let you see its games.</p>
      </div>
      <div class="group">
        <label for="token" data-t="token">Your NPSSO token</label>
        <input id="token" type="password" autocomplete="off" spellcheck="false" aria-describedby="token-error token-help">
        <p id="token-error" class="bad" hidden></p>
        <p id="token-help" class="help" data-t="tokenHelp">It gives access to your account. It is used only for this search and is not saved.</p>
        <details>
          <summary data-t="how">How to get the token</summary>
          <ol>
            <li><span data-t="how1">Sign in to your account at</span> <button type="button" class="link" data-link="sign_in">playstation.com</button>.</li>
            <li><span data-t="how2">In the same browser, open</span> <button type="button" class="link" data-link="token" data-t="how2link">this Sony page</button>.</li>
            <li data-t="how3">Copy everything it shows and paste it above.</li>
          </ol>
        </details>
      </div>
      <button id="submit" class="button" type="submit" data-t="submit">Look up games</button>
    </form>

    <section id="progress" hidden>
      <h2 id="progress-title" tabindex="-1"></h2>
      <div id="bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-labelledby="progress-title"><div id="fill"></div></div>
      <div class="numbers"><span id="count" role="status"></span><span id="percent"></span></div>
      <ol id="steps"></ol>
      <button id="cancel" type="button" class="button plain" data-t="cancel">Cancel</button>
    </section>
  </main>
</div>

<div id="result" hidden>
  <div class="actions">
    <button id="export" type="button" class="button" data-t="exportReport">Export report</button>
    <button id="export-json" type="button" class="button plain" data-t="exportJson">Export JSON</button>
    <p id="message" role="status"></p>
    <button id="again" type="button" class="button plain" data-t="again">New search</button>
  </div>
  <iframe id="report" sandbox="allow-scripts allow-forms" referrerpolicy="no-referrer"></iframe>
</div>

<script>
"use strict";
{
  const EN = {
    preparing: "Looking up", of: "of", frame: "Report", savedIn: "Saved in", exported: "Report exported to",
    savedToken: "Leave empty to use the one in NPSSO_TOKEN",
    waiting: "Waiting for PlayStation's request limit:", minutes: "min", seconds: "s",
    steps: {
      "Token": "Check the token", "Account": "Find the account", "Trophies": "Collect the trophies",
      "Play time": "Collect the play time", "Matching": "Match trophies with play time", "Report": "Prepare the report",
    },
    errors: {
      online_id_missing: "Enter the Online ID.",
      online_id_format: "An Online ID has 3 to 16 characters and starts with a letter. It only has letters, digits, hyphens and underscores.",
      token_missing: "Paste the token.",
      token_format: "The token must have 64 letters and digits. Copy everything Sony's page shows.",
      token_refused: "PlayStation did not accept the token: it is wrong or has expired. Sign in again and get a new one.",
      user_not_found: "There is no PSN account with that Online ID.",
      private_profile: "This profile is private: neither its trophies nor its games are visible.",
      rate_limit: "PlayStation refused the requests because there were too many. Wait a few minutes and try again.",
      network: "Could not reach PlayStation. Check your Internet connection and try again.",
      psn: "PlayStation returned an error. Try again in a few minutes.",
      export_failed: "Could not save the file there. Choose another folder.",
      unexpected: "Something went wrong. Try again.",
    },
    warnings: {
      trophies_private: "This profile's trophies are private.",
      hours_private: "This profile's play time is private.",
      matched_by_name: "Some games were matched by name, so a few may appear twice.",
      skipped: "Some games were left out because PlayStation sent unexpected data.",
      not_saved: "The files could not be saved automatically. Use the export buttons.",
    },
  };
  const PT = {
    preparing: "A procurar", of: "de", frame: "Relatório", savedIn: "Guardado em", exported: "Relatório exportado para",
    savedToken: "Deixa vazio para usar o de NPSSO_TOKEN",
    waiting: "À espera do limite de pedidos da PlayStation:", minutes: "min", seconds: "s",
    steps: {
      "Token": "Verificar o token", "Account": "Encontrar a conta", "Trophies": "Recolher os troféus",
      "Play time": "Recolher as horas", "Matching": "Juntar os troféus às horas", "Report": "Preparar o relatório",
    },
    errors: {
      online_id_missing: "Escreve o Online ID.",
      online_id_format: "Um Online ID tem 3 a 16 caracteres e começa por uma letra. Só tem letras, números, hífenes e traços baixos.",
      token_missing: "Cola o token.",
      token_format: "O token tem de ter 64 letras e números. Copia tudo o que a página da Sony mostra.",
      token_refused: "A PlayStation não aceitou o token: está errado ou expirou. Inicia sessão de novo e copia um novo.",
      user_not_found: "Não existe nenhuma conta PSN com esse Online ID.",
      private_profile: "Este perfil é privado: nem os troféus nem os jogos estão visíveis.",
      rate_limit: "A PlayStation recusou os pedidos por serem demasiados. Espera uns minutos e tenta de novo.",
      network: "Não foi possível ligar à PlayStation. Verifica a tua ligação à Internet e tenta de novo.",
      psn: "A PlayStation devolveu um erro. Tenta de novo daqui a uns minutos.",
      export_failed: "Não foi possível guardar o ficheiro aí. Escolhe outra pasta.",
      unexpected: "Algo correu mal. Tenta de novo.",
    },
    warnings: {
      trophies_private: "Os troféus deste perfil são privados.",
      hours_private: "As horas de jogo deste perfil são privadas.",
      matched_by_name: "Alguns jogos foram juntos pelo nome, por isso podem aparecer repetidos.",
      skipped: "Alguns jogos ficaram de fora porque a PlayStation enviou dados inesperados.",
      not_saved: "Não foi possível guardar os ficheiros automaticamente. Usa os botões de exportar.",
    },
    page: {
      heading: "Vê os jogos de uma conta PSN",
      intro: "Horas, troféus e capas num só relatório.",
      unofficial: "Programa não oficial, sem ligação à Sony Interactive Entertainment.",
      formTitle: "Conta a procurar",
      onlineId: "Online ID",
      onlineIdHelp: "O teu, ou o de qualquer conta cuja privacidade te deixe ver os jogos.",
      token: "O teu token NPSSO",
      tokenHelp: "Dá acesso à tua conta. Só é usado nesta pesquisa e não fica guardado.",
      how: "Como obter o token",
      how1: "Inicia sessão na tua conta em",
      how2: "No mesmo browser, abre",
      how2link: "esta página da Sony",
      how3: "Copia tudo o que ela mostra e cola em cima.",
      submit: "Procurar jogos",
      cancel: "Cancelar",
      exportReport: "Exportar relatório",
      exportJson: "Exportar JSON",
      again: "Nova pesquisa",
    },
  };
  // Where each step starts in the bar, in percent. Matching has by far the most requests.
  const STEPS = { "Token": 0, "Account": 6, "Trophies": 10, "Play time": 25, "Matching": 40, "Report": 97 };
  const NAMES = Object.keys(STEPS);
  const POLL = 250;

  const $ = id => document.getElementById(id);
  const portuguese = /^pt\b/i.test(navigator.language || "");
  const T = portuguese ? PT : EN;
  if (portuguese) {
    document.documentElement.lang = navigator.language;
    for (const e of document.querySelectorAll("[data-t]")) e.textContent = PT.page[e.dataset.t];
  }
  $("report").title = T.frame;
  $("steps").replaceChildren(...NAMES.map(name => {
    const li = document.createElement("li");
    li.textContent = T.steps[name];
    return li;
  }));

  let api = null, timer = 0;
  let search = 0;  // changes when a search starts or is left, so that late answers are ignored

  function show(id) {
    $("home").hidden = id === "result";
    $("result").hidden = id !== "result";
    $("form").hidden = id !== "form";
    $("progress").hidden = id !== "progress";
  }

  function fieldError(field, code) {
    $(`${field}-error`).textContent = code ? T.errors[code] : "";
    $(`${field}-error`).hidden = !code;
    if (code) $(field).setAttribute("aria-invalid", "true");
    else $(field).removeAttribute("aria-invalid");
  }

  function backToForm(problem) {
    clearTimeout(timer);
    search++;
    $("problem").textContent = problem || "";
    $("problem").hidden = !problem;
    $("submit").disabled = false;
    show("form");
    $("online_id").focus();
  }

  function fail(code) {
    backToForm("");
    const field = { token_refused: "token", user_not_found: "online_id", private_profile: "online_id" }[code];
    if (field) {
      fieldError(field, code);
      $(field).focus();
    } else {
      $("problem").textContent = T.errors[code] || T.errors.unexpected;
      $("problem").hidden = false;
    }
    if (field !== "online_id") $("token").select();
  }

  function draw(s) {
    const index = NAMES.indexOf(s.step), start = STEPS[s.step], end = STEPS[NAMES[index + 1]] ?? 100;
    const percent = Math.round(start + (s.total ? (end - start) * s.done / s.total : 0));
    $("fill").style.width = `${percent}%`;
    $("bar").setAttribute("aria-valuenow", percent);
    $("percent").textContent = `${percent}%`;
    [...$("steps").children].forEach((li, i) => {
      li.className = i < index ? "done" : i === index ? "now" : "";
      if (i === index) li.setAttribute("aria-current", "step");
      else li.removeAttribute("aria-current");
    });
    let text = s.total ? `${s.done} ${T.of} ${s.total}` : "";
    if (s.waiting > 5) {
      text = `${T.waiting} ${s.waiting > 90 ? `${Math.ceil(s.waiting / 60)} ${T.minutes}` : `${s.waiting} ${T.seconds}`}`;
    }
    if ($("count").textContent !== text) $("count").textContent = text;
  }

  async function poll(current) {
    let s, report;
    try {
      s = await api.status();
      if (s.state === "done") report = await api.report();
    } catch { s = { state: "error", error: "unexpected" }; }
    if (current !== search) return;
    if (s.state === "running") {
      draw(s);
      timer = setTimeout(poll, POLL, current);
    } else if (s.state === "done") {
      $("report").srcdoc = report;
      const notes = s.warnings.map(w => T.warnings[w]);
      if (s.saved_to) notes.push(`${T.savedIn} ${s.saved_to}`);
      $("message").textContent = notes.join(" ");
      $("token").value = "";
      show("result");
      $("export").focus({ focusVisible: false });
    } else if (s.error === "cancelled") {
      backToForm("");
    } else {
      fail(s.error);
    }
  }

  $("form").addEventListener("submit", async event => {
    event.preventDefault();
    if (!api || $("submit").disabled) return;
    $("submit").disabled = true;
    $("problem").hidden = true;
    let errors;
    try { errors = await api.start($("token").value, $("online_id").value); }
    catch { return fail("unexpected"); }
    for (const field of ["online_id", "token"]) fieldError(field, errors[field]);
    const wrong = ["online_id", "token"].find(field => errors[field]);
    if (wrong) {
      $("submit").disabled = false;
      $(wrong).focus();
      return;
    }
    $("progress-title").textContent = `${T.preparing} ${$("online_id").value.trim()}`;
    draw({ step: "Token", done: 0, total: 0, waiting: 0 });
    show("progress");
    $("progress-title").focus();
    poll(++search);
  });

  $("cancel").addEventListener("click", () => {
    api.cancel();
    backToForm("");
  });
  $("again").addEventListener("click", () => {
    api.cancel();
    $("report").removeAttribute("srcdoc");
    backToForm("");
  });

  // The report cannot call the program: it asks for a game's trophies with a message.
  const report = $("report");
  report.addEventListener("load", () => report.contentWindow.postMessage({ type: "host" }, "*"));
  window.addEventListener("message", async event => {
    if (event.source !== report.contentWindow || event.data?.type !== "trophies") return;
    const id = String(event.data.id);
    const answer = data => report.contentWindow?.postMessage({ type: "trophies", id, ...data }, "*");
    const watch = setInterval(async () => {
      const { waiting } = await api.status();
      if (waiting > 5) answer({ waiting });
    }, 1000);
    let result;
    try { result = await api.trophies(id); } catch { result = { error: "unexpected" }; }
    clearInterval(watch);
    answer(result.error ? { error: T.errors[result.error] || T.errors.unexpected } : result);
  });

  async function save(kind) {
    let result;
    try { result = await api.export(kind); } catch { result = { error: "unexpected" }; }
    if (result.path) $("message").textContent = `${T.exported} ${result.path}`;
    else if (result.error) $("message").textContent = T.errors[result.error];
  }
  $("export").addEventListener("click", () => save("html"));
  $("export-json").addEventListener("click", () => save("json"));
  for (const b of document.querySelectorAll("[data-link]")) b.addEventListener("click", () => api.open_link(b.dataset.link));
  for (const field of ["online_id", "token"]) $(field).addEventListener("input", () => fieldError(field, ""));

  async function begin() {
    if (api) return;
    api = window.pywebview.api;
    const info = await api.info();
    if (info.has_saved_token) $("token").placeholder = T.savedToken;
  }
  if (window.pywebview?.api?.info) begin();
  else window.addEventListener("pywebviewready", begin);
  $("online_id").focus();
}
</script>
</body>
</html>
"""
