/* sohaibali.me, direction 2. Clock, live footnotes, quick-jump palette, copy link. No dependencies. */
(function () {
  "use strict";

  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  /* ---- Lahore clock ------------------------------------------------------------------------ */
  var clock = $("[data-clock]");
  if (clock) {
    var out = $("[data-clock-time]", clock);
    var fmt;
    try {
      fmt = new Intl.DateTimeFormat("en-GB", { timeZone: clock.getAttribute("data-tz"), hour: "2-digit", minute: "2-digit", hour12: false });
    } catch (e) { fmt = null; }
    var tick = function () {
      if (!fmt) return;
      var now = new Date();
      out.textContent = fmt.format(now);
      out.setAttribute("datetime", now.toISOString());
    };
    tick();
    setInterval(tick, 15000);
  }

  /* ---- Live footnotes ---------------------------------------------------------------------- */
  var notesList = $(".sidenotes");
  if (notesList) {
    var wide = window.matchMedia("(min-width: 1100px)");
    var refs = $$(".fn-ref");
    var pinned = null;

    var parts = function (n) {
      return {
        refs: $$('.fn-ref[data-fn="' + n + '"]'),
        clauses: $$('.fn-clause[data-fn="' + n + '"]'),
        note: $('.sn[data-fn="' + n + '"]')
      };
    };
    var show = function (n) {
      $$(".is-active").forEach(function (el) { el.classList.remove("is-active"); });
      notesList.classList.toggle("has-active", !!n);
      if (!n) return;
      var p = parts(n);
      p.refs.concat(p.clauses).forEach(function (el) { el.classList.add("is-active"); });
      if (p.note) p.note.classList.add("is-active");
    };
    var rest = function () { show(pinned); };

    refs.forEach(function (ref) {
      var n = ref.getAttribute("data-fn");
      ref.addEventListener("mouseenter", function () { if (wide.matches) show(n); });
      ref.addEventListener("mouseleave", function () { if (wide.matches) rest(); });
      ref.addEventListener("focus", function () { if (wide.matches) show(n); });
      ref.addEventListener("blur", function () { if (wide.matches) rest(); });
      ref.addEventListener("click", function () {
        var p = parts(n);
        if (wide.matches) {
          $$(".sn.is-pinned").forEach(function (el) { el.classList.remove("is-pinned"); });
          pinned = pinned === n ? null : n;
          if (pinned && p.note) p.note.classList.add("is-pinned");
          refs.forEach(function (r) { r.setAttribute("aria-expanded", String(r.getAttribute("data-fn") === pinned)); });
          show(pinned || n);
        } else {
          var open = !p.note.classList.contains("is-open");
          $$(".sn.is-open").forEach(function (el) { el.classList.remove("is-open"); });
          refs.forEach(function (r) { r.setAttribute("aria-expanded", "false"); });
          if (open) {
            p.note.classList.add("is-open");
            ref.setAttribute("aria-expanded", "true");
          }
          show(open ? n : null);
        }
      });
    });

    $$(".sn").forEach(function (note) {
      var n = note.getAttribute("data-fn");
      note.addEventListener("mouseenter", function () { if (wide.matches) show(n); });
      note.addEventListener("mouseleave", function () { if (wide.matches) rest(); });
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && pinned && !$("[data-palette]").open) {
        pinned = null;
        if (document.activeElement && document.activeElement.classList.contains("fn-ref")) document.activeElement.blur();
        $$(".sn.is-pinned").forEach(function (el) { el.classList.remove("is-pinned"); });
        refs.forEach(function (r) { r.setAttribute("aria-expanded", "false"); });
        show(null);
      }
    });

    var reset = function () {
      pinned = null;
      $$(".sn.is-open, .sn.is-pinned").forEach(function (el) { el.classList.remove("is-open", "is-pinned"); });
      refs.forEach(function (r) { r.setAttribute("aria-expanded", "false"); });
      show(null);
    };
    if (wide.addEventListener) wide.addEventListener("change", reset);
  }

  /* ---- Quick-jump palette (Cmd+K, Ctrl+K, /) ------------------------------------------------ */
  var dialog = $("[data-palette]");
  var dataEl = $("#palette-data");
  if (dialog && dataEl && typeof dialog.showModal === "function") {
    var items = JSON.parse(dataEl.textContent);
    var input = $(".pal-q", dialog);
    var list = $(".pal-list", dialog);
    var active = 0;
    var shown = [];
    var isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
    var touch = window.matchMedia("(hover: none) and (pointer: coarse)").matches;
    $$("[data-kbd]").forEach(function (k) {
      k.textContent = touch ? "Search" : (isMac ? "\u2318K" : "Ctrl K");
      k.classList.toggle("is-word", touch);
    });

    var score = function (item, q) {
      if (!q) return 1;
      var t = item.t.toLowerCase();
      var hay = t + " " + item.k.toLowerCase();
      var words = q.split(/\s+/).filter(Boolean);
      var s = 0;
      for (var i = 0; i < words.length; i++) {
        var at = hay.indexOf(words[i]);
        if (at < 0) return 0;
        s += at === 0 ? 4 : (t.indexOf(" " + words[i]) >= 0 || t.indexOf(words[i]) === 0 ? 3 : 1);
      }
      return s;
    };

    var render = function () {
      var q = input.value.trim().toLowerCase();
      shown = items.map(function (it, i) { return { it: it, s: score(it, q), i: i }; })
        .filter(function (r) { return r.s > 0; })
        .sort(function (a, b) { return b.s - a.s || a.i - b.i; })
        .map(function (r) { return r.it; });
      active = Math.min(active, Math.max(shown.length - 1, 0));
      list.innerHTML = "";
      if (!shown.length) {
        var empty = document.createElement("li");
        empty.className = "pal-empty";
        empty.textContent = "Nothing matches. Try a project, a note, or a page name.";
        list.appendChild(empty);
        input.removeAttribute("aria-activedescendant");
        return;
      }
      shown.forEach(function (it, i) {
        var li = document.createElement("li");
        li.id = "pal-opt-" + i;
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", String(i === active));
        var t = document.createElement("span");
        t.className = "pal-t";
        t.textContent = it.t;
        var k = document.createElement("span");
        k.className = "pal-k";
        k.textContent = it.k;
        li.appendChild(t);
        li.appendChild(k);
        li.addEventListener("mousemove", function () { if (active !== i) { active = i; mark(); } });
        li.addEventListener("click", function () { go(it); });
        list.appendChild(li);
      });
      mark();
    };
    var mark = function () {
      $$("li[role=option]", list).forEach(function (li, i) { li.setAttribute("aria-selected", String(i === active)); });
      var cur = $("#pal-opt-" + active, list);
      if (cur) {
        input.setAttribute("aria-activedescendant", cur.id);
        cur.scrollIntoView({ block: "nearest" });
      }
    };
    var go = function (it) {
      dialog.close();
      if (/^(https?:|mailto:)/.test(it.h)) window.open(it.h, it.h.indexOf("mailto:") === 0 ? "_self" : "_blank", "noopener");
      else window.location.href = it.h;
    };
    var open = function () {
      if (dialog.open) return;
      input.value = "";
      active = 0;
      render();
      dialog.showModal();
      input.focus();
    };

    input.addEventListener("input", function () { active = 0; render(); });
    input.addEventListener("keydown", function (e) {
      if (!dialog.open) return;
      if (e.key === "ArrowDown") { e.preventDefault(); if (shown.length) { active = (active + 1) % shown.length; mark(); } }
      else if (e.key === "ArrowUp") { e.preventDefault(); if (shown.length) { active = (active - 1 + shown.length) % shown.length; mark(); } }
      else if (e.key === "Enter") { e.preventDefault(); if (shown[active]) go(shown[active]); }
    });
    dialog.addEventListener("close", function () { if (!dialog.open && document.activeElement === input) input.blur(); });
    dialog.addEventListener("click", function (e) { if (e.target === dialog) dialog.close(); });
    $$("[data-palette-open]").forEach(function (b) { b.addEventListener("click", open); });

    document.addEventListener("keydown", function (e) {
      var el = document.activeElement;
      var typing = el && !dialog.contains(el) && (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) || el.isContentEditable);
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); dialog.open ? dialog.close() : open(); }
      else if (e.key === "/" && !typing && !dialog.open) { e.preventDefault(); open(); }
    });
  }

  /* ---- Copy link on notes ------------------------------------------------------------------ */
  $$("[data-copy]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var status = btn.parentNode.querySelector(".copy-status");
      var done = function (msg) { if (status) { status.textContent = msg; setTimeout(function () { status.textContent = ""; }, 2400); } };
      if (navigator.clipboard) navigator.clipboard.writeText(btn.getAttribute("data-copy")).then(function () { done("Copied"); }, function () { done("Copy failed"); });
      else done("Copy failed");
    });
  });
})();
