PZ.games.chess = function (root, x) {
  "use strict";
  var t = x.t, esc = x.esc;
  var GLYPH = { K: "♚", Q: "♛", R: "♜", B: "♝", N: "♞", P: "♟" };
  var START = { P: 8, N: 2, B: 2, R: 2, Q: 1 };
  var st = null, sessionId = null, finished = true;

  function menu() {
    if (sessionId && !finished) x.abandon(sessionId);
    sessionId = null; finished = true; st = null;
    root.innerHTML = '<div class="card"><h2 style="margin-top:0">' + t("cs_mode") + '</h2>' +
      '<p style="color:var(--tx2);margin:6px 0 16px">' + t("cs_intro") + '</p>' +
      '<div class="cats" role="group" aria-label="' + t("cs_mode") + '">' +
      '<button class="chip" data-m="cpu" aria-pressed="true">' + t("cs_cpu") + '</button>' +
      '<button class="chip" data-m="local" aria-pressed="false">' + t("cs_2p") + '</button></div>' +
      '<div class="srow"><label for="csd">' + t("diff") + '</label><select id="csd">' +
      [1, 2, 3].map(function (d) { return '<option value="' + d + '">' + t("d" + d) + "</option>"; }).join("") +
      '</select></div><div class="dact" style="justify-content:flex-start"><button class="btn pri" id="cstart">' +
      t("cs_start") + "</button></div></div>";
    var mode = "cpu";
    Array.prototype.forEach.call(root.querySelectorAll("[data-m]"), function (b) {
      b.onclick = function () {
        mode = b.dataset.m;
        Array.prototype.forEach.call(root.querySelectorAll("[data-m]"), function (x2) {
          x2.setAttribute("aria-pressed", x2 === b);
        });
        root.querySelector("#csd").disabled = mode === "local";
      };
    });
    root.querySelector("#cstart").onclick = function () {
      begin(mode, parseInt(root.querySelector("#csd").value, 10) || 1);
    };
  }

  async function begin(mode, difficulty) {
    finished = true;
    root.innerHTML = '<div class="card"><p class="muted">' + t("loading") + "</p></div>";
    try {
      var res = await x.start({ game: "chess", mode: mode, difficulty: difficulty });
      sessionId = res.session.id;
      finished = false;
      st = {
        mode: mode,
        difficulty: difficulty,
        fen: res.payload.fen,
        playerColor: res.payload.player_color || "w",
        turn: res.payload.turn || "w",
        sel: null,
        last: null,
        ai: null,
        over: false,
        thinking: false,
        status: res.payload.status || {},
        moved: 0
      };
      render();
    } catch (error) {
      finished = true;
      root.innerHTML = '<div class="card"><p class="err">' + PZ.apiError(error) + '</p><button class="btn pri" id="back">' +
        t("cs_new") + "</button></div>";
      root.querySelector("#back").onclick = menu;
    }
  }

  function parseFen(fen) {
    var board = new Array(64).fill(null);
    var rows = (fen || "").split(" ")[0].split("/");
    for (var r = 0; r < 8 && r < rows.length; r++) {
      var file = 0;
      for (var i = 0; i < rows[r].length; i++) {
        var ch = rows[r][i];
        if (/[1-8]/.test(ch)) { file += parseInt(ch, 10); continue; }
        if (file > 7) break;
        var lower = ch.toLowerCase();
        board[r * 8 + file] = { c: ch === lower ? "b" : "w", t: lower.toUpperCase() };
        file++;
      }
    }
    return board;
  }

  function squareName(index) {
    return "abcdefgh"[index % 8] + (8 - Math.floor(index / 8));
  }

  function captured(board) {
    var counts = { w: {}, b: {} };
    board.forEach(function (piece) {
      if (!piece) return;
      counts[piece.c][piece.t] = (counts[piece.c][piece.t] || 0) + 1;
    });
    var out = { w: "", b: "" };
    ["w", "b"].forEach(function (color) {
      Object.keys(START).forEach(function (type) {
        var missing = START[type] - (counts[color][type] || 0);
        for (var i = 0; i < missing; i++) out[color] += GLYPH[type] + "\uFE0E";
      });
    });
    return out;
  }

  function findKing(board, color) {
    for (var i = 0; i < 64; i++) {
      if (board[i] && board[i].c === color && board[i].t === "K") return i;
    }
    return -1;
  }

  function statusText() {
    if (st.over) {
      if (st.status.winner === "w") return t("cs_white_win");
      if (st.status.winner === "b") return t("cs_black_win");
      return t("cs_draw");
    }
    if (st.thinking) return t("cs_think");
    if (st.status.check) return t("cs_check") + " " + t(st.turn === "w" ? "cs_w" : "cs_b");
    if (st.mode === "cpu") return t("cs_your_turn");
    return t(st.turn === "w" ? "cs_w" : "cs_b") + " — " + t("cs_to_move");
  }

  function render() {
    var board = parseFen(st.fen);
    var caps = captured(board);
    var checkSquare = st.status.check ? findKing(board, st.turn) : -1;
    var lastSquares = [];
    if (st.last && st.last.length >= 4) {
      lastSquares.push(squareIndex(st.last.slice(0, 2)), squareIndex(st.last.slice(2, 4)));
    }
    if (st.ai && st.ai.length >= 4) {
      lastSquares.push(squareIndex(st.ai.slice(0, 2)), squareIndex(st.ai.slice(2, 4)));
    }
    var html = "";
    for (var i = 0; i < 64; i++) {
      var piece = board[i];
      var r = Math.floor(i / 8), f = i % 8;
      var cls = "sq " + ((r + f) % 2 ? "d" : "l");
      if (i === st.sel) cls += " sel";
      if (lastSquares.indexOf(i) > -1) cls += " lm";
      if (i === checkSquare) cls += " ck";
      html += '<button class="' + cls + '" data-q="' + i + '" data-sq="' + squareName(i) +
        '" aria-label="' + squareName(i) + (piece ? ", " + t(piece.c === "w" ? "cs_white" : "cs_black") + " " + t("pn_" + piece.t) : "") +
        '">' + (piece ? '<span class="pc ' + piece.c + '">' + GLYPH[piece.t] + "\uFE0E</span>" : "") + "</button>";
    }
    root.innerHTML = '<div class="cats" role="group" aria-label="' + t("cs_mode") + '">' +
      '<button class="chip" data-m="cpu" aria-pressed="' + (st.mode === "cpu") + '">' + t("cs_cpu") + '</button>' +
      '<button class="chip" data-m="local" aria-pressed="' + (st.mode === "local") + '">' + t("cs_2p") + '</button>' +
      '<button class="btn sec sm" id="cnew">' + t("cs_new") + "</button></div>" +
      '<div class="capr" aria-label="' + t("cs_cap") + '">' + caps.b + "</div>" +
      '<div class="cb" role="grid" aria-label="' + t("g_chess_n") + '">' + html + "</div>" +
      '<div class="capr" aria-label="' + t("cs_cap") + '">' + caps.w + "</div>" +
      '<p class="msg" id="cm" role="status" aria-live="polite">' + esc(statusText()) + "</p>" +
      (st.mode === "cpu" ? '<p class="muted" style="text-align:center">' + t("cs_you_white") + "</p>" : "");
    Array.prototype.forEach.call(root.querySelectorAll("[data-q]"), function (b) {
      b.onclick = function () { click(parseInt(b.dataset.q, 10)); };
    });
    Array.prototype.forEach.call(root.querySelectorAll("[data-m]"), function (b) {
      b.onclick = function () {
        if (b.dataset.m === st.mode) return;
        if (st.moved && !st.over) {
          x.confirm(t("confirm_restart")).then(function (ok) { if (ok) begin(b.dataset.m, st.difficulty); });
        } else begin(b.dataset.m, st.difficulty);
      };
    });
    root.querySelector("#cnew").onclick = function () {
      if (st.moved && !st.over) x.confirm(t("confirm_restart")).then(function (ok) { if (ok) menu(); });
      else menu();
    };
  }

  function squareIndex(name) {
    var file = "abcdefgh".indexOf(name[0]);
    var rank = parseInt(name[1], 10);
    if (file < 0 || isNaN(rank)) return -1;
    return (8 - rank) * 8 + file;
  }

  function click(index) {
    if (!st || st.over || st.thinking) return;
    var board = parseFen(st.fen);
    var piece = board[index];
    var myTurn = st.mode === "cpu" ? st.playerColor : st.turn;
    if (st.sel !== null && index !== st.sel) {
      attempt(st.sel, index);
      return;
    }
    if (piece && piece.c === myTurn) {
      st.sel = index;
      render();
    } else {
      st.sel = null;
      render();
    }
  }

  function askPromotion() {
    return new Promise(function (resolve) {
      var dlg = document.querySelector("#dlg");
      var done = false;
      dlg.innerHTML = "<h3>" + t("cs_promote") + '</h3><div class="cats">' +
        ["q", "r", "b", "n"].map(function (p) {
          return '<button class="btn sec" data-p="' + p + '">' + GLYPH[p.toUpperCase()] + " " + t("cs_promo_" + p) + "</button>";
        }).join("") + "</div>";
      function finish(value) {
        if (done) return;
        done = true;
        if (dlg.open) dlg.close();
        resolve(value);
      }
      Array.prototype.forEach.call(dlg.querySelectorAll("[data-p]"), function (b) {
        b.onclick = function () { finish(b.dataset.p); };
      });
      dlg.oncancel = function (event) { event.preventDefault(); finish("q"); };
      dlg.showModal();
    });
  }

  async function attempt(from, to) {
    var board = parseFen(st.fen);
    var piece = board[from];
    var promotion = "q";
    if (piece && piece.t === "P" && (Math.floor(to / 8) === 0 || Math.floor(to / 8) === 7)) {
      promotion = await askPromotion();
    }
    st.thinking = true;
    st.sel = null;
    render();
    var result;
    try {
      result = await x.event(sessionId, {
        from: squareName(from),
        to: squareName(to),
        promotion: promotion
      });
    } catch (error) {
      PZ.toast(PZ.apiError(error));
      st.thinking = false;
      st.sel = null;
      render();
      return;
    }
    st.fen = result.fen;
    st.last = result.last;
    st.ai = result.ai;
    st.turn = result.turn;
    st.status = result.status || {};
    st.over = !!st.status.over;
    st.thinking = false;
    st.moved += 1;
    x.sfx(st.over ? "win" : "flip");
    if (st.over) finishGame();
    else render();
  }

  async function finishGame() {
    if (finished || !sessionId) return;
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
    var title = final.result === "win" ? t("cs_win") : final.result === "draw" ? t("cs_draw") : t("cs_loss");
    if (st.mode === "local" && payload.practice) title = t("cs_practice");
    root.innerHTML = '<div class="card"><h2 style="margin-top:0">' + title + '</h2>' +
      (payload.practice ? '<p class="muted">' + t("cs_practice_text") + "</p>" : "") +
      '<p style="font-size:38px;font-weight:800;margin:8px 0">' + final.score + " " + t("pts") + "</p>" +
      (payload.pgn ? '<p style="color:var(--tx2);line-height:1.7;overflow-wrap:anywhere"><b>' + t("cs_pgn") + ":</b> " + esc(payload.pgn) + "</p>" : "") +
      '<div class="dact" style="justify-content:flex-start"><button class="btn pri" id="again">' + t("cs_new") +
      '</button><a class="btn sec" href="/multiplayer">' + t("nav_mp") + "</a></div></div>";
    root.querySelector("#again").onclick = menu;
  }

  menu();
  return {
    restart: menu,
    busy: function () { return !!st && st.moved > 0 && !st.over; }
  };
};
