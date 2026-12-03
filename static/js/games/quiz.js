PZ.games.quiz = function (root, x) {
  "use strict";
  var t = x.t, esc = x.esc;
  var st = null, timer = null, sessionId = null, finished = true, to = null;

  function stop() {
    clearInterval(timer); timer = null;
    clearTimeout(to); to = null;
  }
  x.onDestroy(stop);

  function menu() {
    stop();
    if (sessionId && !finished) x.abandon(sessionId);
    sessionId = null; finished = true; st = null;
    root.innerHTML = '<div class="card"><h2 style="margin-top:0">' + t("qz_pick") + '</h2><p style="color:var(--tx2);margin:6px 0 16px">' +
      t("qz_pick_sub") + '</p><div class="qopts">' + [1, 2, 3].map(function (d) {
        return '<button class="btn sec" data-d="' + d + '">' + t("d" + d) + " · " + t("qz_secs", { n: [0, 20, 15, 10][d] }) + "</button>";
      }).join("") + "</div></div>";
    Array.prototype.forEach.call(root.querySelectorAll("[data-d]"), function (b) {
      b.onclick = function () { begin(parseInt(b.dataset.d, 10)); };
    });
  }

  async function begin(difficulty) {
    stop();
    finished = true;
    root.innerHTML = '<div class="card"><p class="muted">' + t("loading") + "</p></div>";
    try {
      var res = await x.start({ game: "quiz", difficulty: difficulty });
      sessionId = res.session.id;
      finished = false;
      st = {
        difficulty: difficulty,
        qs: res.payload.questions || [],
        seconds: res.payload.seconds || 15,
        i: 0, score: 0, ok: 0, lock: false, end: false, history: []
      };
      if (!st.qs.length) {
        finished = true;
        root.innerHTML = '<div class="card"><p class="err">' + t("qz_noq") + '</p><button class="btn pri" id="back">' + t("qz_again") + "</button></div>";
        root.querySelector("#back").onclick = menu;
        return;
      }
      show();
    } catch (error) {
      finished = true;
      root.innerHTML = '<div class="card"><p class="err">' + PZ.apiError(error) + '</p><button class="btn pri" id="back">' + t("qz_again") + "</button></div>";
      root.querySelector("#back").onclick = menu;
    }
  }

  function show() {
    stop();
    var q = st.qs[st.i];
    if (!q) { finishGame(); return; }
    st.left = st.seconds;
    st.lock = false;
    root.innerHTML = '<div class="card"><div class="qtop"><span>' + t("qz_q", { a: st.i + 1, b: st.qs.length }) +
      '</span><span class="qt" id="qt">' + t("qz_secs", { n: st.left }) + '</span><span>' + t("sc") + ": <b>" + st.score +
      '</b></span></div><div class="pbar" role="progressbar" aria-valuemin="0" aria-valuemax="' + st.qs.length +
      '" aria-valuenow="' + st.i + '"><i style="width:' + (st.i / st.qs.length * 100) + '%"></i></div>' +
      '<p class="muted" style="margin:10px 0 4px">' + esc(t("qz_cat")) + ": " + esc(q.category) + '</p>' +
      '<h2 class="qq" style="margin-top:0">' + esc(q.prompt) + '</h2><div class="qopts">' +
      q.options.map(function (option, index) {
        return '<button class="btn opt" data-o="' + index + '" disabled>' + esc(option) + "</button>";
      }).join("") + '</div><p class="fb" id="fb" role="status" aria-live="polite"></p></div>';
    var buttons = root.querySelectorAll("[data-o]");
    Array.prototype.forEach.call(buttons, function (b) {
      b.onclick = function () { answer(parseInt(b.dataset.o, 10), false); };
    });
    (async function () {
      try { await x.event(sessionId, { ready: true }); } catch (error) { /* timer still runs */ }
      if (!st || st.end || st.lock) return;
      Array.prototype.forEach.call(buttons, function (b) { b.disabled = false; });
      timer = setInterval(function () {
        st.left--;
        var el = root.querySelector("#qt");
        if (el) el.textContent = t("qz_secs", { n: Math.max(0, st.left) });
        if (st.left <= 0) answer(-1, true);
      }, 1000);
    })();
  }

  async function answer(choice, timeout) {
    if (!st || st.lock) return;
    st.lock = true;
    stop();
    var buttons = root.querySelectorAll("[data-o]");
    Array.prototype.forEach.call(buttons, function (b) { b.disabled = true; });
    var result;
    try {
      result = await x.event(sessionId, timeout ? { choice: -1, timeout: true } : { choice: choice });
    } catch (error) {
      PZ.toast(PZ.apiError(error));
      finishGame();
      return;
    }
    var fb = root.querySelector("#fb");
    Array.prototype.forEach.call(buttons, function (b, index) {
      if (index === result.answer) b.classList.add("ok");
      else if (index === choice) b.classList.add("bad");
    });
    var correctText = st.qs[st.i] ? st.qs[st.i].options[result.answer] : "";
    st.score = result.score;
    if (result.correct) {
      st.ok++;
      x.sfx("ok");
      fb.innerHTML = '<span class="done">' + t("qz_ok") + "</span> +" + result.gained + " " + t("pts");
    } else {
      x.sfx("bad");
      fb.textContent = t(timeout ? "qz_timeout" : "qz_bad", { x: correctText });
    }
    if (result.explanation) {
      fb.innerHTML += '<span style="display:block;color:var(--tx2);font-weight:400;margin-top:6px"><b>' +
        t("qz_explain") + ":</b> " + esc(result.explanation) + "</span>";
    }
    st.history.push({
      prompt: st.qs[st.i] ? st.qs[st.i].prompt : "",
      correct: !!result.correct,
      answer: correctText,
      chosen: choice >= 0 && st.qs[st.i] ? st.qs[st.i].options[choice] : null
    });
    to = setTimeout(function () {
      if (result.done) { finishGame(); return; }
      st.i = result.index;
      show();
    }, 1800);
  }

  async function finishGame() {
    stop();
    if (finished || !sessionId) { menu(); return; }
    finished = true;
    var final;
    try {
      final = await x.finish(sessionId, {});
    } catch (error) {
      PZ.toast(PZ.apiError(error));
      menu();
      return;
    }
    var payload = final.payload || {};
    x.sfx(final.result === "win" ? "win" : "bad");
    root.innerHTML = '<div class="card"><h2 style="margin-top:0">' + t("qz_end") + '</h2>' +
      '<p style="font-size:38px;font-weight:800;margin:8px 0">' + final.score + " " + t("pts") + "</p>" +
      '<p style="color:var(--tx2)">' + t("qz_res", { a: payload.correct || st.ok, b: payload.total || st.qs.length }) + "</p>" +
      '<h3 style="margin-top:18px">' + t("qz_hist") + '</h3><div class="card" style="background:var(--bg);margin-top:8px">' +
      st.history.map(function (item) {
        return '<div class="row"><span style="flex:1;min-width:0;overflow-wrap:anywhere">' + esc(item.prompt) +
          '</span><span class="' + (item.correct ? "done" : "err") + '" style="flex:none">' +
          (item.correct ? t("qz_correct") : t("qz_wrong")) + "</span></div>";
      }).join("") + '</div><div class="dact" style="justify-content:flex-start"><button class="btn pri" id="ag">' +
      t("qz_again") + "</button></div></div>";
    root.querySelector("#ag").onclick = menu;
  }

  menu();
  return {
    restart: menu,
    busy: function () { return !!sessionId && !finished; }
  };
};
