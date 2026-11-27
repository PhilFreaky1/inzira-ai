/* INZIRA AI shared browser helper: CSRF, session state and public demo banner. */
(function () {
  "use strict";

  var me = null;
  var config = null;

  // Canonical roles stay unchanged on the server; these are the human labels
  // shown to Rwanda operators (RNP = Traffic Police, ER = Hospital).
  var ROLE_LABELS = {
    "Admin": "Admin",
    "Traffic Officer": "Traffic Police (RNP)",
    "Hospital": "Hospital (ER)",
    "Driver": "Ambulance Driver",
    "Public User": "Public User"
  };

  function roleLabel(role) {
    return ROLE_LABELS[role] || role || "Guest";
  }

  function applyRoleUI(state) {
    var role = state.user && state.user.role;
    document.body.classList.toggle("is-admin", role === "Admin");
    ["role-admin", "role-rnp", "role-hospital", "role-driver", "role-public"]
      .forEach(function (cls) { document.body.classList.remove(cls); });
    if (role === "Admin") document.body.classList.add("role-admin");
    if (role === "Traffic Officer") document.body.classList.add("role-rnp");
    if (role === "Hospital") document.body.classList.add("role-hospital");
    if (role === "Driver") document.body.classList.add("role-driver");
    if (role === "Public User") document.body.classList.add("role-public");

    // Guests and the public demo keep every read-only link. Signed-in users
    // only see the companion screens their role actually permits.
    Array.prototype.forEach.call(document.querySelectorAll("[data-roles]"), function (node) {
      if (!role) { node.hidden = false; return; }
      var allowed = String(node.getAttribute("data-roles") || "").split(",");
      node.hidden = allowed.map(function (s) { return s.trim(); }).indexOf(role) < 0;
    });
  }

  function cookie(name) {
    var parts = document.cookie ? document.cookie.split(";") : [];
    for (var i = 0; i < parts.length; i += 1) {
      var part = parts[i].trim();
      if (part.indexOf(name + "=") === 0) {
        return decodeURIComponent(part.slice(name.length + 1));
      }
    }
    return "";
  }

  function csrf() {
    return (me && me.csrf) || cookie("inzira_csrf");
  }

  function esc(value) {
    return String(value === undefined || value === null ? "" : value).replace(
      /[&<>"']/g,
      function (ch) {
        return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
      }
    );
  }

  async function post(path, body) {
    var response = await fetch(path, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": csrf()
      },
      body: JSON.stringify(body || {})
    });
    var data = {};
    try { data = await response.json(); } catch (_) { /* keep empty */ }
    if (!response.ok) {
      var error = new Error(data.error || ("HTTP " + response.status));
      error.status = response.status;
      error.data = data;
      throw error;
    }
    return data;
  }

  function safeNext(raw) {
    var value = raw || "/";
    if (value.charAt(0) !== "/" || value.charAt(1) === "/") return "/";
    return value;
  }

  function decorate() {
    document.body.classList.remove("live-mode");
    var state = me || { authenticated: false, demo: false, user: null };
    var authPage = ["login", "register", "forgot", "reset"]
      .indexOf(document.body.getAttribute("data-page")) >= 0;
    var demo = !!state.demo && !authPage;
    document.body.classList.toggle("public-demo", demo);
    document.body.classList.toggle("signed-in", !!state.authenticated);
    applyRoleUI(state);

    var bar = document.getElementById("inziraAuthBar");
    if (!bar) {
      bar = document.createElement("div");
      bar.id = "inziraAuthBar";
      bar.className = "auth-bar";
      var first = document.body.firstChild;
      if (first) document.body.insertBefore(bar, first);
      else document.body.appendChild(bar);
    }

    if (demo) {
      bar.className = "auth-bar demo";
      bar.innerHTML = '<b>PUBLIC DEMO — SIMULATION ONLY</b>' +
        '<span>Read-only · no real traffic lights · no emergency services linked</span>' +
        '<span class="auth-bar-links"><a href="/register">Create account</a>' +
        '<a href="/login">Sign in</a></span>';
      Array.prototype.forEach.call(
        document.querySelectorAll(".controls button, #btn-ussd, #portalAppeal"),
        function (button) {
          button.disabled = true;
          button.title = "Sign in to use live controls";
        }
      );
      var hint = document.getElementById("hint");
      if (hint) hint.textContent = "Public demo: traffic and ambulances are simulated. Sign in to control the system.";
    } else if (state.authenticated) {
      var live = !!(config && config.live_mode);
      bar.className = "auth-bar user" + (live ? " live" : "");
      bar.innerHTML = '<b>' + esc(state.user.full_name) + '</b>' +
        '<span class="role-pill">' + esc(roleLabel(state.user.role)) + '</span>' +
        (live
          ? '<span class="live-pill">LIVE · real GPS + traffic data</span>'
          : '<span class="sim-pill">SIMULATION</span>') +
        '<span class="auth-bar-links"><a href="/account">Account</a>' +
        '<a href="/logout">Sign out</a></span>';
      document.body.classList.toggle("live-mode", live);
    } else {
      bar.className = "auth-bar guest";
      bar.innerHTML = '<span>INZIRA AI · Rwanda Smart Mobility Platform</span>' +
        '<span class="auth-bar-links"><a href="/demo">Public demo</a>' +
        '<a href="/login">Sign in</a><a href="/register">Create account</a></span>';
    }
  }

  async function load() {
    try {
      var response = await fetch("/api/auth/me", { cache: "no-store", credentials: "same-origin" });
      if (response.ok) me = await response.json();
    } catch (_) { me = null; }
    try {
      var cfg = await fetch("/api/config", { cache: "no-store", credentials: "same-origin" });
      if (cfg.ok) config = await cfg.json();
    } catch (_) { config = null; }
    decorate();
    return me;
  }

  window.inziraAuth = {
    load: load,
    post: post,
    csrf: csrf,
    esc: esc,
    roleLabel: roleLabel,
    safeNext: safeNext,
    get config() { return config; },
    get me() { return me; }
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", load);
  } else {
    load();
  }
})();
