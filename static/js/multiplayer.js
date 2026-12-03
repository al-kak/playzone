(function () {
  "use strict";

  var GLYPH = { K: "♚", Q: "♛", R: "♜", B: "♝", N: "♞", P: "♟" };
  var socket = null;
  var root = null;
  var code = null;
  var room = null;
  var chat = [];
  var selected = null;
  var joined = false;
  var cleanupRegistered = false;

  function t(key, params) { return PZ.t(key, params); }
  function esc(value) { return PZ.esc(value); }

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

  function squareIndex(name) {
    if (!name || name.length < 2) return -1;
    var file = "abcdefgh".indexOf(name[0]);
    var rank = parseInt(name[1], 10);
    if (file < 0 || isNaN(rank)) return -1;
    return (8 - rank) * 8 + file;
  }

  function playerName(side) {
    if (!side) return null;
    return side.username ? side.username : side;
  }

  function myColor() {
    if (!room) return null;
    var white = playerName(room.white), black = playerName(room.black);
    if (white && white === PZ.S.name) return "w";
    if (black && black === PZ.S.name) return "b";
    return null;
  }

  function connect() {
    if (socket) return socket;
    socket = io({ withCredentials: true });

    socket.on("connect", function () {
      if (code) socket.emit("room:join", { code: code });
    });
    socket.on("connect_error", function () {
      if (root) PZ.toast(t("mp_offline"));
    });
    socket.on("mm:waiting", function () {
      if (root && !code) renderWaitingMatch();
    });
    socket.on("mm:matched", function (data) {
      if (data && data.code) window.location.href = "/multiplayer?room=" + encodeURIComponent(data.code);
    });
    socket.on("room:refresh", function () {
      if (code) socket.emit("room:join", { code: code });
    });
    socket.on("room:state", function (state) {
      if (!state || (code && state.code !== code)) return;
      code = state.code;
      room = state;
      joined = true;
      selected = null;
      renderRoom();
    });
    socket.on("room:chat", function (message) {
      chat.push(message);
      renderChat();
    });
    socket.on("room:opponent", function () {
      PZ.toast(t("mp_opponent_left"));
    });
    socket.on("room:draw_offer", function () {
      PZ.confirm(t("mp_draw_offer")).then(function (ok) {
        if (ok && code) socket.emit("room:draw_accept", { code: code });
      });
    });
    socket.on("room:error", function (error) {
      var messages = {
        not_found: "mp_room_missing",
        forbidden: "mp_forbidden",
        not_active: "mp_not_active",
        not_your_turn: "mp_not_your_turn",
        bad_move: "cs_illegal",
        illegal_move: "cs_illegal",
        moderated: "mp_moderated"
      };
      PZ.toast(t(messages[(error || {}).code] || "error_generic"));
    });
    return socket;
  }

  function unmount() {
    if (socket) {
      socket.disconnect();
      socket = null;
    }
    root = null; code = null; room = null; chat = []; selected = null; joined = false;
  }

  function mount(container) {
    root = container;
    if (!cleanupRegistered) {
      cleanupRegistered = true;
      PZ.cl.push(function () { cleanupRegistered = false; unmount(); });
    }
    connect();
    var params = new URLSearchParams(window.location.search);
    var wanted = params.get("room");
    if (wanted) join(wanted.toUpperCase());
    else renderLobby();
  }

  function header(title, sub) {
    return '<div class="ph"><h1>' + title + "</h1>" + (sub ? "<p>" + sub + "</p>" : "") + "</div>";
  }

  function renderLobby() {
    if (!root) return;
    code = null; room = null; chat = []; selected = null;
    root.innerHTML = '<div class="two"><section><div class="card"><h2 style="margin-top:0">' + t("mp_quick") + "</h2>" +
      '<p style="color:var(--tx2);margin:6px 0 14px">' + t("mp_quick_sub") + '</p>' +
      '<button class="btn pri" id="mmq">' + t("mp_find") + "</button></div>" +
      '<div class="card" style="margin-top:16px"><h2 style="margin-top:0">' + t("mp_create") + "</h2>" +
      '<p style="color:var(--tx2);margin:6px 0 14px">' + t("mp_create_sub") + '</p>' +
      '<button class="btn sec" id="mmc">' + t("mp_create_btn") + "</button></div>" +
      '<div class="card" style="margin-top:16px"><h2 style="margin-top:0">' + t("mp_join") + "</h2>" +
      '<form class="inline-form" id="mmj"><label for="mmcode">' + t("mp_code") + '</label>' +
      '<input id="mmcode" maxlength="6" autocomplete="off" placeholder="' + t("mp_code_ph") + '" style="text-transform:uppercase">' +
      '<button class="btn pri sm" type="submit">' + t("mp_join_btn") + "</button></form>" +
      '<p class="err" id="mmerr" role="alert"></p></div></section>' +
      '<section><h2 style="margin-top:0">' + t("mp_rooms") + '</h2><div class="card" id="roomlist"><p class="muted">' +
      t("loading") + "</p></div></section></div>";
    root.querySelector("#mmq").onclick = function () {
      socket.emit("mm:join", {});
      renderWaitingMatch();
    };
    root.querySelector("#mmc").onclick = async function () {
      try {
        var res = await PZApi.post("/api/v1/rooms", { public: true });
        enter(res.room);
      } catch (error) { PZ.toast(PZ.apiError(error)); }
    };
    root.querySelector("#mmj").onsubmit = function (event) {
      event.preventDefault();
      var value = root.querySelector("#mmcode").value.trim().toUpperCase();
      if (!value) return;
      join(value);
    };
    loadRooms();
  }

  function renderWaitingMatch() {
    if (!root) return;
    root.innerHTML = '<div class="card" style="text-align:center;padding:44px 20px">' +
      '<div class="load" style="height:auto;margin-bottom:14px">♟</div><h2 style="margin:0 0 6px">' + t("mp_searching") + "</h2>" +
      '<p style="color:var(--tx2);margin-bottom:18px">' + t("mp_searching_sub") + "</p>" +
      '<button class="btn sec" id="mmcancel">' + t("cancel") + "</button></div>";
    root.querySelector("#mmcancel").onclick = function () {
      socket.emit("mm:leave", {});
      renderLobby();
    };
  }

  async function loadRooms() {
    var el = root && root.querySelector("#roomlist");
    if (!el) return;
    try {
      var res = await PZApi.get("/api/v1/rooms");
      if (!res.rooms.length) {
        el.innerHTML = '<p class="muted">' + t("mp_no_rooms") + "</p>";
        return;
      }
      el.innerHTML = res.rooms.map(function (item) {
        return '<div class="row"><span><b>' + esc(item.host || "?") + '</b><br><span class="muted">' + item.code +
          '</span></span><button class="btn pri sm" data-join="' + item.code + '">' + t("mp_join_btn") + "</button></div>";
      }).join("");
      Array.prototype.forEach.call(el.querySelectorAll("[data-join]"), function (b) {
        b.onclick = function () { join(b.dataset.join); };
      });
    } catch (error) {
      el.innerHTML = '<p class="err">' + PZ.apiError(error) + "</p>";
    }
  }

  async function join(value) {
    try {
      var res = await PZApi.post("/api/v1/rooms/join", { code: value });
      enter(res.room);
    } catch (error) {
      PZ.toast(PZ.apiError(error));
      if (!room) renderLobby();
    }
  }

  function enter(data) {
    room = data;
    code = data.code;
    selected = null;
    joined = false;
    chat = [];
    try { history.replaceState(null, "", "/multiplayer?room=" + encodeURIComponent(code)); } catch (e) { /* ignore */ }
    if (socket && socket.connected) socket.emit("room:join", { code: code });
    renderRoom();
    loadChat();
  }

  async function loadChat() {
    try {
      var res = await PZApi.get("/api/v1/rooms/" + encodeURIComponent(code) + "/messages");
      chat = res.messages || [];
      renderChat();
    } catch (error) { /* chat is optional */ }
  }

  function statusLine() {
    if (!room) return "";
    if (room.status === "waiting") return t("mp_waiting");
    if (room.status === "finished") {
      if (room.result === "draw") return t("mp_draw_agreed");
      if (room.result === "w_wins") return t("mp_checkmate_white");
      if (room.result === "b_wins") return t("mp_checkmate_black");
      if (room.result === "abandoned") return t("mp_abandoned");
      return t("mp_game_over");
    }
    if (room.check) return t("mp_check") + " " + t(room.turn === "w" ? "mp_turn_white" : "mp_turn_black");
    return t(room.turn === "w" ? "mp_turn_white" : "mp_turn_black");
  }

  function renderRoom() {
    if (!root || !room) return;
    if (room.status === "waiting") {
      root.innerHTML = '<div class="card" style="text-align:center;padding:36px 20px"><p class="muted">' + t("mp_code") + "</p>" +
        '<h2 style="font-size:38px;letter-spacing:6px;margin:6px 0 14px">' + room.code + "</h2>" +
        '<p style="color:var(--tx2);margin-bottom:18px">' + t("mp_wait_host") + "</p>" +
        '<div class="dact" style="justify-content:center;flex-wrap:wrap"><button class="btn pri" id="copy">' + t("mp_copy") +
        '</button><button class="btn sec" id="leave">' + t("mp_leave") + '</button></div>' +
        '<p class="muted" style="margin-top:16px">' + t("mp_waiting") + "</p></div>";
      root.querySelector("#copy").onclick = copyLink;
      root.querySelector("#leave").onclick = leave;
      return;
    }

    var board = parseFen(room.fen);
    var my = myColor();
    var turn = room.turn;
    var checkSquare = room.check ? findKing(board, turn) : -1;
    var lastSquares = [];
    if (room.last && room.last.length >= 4) {
      lastSquares.push(squareIndex(room.last.slice(0, 2)), squareIndex(room.last.slice(2, 4)));
    }
    var white = playerName(room.white), black = playerName(room.black);
    var html = "";
    for (var i = 0; i < 64; i++) {
      var piece = board[i];
      var r = Math.floor(i / 8), f = i % 8;
      var cls = "sq " + ((r + f) % 2 ? "d" : "l");
      if (i === selected) cls += " sel";
      if (lastSquares.indexOf(i) > -1) cls += " lm";
      if (i === checkSquare) cls += " ck";
      html += '<button class="' + cls + '" data-q="' + i + '" aria-label="' + squareName(i) +
        (piece ? ", " + t(piece.c === "w" ? "cs_white" : "cs_black") + " " + t("pn_" + piece.t) : "") +
        '">' + (piece ? '<span class="pc ' + piece.c + '">' + GLYPH[piece.t] + "\uFE0E</span>" : "") + "</button>";
    }

    root.innerHTML = '<div class="card" style="margin-bottom:14px"><div class="row" style="border:0;padding:0">' +
      '<span><span class="dot"></span> <b>' + esc(black || "—") + '</b> <span class="muted">' + t("cs_black") + "</span></span>" +
      '<span style="margin-inline-start:auto;display:flex;gap:8px;flex-wrap:wrap">' +
      '<button class="btn sec sm" id="invite">' + t("mp_invite_friend") + '</button>' +
      '<button class="btn sec sm" id="copy">' + t("mp_copy") + '</button></span></div></div>' +
      '<div class="cb" role="grid" aria-label="' + t("g_chess_n") + '">' + html + "</div>" +
      '<div class="card" style="margin-top:12px"><div class="row" style="border:0;padding:0">' +
      '<span><span class="dot"></span> <b>' + esc(white || "—") + '</b> <span class="muted">' + t("cs_white") + "</span></span>" +
      '<span style="margin-inline-start:auto">' + (my ? t(my === "w" ? "mp_you_white" : "mp_you_black") : t("mp_spectator")) +
      "</span></div></div>" +
      '<p class="msg" id="mpmsg" role="status" aria-live="polite">' + statusLine() + "</p>" +
      '<div class="dact" style="justify-content:flex-start;flex-wrap:wrap">' +
      (room.status === "active" && my ? '<button class="btn sec sm" id="resign">' + t("mp_resign") +
        '</button><button class="btn sec sm" id="draw">' + t("mp_draw") + "</button>" : "") +
      '<button class="btn sec sm" id="leave">' + t("mp_leave") + '</button>' +
      (room.status === "finished" ? '<button class="btn pri sm" id="newgame">' + t("mp_rematch") + "</button>" : "") +
      "</div>" +
      '<h2 style="margin-top:24px">' + t("mp_chat") + '</h2><div class="card chatlog" id="chatlog"></div>' +
      '<form class="inline-form" id="chatf" style="margin-top:10px"><input id="chatinput" maxlength="300" autocomplete="off" placeholder="' +
      esc(t("mp_chat_ph")) + '"><button class="btn pri sm" type="submit">' + t("mp_send") + "</button></form>";

    Array.prototype.forEach.call(root.querySelectorAll("[data-q]"), function (b) {
      b.onclick = function () { click(parseInt(b.dataset.q, 10)); };
    });
    root.querySelector("#copy").onclick = copyLink;
    root.querySelector("#leave").onclick = leave;
    if (root.querySelector("#resign")) {
      root.querySelector("#resign").onclick = function () {
        PZ.confirm(t("mp_resign_q")).then(function (ok) {
          if (ok) socket.emit("room:resign", { code: code });
        });
      };
    }
    if (root.querySelector("#draw")) {
      root.querySelector("#draw").onclick = function () { socket.emit("room:draw", { code: code }); };
    }
    if (root.querySelector("#newgame")) {
      root.querySelector("#newgame").onclick = function () { renderLobby(); };
    }
    if (root.querySelector("#invite")) {
      root.querySelector("#invite").onclick = function () {
        var username = window.prompt(t("mp_invite_prompt"));
        if (!username) return;
        PZApi.post("/api/v1/rooms/" + encodeURIComponent(code) + "/invite", { username: username })
          .then(function () { PZ.toast(t("invite_sent")); })
          .catch(function (error) { PZ.toast(PZ.apiError(error)); });
      };
    }
    root.querySelector("#chatf").onsubmit = function (event) {
      event.preventDefault();
      var input = root.querySelector("#chatinput");
      var body = input.value.trim();
      if (!body) return;
      socket.emit("room:chat", { code: code, body: body });
      input.value = "";
    };
    renderChat();
  }

  function findKing(board, color) {
    for (var i = 0; i < 64; i++) {
      if (board[i] && board[i].c === color && board[i].t === "K") return i;
    }
    return -1;
  }

  function click(index) {
    if (!room || room.status !== "active") return;
    var my = myColor();
    if (!my || room.turn !== my) return;
    var board = parseFen(room.fen);
    var piece = board[index];
    if (selected !== null && index !== selected) {
      socket.emit("room:move", {
        code: code,
        from: squareName(selected),
        to: squareName(index),
        promotion: "q"
      });
      selected = null;
      return;
    }
    if (piece && piece.c === my) selected = index;
    else selected = null;
    renderRoom();
  }

  function renderChat() {
    var log = root && root.querySelector("#chatlog");
    if (!log) return;
    log.innerHTML = chat.length ? chat.map(function (message) {
      return '<div class="chatrow"><b>' + esc(message.user) + '</b> <span>' + esc(message.body) + "</span></div>";
    }).join("") : '<p class="muted">' + t("mp_chat_empty") + "</p>";
    log.scrollTop = log.scrollHeight;
  }

  function copyLink() {
    var link = window.location.origin + "/multiplayer?room=" + encodeURIComponent(code);
    function done() { PZ.toast(t("mp_copied")); }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(link).then(done).catch(function () { window.prompt(t("mp_copy"), link); });
    } else {
      window.prompt(t("mp_copy"), link);
    }
  }

  function leave() {
    var target = code;
    PZApi.post("/api/v1/rooms/" + encodeURIComponent(target) + "/leave", {}).catch(function () {});
    try { history.replaceState(null, "", "/multiplayer"); } catch (e) { /* ignore */ }
    renderLobby();
  }

  window.PZ = window.PZ || {};
  PZ.mp = { mount: mount, unmount: unmount };
})();
