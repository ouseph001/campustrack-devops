/* CampusTrack frontend. Talks to the backend with relative /api URLs.
   For local development without Docker set window.CAMPUSTRACK_API_BASE before this script. */
(function () {
  "use strict";

  var API_BASE = window.CAMPUSTRACK_API_BASE || "/api";
  var TOKEN_KEY = "campustrackToken";
  var USER_KEY = "campustrackUser";
  var current = "dashboard";

  function $(id) { return document.getElementById(id); }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function toast(message) {
    var t = $("toast");
    t.textContent = message;
    t.classList.remove("hidden");
    clearTimeout(toast.timer);
    toast.timer = setTimeout(function () { t.classList.add("hidden"); }, 2600);
  }

  /* ---------- API helper ---------- */
  function api(path, options) {
    options = options || {};
    var headers = { "Content-Type": "application/json" };
    var token = sessionStorage.getItem(TOKEN_KEY);
    if (token) headers.Authorization = "Bearer " + token;
    return fetch(API_BASE + path, {
      method: options.method || "GET",
      headers: headers,
      body: options.body ? JSON.stringify(options.body) : undefined
    }).then(function (res) {
      if (res.status === 401 && path !== "/auth/login") {
        showLogin();
        throw new Error("Please log in again");
      }
      if (res.status === 204) return null;
      return res.json().then(function (data) {
        if (!res.ok) throw new Error(data.error || res.statusText);
        return data;
      });
    });
  }

  function guard(promise) {
    return promise.catch(function (err) { toast(err.message); });
  }

  /* ---------- login / logout ---------- */
  function showLogin() {
    sessionStorage.removeItem(TOKEN_KEY);
    $("appView").classList.add("hidden");
    $("loginView").classList.remove("hidden");
  }

  function showApp(user) {
    $("loginView").classList.add("hidden");
    $("appView").classList.remove("hidden");
    $("userLabel").textContent = user ? user.name + " | " + user.class_name : "";
    switchView("dashboard");
  }

  function login() {
    $("loginError").textContent = "";
    $("loginBtn").disabled = true;
    api("/auth/login", { method: "POST", body: { email: $("email").value, password: $("password").value } })
      .then(function (data) {
        sessionStorage.setItem(TOKEN_KEY, data.token);
        sessionStorage.setItem(USER_KEY, JSON.stringify(data.user));
        $("password").value = "";
        showApp(data.user);
      })
      .catch(function (err) { $("loginError").textContent = err.message; })
      .then(function () { $("loginBtn").disabled = false; });
  }

  function logout() {
    api("/auth/logout", { method: "POST" }).catch(function () {}).then(function () {
      sessionStorage.removeItem(USER_KEY);
      showLogin();
    });
  }

  function checkServer() {
    var s = $("apiStatus");
    api("/health").then(function () {
      s.textContent = "online"; s.className = "ok";
    }).catch(function () {
      s.textContent = "offline"; s.className = "bad";
    });
  }

  /* ---------- navigation ---------- */
  function switchView(name) {
    current = name;
    Array.prototype.forEach.call(document.querySelectorAll(".view"), function (v) {
      v.classList.toggle("hidden", v.id !== "view-" + name);
    });
    Array.prototype.forEach.call(document.querySelectorAll(".tab"), function (t) {
      t.classList.toggle("active", t.getAttribute("data-view") === name);
    });
    var loaders = { dashboard: loadDashboard, assignments: loadAssignments, attendance: loadAttendance, exams: loadExams };
    guard(loaders[name]());
  }

  /* ---------- dashboard ---------- */
  function stat(num, label, kind) {
    var box = el("div", "stat" + (kind ? " " + kind : ""));
    box.appendChild(el("div", "num", String(num)));
    box.appendChild(el("div", "lbl", label));
    return box;
  }

  function loadDashboard() {
    return api("/summary").then(function (s) {
      $("greeting").textContent = "Welcome back, " + s.profile.name.split(" ")[0];
      var stats = $("stats");
      stats.innerHTML = "";
      stats.appendChild(stat(s.pending_assignments, "Pending assignments"));
      stats.appendChild(stat(s.due_this_week, "Due in the next 7 days", s.due_this_week ? "warn" : ""));
      stats.appendChild(stat(s.overdue_assignments, "Overdue", s.overdue_assignments ? "bad" : ""));
      stats.appendChild(stat(s.overall_attendance + "%", "Overall attendance",
        s.overall_attendance < s.required_percent ? "bad" : ""));

      var next = $("nextExam");
      next.innerHTML = "";
      if (s.next_exam) {
        next.appendChild(el("div", "pct", s.next_exam.days_left + " days"));
        next.appendChild(el("p", "", s.next_exam.title));
        next.appendChild(el("p", "muted", s.next_exam.date));
      } else {
        next.appendChild(el("p", "muted", "No upcoming exams. Add one in the Exams tab."));
      }

      var att = $("attention");
      att.innerHTML = "";
      var any = false;
      if (s.overdue_assignments) { att.appendChild(el("p", "", s.overdue_assignments + " assignment(s) are overdue.")); any = true; }
      if (s.lowest_attendance && s.lowest_attendance.status === "low") {
        att.appendChild(el("p", "", s.lowest_attendance.name + " is at " + s.lowest_attendance.percent +
          "%. Attend the next " + s.lowest_attendance.need_to_attend + " classes to reach " + s.required_percent + "%."));
        any = true;
      }
      if (!any) att.appendChild(el("p", "muted", "Nothing urgent. Keep it up!"));
    });
  }

  /* ---------- assignments ---------- */
  function loadAssignments() {
    return api("/assignments").then(function (data) {
      var list = $("assignmentList");
      list.innerHTML = "";
      if (!data.assignments.length) list.appendChild(el("p", "muted", "No assignments yet."));
      data.assignments.forEach(function (a) {
        var row = el("div", "item" + (a.done ? " done" : ""));
        var info = el("div");
        var title = el("div", "title", a.title);
        if (a.overdue) title.appendChild(el("span", "badge red", "Overdue"));
        if (a.done) title.appendChild(el("span", "badge green", "Done"));
        info.appendChild(title);
        info.appendChild(el("div", "meta", a.subject + " | due " + a.due_date));
        var actions = el("div", "actions");
        var toggle = el("button", "btn small good", a.done ? "Undo" : "Mark done");
        toggle.onclick = function () {
          guard(api("/assignments/" + a.id, { method: "PATCH", body: { done: !a.done } }).then(loadAssignments));
        };
        var del = el("button", "btn small danger", "Delete");
        del.onclick = function () { guard(api("/assignments/" + a.id, { method: "DELETE" }).then(loadAssignments)); };
        actions.appendChild(toggle);
        actions.appendChild(del);
        row.appendChild(info);
        row.appendChild(actions);
        list.appendChild(row);
      });
    });
  }

  function addAssignment() {
    guard(api("/assignments", { method: "POST", body: {
      title: $("aTitle").value, subject: $("aSubject").value, due_date: $("aDue").value
    } }).then(function () {
      $("aTitle").value = ""; $("aSubject").value = ""; $("aDue").value = "";
      toast("Assignment added");
      return loadAssignments();
    }));
  }

  /* ---------- attendance ---------- */
  function loadAttendance() {
    return api("/attendance").then(function (data) {
      $("attendanceInfo").textContent = "Overall attendance: " + data.overall_percent +
        "%. The required minimum is " + data.required_percent + "%.";
      var box = $("attendanceList");
      box.innerHTML = "";
      data.subjects.forEach(function (s) {
        var card = el("div", "subject");
        card.appendChild(el("h3", "", s.name));
        card.appendChild(el("div", "pct", s.percent + "%"));
        var bar = el("div", "bar" + (s.status === "low" ? " low" : ""));
        var fill = el("div");
        fill.style.width = Math.min(s.percent, 100) + "%";
        bar.appendChild(fill);
        card.appendChild(bar);
        card.appendChild(el("div", "muted", s.attended + " attended of " + s.total + " classes"));

        var text, cls = "note";
        if (s.status === "no-classes") { text = "No classes recorded yet."; }
        else if (s.status === "safe") {
          cls += " safe";
          text = s.can_miss > 0 ? "Safe. You can miss " + s.can_miss + " more class(es)." : "Right on the limit. Do not miss the next class.";
        } else {
          cls += " low";
          text = "Low. Attend the next " + s.need_to_attend + " class(es) to reach " + data.required_percent + "%.";
        }
        card.appendChild(el("p", cls, text));

        var row = el("div", "row");
        var present = el("button", "btn small good", "Present");
        present.onclick = function () { mark(s.id, true); };
        var absent = el("button", "btn small danger", "Absent");
        absent.onclick = function () { mark(s.id, false); };
        var del = el("button", "btn small ghost", "Remove");
        del.onclick = function () { guard(api("/attendance/" + s.id, { method: "DELETE" }).then(loadAttendance)); };
        row.appendChild(present); row.appendChild(absent); row.appendChild(del);
        card.appendChild(row);
        box.appendChild(card);
      });
    });
  }

  function mark(id, present) {
    guard(api("/attendance/" + id + "/mark", { method: "POST", body: { present: present } }).then(loadAttendance));
  }

  function addSubject() {
    guard(api("/attendance/subjects", { method: "POST", body: { name: $("sName").value } }).then(function () {
      $("sName").value = "";
      toast("Subject added");
      return loadAttendance();
    }));
  }

  /* ---------- exams ---------- */
  function loadExams() {
    return api("/exams").then(function (data) {
      var list = $("examList");
      list.innerHTML = "";
      if (!data.exams.length) list.appendChild(el("p", "muted", "No exams added yet."));
      data.exams.forEach(function (e) {
        var row = el("div", "item");
        var info = el("div");
        var title = el("div", "title", e.title);
        var label, kind;
        if (e.days_left < 0) { label = "Finished"; kind = "green"; }
        else if (e.days_left === 0) { label = "Today"; kind = "red"; }
        else { label = e.days_left + " days left"; kind = e.days_left <= 7 ? "amber" : "green"; }
        title.appendChild(el("span", "badge " + kind, label));
        info.appendChild(title);
        info.appendChild(el("div", "meta", e.date));
        var del = el("button", "btn small danger", "Delete");
        del.onclick = function () { guard(api("/exams/" + e.id, { method: "DELETE" }).then(loadExams)); };
        row.appendChild(info);
        row.appendChild(del);
        list.appendChild(row);
      });
    });
  }

  function addExam() {
    guard(api("/exams", { method: "POST", body: { title: $("eTitle").value, date: $("eDate").value } }).then(function () {
      $("eTitle").value = ""; $("eDate").value = "";
      toast("Exam added");
      return loadExams();
    }));
  }

  /* ---------- start up ---------- */
  function init() {
    $("loginBtn").onclick = login;
    $("logoutBtn").onclick = logout;
    $("aAdd").onclick = addAssignment;
    $("sAdd").onclick = addSubject;
    $("eAdd").onclick = addExam;
    Array.prototype.forEach.call(document.querySelectorAll(".tab"), function (t) {
      t.onclick = function () { switchView(t.getAttribute("data-view")); };
    });
    ["email", "password"].forEach(function (id) {
      $(id).addEventListener("keydown", function (e) { if (e.key === "Enter") login(); });
    });

    checkServer();
    if (sessionStorage.getItem(TOKEN_KEY)) {
      var user = null;
      try { user = JSON.parse(sessionStorage.getItem(USER_KEY)); } catch (e) { /* ignore */ }
      showApp(user);
    }
  }

  init();
})();
