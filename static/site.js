"use strict";
{
  const EN = {
    preparing: "Looking up", retrying: "Connection lost. Trying again...",
    steps: { "Token": "Checking the token", "Trophies": "Collecting trophies", "Play time": "Collecting play time", "Matching": "Matching trophies with hours" },
    of: "of",
    errors: {
      token_format: "The token must have 64 letters and digits. Copy everything Sony's page shows.",
      online_id_format: "An Online ID has 3 to 16 characters and starts with a letter. It only has letters, digits, hyphens and underscores.",
      token_refused: "PlayStation did not accept the token: it is wrong or has expired. Sign in again and get a new one.",
      user_not_found: "There is no PSN account with that Online ID.",
      private_profile: "This profile is private: neither its trophies nor its games are visible.",
      rate_limit: "PlayStation refused the requests because there were too many. Wait a few minutes and try again.",
      network: "The site could not reach PlayStation. Try again in a few minutes.",
      psn: "PlayStation returned an error. Try again in a few minutes.",
      busy: "The site is busy with other searches. Try again in a few minutes.",
      lost: "The site no longer has this search. Start it again.",
      offline: "Could not reach the site. Check your connection and try again.",
      unexpected: "Something went wrong. Try again.",
    },
    warnings: {
      trophies_private: "This profile's trophies are private.",
      hours_private: "This profile's play time is private.",
      matched_by_name: "Some games were matched by name, so a few may appear twice.",
      skipped: "Some games were left out because PlayStation sent unexpected data.",
    },
    frame: "List of games",
  };
  const PT = {
    preparing: "A procurar", retrying: "Sem ligação. A tentar de novo...",
    steps: { "Token": "A verificar o token", "Trophies": "A recolher os troféus", "Play time": "A recolher as horas", "Matching": "A juntar os troféus às horas" },
    of: "de",
    errors: {
      token_format: "O token tem de ter 64 letras e números. Copia tudo o que a página da Sony mostra.",
      online_id_format: "Um Online ID tem 3 a 16 caracteres e começa por uma letra. Só tem letras, números, hífenes e traços baixos.",
      token_refused: "A PlayStation não aceitou o token: está errado ou expirou. Inicia sessão de novo e copia um novo.",
      user_not_found: "Não existe nenhuma conta PSN com esse Online ID.",
      private_profile: "Este perfil é privado: nem os troféus nem os jogos estão visíveis.",
      rate_limit: "A PlayStation recusou os pedidos por serem demasiados. Espera uns minutos e tenta de novo.",
      network: "O site não conseguiu ligar-se à PlayStation. Tenta de novo daqui a uns minutos.",
      psn: "A PlayStation devolveu um erro. Tenta de novo daqui a uns minutos.",
      busy: "O site está ocupado com outras pesquisas. Tenta de novo daqui a uns minutos.",
      lost: "O site já não tem esta pesquisa. Começa de novo.",
      offline: "Não foi possível ligar ao site. Verifica a tua ligação e tenta de novo.",
      unexpected: "Algo correu mal. Tenta de novo.",
    },
    warnings: {
      trophies_private: "Os troféus deste perfil são privados.",
      hours_private: "As horas de jogo deste perfil são privadas.",
      matched_by_name: "Alguns jogos foram juntos pelo nome, por isso podem aparecer repetidos.",
      skipped: "Alguns jogos ficaram de fora porque a PlayStation enviou dados inesperados.",
    },
    frame: "Lista de jogos",
    page: {
      heading: "Vê os jogos de uma conta PSN",
      intro: "Horas, troféus e capas numa só lista, para veres aqui ou descarregares em JSON.",
      onlineId: "Online ID a procurar",
      onlineIdHelp: "O teu, ou o de qualquer conta cuja privacidade te deixe ver os jogos.",
      token: "O teu token NPSSO",
      how: "Como obter o token",
      how1: "Inicia sessão na tua conta em",
      how2: "No mesmo browser, abre",
      how2link: "esta página da Sony",
      how3: "Copia tudo o que ela mostra e cola em cima.",
      careTitle: "Antes de o colares",
      care1: "O token dá acesso à tua conta PSN. Cola-o aqui só se confiares em quem gere este site.",
      care2: "Só é usado nesta pesquisa. O site não o guarda e esquece-o quando a pesquisa acaba.",
      care3: "Os termos da PlayStation proíbem partilhar dados da conta, e ela pode suspender contas que não os cumpram. Usas isto por tua conta e risco.",
      alternative: "Preferes não o colar num site?",
      alternativeLink: "Corre o programa no teu computador",
      submit: "Procurar jogos",
      wait: "Pode demorar vários minutos, porque a PlayStation limita o número de pedidos. Mantém esta página aberta.",
      cancel: "Cancelar",
      unofficial: "Site não oficial, sem ligação à Sony Interactive Entertainment.",
      download: "Descarregar JSON",
      again: "Nova pesquisa",
    },
  };
  const $ = id => document.getElementById(id);
  const portuguese = /^pt\b/i.test(navigator.language || "");
  const T = portuguese ? PT : EN;
  if (portuguese) {
    document.documentElement.lang = navigator.language;
    document.title = "Jogos PSN";
    for (const e of document.querySelectorAll("[data-t]")) e.textContent = PT.page[e.dataset.t];
  }
  $("page").title = T.frame;

  // Only the number of the search is kept, so that reloading the page does not lose it.
  const KEY = "search";
  const POLL = 1500, MAX_FAILURES = 20;
  let current = null, timer = 0;

  const show = id => {
    $("home").hidden = id === "result";
    $("form").hidden = id !== "form";
    $("progress").hidden = id !== "progress";
    $("result").hidden = id !== "result";
  };

  function fail(code, field) {
    show("form");
    $("submit").disabled = false;
    $("error").textContent = T.errors[code] || T.errors.unexpected;
    $("error").hidden = false;
    for (const id of ["token", "online-id"]) $(id).toggleAttribute("aria-invalid", false);
    if (field) {
      $(field).setAttribute("aria-invalid", "true");
      $(field).focus();
    }
  }

  function end() {
    clearTimeout(timer);
    current = null;
    sessionStorage.removeItem(KEY);
  }

  // Accepts the 64 characters alone or all the text of Sony's page: {"npsso":"..."}.
  const findToken = text => (text.match(/(?<![A-Za-z0-9])[A-Za-z0-9]{64}(?![A-Za-z0-9])/) || [""])[0];

  $("form").addEventListener("submit", async event => {
    event.preventDefault();
    $("error").hidden = true;
    const online_id = $("online-id").value.trim(), token = findToken($("token").value);
    if (!/^[A-Za-z][A-Za-z0-9_-]{2,15}$/.test(online_id)) return fail("online_id_format", "online-id");
    if (!token) return fail("token_format", "token");
    $("submit").disabled = true;
    let response, data;
    try {
      response = await fetch("/api/searches", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token, online_id }),
      });
      data = await response.json();
    } catch {
      return fail("offline");
    }
    if (!response.ok) return fail(data.error);
    $("token").value = "";
    sessionStorage.setItem(KEY, data.id);
    follow(data.id, online_id);
  });

  function follow(id, onlineId) {
    current = id;
    $("progress-title").textContent = onlineId ? `${T.preparing} ${onlineId}` : T.preparing;
    $("step").textContent = "";
    $("bar").removeAttribute("value");
    show("progress");
    $("progress-title").focus();
    poll(id, 0);
  }

  async function poll(id, failures) {
    let data;
    try {
      const response = await fetch(`/api/searches/${id}`);
      if (!response.ok && response.status !== 404) throw new Error();
      data = await response.json();
    } catch {
      if (current !== id) return;
      if (failures >= MAX_FAILURES) { end(); return fail("offline"); }
      $("step").textContent = T.retrying;
      timer = setTimeout(poll, POLL * 2, id, failures + 1);
      return;
    }
    if (current !== id) return;
    if (data.state === "running") {
      $("progress-title").textContent = `${T.preparing} ${data.online_id}`;
      $("step").textContent = T.steps[data.step] + (data.total ? `: ${data.done} ${T.of} ${data.total}` : "...");
      if (data.total) { $("bar").max = data.total; $("bar").value = data.done; }
      else $("bar").removeAttribute("value");
      timer = setTimeout(poll, POLL, id, 0);
    } else if (data.state === "done") {
      $("download").href = `/api/searches/${id}/json`;
      $("page").src = `/api/searches/${id}/page`;
      $("warnings").textContent = data.warnings.map(w => T.warnings[w]).join(" ");
      $("warnings").hidden = !data.warnings.length;
      show("result");
    } else {
      end();
      fail(data.error === "stopped" ? "lost" : data.error);
    }
  }

  function forget() {
    const id = current;
    end();
    if (id) fetch(`/api/searches/${id}`, { method: "DELETE", keepalive: true }).catch(() => {});
    $("page").removeAttribute("src");
    $("error").hidden = true;
    $("submit").disabled = false;
    show("form");
    $("online-id").focus();
  }
  $("cancel").addEventListener("click", forget);
  $("again").addEventListener("click", forget);

  const saved = sessionStorage.getItem(KEY);
  if (saved) follow(saved, "");
}
