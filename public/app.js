/* sohaibali.me: live city clock, generative phase-interference ribbon, exhibits carousel, copy link.
   No dependencies. Everything degrades to static HTML/SVG without JavaScript. */
(function () {
  "use strict";

  var reduceQuery = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
  function prefersReduced() { return !!(reduceQuery && reduceQuery.matches); }
  function onReduceChange(fn) {
    if (!reduceQuery) return;
    if (reduceQuery.addEventListener) reduceQuery.addEventListener("change", fn);
    else if (reduceQuery.addListener) reduceQuery.addListener(fn);
  }

  /* ---- Clock: city time with a clock face whose hands show it ------------------------------ */
  function initClock() {
    var root = document.querySelector("[data-clock]");
    if (!root) return;
    var out = root.querySelector("[data-clock-time]");
    var hourHand = root.querySelector('[data-hand="h"]');
    var minuteHand = root.querySelector('[data-hand="m"]');
    var tz = root.getAttribute("data-tz") || "Asia/Karachi";
    var fmt;
    try {
      fmt = new Intl.DateTimeFormat("en-GB", { timeZone: tz, hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
    } catch (e) {
      return;
    }
    function tick() {
      var parts = fmt.formatToParts(new Date());
      var h = 0, m = 0;
      for (var i = 0; i < parts.length; i++) {
        if (parts[i].type === "hour") h = parseInt(parts[i].value, 10) % 24;
        if (parts[i].type === "minute") m = parseInt(parts[i].value, 10);
      }
      var text = (h < 10 ? "0" : "") + h + ":" + (m < 10 ? "0" : "") + m;
      out.textContent = text;
      out.setAttribute("datetime", text);
      if (hourHand) hourHand.style.transform = "rotate(" + ((h % 12) * 30 + m * 0.5) + "deg)";
      if (minuteHand) minuteHand.style.transform = "rotate(" + m * 6 + "deg)";
    }
    tick();
    setTimeout(function () { tick(); setInterval(tick, 60000); }, (60 - new Date().getSeconds()) * 1000 + 50);
  }

  /* ---- Wave: keep waveY in lockstep with wave_y() in scripts/visuals.py -------------------- */
  var TAU = Math.PI * 2;
  var SPECTRUM = [[0, "#7297b9"], [0.26, "#a7cbe3"], [0.5, "#cecbd3"], [0.74, "#e4c8a9"], [1, "#bf9269"]];

  function waveY(i, n, x, t, mx, my, ma) {
    var u = 2 * i / (n - 1) - 1;
    var d = x - mx;
    var g = Math.exp(-d * d / 0.014) * ma;
    var phase = TAU * x;
    var center = 0.32 * Math.sin(2.7 * phase - 2.0 + 0.38 * Math.sin(0.31 * t))
      - 0.08 * Math.sin(phase + 0.16 * t) + g * my * 0.1;
    var fold = Math.cos(1.86 * phase + 0.75 + 0.48 * Math.sin(0.24 * t) + g * 0.45);
    var ripple = 0.105 * Math.sin(3.2 * phase + 3.8 * u - 0.34 * t);
    return center + 0.51 * u * fold + ripple;
  }

  function initWave() {
    var root = document.querySelector("[data-wave]");
    if (!root) return;
    var canvas = root.querySelector("canvas");
    var ctx = canvas && canvas.getContext && canvas.getContext("2d");
    if (!ctx) return;

    var W = 0, H = 0, dpr = 1, gradient = null;
    var running = false, visible = true, raf = 0, last = 0, clock = 0;
    var pointer = { x: 0.5, y: 0, a: 0, tx: 0.5, ty: 0, ta: 0 };

    function resize() {
      var rect = root.getBoundingClientRect();
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      W = Math.max(1, Math.round(rect.width));
      H = Math.max(1, Math.round(rect.height));
      canvas.width = Math.round(W * dpr);
      canvas.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      gradient = ctx.createLinearGradient(0, 0, W, 0);
      SPECTRUM.forEach(function (s) { gradient.addColorStop(s[0], s[1]); });
      if (!running) draw(clock);
    }

    function draw(t) {
      var lines = W < 520 ? 26 : 40;
      var samples = Math.min(260, Math.max(90, Math.round(W / 4)));
      var scale = H * 0.44;
      var mid = H / 2;
      ctx.clearRect(0, 0, W, H);
      ctx.strokeStyle = gradient;
      ctx.lineJoin = "round";
      for (var i = 0; i < lines; i++) {
        var edge = Math.abs(i / (lines - 1) - 0.5) * 2;
        ctx.globalAlpha = 0.35 + 0.42 * edge * edge;
        ctx.lineWidth = 0.78;
        ctx.beginPath();
        for (var s = 0; s <= samples; s++) {
          var x = s / samples;
          var y = mid + waveY(i, lines, x, t, pointer.x, pointer.y, pointer.a) * scale;
          if (s === 0) ctx.moveTo(0, y); else ctx.lineTo(x * W, y);
        }
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }

    function frame(now) {
      var dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      clock += dt;
      pointer.x += (pointer.tx - pointer.x) * 0.06;
      pointer.y += (pointer.ty - pointer.y) * 0.06;
      pointer.a += (pointer.ta - pointer.a) * 0.05;
      draw(clock);
      raf = requestAnimationFrame(frame);
    }

    function play() {
      if (running || !visible || document.hidden || prefersReduced()) return;
      running = true;
      last = performance.now();
      raf = requestAnimationFrame(frame);
    }
    function stop() {
      running = false;
      cancelAnimationFrame(raf);
    }

    function setMode() {
      if (prefersReduced()) {
        stop();
        root.classList.remove("is-live");
      } else {
        root.classList.add("is-live");
        resize();
        play();
      }
    }

    root.addEventListener("pointermove", function (e) {
      var rect = root.getBoundingClientRect();
      pointer.tx = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
      pointer.ty = Math.max(-1.2, Math.min(1.2, ((e.clientY - rect.top) / rect.height - 0.5) * 2));
      pointer.ta = 1;
    }, { passive: true });
    root.addEventListener("pointerleave", function () { pointer.ta = 0; });

    if ("ResizeObserver" in window) new ResizeObserver(function () { if (root.classList.contains("is-live")) resize(); }).observe(root);
    else window.addEventListener("resize", resize);

    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (entries) {
        visible = entries[0].isIntersecting;
        if (visible) play(); else stop();
      }).observe(root);
    }
    document.addEventListener("visibilitychange", function () { if (document.hidden) stop(); else play(); });
    onReduceChange(setMode);
    setMode();
  }

  /* ---- Exhibits carousel ------------------------------------------------------------------- */
  function initCarousel() {
    var root = document.querySelector("[data-carousel]");
    if (!root) return;
    var track = root.querySelector("[data-track]");
    var pauseBtn = root.querySelector("[data-pause]");
    var userPaused = prefersReduced();
    var hovering = false, timer = 0;
    var DELAY = 4200;

    function step() {
      var item = track.querySelector(".ex");
      if (!item) return track.clientWidth;
      var gap = parseFloat(getComputedStyle(track).columnGap) || 16;
      return item.getBoundingClientRect().width + gap;
    }
    function behavior() { return prefersReduced() ? "auto" : "smooth"; }
    function atEnd() { return track.scrollLeft + track.clientWidth >= track.scrollWidth - 4; }
    function next() {
      if (atEnd()) track.scrollTo({ left: 0, behavior: behavior() });
      else track.scrollBy({ left: step(), behavior: behavior() });
    }
    function prev() {
      if (track.scrollLeft <= 4) track.scrollTo({ left: track.scrollWidth, behavior: behavior() });
      else track.scrollBy({ left: -step(), behavior: behavior() });
    }

    function schedule() {
      clearTimeout(timer);
      if (userPaused || hovering || document.hidden) return;
      timer = setTimeout(function () { next(); schedule(); }, DELAY);
    }
    function render() {
      pauseBtn.setAttribute("aria-pressed", userPaused ? "true" : "false");
      pauseBtn.setAttribute("aria-label", userPaused ? "Play exhibits" : "Pause exhibits");
      track.setAttribute("aria-live", userPaused ? "polite" : "off");
    }

    root.querySelector("[data-next]").addEventListener("click", function () { next(); schedule(); });
    root.querySelector("[data-prev]").addEventListener("click", function () { prev(); schedule(); });
    pauseBtn.addEventListener("click", function () { userPaused = !userPaused; render(); schedule(); });
    track.addEventListener("keydown", function (e) {
      if (e.key === "ArrowRight") { e.preventDefault(); next(); schedule(); }
      if (e.key === "ArrowLeft") { e.preventDefault(); prev(); schedule(); }
    });
    track.addEventListener("pointerenter", function () { hovering = true; schedule(); });
    track.addEventListener("pointerleave", function () { hovering = false; schedule(); });
    root.addEventListener("focusin", function () { hovering = true; schedule(); });
    root.addEventListener("focusout", function (e) {
      if (!root.contains(e.relatedTarget)) { hovering = false; schedule(); }
    });
    document.addEventListener("visibilitychange", schedule);
    onReduceChange(function () { if (prefersReduced()) { userPaused = true; render(); schedule(); } });
    render();
    schedule();
  }

  /* ---- Copy link --------------------------------------------------------------------------- */
  function initCopy() {
    var btn = document.querySelector("[data-copy]");
    if (!btn) return;
    var status = document.querySelector(".copy-status");
    btn.addEventListener("click", function () {
      var url = btn.getAttribute("data-copy");
      function done(ok) {
        btn.textContent = ok ? "Link copied" : "Copy link";
        if (status) status.textContent = ok ? "" : "Copying failed. The link is " + url;
        if (ok) setTimeout(function () { btn.textContent = "Copy link"; }, 2200);
      }
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(url).then(function () { done(true); }, function () { done(false); });
      } else {
        var area = document.createElement("textarea");
        area.value = url;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        var ok = false;
        try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
        document.body.removeChild(area);
        done(ok);
      }
    });
  }

  function boot() {
    initClock();
    initWave();
    initCarousel();
    initCopy();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
