(function () {
  "use strict";
  var meta = document.querySelector('meta[name="csrf-token"]');
  var csrf = meta ? meta.content : "";

  function setCsrf(token) {
    if (!token) return;
    csrf = token;
    if (meta) meta.content = token;
  }

  async function call(method, path, body) {
    var options = {
      method: method,
      credentials: "same-origin",
      headers: { Accept: "application/json" }
    };
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    if (method !== "GET") options.headers["X-CSRFToken"] = csrf;
    var response = await fetch(path, options);
    var data = null;
    try { data = await response.json(); } catch (e) { data = null; }
    if (!response.ok) {
      var payload = (data && data.error) || {};
      var error = new Error(payload.message || payload.code || ("HTTP " + response.status));
      error.status = response.status;
      error.code = payload.code;
      error.fields = payload.fields || null;
      error.data = data;
      throw error;
    }
    if (data && data.csrf) setCsrf(data.csrf);
    return data;
  }

  window.PZApi = {
    call: call,
    get: function (path) { return call("GET", path); },
    post: function (path, body) { return call("POST", path, body); },
    patch: function (path, body) { return call("PATCH", path, body); },
    del: function (path, body) { return call("DELETE", path, body); },
    setCsrf: setCsrf,
    csrf: function () { return csrf; }
  };
})();
