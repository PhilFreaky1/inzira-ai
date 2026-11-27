/* INZIRA AI account pages: login, register, forgot, reset and account. */
(function () {
  "use strict";

  var auth = window.inziraAuth;
  var page = document.body.getAttribute("data-page") || "";

  var ROLE_HINTS = {
    "Admin": "Full command access: dashboard, corridors, verification and account roles.",
    "Traffic Officer": "RNP tools: command dashboard, violation verification and event logging.",
    "Hospital": "ER tools: triage board, patient priority and hospital sync.",
    "Driver": "Driver companion: ambulance route guidance and corridor status.",
    "Public User": "Verify a violation, appeal a record and follow corridor status."
  };

  function el(id) { return document.getElementById(id); }

  function message(id, text, ok) {
    var box = el(id);
    if (!box) return;
    box.textContent = text || "";
    box.className = "auth-message" + (text ? (ok ? " ok" : " error") : "");
  }

  function value(id) { var node = el(id); return node ? node.value.trim() : ""; }

  function busy(button, active) {
    if (!button) return;
    button.disabled = !!active;
    button.textContent = active ? "Please wait…" : button.getAttribute("data-label") || button.textContent;
  }

  function wireRegister() {
    el("registerForm").addEventListener("submit", async function (event) {
      event.preventDefault();
      var button = el("registerSubmit");
      message("registerMsg", "");
      busy(button, true);
      try {
        var result = await auth.post("/api/auth/register", {
          full_name: value("regName"), email: value("regEmail"), phone: value("regPhone"),
          password: el("regPassword").value, confirm: el("regConfirm").value
        });
        message("registerMsg", result.message + " Redirecting to sign in…", true);
        setTimeout(function () { location.href = "/login?registered=1"; }, 900);
      } catch (error) {
        message("registerMsg", error.message, false);
        busy(button, false);
      }
    });
  }

  function wireLogin() {
    if (el("loginMsg")) {
      var params = new URLSearchParams(location.search);
      if (params.get("registered")) message("loginMsg", "Account created. Sign in to continue.", true);
      else if (params.get("reset")) message("loginMsg", "Password updated. Sign in with your new password.", true);
    }
    el("loginForm").addEventListener("submit", async function (event) {
      event.preventDefault();
      var button = el("loginSubmit");
      message("loginMsg", "");
      busy(button, true);
      try {
        await auth.post("/api/auth/login", {
          email: value("loginEmail"), password: el("loginPassword").value
        });
        location.href = auth.safeNext(new URLSearchParams(location.search).get("next"));
      } catch (error) {
        message("loginMsg", error.message, false);
        busy(button, false);
      }
    });
  }

  function wireForgot() {
    el("forgotForm").addEventListener("submit", async function (event) {
      event.preventDefault();
      var button = el("forgotSubmit");
      message("forgotMsg", "");
      busy(button, true);
      try {
        var result = await auth.post("/api/auth/forgot", { email: value("forgotEmail") });
        var text = result.message || "If that email exists, a reset link was created.";
        if (result.demo_token) {
          text += " Demo reset token: " + result.demo_token +
            " (open /reset?token=" + encodeURIComponent(result.demo_token) + ")";
        }
        message("forgotMsg", text, true);
        busy(button, false);
      } catch (error) {
        message("forgotMsg", error.message, false);
        busy(button, false);
      }
    });
  }

  function wireReset() {
    var token = new URLSearchParams(location.search).get("token") || "";
    el("resetToken").value = token;
    el("resetForm").addEventListener("submit", async function (event) {
      event.preventDefault();
      var button = el("resetSubmit");
      message("resetMsg", "");
      busy(button, true);
      try {
        var result = await auth.post("/api/auth/reset", {
          token: value("resetToken"), password: el("resetPassword").value,
          confirm: el("resetConfirm").value
        });
        message("resetMsg", result.message + " Redirecting…", true);
        setTimeout(function () { location.href = "/login?reset=1"; }, 900);
      } catch (error) {
        message("resetMsg", error.message, false);
        busy(button, false);
      }
    });
  }

  function renderUsers(users) {
    var box = el("adminUsers");
    if (!box) return;
    if (!users || !users.length) {
      box.textContent = "No accounts yet.";
      return;
    }
    var rows = users.map(function (user) {
      var options = ["Admin", "Traffic Officer", "Hospital", "Driver", "Public User"].map(function (role) {
        return '<option value="' + auth.esc(role) + '"' +
          (role === user.role ? " selected" : "") + ">" +
          auth.esc(auth.roleLabel ? auth.roleLabel(role) : role) + "</option>";
      }).join("");
      return '<div class="admin-row" data-id="' + Number(user.id) + '">' +
        '<span class="admin-who"><b>' + auth.esc(user.full_name) + "</b><small>" +
        auth.esc(user.email) + " · " + auth.esc(user.phone || "—") + "</small></span>" +
        '<select class="role-select">' + options + "</select>" +
        '<button class="btn small role-save" data-label="Save">Save role</button></div>';
    });
    box.innerHTML = rows.join("");
    Array.prototype.forEach.call(box.querySelectorAll(".role-save"), function (button) {
      button.addEventListener("click", async function () {
        var row = button.closest(".admin-row");
        var select = row.querySelector(".role-select");
        try {
          var result = await auth.post("/api/auth/role", {
            user_id: Number(row.getAttribute("data-id")), role: select.value
          });
          message("adminMsg", "Role updated for " + result.user.email + ".", true);
        } catch (error) {
          message("adminMsg", error.message, false);
        }
      });
    });
  }

  function wireAccount() {
    auth.load().then(function (state) {
      if (!state || !state.authenticated) {
        location.href = "/login?next=/account";
        return;
      }
      var user = state.user;
      var first = String(user.full_name || "").trim().split(/\s+/)[0];
      var welcome = el("accWelcome");
      if (welcome) welcome.textContent = "Welcome back, " + (first || "there") + ".";
      var hint = el("accRoleHint");
      if (hint) hint.textContent = ROLE_HINTS[user.role] ||
        "Manage your profile and open the tools your role allows.";
      var chip = el("accChipRole");
      if (chip) chip.textContent = auth.roleLabel ? auth.roleLabel(user.role) : user.role;
      el("accName").value = user.full_name || "";
      el("accEmail").value = user.email || "";
      el("accPhone").value = user.phone || "";
      el("accRole").textContent = (auth.roleLabel ? auth.roleLabel(user.role) : user.role) || "—";
      el("accSince").textContent = user.created_at || "—";
      if (user.role === "Admin") {
        el("adminPanel").hidden = false;
        fetch("/api/auth/users", { credentials: "same-origin" })
          .then(function (response) { return response.json(); })
          .then(function (data) { renderUsers(data.users || []); })
          .catch(function () { message("adminMsg", "Could not load accounts.", false); });
      }
    });

    el("profileForm").addEventListener("submit", async function (event) {
      event.preventDefault();
      try {
        var result = await auth.post("/api/auth/profile", {
          full_name: value("accName"), phone: value("accPhone")
        });
        message("accountMsg", "Profile saved.", true);
        el("accPhone").value = result.user.phone || "";
      } catch (error) {
        message("accountMsg", error.message, false);
      }
    });

    el("passwordForm").addEventListener("submit", async function (event) {
      event.preventDefault();
      try {
        var result = await auth.post("/api/auth/password", {
          old_password: el("accOld").value,
          new_password: el("accNew").value,
          confirm: el("accConfirm").value
        });
        message("passwordMsg", result.message + " Redirecting…", true);
        setTimeout(function () { location.href = "/login"; }, 900);
      } catch (error) {
        message("passwordMsg", error.message, false);
      }
    });
  }

  var handlers = {
    login: wireLogin,
    register: wireRegister,
    forgot: wireForgot,
    reset: wireReset,
    account: wireAccount
  };

  if (handlers[page] && document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", handlers[page]);
  } else if (handlers[page]) {
    handlers[page]();
  }
})();
