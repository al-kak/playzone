PZ.games.word = function (root, x) {
  "use strict";
  var t = x.t, esc = x.esc;
  var st = null, sessionId = null, finished = true;

  function alphabet() {
    return x.lang === "ar"
      ? "ابتثجحخدذرزسشصضطظعغفقكلمنهوية"
      : "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
  }

  function normalizeKey(key) {
    if (x.lang === "ar") {
      return String(key || "").replace(/[أإآ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه").replace(/ؤ/g, "و").replace(/ئ/g, "ي");
    }
    return String(key || "").toUpperCase();
  }

  function menu() {
    if (sessionId && !finished) x.abandon(sessionId);
    sessionId = null; finished = true; st = null;
    root.innerHTML = '<div class="card"><h2 style="margin-top:0">' + t("wd_cat") + '</h2>' +
      '<p style="color:var(--tx2);margin:6px 0 16px">' + t("wd_intro") + '</p><div class="qopts">' +
      ["animals", "food", "tech"].map(function (c) {
        return '<button class="btn sec" data-c="' + c + '">' + t("cat_" + c) + "</button>";
      }).join("") + "</div></div>";
    Array.prototype.forEach.call(root.querySelectorAll("[data-c]"), function (b) {
      b.onclick = function () { begin(b.dataset.c); };
    });
  }

  async function begin(category) {
    finished = true;
    root.innerHTML = '<div class="card"><p class="muted">' + t("loading") + "</p></div>";
    try {
      var res = await x.start({ game: "word", category: category });
      sessionId = res.session.id;
      finished = false;
      st = {
        category: res.payload.category,
        categories: res.payload.categories || ["animals", "food", "tech"],
        maxWrong: res.payload.max_wrong || 6,
        length: res.payload.length,
        display: res.payload.display || new Array(res.payload.length).fill(null),
        guessed: [],
        wrong: 0,
        done: false,
        won: false
      };
      render();
    } catch (error) {
      finished = true;
      root.innerHTML = '<div class="card"><p class="err">' + PZ.apiError(error) + '</p><button class="btn pri" id="back">' +
        t("wd_new") + "</button></div>";
      root.querySelector("#back").onclick = menu;
    }
  }

  function render(message) {
    var rtl = x.lang === "ar";
    var lives = "";
    for (var i = 0; i < st.maxWrong; i++) lives += '<i class="' + (i < st.maxWrong - st.wrong ? "" : "x") + '"></i>';
    var letters = alphabet().split("");
    root.innerHTML = '<div class="cats" role="group" aria-label="' + t("wd_cat") + '">' +
      st.categories.map(function (c) {
        return '<button class="chip" data-c="' + c + '" aria-pressed="' + (c === st.category) + '">' + t("cat_" + c) + "</button>";
      }).join("") + '</div><div class="lives" id="lv">' + lives + '<span style="margin-inline-start:8px">' +
      t("wd_left", { n: st.maxWrong - st.wrong }) + "</span></div>" +
      '<div class="wd" id="wd" dir="' + (rtl ? "rtl" : "ltr") + '" aria-live="polite">' +
      st.display.map(function (ch) {
        return '<span class="wl">' + (ch ? esc(ch) : "") + "</span>";
      }).join("") + "</div>" +
      '<div class="kb" id="kb" dir="' + (rtl ? "rtl" : "ltr") + '">' + letters.map(function (letter) {
        var cls = "k";
        if (st.guessed.indexOf(letter) > -1) {
          var hit = st.display.some(function (ch) { return ch && normalizeKey(ch) === letter; });
          cls += hit ? " ok" : " bad";
        }
        return '<button class="' + cls + '" data-l="' + letter + '"' + (st.guessed.indexOf(letter) > -1 || st.done ? " disabled" : "") + ">" + letter + "</button>";
      }).join("") + "</div>" +
      '<p class="msg" id="wm" role="status" aria-live="polite">' + esc(message || "") + "</p>" +
      '<div class="dact" style="justify-content:flex-start"><button class="btn sec" id="wn">' + t("wd_new") + "</button></div>";
    Array.prototype.forEach.call(root.querySelectorAll("[data-c]"), function (b) {
      b.onclick = function () {
        if (b.dataset.c === st.category) return;
        if (busy()) x.confirm(t("confirm_restart")).then(function (ok) { if (ok) begin(b.dataset.c); });
        else begin(b.dataset.c);
      };
    });
    Array.prototype.forEach.call(root.querySelectorAll("[data-l]"), function (b) {
      b.onclick = function () { guess(b.dataset.l); };
    });
    root.querySelector("#wn").onclick = function () {
      if (busy()) x.confirm(t("confirm_restart")).then(function (ok) { if (ok) begin(st.category); });
      else begin(st.category);
    };
  }

  async function guess(letter) {
    if (!st || st.done) return;
    var key = normalizeKey(letter);
    if (alphabet().indexOf(key) < 0 || st.guessed.indexOf(key) > -1) return;
    var result;
    try {
      result = await x.event(sessionId, { letter: key });
    } catch (error) {
      PZ.toast(PZ.apiError(error));
      return;
    }
    st.guessed = result.guessed;
    st.wrong = result.wrong;
    st.display = result.display;
    st.done = result.done;
    st.won = result.won;
    x.sfx(result.hit ? "ok" : "bad");
    if (result.done) {
      finishGame(result.word || "");
      return;
    }
    render(result.hit ? t("wd_hit") : t("wd_miss"));
  }

  async function finishGame(word) {
    if (finished || !sessionId) { menu(); return; }
    finished = true;
    st.done = true;
    var final;
    try {
      final = await x.finish(sessionId, {});
    } catch (error) {
      PZ.toast(PZ.apiError(error));
      menu();
      return;
    }
    var payload = final.payload || {};
    var answer = payload.word || word || "";
    x.sfx(final.result === "win" ? "win" : "bad");
    root.innerHTML = '<div class="card"><h2 style="margin-top:0">' + (final.result === "win" ? t("wd_win") : t("wd_lose", { w: answer })) + "</h2>" +
      '<p style="font-size:38px;font-weight:800;margin:8px 0">' + final.score + " " + t("pts") + "</p>" +
      (final.result === "win" ? '<p style="color:var(--tx2)">' + t("wd_reveal") + ': <b dir="auto">' + esc(answer) + "</b></p>" : "") +
      '<div class="dact" style="justify-content:flex-start"><button class="btn pri" id="again">' + t("wd_new") +
      '</button><a class="btn sec" href="/explore">' + t("nav_explore") + "</a></div></div>";
    root.querySelector("#again").onclick = menu;
  }

  function busy() { return !!st && st.guessed.length > 0 && !st.done; }

  function keydown(event) {
    if (!root.querySelector("#kb")) return;
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    var tag = event.target.tagName;
    if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
    if (event.key.length !== 1) return;
    var key = normalizeKey(event.key);
    if (alphabet().indexOf(key) > -1) guess(key);
  }
  document.addEventListener("keydown", keydown);
  x.onDestroy(function () { document.removeEventListener("keydown", keydown); });

  menu();
  return {
    restart: menu,
    busy: busy
  };
};
