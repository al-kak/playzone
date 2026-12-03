PZ.games.memory = function (root, x) {
  "use strict";
  var t = x.t;
  var SH = [
    '<circle cx="12" cy="12" r="7"/>',
    '<rect x="5" y="5" width="14" height="14" rx="2"/>',
    '<path d="M12 4l9 16H3z"/>',
    '<path d="M12 3l2.8 5.7 6.2.9-4.5 4.4 1 6.2L12 17.2 6.5 20.2l1-6.2L3 9.6l6.2-.9z"/>',
    '<path d="M12 3l9 9-9 9-9-9z"/>',
    '<path d="M12 20s-8-5-8-11a4.5 4.5 0 018-2.5A4.5 4.5 0 0120 9c0 6-8 11-8 11z"/>',
    '<path d="M12 4v16M4 12h16"/>',
    '<path d="M13 3L5 14h6l-1 7 8-11h-6z"/>',
    '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/>',
    '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/>'
  ];
  var st = null, sessionId = null, timer = null, finished = true, to = null;

  function stop() {
    clearInterval(timer); timer = null;
    clearTimeout(to); to = null;
  }
  x.onDestroy(stop);

  function menu() {
    stop();
    if (sessionId && !finished) x.abandon(sessionId);
    sessionId = null; finished = true; st = null;
    root.innerHTML = '<div class="card"><h2 style="margin-top:0">' + t("mm_size") + '</h2><p style="color:var(--tx2);margin:6px 0 16px">' +
      t("mm_pick") + '</p><div class="qopts">' + [1, 2, 3].map(function (d) {
        var sizes = { 1: "4×3", 2: "4×4", 3: "5×4" };
        return '<button class="btn sec" data-d="' + d + '">' + t("d" + d) + " · " + sizes[d] + "</button>";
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
      var res = await x.start({ game: "memory", difficulty: difficulty });
      sessionId = res.session.id;
      finished = false;
      st = {
        difficulty: difficulty,
        cols: res.payload.cols,
        rows: res.payload.rows,
        pairs: res.payload.pairs,
        count: res.payload.count,
        values: new Array(res.payload.count).fill(null),
        open: [], matched: [], moves: 0, seconds: 0,
        lock: false, started: false, done: false
      };
      draw();
    } catch (error) {
      finished = true;
      root.innerHTML = '<div class="card"><p class="err">' + PZ.apiError(error) + '</p><button class="btn pri" id="back">' +
        t("mm_new") + "</button></div>";
      root.querySelector("#back").onclick = menu;
    }
  }

  function preview() {
    return Math.max(0, Math.round((st.matched.length * 100 - st.moves * 5) / 4));
  }

  function draw() {
    root.innerHTML = '<div class="cats" role="group" aria-label="' + t("mm_size") + '">' +
      [1, 2, 3].map(function (d) {
        return '<button class="chip" data-s="' + d + '" aria-pressed="' + (d === st.difficulty) + '">' + t("d" + d) + "</button>";
      }).join("") + '</div><div class="bx"><div class="box"><small>' + t("moves") + '</small><b id="mv">0</b></div>' +
      '<div class="box"><small>' + t("tm") + '</small><b id="mt">0</b></div>' +
      '<div class="box"><small>' + t("sc") + '</small><b id="ms">0</b></div>' +
      '<div class="box"><small>' + t("mm_pairs") + '</small><b id="mp">0/' + st.pairs + '</b></div></div>' +
      '<div class="mg" id="mg" style="grid-template-columns:repeat(' + st.cols + ',1fr)">' +
      st.values.map(function (value, index) {
        return '<button class="mc" data-i="' + index + '" aria-label="' + t("mm_card") + " " + (index + 1) + '">' +
          '<span class="mf"></span><span class="mb"></span></button>';
      }).join("") + '</div><p class="msg" id="mm" role="status" aria-live="polite"></p>';
    Array.prototype.forEach.call(root.querySelectorAll("[data-s]"), function (b) {
      b.onclick = function () {
        var next = parseInt(b.dataset.s, 10);
        if (next === st.difficulty) return;
        if (st.started && !st.done) {
          x.confirm(t("confirm_restart")).then(function (ok) { if (ok) begin(next); });
        } else begin(next);
      };
    });
    Array.prototype.forEach.call(root.querySelectorAll("[data-i]"), function (b) {
      b.onclick = function () { flip(parseInt(b.dataset.i, 10)); };
    });
    update();
  }

  function card(index) { return root.querySelector('[data-i="' + index + '"]'); }

  function paint(index) {
    var value = st.values[index];
    var el = card(index);
    if (!el || value === null || value === undefined) return;
    el.style.setProperty("--k", "hsl(" + (value * 36) + ",65%,45%)");
    el.querySelector(".mf").innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true">' + SH[value % SH.length] + "</svg>";
  }

  function update() {
    var mv = root.querySelector("#mv"), mt = root.querySelector("#mt");
    var ms = root.querySelector("#ms"), mp = root.querySelector("#mp");
    if (!mv) return;
    mv.textContent = st.moves;
    mt.textContent = st.seconds;
    ms.textContent = preview();
    mp.textContent = (st.matched.length / 2) + "/" + st.pairs;
  }

  function startClock() {
    if (st.started) return;
    st.started = true;
    timer = setInterval(function () { st.seconds++; update(); }, 1000);
  }

  async function flip(index) {
    if (!st || st.lock || st.done) return;
    if (st.matched.indexOf(index) > -1 || st.open.indexOf(index) > -1) return;
    startClock();
    st.open.push(index);
    var el = card(index);
    if (el) el.classList.add("on");
    x.sfx("flip");
    var result;
    try {
      result = await x.event(sessionId, { index: index });
    } catch (error) {
      PZ.toast(PZ.apiError(error));
      st.open = [];
      if (el) el.classList.remove("on");
      return;
    }
    st.values[index] = result.value;
    paint(index);
    if (st.open.length === 2) {
      st.moves = result.moves;
      var a = st.open[0], b = st.open[1];
      if (result.match) {
        st.matched.push(a, b);
        st.open = [];
        [a, b].forEach(function (i) {
          var c = card(i);
          if (c) { c.classList.remove("on"); c.classList.add("m"); c.disabled = true; }
        });
        x.sfx("ok");
        update();
      } else {
        st.lock = true;
        update();
        to = setTimeout(function () {
          [a, b].forEach(function (i) {
            var c = card(i);
            if (c) c.classList.remove("on");
          });
          st.open = [];
          st.lock = false;
        }, 850);
      }
    }
    if (result.done) finishGame();
  }

  async function finishGame() {
    stop();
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
    x.sfx("win");
    root.innerHTML = '<div class="card"><h2 style="margin-top:0">' + t("mm_done") + '</h2>' +
      '<p style="font-size:38px;font-weight:800;margin:8px 0">' + final.score + " " + t("pts") + "</p>" +
      '<p style="color:var(--tx2)">' + t("mm_res", { m: payload.moves || st.moves, s: payload.seconds || st.seconds }) + "</p>" +
      '<div class="dact" style="justify-content:flex-start"><button class="btn pri" id="ag">' + t("mm_new") + "</button></div></div>";
    root.querySelector("#ag").onclick = menu;
  }

  menu();
  return {
    restart: menu,
    busy: function () { return !!st && st.started && !st.done; }
  };
};
