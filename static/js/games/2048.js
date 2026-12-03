PZ.games["2048"] = function (root, x) {
  "use strict";
  var t = x.t;
  var SIZE = 4;
  var st = null, sessionId = null, finished = true, over = false, reached = false, paused = false;
  var board = null, rand = null, moves = [], score = 0, fresh = [], merged = [], best = 0;
  var keyHandler = null;

  function bestScore() {
    var value = 0;
    (PZ.S.activity || []).forEach(function (row) {
      if (row.game === "2048" && row.score > value) value = row.score;
    });
    return Math.max(value, best);
  }

  function spawn() {
    var empty = [];
    for (var r = 0; r < SIZE; r++) {
      for (var c = 0; c < SIZE; c++) if (!board[r][c]) empty.push([r, c]);
    }
    if (!empty.length) return null;
    var pick = empty[Math.floor(rand() * empty.length)];
    board[pick[0]][pick[1]] = rand() < 0.9 ? 2 : 4;
    return pick[0] * SIZE + pick[1];
  }

  function slide(grid, move) {
    var gained = 0, moved = false, mergedCells = [];
    function cells(index) {
      var out = [], i;
      if (move === 0) { for (i = 0; i < SIZE; i++) out.push([index, i]); }
      else if (move === 2) { for (i = 0; i < SIZE; i++) out.push([index, SIZE - 1 - i]); }
      else if (move === 1) { for (i = 0; i < SIZE; i++) out.push([i, index]); }
      else { for (i = 0; i < SIZE; i++) out.push([SIZE - 1 - i, index]); }
      return out;
    }
    for (var index = 0; index < SIZE; index++) {
      var line = cells(index);
      var values = [];
      for (var k = 0; k < line.length; k++) {
        var value = grid[line[k][0]][line[k][1]];
        if (value) values.push(value);
      }
      var out = [], marks = [], i = 0;
      while (i < values.length) {
        if (i + 1 < values.length && values[i] === values[i + 1]) {
          out.push(values[i] * 2);
          marks.push(true);
          gained += values[i] * 2;
          i += 2;
        } else {
          out.push(values[i]);
          marks.push(false);
          i += 1;
        }
      }
      while (out.length < SIZE) out.push(0);
      for (var p = 0; p < line.length; p++) {
        var r = line[p][0], c = line[p][1];
        if (grid[r][c] !== out[p]) {
          moved = true;
          grid[r][c] = out[p];
        }
        if (p < marks.length && marks[p]) mergedCells.push(r * SIZE + c);
      }
    }
    return { moved: moved, gained: gained, merged: mergedCells };
  }

  function canMove() {
    for (var r = 0; r < SIZE; r++) {
      for (var c = 0; c < SIZE; c++) {
        if (!board[r][c]) return true;
        if (c < SIZE - 1 && board[r][c] === board[r][c + 1]) return true;
        if (r < SIZE - 1 && board[r][c] === board[r + 1][c]) return true;
      }
    }
    return false;
  }

  function color(value) {
    if (!value) return "";
    var h = 265 - Math.min(Math.log(value) / Math.LN2 - 1, 10) * 8;
    return "background:hsl(" + h + ",75%," + (value > 4 ? 50 : 38) + "%)";
  }

  function draw() {
    var grid = root.querySelector("#board");
    if (!grid) return;
    var html = "";
    for (var r = 0; r < SIZE; r++) {
      for (var c = 0; c < SIZE; c++) {
        var value = board[r][c], index = r * SIZE + c;
        var cls = "t" + (fresh.indexOf(index) > -1 ? " n" : merged.indexOf(index) > -1 ? " mg2" : "");
        html += '<div class="' + cls + '" role="gridcell" style="' + color(value) + '">' + (value || "") + "</div>";
      }
    }
    grid.innerHTML = html;
    root.querySelector("#sc").textContent = score;
    root.querySelector("#bs").textContent = bestScore();
    fresh = []; merged = [];
  }

  function message(text) {
    var el = root.querySelector("#msg");
    if (el) el.textContent = text || "";
  }

  function move(direction) {
    if (!st || finished || over || paused) return;
    var probe = board.map(function (row) { return row.slice(); });
    var result = slide(probe, direction);
    if (!result.moved) return;
    board = probe;
    score += result.gained;
    moves.push(direction);
    merged = result.merged;
    var spot = spawn();
    fresh = spot === null ? [] : [spot];
    x.sfx("flip");
    if (score > best) best = score;

    var has2048 = board.some(function (row) { return row.indexOf(2048) > -1; });
    if (has2048 && !reached) {
      reached = true;
      paused = true;
      x.sfx("win");
      message(t("tf_reached"));
      draw();
      showContinue();
      return;
    }
    if (!canMove()) {
      over = true;
      message(t("tf_over"));
      draw();
      finishGame();
      return;
    }
    draw();
  }

  function showContinue() {
    var el = root.querySelector("#msg");
    if (!el) return;
    el.innerHTML = esc(t("tf_reached")) +
      '<span class="dact" style="justify-content:flex-start;margin-top:10px">' +
      '<button class="btn pri sm" id="keep">' + t("tf_continue") + '</button>' +
      '<button class="btn sec sm" id="stop">' + t("tf_finish") + "</button></span>";
    root.querySelector("#keep").onclick = function () {
      paused = false;
      message("");
      draw();
    };
    root.querySelector("#stop").onclick = function () { finishGame(); };
  }

  function esc(value) {
    return String(value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  async function startGame() {
    finished = true;
    paused = false;
    root.innerHTML = '<div class="card"><p class="muted">' + t("loading") + "</p></div>";
    try {
      var res = await x.start({ game: "2048" });
      sessionId = res.session.id;
      finished = false;
      over = false;
      reached = false;
      paused = false;
      score = 0;
      moves = [];
      fresh = [];
      merged = [];
      rand = PZ.rng.mulberry32(res.payload.seed);
      board = [];
      for (var r = 0; r < SIZE; r++) board.push([0, 0, 0, 0]);
      spawn();
      spawn();
      render();
    } catch (error) {
      finished = true;
      root.innerHTML = '<div class="card"><p class="err">' + PZ.apiError(error) + '</p><button class="btn pri" id="again">' +
        t("tf_new") + "</button></div>";
      root.querySelector("#again").onclick = startGame;
    }
  }

  function render() {
    root.innerHTML = '<div class="bx"><div class="box"><small>' + t("sc") + '</small><b id="sc">0</b></div>' +
      '<div class="box"><small>' + t("best") + '</small><b id="bs">0</b></div>' +
      '<button class="btn pri" id="nw">' + t("tf_new") + '</button></div>' +
      '<div id="board" role="grid" aria-label="2048" tabindex="0"></div>' +
      '<p class="msg" id="msg" role="status" aria-live="polite"></p>';
    draw();
    root.querySelector("#nw").onclick = function () {
      if (busy()) x.confirm(t("confirm_restart")).then(function (ok) { if (ok) startGame(); });
      else startGame();
    };
    var grid = root.querySelector("#board");
    var sx = 0, sy = 0;
    grid.addEventListener("touchstart", function (event) {
      sx = event.touches[0].clientX;
      sy = event.touches[0].clientY;
    }, { passive: true });
    grid.addEventListener("touchend", function (event) {
      var dx = event.changedTouches[0].clientX - sx;
      var dy = event.changedTouches[0].clientY - sy;
      if (Math.max(Math.abs(dx), Math.abs(dy)) < 24) return;
      move(Math.abs(dx) > Math.abs(dy) ? (dx < 0 ? 0 : 2) : (dy < 0 ? 1 : 3));
    });
    grid.focus();
  }

  async function finishGame() {
    if (finished || !sessionId) return;
    finished = true;
    paused = false;
    if (keyHandler) document.removeEventListener("keydown", keyHandler);
    var final;
    try {
      final = await x.finish(sessionId, { moves: moves });
    } catch (error) {
      PZ.toast(PZ.apiError(error));
      finished = false;
      return;
    }
    var payload = final.payload || {};
    x.sfx(final.result === "win" ? "win" : "bad");
    root.innerHTML = '<div class="card"><h2 style="margin-top:0">' +
      (final.result === "win" ? t("tf_win") : t("tf_over")) + '</h2>' +
      '<p style="font-size:38px;font-weight:800;margin:8px 0">' + final.score + " " + t("pts") + "</p>" +
      '<p style="color:var(--tx2)">' + t("tf_moves", { n: payload.moves || moves.length }) + "</p>" +
      '<div class="dact" style="justify-content:flex-start"><button class="btn pri" id="again">' + t("tf_new") + "</button></div></div>";
    root.querySelector("#again").onclick = startGame;
  }

  function busy() { return !finished && score > 0 && !over; }

  keyHandler = function (event) {
    if (!root.querySelector("#board")) return;
    var tag = event.target.tagName;
    if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
    var map = {
      ArrowLeft: 0, ArrowUp: 1, ArrowRight: 2, ArrowDown: 3,
      a: 0, w: 1, d: 2, s: 3, A: 0, W: 1, D: 2, S: 3
    };
    var direction = map[event.key];
    if (direction === undefined) return;
    event.preventDefault();
    move(direction);
  };
  document.addEventListener("keydown", keyHandler);
  x.onDestroy(function () { document.removeEventListener("keydown", keyHandler); });

  startGame();
  return {
    restart: startGame,
    busy: busy
  };
};
