(function () {
  "use strict";

  var boot = JSON.parse(document.getElementById("pz-boot").textContent);
  // Merge into any existing PZ (rng.js loads first and adds PZ.rng) instead
  // of replacing the object, otherwise the 2048 replay PRNG is lost.
  var PZ = window.PZ = Object.assign(window.PZ || {}, {
    games: {}, I: {}, S: null, cl: [], q: "", cat: "all", sort: "name", boot: boot, session: null
  });

  /* ---------------------------------------------------------------- utils */
  function $(sel, el) { return (el || document).querySelector(sel); }
  function $$(sel, el) { return Array.prototype.slice.call((el || document).querySelectorAll(sel)); }
  function esc(value) {
    return String(value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  PZ.esc = esc;

  function t(key, params) {
    var table = PZ.I[PZ.S.lang] || {};
    var value = table[key];
    if (value === undefined) value = (PZ.I.en || {})[key];
    if (value === undefined) return key;
    value = String(value);
    if (params) {
      Object.keys(params).forEach(function (name) {
        value = value.split("{" + name + "}").join(params[name]);
      });
    }
    return value;
  }
  PZ.t = t;

  function num(n) {
    try { return Number(n).toLocaleString(PZ.S.lang === "ar" ? "ar-EG" : PZ.S.lang); }
    catch (e) { return String(n); }
  }

  var IC = {
    home: '<path d="M3 11l9-8 9 8M5 10v10h14V10"/>',
    grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    trophy: '<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 01-10 0zM7 6H4v1a3 3 0 003 3M17 6h3v1a3 3 0 01-3 3"/>',
    target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0116 0"/>',
    medal: '<circle cx="12" cy="15" r="6"/><path d="M8.5 3l3.5 7 3.5-7"/>',
    gear: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
    bell: '<path d="M6 17V11a6 6 0 0112 0v6l2 2H4zM10 21h4"/>',
    heart: '<path d="M12 20s-8-5-8-11a4.5 4.5 0 018-2.5A4.5 4.5 0 0120 9c0 6-8 11-8 11z"/>',
    play: '<path d="M7 4l13 8-13 8z"/>',
    menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
    star: '<path d="M12 3l2.8 5.7 6.2.9-4.5 4.4 1 6.2L12 17.2 6.5 20.2l1-6.2L3 9.6l6.2-.9z"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    back: '<path d="M15 5l-7 7 7 7"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2 21a7 7 0 0114 0M16 5.5a3.5 3.5 0 010 6.5M17 15a6 6 0 015 6"/>',
    swords: '<path d="M3 3l6 6M21 3l-6 6M6 15l3 3M15 15l3 3M9 21l3-3 3 3M12 9l3 3-3 3-3-3z"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    check: '<path d="M5 13l4 4L19 7"/>',
    x: '<path d="M6 6l12 12M18 6L6 18"/>',
    copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 012-2h10"/>',
    send: '<path d="M4 12l16-8-6 16-3-7z"/>',
    shield: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/>',
    edit: '<path d="M4 20h4L20 8l-4-4L4 16z"/>'
  };
  function ic(name) {
    return '<svg class="i" viewBox="0 0 24 24" aria-hidden="true">' + (IC[name] || IC.star) + "</svg>";
  }

  var GAMES = [
    { id: "quiz", cat: "edu", time: 5, diff: 1, a: "#8B5CF6,#4C1D95", s: '<path d="M9 9a3 3 0 116 0c0 2-3 2-3 5M12 18h.01"/>' },
    { id: "memory", cat: "memory", time: 4, diff: 1, a: "#22D3EE,#0E7490", s: '<rect x="4" y="4" width="7" height="7" rx="1"/><rect x="13" y="13" width="7" height="7" rx="1"/><path d="M13 7h7M4 17h7"/>' },
    { id: "2048", cat: "puzzle", time: 8, diff: 2, a: "#F59E0B,#B45309", s: '<rect x="3" y="3" width="8" height="8" rx="2"/><rect x="13" y="3" width="8" height="8" rx="2"/><rect x="3" y="13" width="8" height="8" rx="2"/>' },
    { id: "chess", cat: "strategy", time: 15, diff: 3, a: "#64748B,#1E293B", s: '<path d="M9 21h6M8 18h8l-1-5c2-1 2-4 0-5l-3-4-3 4c-2 1-2 4 0 5z"/>' },
    { id: "word", cat: "word", time: 5, diff: 1, a: "#EC4899,#9D174D", s: '<path d="M4 18V8l4 6 4-6v10M15 18l3-10 3 10M16 15h4"/>' }
  ];
  var CATS = ["all", "edu", "puzzle", "memory", "strategy", "word"];
  function G(id) { return GAMES.filter(function (g) { return g.id === id; })[0]; }

  function normalize(state) {
    state.lang = state.user ? state.user.locale : boot.locale;
    state.name = state.user ? state.user.username : "guest";
    state.theme = state.user ? (state.user.theme || "dark") : "dark";
    state.sound = state.user ? !!state.user.sound : false;
    state.favs = state.favorites || [];
    state.ach = (state.achievements || []).filter(function (a) { return a.unlocked; }).map(function (a) { return a.slug; });
    state.notes = state.notifications || [];
    state.act = state.activity || [];
    state.wk = state.weekly || { pts: 0, games: 0 };
    state.gp = {};
    (state.activity || []).forEach(function (a) { state.gp[a.game] = (state.gp[a.game] || 0) + 1; });
    return state;
  }
  PZ.S = normalize(boot.state);

  function applyPrefs() {
    var root = document.documentElement;
    root.lang = PZ.S.lang;
    root.dir = PZ.S.lang === "ar" ? "rtl" : "ltr";
    root.dataset.theme = PZ.S.theme || "dark";
  }

  function applyState(state) {
    PZ.S = normalize(state);
    applyPrefs();
  }
  PZ.applyState = applyState;

  async function refresh() {
    var result = await PZApi.get("/api/v1/me");
    applyState(result.state);
    return PZ.S;
  }
  PZ.refresh = refresh;

  function apiError(error) {
    if (error && error.fields) {
      var first = Object.keys(error.fields)[0];
      if (first) return t(error.fields[first]);
    }
    if (error && error.code === "unauthorized") return t("need_login");
    if (error && error.code === "rate_limited") return t("rate_limited");
    var message = error && error.message;
    if (message && (PZ.I[PZ.S.lang] || {})[message]) return t(message);
    if (message && (PZ.I.en || {})[message]) return t(message);
    return t("error_generic");
  }
  PZ.apiError = apiError;

  /* ---------------------------------------------------------------- chrome */
  var toastTimer;
  function toast(message) {
    var el = $("#toast");
    if (!el) return;
    el.textContent = message;
    el.classList.add("on");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove("on"); }, 2600);
  }
  PZ.toast = toast;

  PZ.confirm = function (message) {
    return new Promise(function (resolve) {
      var dialog = $("#dlg");
      var done = false;
      dialog.innerHTML = '<p>' + esc(message) + '</p><div class="dact"><button class="btn sec" data-v="0">' +
        t("cancel") + '</button><button class="btn pri" data-v="1">' + t("yes") + "</button></div>";
      function finish(value) { if (done) return; done = true; if (dialog.open) dialog.close(); resolve(value); }
      $$("button", dialog).forEach(function (button) {
        button.onclick = function () { finish(button.dataset.v === "1"); };
      });
      dialog.oncancel = function (event) { event.preventDefault(); finish(false); };
      dialog.showModal();
    });
  };

  PZ.info = function (title, html) {
    var dialog = $("#dlg");
    dialog.innerHTML = "<h3>" + esc(title) + "</h3>" + html +
      '<div class="dact"><button class="btn pri" id="dc">' + t("close") + "</button></div>";
    $("#dc", dialog).onclick = function () { dialog.close(); };
    dialog.oncancel = null;
    dialog.showModal();
  };

  PZ.askPassword = function (title) {
    return new Promise(function (resolve) {
      var dialog = $("#dlg");
      var done = false;
      dialog.innerHTML = "<h3>" + esc(title) + "</h3>" +
        '<div class="field"><label for="dpw">' + t("password") + '</label><input id="dpw" type="password" autocomplete="current-password"></div>' +
        '<div class="dact"><button class="btn sec" data-v="0">' + t("cancel") + '</button><button class="btn pri" data-v="1">' + t("confirm") + "</button></div>";
      function finish(value) { if (done) return; done = true; var v = value ? $("#dpw", dialog).value : null; if (dialog.open) dialog.close(); resolve(v); }
      $$("button", dialog).forEach(function (button) {
        button.onclick = function () { finish(button.dataset.v === "1"); };
      });
      dialog.oncancel = function (event) { event.preventDefault(); finish(false); };
      dialog.showModal();
    });
  };

  var audio;
  function sfx(kind) {
    if (!PZ.S.sound) return;
    try {
      var ctx = audio || (audio = new (window.AudioContext || window.webkitAudioContext)());
      var osc = ctx.createOscillator();
      var gain = ctx.createGain();
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.frequency.value = { ok: 660, bad: 180, win: 880, flip: 420 }[kind] || 400;
      gain.gain.value = 0.04;
      osc.start();
      osc.stop(ctx.currentTime + 0.12);
    } catch (e) { /* audio is optional */ }
  }

  function href(page, gid) {
    if (page === "home") return "/";
    if (page === "player") return "/player/" + encodeURIComponent(gid);
    return gid ? "/" + page + "/" + gid : "/" + page;
  }
  function go(page, gid) { window.location.href = href(page, gid); }

  function cur() {
    return { p: document.body.dataset.page, g: document.body.dataset.gid || "" };
  }

  function head(key, sub) {
    return '<div class="ph"><h1>' + t(key) + "</h1>" + (sub ? "<p>" + t(sub) + "</p>" : "") + "</div>";
  }

  function cover(game, height, big) {
    var colors = game.a.split(",");
    return '<div class="cover' + (big ? " big" : "") + '" style="height:' + height +
      "px;background:linear-gradient(135deg," + colors[0] + "," + colors[1] + ')">' +
      '<svg class="art" viewBox="0 0 24 24" aria-hidden="true">' + game.s + "</svg></div>";
  }

  function card(game) {
    var fav = PZ.S.favs.indexOf(game.id) > -1;
    var name = t("g_" + game.id + "_n");
    return '<article class="card g"><div class="cw">' + cover(game, 120) +
      '<button class="fav" data-fav="' + game.id + '" aria-pressed="' + fav + '" aria-label="' +
      esc(t("fav") + ": " + name) + '">' + ic("heart") + "</button></div>" +
      '<div class="gb"><em>' + t("c_" + game.cat) + "</em><h3><a href=\"" + href("game", game.id) + "\">" + name + "</a></h3>" +
      "<p>" + t("g_" + game.id + "_d") + '</p><div class="gf"><span class="tm">' + ic("clock") + game.time + " " + t("min") +
      '</span><a class="btn pri sm" href="' + href("play", game.id) + '">' + ic("play") + t("play") + "</a></div></div></article>";
  }

  function bindFav(root) {
    $$("[data-fav]", root).forEach(function (button) {
      button.onclick = async function () {
        var id = button.dataset.fav;
        var on = PZ.S.favs.indexOf(id) > -1;
        if (!PZ.S.user) { go("login"); return; }
        button.disabled = true;
        try {
          var result = on ? await PZApi.del("/api/v1/favorites/" + id) : await PZApi.post("/api/v1/favorites/" + id, {});
          PZ.S.favs = result.favorites;
          button.setAttribute("aria-pressed", !on);
          toast(t(!on ? "fav_add" : "fav_rm"));
          await refresh();
        } catch (error) {
          toast(apiError(error));
        }
        button.disabled = false;
      };
    });
  }

  function catBar(callback) {
    var el = $("#cats");
    if (!el) return;
    el.innerHTML = CATS.map(function (cat) {
      return '<button class="chip" data-c="' + cat + '" aria-pressed="' + (PZ.cat === cat) + '">' + t("c_" + cat) + "</button>";
    }).join("");
    $$(".chip", el).forEach(function (button) {
      button.onclick = function () {
        PZ.cat = button.dataset.c;
        $$(".chip", el).forEach(function (x) { x.setAttribute("aria-pressed", x === button); });
        callback();
      };
    });
  }

  function emptyCard(textKey, link, linkKey) {
    return '<div class="empty"><p>' + t(textKey) + "</p>" +
      (link ? '<a class="btn pri sm" href="' + link + '">' + t(linkKey) + "</a>" : "") + "</div>";
  }

  function gate() {
    return '<section class="card gate">' + ic("shield") + "<h2>" + t("gate_title") + "</h2><p>" +
      t("gate_text") + '</p><div class="dact" style="justify-content:center"><a class="btn pri" href="/register">' +
      t("register") + '</a><a class="btn sec" href="/login">' + t("login") + "</a></div></section>";
  }

  function needAuth() { return !PZ.S.user; }

  function statGrid(stats) {
    return '<section class="stats">' + [
      ["star", num(stats.points), "st_pts"],
      ["play", num(stats.played), "st_games"],
      ["medal", (PZ.S.ach ? PZ.S.ach.length : 0) + " / " + (PZ.S.achievements ? PZ.S.achievements.length : 0), "st_ach"],
      ["trophy", stats.rank ? "#" + stats.rank : "—", "st_rank"]
    ].map(function (item) {
      return '<div class="card stat">' + ic(item[0]) + "<small>" + t(item[2]) + "</small><strong>" + item[1] + "</strong></div>";
    }).join("") + "</section>";
  }

  function chCard(challenge) {
    var percent = Math.min(100, challenge.goal ? challenge.value / challenge.goal * 100 : 0);
    return '<div class="card"><h3>' + t(challenge.slug + "n") + "</h3><p style=\"color:var(--tx2);margin-top:6px\">" +
      t(challenge.slug + "d") + '</p><div class="bar" role="progressbar" aria-valuemin="0" aria-valuemax="' +
      challenge.goal + '" aria-valuenow="' + challenge.value + '" aria-label="' + t(challenge.slug + "n") +
      '"><i style="width:' + percent + '%"></i></div><div class="gf"><span>' + challenge.value + " / " + challenge.goal +
      ' · <span style="color:var(--c)">' + t("reward") + ": +" + challenge.reward + "</span></span>" +
      (challenge.completed ? '<span class="done">' + ic("check") + t("done") + "</span>" :
        '<a class="btn pri sm" href="' + href("play", challenge.game || "quiz") + '">' + t("start") + "</a>") +
      "</div></div>";
  }

  /* ---------------------------------------------------------------- shell */
  var NAV = [
    ["home", "home", "nav_home"],
    ["explore", "grid", "nav_explore"],
    ["leaderboard", "trophy", "nav_lb"],
    ["challenges", "target", "nav_ch"],
    ["achievements", "medal", "nav_ach"],
    ["friends", "users", "nav_friends"],
    ["multiplayer", "swords", "nav_mp"],
    ["profile", "user", "nav_prof"],
    ["settings", "gear", "nav_set"]
  ];

  function shell(inner, page) {
    var S = PZ.S;
    var unread = S.unread || 0;
    var current = page === "game" || page === "play" || page === "player" ? "explore" : page;
    var admin = S.user && S.user.role === "admin"
      ? '<a class="nav" href="/admin">' + ic("shield") + "<span>" + t("admin_title") + "</span></a>" : "";
    var account = S.user
      ? '<a class="av" href="/profile" aria-label="' + t("prof") + '">' + esc(S.name.charAt(0).toUpperCase()) + "</a>"
      : '<a class="btn pri sm" href="/register">' + t("register") + "</a>";
    return '<div class="app"><aside class="side" id="side"><div class="logo">PLAYZONE</div><nav aria-label="Main">' +
      NAV.map(function (item) {
        return '<a class="nav' + (item[0] === current ? " on" : "") + '" href="' + href(item[0]) + '"' +
          (item[0] === current ? ' aria-current="page"' : "") + ">" + ic(item[1]) + "<span>" + t(item[2]) + "</span></a>";
      }).join("") + admin + "</nav></aside>" +
      '<div class="scrim" id="scrim"></div><div class="main"><header class="top">' +
      '<button class="ib menu" id="mb" aria-label="' + t("menu") + '">' + ic("menu") + "</button>" +
      '<label class="search">' + ic("search") + '<input id="q" type="search" placeholder="' + esc(t("search_ph")) +
      '" aria-label="' + esc(t("search_ph")) + '" autocomplete="off"></label>' +
      '<select id="lg" aria-label="' + t("lang") + '"><option value="en">English</option><option value="fr">Français</option>' +
      '<option value="ar">العربية</option></select>' +
      '<a class="ib bell" id="bell" href="/notifications" aria-label="' + t("notif") + '">' + ic("bell") +
      (unread ? "<b></b>" : "") + "</a>" + account + "</header>" +
      '<main id="view">' + inner + "</main>" +
      '<footer><span>© 2026 PLAYZONE</span><span>' + t("footer") + "</span></footer></div></div>";
  }

  /* ---------------------------------------------------------------- pages */
  var P = {};

  P.home = {
    t: "nav_home",
    html: function () {
      var S = PZ.S;
      var daily = (S.challenges || []).filter(function (c) { return c.period === "daily"; }).slice(0, 3);
      var hero = '<svg class="art" viewBox="0 0 260 200" aria-hidden="true"><defs><linearGradient id="ga" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8B5CF6"/><stop offset="1" stop-color="#22D3EE"/></linearGradient></defs><rect x="30" y="50" width="200" height="110" rx="40" fill="url(#ga)" opacity=".9"/><path d="M70 105h36M88 87v36" stroke="#fff" stroke-width="9" stroke-linecap="round"/><circle cx="165" cy="95" r="9" fill="#fff"/><circle cx="192" cy="118" r="9" fill="#fff" opacity=".85"/><circle cx="40" cy="30" r="6" fill="#22D3EE"/><circle cx="225" cy="30" r="4" fill="#9270FF"/></svg>';
      var greeting = S.user
        ? '<p class="hello"><strong>' + t("hi", { n: esc(S.name) }) + "</strong>" + t("welcome") + "</p>"
        : '<p class="hello"><strong>' + t("hi_guest") + "</strong>" + t("welcome_guest") + "</p>";
      return greeting +
        '<section class="hero"><div><h1>' + t("h1") + "</h1><p>" + t("hp") + '</p><div class="hbtns"><button class="btn pri" id="expB">' +
        ic("play") + t("explore_btn") + '</button><button class="btn sec" id="howB">' + t("how_btn") + "</button></div></div>" + hero + "</section>" +
        statGrid(S.stats) +
        '<h2 id="games">' + t("featured") + '</h2><div class="cats" id="cats"></div><div class="grid" id="grid"></div>' +
        '<div class="two"><section><h2>' + t("daily") + "</h2>" +
        (daily.length ? daily.map(chCard).join("") : '<div class="card"><p class="muted">' + t("ch_none") + "</p></div>") +
        '</section><section><h2>' + t("top") + '</h2><div id="topList" class="card"><p class="muted">' + t("loading") + "</p></div></section></div>";
    },
    init: function () {
      function fill() {
        var list = GAMES.filter(function (game) { return PZ.cat === "all" || game.cat === PZ.cat; });
        var grid = $("#grid");
        grid.innerHTML = list.length ? list.map(card).join("") : emptyCard("none", "/explore", "explore_btn");
        bindFav(grid);
      }
      catBar(fill);
      fill();
      $("#expB").onclick = function () { $("#games").scrollIntoView({ behavior: "smooth" }); };
      $("#howB").onclick = function () {
        PZ.info(t("how_btn"), "<ol><li>" + t("how1") + "</li><li>" + t("how2") + "</li><li>" + t("how3") + "</li></ol>");
      };
      PZApi.get("/api/v1/leaderboard?scope=global").then(function (result) {
        var el = $("#topList");
        if (!el) return;
        if (!result.entries.length) {
          el.innerHTML = '<div class="empty"><p>' + t("lb_empty") + '</p><a class="btn pri sm" href="/explore">' + t("play") + "</a></div>";
          return;
        }
        el.innerHTML = result.entries.slice(0, 5).map(function (row, index) {
          return '<div class="row"><span class="rk">' + (index + 1) + "</span><a href=\"/player/" +
            encodeURIComponent(row.username) + "\">" + esc(row.username) + '</a><span class="pt">' + num(row.points) + "</span></div>";
        }).join("");
      }).catch(function () {
        var el = $("#topList");
        if (el) el.innerHTML = '<p class="muted">' + t("error_generic") + "</p>";
      });
    }
  };

  P.explore = {
    t: "nav_explore",
    html: function () {
      return head("ex_title") + '<div class="tools"><div class="cats" id="cats"></div><label class="sortl">' + t("sort") +
        '<select id="sort">' + [["name", "s_name"], ["time", "s_time"], ["diff", "s_diff"]].map(function (option) {
          return '<option value="' + option[0] + '"' + (PZ.sort === option[0] ? " selected" : "") + ">" + t(option[1]) + "</option>";
        }).join("") + '</select></label></div><p class="cnt" id="cnt" aria-live="polite"></p><div class="grid" id="grid"></div>';
    },
    init: function () {
      function fill() {
        var query = PZ.q.trim().toLowerCase();
        var list = GAMES.filter(function (game) {
          var haystack = (t("g_" + game.id + "_n") + " " + t("g_" + game.id + "_d") + " " + t("c_" + game.cat)).toLowerCase();
          return (PZ.cat === "all" || game.cat === PZ.cat) && (!query || haystack.indexOf(query) > -1);
        });
        list.sort(function (a, b) {
          return PZ.sort === "name" ? t("g_" + a.id + "_n").localeCompare(t("g_" + b.id + "_n"), PZ.S.lang) : a[PZ.sort] - b[PZ.sort];
        });
        $("#cnt").textContent = t("ex_count", { n: list.length });
        var grid = $("#grid");
        grid.innerHTML = list.length ? list.map(card).join("") : emptyCard("none", null, null);
        bindFav(grid);
      }
      PZ.fill = fill;
      catBar(fill);
      $("#sort").onchange = function () { PZ.sort = this.value; fill(); };
      fill();
    }
  };

  P.game = {
    t: "nav_explore",
    html: function (id) {
      var game = G(id);
      if (!game) return null;
      var related = GAMES.filter(function (x) { return x.id !== id; })
        .sort(function (a, b) { return (b.cat === game.cat) - (a.cat === game.cat); }).slice(0, 3);
      return '<a class="btn sec sm" href="/explore">' + ic("back") + t("back_games") + "</a>" +
        '<div class="det" style="margin-top:16px">' + cover(game, 300, true) + "<div><em style=\"color:var(--c);font-weight:600\">" +
        t("c_" + game.cat) + "</em><h1>" + t("g_" + id + "_n") + "</h1><p style=\"color:var(--tx2);margin-top:8px\">" +
        t("g_" + id + "_d") + '</p><div class="meta"><span>' + t("diff") + ': <span class="dots">' +
        [1, 2, 3].map(function (i) { return '<i class="' + (i <= game.diff ? "on" : "") + '"></i>'; }).join("") +
        "</span> " + t("d" + game.diff) + "</span><span>" + ic("clock") + t("time") + ": " + game.time + " " + t("min") +
        "</span></div><h3>" + t("how_to") + "</h3><p style=\"color:var(--tx2);line-height:1.6;margin:6px 0 18px\">" +
        t("g_" + id + "_h") + '</p><a class="btn pri" href="' + href("play", id) + '">' + ic("play") + t("play_now") +
        '</a></div></div><h2>' + t("related") + '</h2><div class="grid" id="grid">' + related.map(card).join("") + "</div>";
    },
    init: function () { bindFav(document); }
  };

  P.play = {
    t: "nav_explore",
    html: function (id) {
      var game = G(id);
      if (!game) return null;
      if (needAuth()) return gate();
      return '<div class="pt1"><a class="btn sec sm" href="/explore">' + ic("back") + t("back_games") +
        '</a><button class="btn sec sm" id="rs">' + t("restart") + "</button></div>" +
        '<div class="ga"><h1>' + t("g_" + id + "_n") + '</h1><p style="color:var(--tx2);line-height:1.6;margin:8px 0 16px">' +
        t("g_" + id + "_h") + '</p><div id="ga"></div></div>';
    },
    init: function (id) {
      if (needAuth()) return;
      var root = $("#ga");
      var api = null;
      var ctx = {
        t: t, lang: PZ.S.lang, esc: esc, sfx: sfx, confirm: PZ.confirm,
        start: function (options) {
          return PZApi.post("/api/v1/sessions", Object.assign({ game: id }, options || {}));
        },
        event: function (sessionId, data) {
          // The API wraps game payloads as {ok, result}. Games work with the
          // inner result object, so unwrap it once here.
          return PZApi.post("/api/v1/sessions/" + sessionId + "/event", data)
            .then(function (response) { return response.result; });
        },
        finish: function (sessionId, data) {
          return PZ.finishSession(sessionId, data);
        },
        abandon: function (sessionId) {
          return PZApi.post("/api/v1/sessions/" + sessionId + "/abandon", {}).catch(function () {});
        },
        onDestroy: function (fn) { PZ.cl.push(fn); }
      };
      try {
        if (!PZ.games[id]) throw new Error("missing game");
        api = PZ.games[id](root, ctx);
      } catch (error) {
        console.error(error);
        root.innerHTML = '<div class="card"><p class="err">' + t("err_game") + "</p></div>";
      }
      var restart = $("#rs");
      if (restart) {
        restart.onclick = function () {
          if (!api) return;
          var run = function () { api.restart(); };
          if (api.busy && api.busy()) PZ.confirm(t("confirm_restart")).then(function (ok) { if (ok) run(); });
          else run();
        };
      }
    }
  };

  P.leaderboard = {
    t: "nav_lb",
    html: function () {
      return head("lb_title") + '<div class="tabs" role="group"><button class="chip" data-scope="global" aria-pressed="true">' +
        t("alltime") + '</button><button class="chip" data-scope="weekly" aria-pressed="false">' + t("weekly") +
        '</button><button class="chip" data-scope="monthly" aria-pressed="false">' + t("monthly") +
        '</button></div><div class="tools"><label class="sortl">' + t("game_filter") +
        '<select id="lbGame"><option value="">' + t("all_games") + "</option>" + GAMES.map(function (game) {
          return '<option value="' + game.id + '">' + t("g_" + game.id + "_n") + "</option>";
        }).join("") + '</select></label></div><div id="lb"><p class="muted">' + t("loading") + "</p></div>";
    },
    init: function () {
      var scope = "global";
      async function fill() {
        var container = $("#lb");
        if (!container) return;
        container.innerHTML = '<p class="muted">' + t("loading") + "</p>";
        var game = $("#lbGame").value;
        try {
          var result = await PZApi.get("/api/v1/leaderboard?scope=" + scope + (game ? "&game=" + encodeURIComponent(game) : ""));
          if (!result.entries.length) {
            container.innerHTML = '<div class="card empty"><p>' + t("lb_empty") + "</p></div>";
            return;
          }
          var podium = result.entries.slice(0, 3).map(function (row, index) {
            return '<div class="card pod"><span class="md">' + (index + 1) + "</span><b>" + num(row.points) +
              "</b><a href=\"/player/" + encodeURIComponent(row.username) + "\">" + esc(row.username) +
              (result.me === row.username ? " (" + t("you") + ")" : "") + "</a></div>";
          }).join("");
          var rows = result.entries.map(function (row) {
            return '<div class="row' + (result.me === row.username ? " me" : "") + '"><span class="rk">' + row.rank +
              "</span><a href=\"/player/" + encodeURIComponent(row.username) + "\">" + esc(row.username) +
              (row.online ? ' <span class="dot" title="' + t("online") + '"></span>' : "") +
              '</a><span class="pt">' + num(row.points) + '</span><span class="muted">' + row.games + " " + t("games") + "</span></div>";
          }).join("");
          container.innerHTML = '<div class="podium">' + podium + '</div><div class="card tbl"><div class="row hd"><span>' +
            t("rank") + "</span><span>" + t("player") + "</span><span>" + t("points") + "</span><span>" + t("games") +
            "</span></div>" + rows + "</div>" + (result.my_rank ? '<p class="muted">' + t("your_rank") + ": #" + result.my_rank + "</p>" : "");
        } catch (error) {
          container.innerHTML = '<div class="card"><p class="err">' + apiError(error) + "</p></div>";
        }
      }
      $$("[data-scope]").forEach(function (button) {
        button.onclick = function () {
          scope = button.dataset.scope;
          $$("[data-scope]").forEach(function (x) { x.setAttribute("aria-pressed", x === button); });
          fill();
        };
      });
      $("#lbGame").onchange = fill;
      fill();
    }
  };

  P.challenges = {
    t: "nav_ch",
    html: function () {
      if (needAuth()) return gate();
      var daily = (PZ.S.challenges || []).filter(function (c) { return c.period === "daily"; });
      var weekly = (PZ.S.challenges || []).filter(function (c) { return c.period === "weekly"; });
      return head("ch_title", "ch_sub") +
        '<h2>' + t("daily") + "</h2><div class=\"grid\">" + (daily.length ? daily.map(chCard).join("") : '<div class="card">' + t("ch_none") + "</div>") + "</div>" +
        '<h2>' + t("weekly") + "</h2><div class=\"grid\">" + (weekly.length ? weekly.map(chCard).join("") : '<div class="card">' + t("ch_none") + "</div>") + "</div>";
    }
  };

  P.achievements = {
    t: "nav_ach",
    html: function () {
      if (needAuth()) return gate();
      var list = PZ.S.achievements || [];
      return head("ach_title") + '<p class="cnt">' + PZ.S.ach.length + " / " + list.length + " " + t("unlocked") + "</p>" +
        '<div class="ags">' + list.map(function (ach) {
          var percent = ach.goal ? Math.min(100, ach.value / ach.goal * 100) : 0;
          return '<div class="card ag' + (ach.unlocked ? "" : " lk") + '">' + ic(ach.unlocked ? "medal" : "star") +
            "<h3>" + t(ach.slug + "n") + "</h3><p style=\"color:var(--tx2);font-size:14px\">" + t(ach.slug + "d") +
            '</p><div class="bar" role="progressbar" aria-valuemin="0" aria-valuemax="' + ach.goal + '" aria-valuenow="' +
            ach.value + '" aria-label="' + t(ach.slug + "n") + '"><i style="width:' + percent + '%"></i></div><span class="badge">' +
            (ach.unlocked ? t("unlocked") : t("locked") + " · " + ach.value + " / " + ach.goal) + "</span></div>";
        }).join("") + "</div>";
    }
  };

  P.profile = {
    t: "nav_prof",
    html: function () {
      if (needAuth()) return gate();
      var S = PZ.S;
      var favorites = S.favs.map(G).filter(Boolean);
      return head("pr_title") + '<div class="card prof"><div class="avl">' + esc(S.name.charAt(0).toUpperCase()) +
        '</div><div><h2 style="margin:0">' + esc(S.name) + '</h2><p style="color:var(--tx2)">' +
        (S.user.verified ? ic("check") + " " + t("verified") : t("unverified")) + " · " + t("level") + " " + S.user.level +
        '</p></div><div style="margin-inline-start:auto;display:flex;gap:8px;flex-wrap:wrap"><a class="btn sec sm" href="/settings">' +
        t("edit") + '</a><button class="btn sec sm" id="lo">' + t("logout") + "</button></div></div>" +
        statGrid(S.stats) +
        '<div class="two"><section><h2>' + t("recent") + '</h2><div class="card">' +
        (S.act.length ? S.act.slice(0, 6).map(function (item) {
          return '<div class="row"><span>' + t("g_" + item.game + "_n") + '</span><span class="pt">+' + item.score + " " +
            t("pts") + "</span></div>";
        }).join("") : '<p class="muted">' + t("no_act") + "</p>") + "</div></section>" +
        "<section><h2>" + t("favs") + "</h2>" + (favorites.length ? '<div class="card">' + favorites.map(function (game) {
          return '<div class="row"><a href="' + href("game", game.id) + '">' + t("g_" + game.id + "_n") +
            '</a><a class="btn pri sm" style="margin-inline-start:auto" href="' + href("play", game.id) + '">' + t("play") + "</a></div>";
        }).join("") + "</div>" : '<div class="card"><p class="muted">' + t("no_favs") + "</p></div>") + "</section></div>";
    },
    init: function () {
      var button = $("#lo");
      if (button) button.onclick = async function () {
        await PZApi.post("/api/v1/auth/logout", {});
        window.location.href = "/";
      };
    }
  };

  P.notifications = {
    t: "nav_notif",
    html: function () {
      if (needAuth()) return gate();
      return head("nt_title") + '<div class="pt1"><button class="btn sec sm" id="ma">' + t("mark_all") +
        '</button><button class="btn sec sm" id="ca">' + t("clear_all") + '</button></div><div class="nl" id="nl"></div>';
    },
    init: function () {
      function noteText(note) {
        var params = {};
        Object.keys(note.params || {}).forEach(function (key) {
          params[key] = t(note.params[key]);
        });
        return t(note.key, params);
      }
      function fill() {
        var list = PZ.S.notes;
        var container = $("#nl");
        container.innerHTML = list.length ? list.map(function (note) {
          return '<button class="card ni' + (note.read ? "" : " un") + '" data-id="' + note.id + '" data-link="' +
            (note.link || "") + '"><span>' + esc(noteText(note)) + "</span>" +
            (note.read ? "" : '<span class="dot" title="' + t("unread") + '" aria-label="' + t("unread") + '"></span>') + "</button>";
        }).join("") : '<div class="card empty">' + t("nt_empty") + "</div>";
        $("#ma").disabled = !list.some(function (note) { return !note.read; });
        $("#ca").disabled = !list.length;
        $$(".ni", container).forEach(function (button) {
          button.onclick = async function () {
            var note = PZ.S.notes.filter(function (n) { return String(n.id) === button.dataset.id; })[0];
            if (note && !note.read) {
              var result = await PZApi.post("/api/v1/notifications/read", { ids: [note.id] });
              PZ.S.notes = result.notifications; PZ.S.unread = result.unread;
              updateBell();
            }
            if (button.dataset.link) window.location.href = button.dataset.link;
            else fill();
          };
        });
      }
      $("#ma").onclick = async function () {
        var result = await PZApi.post("/api/v1/notifications/read", { all: true });
        PZ.S.notes = result.notifications; PZ.S.unread = result.unread;
        updateBell(); fill();
      };
      $("#ca").onclick = async function () {
        if (!await PZ.confirm(t("clear_q"))) return;
        await PZApi.del("/api/v1/notifications");
        PZ.S.notes = []; PZ.S.unread = 0; updateBell(); fill();
      };
      fill();
    }
  };

  P.settings = {
    t: "nav_set",
    html: function () {
      if (needAuth()) return gate();
      var S = PZ.S;
      return head("st_title") + '<div class="card"><div class="srow"><label for="sl">' + t("st_lang") +
        '</label><select id="sl"><option value="en">English</option><option value="fr">Français</option><option value="ar">العربية</option></select></div>' +
        '<div class="srow"><label for="sth">' + t("st_theme") + '</label><select id="sth"><option value="dark">' +
        t("th_dark") + '</option><option value="light">' + t("th_light") + '</option></select></div>' +
        '<div class="srow"><span id="snd">' + t("st_sound") + '</span><button class="sw" id="ss" role="switch" aria-labelledby="snd" aria-checked="' +
        S.sound + '"></button></div>' +
        '<div class="srow"><div class="field" style="flex:1;max-width:320px"><label for="sn">' + t("st_name") +
        '</label><input id="sn" maxlength="20" value="' + esc(S.name) + '" autocomplete="username"><p class="err" id="se" role="alert"></p></div></div>' +
        '<div class="srow"><div class="field" style="flex:1;max-width:520px"><label for="sb">' + t("bio") +
        '</label><textarea id="sb" maxlength="280" rows="3">' + esc(S.user.bio || "") + '</textarea></div></div>' +
        '<div class="srow"><button class="btn pri" id="sv">' + t("save") + "</button></div></div>" +
        '<div class="card" style="margin-top:16px"><h3>' + t("security") + "</h3><p class=\"muted\">" + t("security_text") +
        '</p><a class="btn sec sm" href="/forgot">' + t("change_password") + "</a></div>" +
        '<div class="card" style="margin-top:16px;border-color:rgba(248,113,113,.4)"><h3>' + t("danger_zone") +
        '</h3><p class="muted">' + t("delete_desc") + '</p><button class="btn sec sm" id="del">' + t("delete_account") + "</button></div>";
    },
    init: function () {
      var S = PZ.S;
      $("#sl").value = S.lang;
      $("#sth").value = S.theme || "dark";
      $("#sl").onchange = async function () {
        try {
          var result = await PZApi.patch("/api/v1/me/settings", { locale: this.value });
          applyState(result.state); PZ.render(); toast(t("saved"));
        } catch (error) { toast(apiError(error)); }
      };
      $("#sth").onchange = async function () {
        try {
          var result = await PZApi.patch("/api/v1/me/settings", { theme: this.value });
          applyState(result.state); applyPrefs(); toast(t("saved"));
        } catch (error) { toast(apiError(error)); }
      };
      $("#ss").onclick = async function () {
        var next = this.getAttribute("aria-checked") !== "true";
        try {
          var result = await PZApi.patch("/api/v1/me/settings", { sound: next });
          applyState(result.state);
          this.setAttribute("aria-checked", String(next));
          toast(t("saved"));
        } catch (error) { toast(apiError(error)); }
      };
      $("#sv").onclick = async function () {
        var username = $("#sn").value.trim();
        var bio = $("#sb").value.trim();
        try {
          var result = await PZApi.patch("/api/v1/me", { username: username, bio: bio });
          applyState(result.state);
          toast(t("saved"));
          PZ.render();
        } catch (error) {
          $("#se").textContent = apiError(error);
          $("#sn").setAttribute("aria-invalid", "true");
        }
      };
      $("#del").onclick = async function () {
        if (!await PZ.confirm(t("delete_q"))) return;
        var password = await PZ.askPassword(t("delete_account"));
        if (!password) return;
        try {
          await PZApi.del("/api/v1/me", { password: password });
          window.location.href = "/";
        } catch (error) { toast(apiError(error)); }
      };
    }
  };

  P.friends = {
    t: "nav_friends",
    html: function () {
      if (needAuth()) return gate();
      return head("friends_title", "friends_sub") +
        '<div class="card"><form class="inline-form" id="addF"><label for="fu">' + t("add_friend") +
        '</label><input id="fu" placeholder="' + esc(t("username")) + '" autocomplete="off"><button class="btn pri sm" type="submit">' +
        ic("plus") + t("add") + '</button></form><p class="err" id="fe" role="alert"></p></div><div id="fl"><p class="muted">' + t("loading") + "</p></div>";
    },
    init: function () {
      async function load() {
        var container = $("#fl");
        try {
          var result = await PZApi.get("/api/v1/friends");
          var html = "";
          if (result.incoming.length) {
            html += "<h2>" + t("requests") + '</h2><div class="card">' + result.incoming.map(function (item) {
              return '<div class="row"><span>' + esc(item.username) + '</span><span class="pt" style="display:flex;gap:6px">' +
                '<button class="btn pri sm" data-accept="' + esc(item.username) + '">' + t("accept") + '</button>' +
                '<button class="btn sec sm" data-decline="' + esc(item.username) + '">' + t("decline") + "</button></span></div>";
            }).join("") + "</div>";
          }
          html += "<h2>" + t("my_friends") + '</h2><div class="card">' + (result.friends.length ? result.friends.map(function (item) {
            return '<div class="row"><a href="/player/' + encodeURIComponent(item.username) + '">' + esc(item.username) +
              (item.online ? ' <span class="dot" title="' + t("online") + '"></span>' : "") +
              '</a><span class="pt" style="display:flex;gap:6px"><button class="btn sec sm" data-invite="' + esc(item.username) + '">' +
              t("invite") + '</button><button class="btn sec sm" data-remove="' + esc(item.username) + '">' + t("remove") +
              '</button><button class="btn sec sm" data-block="' + esc(item.username) + '">' + t("block") + "</button></span></div>";
          }).join("") : '<p class="muted">' + t("no_friends") + "</p>") + "</div>";
          if (result.outgoing.length) {
            html += "<h2>" + t("outgoing") + '</h2><div class="card">' + result.outgoing.map(function (item) {
              return '<div class="row"><span>' + esc(item.username) + '</span><span class="pt muted">' + t("pending") + "</span></div>";
            }).join("") + "</div>";
          }
          if (result.blocked.length) {
            html += "<h2>" + t("blocked") + '</h2><div class="card">' + result.blocked.map(function (item) {
              return '<div class="row"><span>' + esc(item.username) + '</span><span class="pt"><button class="btn sec sm" data-unblock="' +
                esc(item.username) + '">' + t("unblock") + "</button></span></div>";
            }).join("") + "</div>";
          }
          container.innerHTML = html;

          $$("[data-accept]").forEach(function (b) { b.onclick = function () { act("/api/v1/friends/" + encodeURIComponent(b.dataset.accept) + "/accept"); }; });
          $$("[data-decline]").forEach(function (b) { b.onclick = function () { act("/api/v1/friends/" + encodeURIComponent(b.dataset.decline) + "/decline"); }; });
          $$("[data-remove]").forEach(function (b) { b.onclick = function () { act("/api/v1/friends/" + encodeURIComponent(b.dataset.remove), "DELETE"); }; });
          $$("[data-block]").forEach(function (b) {
            b.onclick = async function () {
              if (!await PZ.confirm(t("block_q"))) return;
              act("/api/v1/users/" + encodeURIComponent(b.dataset.block) + "/block");
            };
          });
          $$("[data-unblock]").forEach(function (b) { b.onclick = function () { act("/api/v1/users/" + encodeURIComponent(b.dataset.unblock) + "/block", "DELETE"); }; });
          $$("[data-invite]").forEach(function (b) { b.onclick = function () { invite(b.dataset.invite); }; });
        } catch (error) {
          container.innerHTML = '<div class="card"><p class="err">' + apiError(error) + "</p></div>";
        }
      }
      async function act(url, method) {
        try { await PZApi.call(method || "POST", url, {}); await load(); }
        catch (error) { toast(apiError(error)); }
      }
      async function invite(username) {
        try {
          var room = await PZApi.post("/api/v1/rooms", { public: false });
          await PZApi.post("/api/v1/rooms/" + room.room.code + "/invite", { username: username });
          toast(t("invite_sent"));
          window.location.href = "/multiplayer?room=" + room.room.code;
        } catch (error) { toast(apiError(error)); }
      }
      $("#addF").onsubmit = async function (event) {
        event.preventDefault();
        var username = $("#fu").value.trim();
        if (!username) return;
        try {
          await PZApi.post("/api/v1/friends/request", { username: username });
          $("#fu").value = ""; $("#fe").textContent = ""; toast(t("request_sent")); load();
        } catch (error) { $("#fe").textContent = apiError(error); }
      };
      load();
    }
  };

  P.multiplayer = {
    t: "nav_mp",
    html: function () {
      if (needAuth()) return gate();
      return head("mp_title", "mp_sub") + '<div id="mpRoot"><p class="muted">' + t("loading") + "</p></div>";
    },
    init: function () {
      if (PZ.mp) PZ.mp.mount($("#mpRoot"));
    }
  };

  P.player = {
    t: "prof",
    html: function () {
      return '<div id="pp"><p class="muted">' + t("loading") + "</p></div>";
    },
    init: async function () {
      var username = decodeURIComponent(window.location.pathname.split("/")[2] || "");
      try {
        var result = await PZApi.get("/api/v1/users/" + encodeURIComponent(username));
        var profile = result.profile;
        $("#pp").innerHTML = '<a class="btn sec sm" href="/leaderboard">' + ic("back") + t("nav_lb") + "</a>" +
          '<div class="card prof" style="margin-top:16px"><div class="avl">' + esc(profile.username.charAt(0).toUpperCase()) +
          '</div><div><h2 style="margin:0">' + esc(profile.username) + '</h2><p style="color:var(--tx2)">' +
          (profile.online ? t("online") : t("offline")) + " · " + t("level") + " " + profile.level + " · " + t("member_since") + " " +
          profile.member_since + "</p>" + (profile.bio ? '<p style="color:var(--tx2);margin-top:6px">' + esc(profile.bio) + "</p>" : "") +
          '</div></div><section class="stats">' + [["star", num(profile.points), "st_pts"], ["play", num(profile.games), "st_games"],
          ["medal", profile.wins, "wins"], ["trophy", "#" + profile.rank, "st_rank"]].map(function (item) {
            return '<div class="card stat">' + ic(item[0]) + "<small>" + t(item[2]) + "</small><strong>" + item[1] + "</strong></div>";
          }).join("") + "</section>" +
          "<h2>" + t("game_stats") + '</h2><div class="card">' + (profile.games_stats.length ? profile.games_stats.map(function (row) {
            return '<div class="row"><span>' + t("g_" + row.game + "_n") + '</span><span class="pt">' + t("best") + ": " +
              row.best + " · " + row.wins + " " + t("wins") + "</span></div>";
          }).join("") : '<p class="muted">' + t("no_act") + "</p>") + "</div>" +
          "<h2>" + t("ach_title") + '</h2><div class="ags">' + profile.achievements.map(function (ach) {
            return '<div class="card ag' + (ach.unlocked ? "" : " lk") + '">' + ic(ach.unlocked ? "medal" : "star") +
              "<h3>" + t(ach.slug + "n") + "</h3><span class=\"badge\">" + (ach.unlocked ? t("unlocked") : t("locked")) + "</span></div>";
          }).join("") + "</div>" +
          (PZ.S.user && PZ.S.user.username !== profile.username ?
            '<div class="dact" style="justify-content:flex-start;margin-top:18px"><button class="btn sec sm" id="rp">' +
            ic("shield") + t("report") + "</button></div>" : "");
        var report = $("#rp");
        if (report) report.onclick = async function () {
          if (!await PZ.confirm(t("report_q"))) return;
          try {
            await PZApi.post("/api/v1/reports", {
              target_type: "user", target_id: profile.username, reason: "abuse"
            });
            toast(t("report_sent"));
          } catch (error) { toast(apiError(error)); }
        };
      } catch (error) {
        $("#pp").innerHTML = '<div class="card"><p class="err">' + apiError(error) + "</p></div>";
      }
    }
  };

  /* ---------------------------------------------------------------- auth */
  function authPage(register) {
    return {
      t: register ? "register" : "login",
      html: function () {
        if (PZ.S.user) return '<div class="card empty"><p>' + t("already_in") + '</p><a class="btn pri" href="/">' + t("back_home") + "</a></div>";
        return head(register ? "register" : "login", register ? "register_sub" : "login_sub") +
          '<div class="card" style="max-width:460px"><form class="form" id="af" novalidate>' +
          (register ? '<div class="field"><label for="an">' + t("username") + '</label><input id="an" maxlength="20" autocomplete="username"><p class="err" id="e0" role="alert"></p></div>' : "") +
          '<div class="field"><label for="ae">' + t("email") + '</label><input id="ae" type="' + (register ? "email" : "text") +
          '" autocomplete="' + (register ? "email" : "username") + '"><p class="err" id="e1" role="alert"></p></div>' +
          '<div class="field"><label for="ap">' + t("password") + '</label><input id="ap" type="password" autocomplete="' +
          (register ? "new-password" : "current-password") + '"><p class="err" id="e2" role="alert"></p></div>' +
          (register ? '<p class="muted">' + t("pw_hint") + "</p>" : "") +
          '<button class="btn pri" type="submit">' + t(register ? "register" : "login") + "</button>" +
          '<a href="' + (register ? "/login" : "/register") + '">' + t(register ? "to_login" : "to_reg") + "</a>" +
          (!register ? '<a href="/forgot">' + t("forgot_link") + "</a>" : "") + "</form></div>";
      },
      init: function () {
        var form = $("#af");
        if (!form) return;
        form.onsubmit = async function (event) {
          event.preventDefault();
          ["e0", "e1", "e2"].forEach(function (id) { var el = $("#" + id); if (el) el.textContent = ""; });
          var body = { email: $("#ae").value.trim(), password: $("#ap").value };
          if (register) body.username = $("#an").value.trim();
          var button = form.querySelector("button[type=submit]");
          button.disabled = true;
          try {
            var result = await PZApi.post("/api/v1/auth/" + (register ? "register" : "login"), body);
            PZApi.setCsrf(result.csrf);
            applyState(result.state);
            toast(t(register ? "rg_ok" : "lg_ok"));
            var next = new URLSearchParams(window.location.search).get("next") || "/";
            window.location.href = next.startsWith("/") ? next : "/";
          } catch (error) {
            var fields = (error.fields) || {};
            if (fields.username) $("#e0").textContent = t(fields.username);
            if (fields.email) $("#e1").textContent = t(fields.email);
            if (fields.password) $("#e2").textContent = t(fields.password);
            if (!Object.keys(fields).length) toast(apiError(error));
            button.disabled = false;
          }
        };
      }
    };
  }
  P.login = authPage(false);
  P.register = authPage(true);

  P.forgot = {
    t: "forgot_title",
    html: function () {
      return head("forgot_title", "forgot_sub") + '<div class="card" style="max-width:460px"><form class="form" id="ff" novalidate>' +
        '<div class="field"><label for="fe">' + t("email") + '</label><input id="fe" type="email" autocomplete="email"><p class="err" id="ferr" role="alert"></p></div>' +
        '<button class="btn pri" type="submit">' + t("forgot_send") + '</button><a href="/login">' + t("to_login") + "</a></form></div>";
    },
    init: function () {
      $("#ff").onsubmit = async function (event) {
        event.preventDefault();
        var button = this.querySelector("button");
        button.disabled = true;
        try {
          await PZApi.post("/api/v1/auth/forgot", { email: $("#fe").value.trim() });
          $("#ff").innerHTML = '<p class="notice ok">' + t("forgot_sent") + '</p><a class="btn sec" href="/login">' + t("to_login") + "</a>";
        } catch (error) {
          $("#ferr").textContent = apiError(error);
          button.disabled = false;
        }
      };
    }
  };

  P.notfound = {
    t: "nf_title",
    html: function () { return head("nf_title", "nf_text") + '<a class="btn pri" href="/">' + t("back_home") + "</a>"; }
  };

  /* ---------------------------------------------------------------- render */
  var lastKey = "";

  function updateBell() {
    var bell = $("#bell");
    if (!bell) return;
    var dot = $("b", bell);
    var unread = (PZ.S.notes || []).some(function (note) { return !note.read; });
    if (unread && !dot) bell.insertAdjacentHTML("beforeend", "<b></b>");
    if (!unread && dot) dot.remove();
  }
  PZ.updateBell = updateBell;

  function updateChrome() {
    $$("[data-bind='points']").forEach(function (el) { el.textContent = num(PZ.S.points); });
    updateBell();
  }
  PZ.updateChrome = updateChrome;

  PZ.finishSession = async function (sessionId, data) {
    var result = await PZApi.post("/api/v1/sessions/" + sessionId + "/finish", data || {});
    applyState(result.state);
    updateChrome();
    return result;
  };

  PZ.render = function () {
    PZ.cl.forEach(function (fn) { try { fn(); } catch (e) { /* ignore cleanup errors */ } });
    PZ.cl = [];
    var current = cur();
    var page = P[current.p] || P.notfound;
    var inner = page.html(current.g);
    if (inner === null) { page = P.notfound; inner = page.html(); }
    applyPrefs();
    document.title = "PLAYZONE · " + t(page.t);
    $("#root").innerHTML = shell(inner, current.p);

    var q = $("#q");
    if (q) {
      q.value = PZ.q;
      q.oninput = function () {
        PZ.q = q.value;
        if (current.p === "explore" && PZ.fill) PZ.fill();
      };
      q.onkeydown = function (event) {
        if (event.key === "Enter" && current.p !== "explore") {
          PZ.q = q.value;
          go("explore");
        }
      };
    }
    var lang = $("#lg");
    if (lang) {
      lang.value = PZ.S.lang;
      lang.onchange = function () { setLang(this.value); };
    }
    var side = $("#side"), scrim = $("#scrim");
    if ($("#mb")) {
      $("#mb").onclick = function () { side.classList.toggle("open"); scrim.classList.toggle("open"); };
      scrim.onclick = function () { side.classList.remove("open"); scrim.classList.remove("open"); };
    }
    if (page.init) {
      try {
        var maybe = page.init(current.g);
        if (maybe && maybe.catch) maybe.catch(function (error) { console.error(error); });
      } catch (error) { console.error(error); }
    }
    var key = current.p + current.g;
    if (key !== lastKey) window.scrollTo(0, 0);
    lastKey = key;
  };

  async function setLang(locale) {
    if (PZ.S.user) {
      try {
        var result = await PZApi.patch("/api/v1/me/settings", { locale: locale });
        applyState(result.state);
      } catch (error) { toast(apiError(error)); return; }
    } else {
      PZ.S.lang = locale;
      document.cookie = "pz_lang=" + locale + "; path=/; max-age=31536000; samesite=lax";
    }
    applyPrefs();
    PZ.render();
  }

  function loadI18n() {
    return Promise.all(["en", "fr", "ar"].map(function (locale) {
      return fetch("/i18n/" + locale + ".json").then(function (response) {
        if (!response.ok) throw new Error(locale);
        return response.json();
      }).then(function (json) { PZ.I[locale] = json; });
    }));
  }

  PZ.start = function () {
    applyPrefs();
    loadI18n().then(function () {
      PZ.render();
      window.addEventListener("popstate", PZ.render);
    }).catch(function () {
      $("#root").innerHTML = '<div class="load">Could not load language files. Reload the page.</div>';
    });
  };
})();
