(function() {
  "use strict";
  var T = window.HP_TWIN, cv = document.getElementById("twinLens"), hud = document.getElementById("twinHud");
  if (!T || !cv || !hud) return;
  var root = document.documentElement, TAU = Math.PI * 2;
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var css = function(n) {
    return getComputedStyle(root).getPropertyValue(n).trim();
  };
  var clamp = function(v, a, b) {
    return Math.max(a, Math.min(b, v));
  };
  var ease = function(t) {
    return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  };
  var seg = function(t, a, b) {
    return clamp((t - a) / (b - a), 0, 1);
  };
  var esc = function(s) {
    return String(s).replace(/[&<>"]/g, (function(c) {
      return {
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;"
      }[c];
    }));
  };
  var W = T.W, H = T.H, CELL = T.cell, WM = W * CELL, HM = H * CELL, N = W * H;
  var hgt = new Float32Array(N), gnd = new Float32Array(N), bid = new Int32Array(N), rgb = new Uint8Array(N * 3);
  var nB = T.blobs.length, bArea = T.blobs.map((function(b) {
    return b[0];
  })), bMed = T.blobs.map((function(b) {
    return b[1];
  }));
  var topC = new Array(N), sideC = new Array(N);
  var col = {};
  function pixels(src) {
    return new Promise((function(res, rej) {
      var im = new Image;
      im.onload = function() {
        var c = document.createElement("canvas");
        c.width = W;
        c.height = H;
        var g = c.getContext("2d");
        g.drawImage(im, 0, 0);
        try {
          res(g.getImageData(0, 0, W, H).data);
        } catch (e) {
          rej(e);
        }
      };
      im.onerror = rej;
      im.src = src;
    }));
  }
  function hex(h) {
    h = h.replace("#", "");
    if (h.length === 3) h = h.replace(/./g, "$&$&");
    return [ 0, 2, 4 ].map((function(i) {
      return parseInt(h.substr(i, 2), 16);
    }));
  }
  function readPalette() {
    var dark = root.getAttribute("data-theme") === "dark";
    col = {
      dark: dark,
      rabbit: css("--rabbit") || "#ff6ad5",
      tank: css("--tank") || "#5ee7ff",
      gold: css("--gold") || "#d4ff3a",
      ink: dark ? "#0b0c18" : "#ffffff",
      mono: css("--mono") || "monospace",
      wide: css("--wide") || "sans-serif"
    };
    col.rab = hex(col.rabbit);
    col.tk = hex(col.tank);
    for (var k = 0; k < N; k++) {
      var r = rgb[3 * k], g = rgb[3 * k + 1], b = rgb[3 * k + 2];
      if (bid[k]) topC[k] = "rgb(" + Math.min(255, r * 1.12 + 6 | 0) + "," + Math.min(255, g * 1.12 + 6 | 0) + "," + Math.min(255, b * 1.12 + 6 | 0) + ")"; else topC[k] = "rgb(" + (r * .5 + 34 | 0) + "," + (g * .5 + 62 | 0) + "," + (b * .5 + 30 | 0) + ")";
      if (bid[k]) sideC[k] = "rgb(" + (r * .42 + col.rab[0] * .22 | 0) + "," + (g * .42 + col.rab[1] * .22 | 0) + "," + (b * .42 + col.rab[2] * .22 | 0) + ")"; else sideC[k] = "rgb(" + (r * .3 + 14 | 0) + "," + (g * .34 + 30 | 0) + "," + (b * .3 + 14 | 0) + ")";
    }
  }
  var photo = new Image, ready = false, S = null;
  var lens = {
    x: 0,
    y: 0
  }, R = 0, user = false, running = false, visible = true, down = null, born = 0;
  var lock = null, lastKey = "", back = null;
  var sizeEl = document.getElementById("twinSize"), askBtn = document.getElementById("twinAsk");
  var qEl = document.getElementById("twinQ"), progEl = document.getElementById("twinProg"), ansEl = document.getElementById("twinA");
  var chips = [], HINT = "Pick a question to hold the view in the lens and run its program.";
  function fit() {
    var r = cv.getBoundingClientRect(), dpr = Math.min(2, window.devicePixelRatio || 1);
    cv.width = Math.round(r.width * dpr);
    cv.height = Math.round(r.height * dpr);
    var g = cv.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    var sc = Math.max(r.width / WM, r.height / HM);
    S = {
      g: g,
      w: r.width,
      h: r.height,
      sc: sc,
      ox: (r.width - WM * sc) / 2,
      oy: (r.height - HM * sc) / 2
    };
    R = clamp(R || r.width * .09, 56, Math.min(190, r.height * .42));
  }
  var toPx = function(mx, my) {
    return [ S.ox + mx * S.sc, S.oy + my * S.sc ];
  };
  var path = function(t) {
    return [ S.w * .5 + Math.sin(t * 17e-5) * S.w * .36 + Math.sin(t * 49e-5) * S.w * .06, S.h * .5 + Math.sin(t * 31e-5 + 1.1) * S.h * .26 ];
  };
  function place(t) {
    if (reduce) {
      var p = toPx(650, 150);
      lens.x = p[0];
      lens.y = p[1];
      return;
    }
    var q = path(t);
    if (back) {
      var k = ease(seg(t - back.t, 0, back.d));
      q = [ back.x + (q[0] - back.x) * k, back.y + (q[1] - back.y) * k ];
      if (k >= 1) back = null;
    }
    lens.x = q[0];
    lens.y = q[1];
  }
  var QS = [ {
    key: "max",
    chip: "Tallest building",
    q: "What is the height of the tallest building in the region?",
    prog: 'value(object_max(OBJECT_HEIGHT, BUILDING, o), step=1, unit="m")',
    layer: "h"
  }, {
    key: "mean",
    chip: "Mean height",
    q: "What is the mean height of the buildings in the region?",
    prog: 'value(masked_mean(OBJECT_HEIGHT, BUILDING, o), step=1, unit="m")',
    layer: "h"
  }, {
    key: "count",
    chip: "How many",
    q: "How many buildings are in the region?",
    prog: 'value(count(BUILDING, o), step=1, unit="")',
    layer: "b"
  }, {
    key: "ground",
    chip: "Ground elevation",
    q: "What is the mean ground elevation of the region?",
    prog: 'value(mean(GROUND, o), step=10, unit="m")',
    layer: "g"
  } ];
  function cellsIn(test, i0, i1, j0, j1) {
    var inside = new Int32Array(nB + 1), list = [];
    for (var j = j0; j <= j1; j++) for (var i = i0; i <= i1; i++) {
      if (!test(i, j)) continue;
      var k = j * W + i;
      list.push(k);
      inside[bid[k]]++;
    }
    return {
      inside: inside,
      list: list
    };
  }
  function objects(inside, minArea) {
    var ids = [];
    for (var b = 1; b <= nB; b++) if (bArea[b - 1] >= minArea && inside[b] * CELL * CELL >= .5 * bArea[b - 1]) ids.push(b);
    return ids;
  }
  function execute(q, reg) {
    var c = reg.list, ids, v = 0, k, n = 0, s = 0, best = 0;
    if (q.key === "max") {
      ids = objects(reg.inside, 50);
      ids.forEach((function(b) {
        if (bMed[b - 1] > v) {
          v = bMed[b - 1];
          best = b;
        }
      }));
      return {
        v: v,
        txt: Math.round(v) + " m",
        ids: ids,
        best: best
      };
    }
    if (q.key === "mean") {
      for (k = 0; k < c.length; k++) if (bid[c[k]]) {
        s += hgt[c[k]];
        n++;
      }
      v = n ? s / n : 0;
      return {
        v: v,
        txt: Math.round(v) + " m",
        n: n
      };
    }
    if (q.key === "count") {
      ids = objects(reg.inside, 20);
      return {
        v: ids.length,
        txt: String(ids.length),
        ids: ids
      };
    }
    for (k = 0; k < c.length; k++) s += gnd[c[k]];
    v = c.length ? s / c.length : 0;
    return {
      v: v,
      txt: Math.round(v / 10) * 10 + " m"
    };
  }
  function pill(g, x, y, text, bg, fg, size) {
    g.font = "700 " + size + "px " + col.mono;
    var w = g.measureText(text).width + size * 1.2, h = size * 1.75;
    x = clamp(x, w / 2 + 4, S.w - w / 2 - 4);
    y = clamp(y, h / 2 + 4, S.h - h / 2 - 4);
    var k = h * .28;
    g.fillStyle = bg;
    g.beginPath();
    g.moveTo(x - w / 2 + k, y - h / 2);
    g.lineTo(x + w / 2 + k, y - h / 2);
    g.lineTo(x + w / 2 - k, y + h / 2);
    g.lineTo(x - w / 2 - k, y + h / 2);
    g.closePath();
    g.fill();
    g.fillStyle = fg;
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.fillText(text, x, y + .5);
    return [ x, y, w, h ];
  }
  function twin(g, shape, test, lift, tint) {
    var sc = S.sc, cs = CELL * sc, kz = sc;
    g.save();
    g.beginPath();
    if (shape.r) g.arc(shape.x, shape.y, shape.r, 0, TAU); else if (shape.rr && g.roundRect) g.roundRect(shape.x0, shape.y0, shape.x1 - shape.x0, shape.y1 - shape.y0, shape.rr); else g.rect(shape.x0, shape.y0, shape.x1 - shape.x0, shape.y1 - shape.y0);
    g.clip();
    g.drawImage(photo, S.ox, S.oy, WM * sc, HM * sc);
    g.fillStyle = "rgba(8,8,10,.58)";
    g.fillRect(0, 0, S.w, S.h);
    if (tint) {
      g.fillStyle = tint;
      g.fillRect(0, 0, S.w, S.h);
    }
    var b = shape.box, i0 = clamp(Math.floor(b[0] / CELL), 0, W - 1), i1 = clamp(Math.ceil(b[2] / CELL), 0, W - 1);
    var j0 = clamp(Math.floor(b[1] / CELL), 0, H - 1), j1 = clamp(Math.ceil(b[3] / CELL), 0, H - 1);
    g.strokeStyle = "rgba(" + col.tk.join(",") + ",.28)";
    g.lineWidth = 1;
    g.beginPath();
    for (var gx = Math.ceil(b[0] / 10) * 10; gx <= b[2]; gx += 10) {
      var px = S.ox + gx * sc;
      g.moveTo(px, S.oy + b[1] * sc);
      g.lineTo(px, S.oy + b[3] * sc);
    }
    for (var gy = Math.ceil(b[1] / 10) * 10; gy <= b[3]; gy += 10) {
      var py = S.oy + gy * sc;
      g.moveTo(S.ox + b[0] * sc, py);
      g.lineTo(S.ox + b[2] * sc, py);
    }
    g.stroke();
    var tops = {};
    for (var j = j0; j <= j1; j++) {
      var y = S.oy + j * cs;
      for (var i = i0; i <= i1; i++) {
        if (!test(i, j)) continue;
        var k = j * W + i, h = hgt[k] * lift(k);
        if (h < 1.5) continue;
        var x = S.ox + i * cs, top = y - h * kz;
        g.fillStyle = sideC[k];
        g.fillRect(x, top + cs * .5, cs + .5, h * kz + cs * .5);
        g.fillStyle = topC[k];
        g.fillRect(x, top, cs + .5, cs + .5);
        if (bid[k]) {
          if (j === 0 || hgt[k - W] * lift(k - W) < h - 2) {
            g.fillStyle = col.rabbit;
            g.fillRect(x, top, cs + .5, 1.2);
          }
          var t = tops[bid[k]];
          if (!t || top < t[1]) tops[bid[k]] = [ x + cs / 2, top ];
        }
      }
    }
    g.restore();
    return tops;
  }
  var cache = null, cacheTops = {};
  function buildCache() {
    if (!S || !ready) return;
    var c = cache || document.createElement("canvas"), dpr = cv.width / S.w;
    c.width = cv.width;
    c.height = cv.height;
    var g = c.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    cacheTops = twin(g, {
      x0: S.ox,
      y0: S.oy,
      x1: S.ox + WM * S.sc,
      y1: S.oy + HM * S.sc,
      box: [ 0, 0, WM, HM ]
    }, (function() {
      return true;
    }), (function() {
      return 1;
    }));
    cache = c;
  }
  function draw(now) {
    if (!S || !ready) return;
    var g = S.g;
    g.clearRect(0, 0, S.w, S.h);
    g.drawImage(photo, S.ox, S.oy, WM * S.sc, HM * S.sc);
    if (lock) return drawLock(g, now);
    var cx = (lens.x - S.ox) / S.sc, cy = (lens.y - S.oy) / S.sc, rm = R / S.sc;
    var test = function(i, j) {
      var dx = (i + .5) * CELL - cx, dy = (j + .5) * CELL - cy;
      return dx * dx + dy * dy <= rm * rm;
    };
    var grow = reduce ? 1 : ease(seg(now - born, 0, 900));
    var tops;
    if (grow >= 1 && cache) {
      g.save();
      g.beginPath();
      g.arc(lens.x, lens.y, R, 0, TAU);
      g.clip();
      g.drawImage(cache, 0, 0, S.w, S.h);
      g.restore();
      tops = cacheTops;
    } else tops = twin(g, {
      x: lens.x,
      y: lens.y,
      r: R,
      box: [ cx - rm, cy - rm, cx + rm, cy + rm ]
    }, test, (function() {
      return grow;
    }));
    var reg = cellsIn(test, clamp(Math.floor((cx - rm) / CELL), 0, W - 1), clamp(Math.ceil((cx + rm) / CELL), 0, W - 1), clamp(Math.floor((cy - rm) / CELL), 0, H - 1), clamp(Math.ceil((cy + rm) / CELL), 0, H - 1));
    var ids = objects(reg.inside, 50), hi = 0, lo = 0, other = 0;
    ids = ids.filter((function(b) {
      return bMed[b - 1] >= 3;
    }));
    ids.forEach((function(b) {
      if (!hi || bMed[b - 1] > bMed[hi - 1]) hi = b;
      if (!lo || bMed[b - 1] < bMed[lo - 1]) lo = b;
    }));
    reg.list.forEach((function(k) {
      if (!bid[k] && hgt[k] > other) other = hgt[k];
    }));
    ring(g, now);
    if (grow > .8) {
      [ lo !== hi ? lo : 0, hi ].forEach((function(b, n) {
        if (!b || !tops[b]) return;
        var p = tops[b], y = p[1] - 22;
        if (Math.hypot(p[0] - lens.x, p[1] - lens.y) > R - 4) return;
        if (!n && hi && tops[hi] && Math.abs(p[0] - tops[hi][0]) < 60 && Math.abs(p[1] - tops[hi][1]) < 30) return;
        g.strokeStyle = col.rabbit;
        g.lineWidth = 1.2;
        g.beginPath();
        g.moveTo(p[0], p[1]);
        g.lineTo(p[0], y + 8);
        g.stroke();
        pill(g, p[0], y, Math.round(bMed[b - 1]) + " m", n ? col.rabbit : "rgba(12,12,14,.9)", n ? col.ink : "#ffffff", n ? 13 : 11);
      }));
    }
    if (sizeEl) sizeEl.textContent = "lens " + Math.round(2 * rm) + " m";
    var key = hi + "|" + lo + "|" + Math.round(other / 2);
    if (key !== lastKey) {
      lastKey = key;
      var tall = hi ? Math.round(bMed[hi - 1]) : 0, low = lo ? Math.round(bMed[lo - 1]) : 0;
      qEl.innerHTML = !hi ? 'No building in the lens. Inside it each 2 m cell is lifted to its height above ground; the tallest tree or other object here reaches <b class="h">' + Math.round(other) + " m</b>." : hi !== lo && tall - low >= 6 ? 'Inside the lens each 2 m cell rises to its height above ground. The tallest building here stands <b class="h">' + tall + ' m</b> and the lowest <b class="h">' + low + " m</b>; from above, both are flat roofs." : 'Inside the lens each 2 m cell rises to its height above ground. The building here stands <b class="h">' + tall + " m</b>, which the roof alone does not show.";
    }
  }
  function ring(g, now) {
    g.save();
    g.lineWidth = 7;
    g.strokeStyle = "rgba(12,12,14,.75)";
    g.beginPath();
    g.arc(lens.x, lens.y, R + 1, 0, TAU);
    g.stroke();
    g.lineWidth = 3;
    g.strokeStyle = "#f4f1ea";
    g.beginPath();
    g.arc(lens.x, lens.y, R, 0, TAU);
    g.stroke();
    var a0 = reduce ? 0 : now * 4e-4;
    g.lineWidth = 4;
    g.strokeStyle = col.gold;
    g.beginPath();
    g.arc(lens.x, lens.y, R + 7, a0, a0 + .9);
    g.stroke();
    g.fillStyle = col.gold;
    for (var q = 0; q < 4; q++) {
      var an = q * Math.PI / 2, ux = Math.cos(an), uy = Math.sin(an), px = -uy, py = ux;
      var o = R + 5, i = R - 16;
      g.beginPath();
      g.moveTo(lens.x + ux * o + px * 5, lens.y + uy * o + py * 5);
      g.lineTo(lens.x + ux * o - px * 1, lens.y + uy * o - py * 1);
      g.lineTo(lens.x + ux * i - px * 3, lens.y + uy * i - py * 3);
      g.lineTo(lens.x + ux * i + px * 3, lens.y + uy * i + py * 3);
      g.closePath();
      g.fill();
    }
    g.restore();
  }
  function hold(n) {
    var cx = (lens.x - S.ox) / S.sc, cy = (lens.y - S.oy) / S.sc, rm = R / S.sc;
    var b = [ clamp(cx - rm, 0, WM), clamp(cy - rm, 0, HM), clamp(cx + rm, 0, WM), clamp(cy + rm, 0, HM) ];
    var i0 = Math.ceil(b[0] / CELL - .5), i1 = Math.floor(b[2] / CELL - .5), j0 = Math.ceil(b[1] / CELL - .5), j1 = Math.floor(b[3] / CELL - .5);
    i0 = clamp(i0, 0, W - 1);
    i1 = clamp(i1, 0, W - 1);
    j0 = clamp(j0, 0, H - 1);
    j1 = clamp(j1, 0, H - 1);
    var test = function(i, j) {
      return i >= i0 && i <= i1 && j >= j0 && j <= j1;
    };
    lock = {
      x: lens.x,
      y: lens.y,
      r: R,
      box: b,
      test: test,
      reg: cellsIn(test, i0, i1, j0, j1),
      t: performance.now(),
      q: null
    };
    user = true;
    if (askBtn) askBtn.hidden = false;
    ask(n || 0);
  }
  function release() {
    lock = null;
    lastKey = "";
    if (askBtn) askBtn.hidden = true;
    chips.forEach((function(c) {
      c.setAttribute("aria-pressed", "false");
    }));
    progEl.textContent = "";
    progEl.removeAttribute("data-n");
    ansEl.innerHTML = HINT;
    ansEl.removeAttribute("data-on");
    kick();
    draw(performance.now());
  }
  function ask(n) {
    var q = QS[n];
    lock.q = q;
    lock.n = n;
    lock.qt = performance.now();
    lock.res = execute(q, lock.reg);
    var pct = lock.box.map((function(v, i) {
      return Math.round(100 * v / (i % 2 ? HM : WM));
    }));
    chips.forEach((function(c, i) {
      c.setAttribute("aria-pressed", String(i === n));
    }));
    qEl.textContent = q.q.replace("the region", "the region [" + pct.join("%, ") + "%]");
    progEl.textContent = "";
    progEl.removeAttribute("data-n");
    ansEl.textContent = "";
    ansEl.removeAttribute("data-on");
    kick();
    draw(performance.now());
  }
  function drawLock(g, now) {
    var L = lock, q = L.q, t = reduce ? 9 : (now - L.qt) / 1e3, m = reduce ? 1 : ease(seg(now - L.t, 0, 350));
    var x0 = S.ox + L.box[0] * S.sc, y0 = S.oy + L.box[1] * S.sc, x1 = S.ox + L.box[2] * S.sc, y1 = S.oy + L.box[3] * S.sc;
    var prog = progEl, ans = ansEl;
    var typed = Math.round(q.prog.length * seg(t, 0, .7));
    if (prog && prog.getAttribute("data-n") !== String(typed)) {
      prog.setAttribute("data-n", typed);
      prog.textContent = q.prog.slice(0, typed);
    }
    var pRead = ease(seg(t, .6, 1.4)), done = t >= 1.5, res = L.res, keep = {};
    if (res.ids) res.ids.forEach((function(b) {
      keep[b] = 1;
    }));
    var lift = function(k) {
      if (q.layer === "g") return 1 - pRead;
      if (q.layer === "b") return bid[k] && keep[bid[k]] ? 1 : 1 - pRead;
      return bid[k] ? 1 : 1 - pRead;
    };
    var tint = q.layer === "g" ? "rgba(" + col.tk.join(",") + "," + (.28 * pRead).toFixed(3) + ")" : null;
    var mx = function(a, b) {
      return a + (b - a) * m;
    };
    var shape = {
      x0: mx(L.x - L.r, x0),
      y0: mx(L.y - L.r, y0),
      x1: mx(L.x + L.r, x1),
      y1: mx(L.y + L.r, y1),
      rr: L.r * (1 - m) + .01,
      box: L.box
    };
    var tops = twin(g, shape, L.test, lift, tint);
    g.save();
    g.lineWidth = 3;
    g.strokeStyle = done ? col.gold : "#f4f1ea";
    g.setLineDash(done ? [] : [ 12, 6 ]);
    g.beginPath();
    if (g.roundRect) g.roundRect(shape.x0, shape.y0, shape.x1 - shape.x0, shape.y1 - shape.y0, shape.rr); else g.rect(shape.x0, shape.y0, shape.x1 - shape.x0, shape.y1 - shape.y0);
    g.stroke();
    g.restore();
    if (q.key === "count" && pRead > .3) {
      res.ids.forEach((function(b, n) {
        if (!tops[b] || seg(t, .8 + n * .08, .9 + n * .08) <= 0) return;
        pill(g, tops[b][0], tops[b][1] - 12, String(n + 1), "rgba(12,12,14,.9)", "#ffffff", 11);
      }));
    }
    if (q.key === "max" && res.best && tops[res.best] && pRead > .9) {
      var p = tops[res.best];
      g.strokeStyle = col.gold;
      g.lineWidth = 1.4;
      g.beginPath();
      g.moveTo(p[0], p[1]);
      g.lineTo(p[0], p[1] - 16);
      g.stroke();
    }
    if (done) {
      var at = q.key === "max" && res.best && tops[res.best] ? [ tops[res.best][0], tops[res.best][1] - 26 ] : [ (x0 + x1) / 2, y0 - 18 ];
      pill(g, at[0], at[1], res.txt, col.gold, col.dark ? "#0b0c18" : "#ffffff", 14);
      if (ans && !ans.getAttribute("data-on")) {
        ans.setAttribute("data-on", 1);
        ans.innerHTML = "<b>" + esc(res.txt) + "</b>, computed by the executor from the " + (q.layer === "g" ? "ground layer" : q.layer === "b" ? "building layer" : "height and building layers") + ". The writer that chose this program saw the question, never the photograph.";
      }
    } else pill(g, (x0 + x1) / 2, y0 - 18, "running", "rgba(12,12,14,.9)", "#ffffff", 12);
    if (sizeEl) sizeEl.textContent = "region " + Math.round(L.box[2] - L.box[0]) + " × " + Math.round(L.box[3] - L.box[1]) + " m";
  }
  function busy(now) {
    if (lock) return !reduce && (now - lock.qt < 1700 || now - lock.t < 400);
    return !user || now - born < 1e3;
  }
  function frame(now) {
    if (!running) return;
    if (!ready) {
      running = false;
      return;
    }
    if (!user && !lock) place(now);
    draw(now);
    if (visible && busy(now)) requestAnimationFrame(frame); else running = false;
  }
  function kick() {
    if (!running && visible) {
      running = true;
      requestAnimationFrame(frame);
    }
  }
  function moveTo(e) {
    lens.x = e.offsetX;
    lens.y = e.offsetY;
    user = true;
    back = null;
    kick();
  }
  function resize(f) {
    if (lock) return;
    R = clamp(R * f, 46, Math.min(200, S.h * .46));
    lastKey = "";
    kick();
  }
  var toggle = function() {
    if (lock) release(); else hold();
  };
  cv.addEventListener("pointermove", (function(e) {
    if (!lock && e.pointerType === "mouse") moveTo(e);
  }));
  cv.addEventListener("pointerdown", (function(e) {
    down = [ e.clientX, e.clientY ];
    if (!lock && e.pointerType !== "mouse") moveTo(e);
  }));
  cv.addEventListener("pointerup", (function(e) {
    if (down && e.pointerType === "mouse" && Math.hypot(e.clientX - down[0], e.clientY - down[1]) < 6) toggle();
    down = null;
  }));
  cv.parentNode.addEventListener("pointerleave", (function(e) {
    if (e.pointerType !== "mouse" || lock || !user || reduce || !ready) return;
    var t = performance.now(), p = path(t);
    back = {
      t: t,
      x: lens.x,
      y: lens.y,
      d: clamp(Math.hypot(p[0] - lens.x, p[1] - lens.y) / .4, 500, 2e3)
    };
    user = false;
    kick();
  }));
  cv.addEventListener("wheel", (function(e) {
    if (document.activeElement !== cv && !e.ctrlKey) return;
    e.preventDefault();
    resize(e.deltaY < 0 ? 1.1 : 1 / 1.1);
  }), {
    passive: false
  });
  cv.addEventListener("keydown", (function(e) {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      toggle();
      return;
    }
    if (e.key === "Escape" && lock) {
      release();
      return;
    }
    if (lock && /^[1-4]$/.test(e.key)) {
      ask(+e.key - 1);
      return;
    }
    if (e.key === "+" || e.key === "=") {
      resize(1.2);
      return;
    }
    if (e.key === "-" || e.key === "_") {
      resize(1 / 1.2);
      return;
    }
    var d = {
      ArrowLeft: [ -20, 0 ],
      ArrowRight: [ 20, 0 ],
      ArrowUp: [ 0, -20 ],
      ArrowDown: [ 0, 20 ]
    }[e.key];
    if (!d || lock) return;
    e.preventDefault();
    user = true;
    lens.x = clamp(lens.x + d[0], 0, S.w);
    lens.y = clamp(lens.y + d[1], 0, S.h);
    kick();
  }));
  var bigger = document.getElementById("twinLarger"), smaller = document.getElementById("twinSmaller");
  if (bigger) bigger.addEventListener("click", (function() {
    resize(1.2);
  }));
  if (smaller) smaller.addEventListener("click", (function() {
    resize(1 / 1.2);
  }));
  if (askBtn) askBtn.addEventListener("click", (function() {
    if (lock) release();
  }));
  var box = hud.querySelector(".twin-qs");
  chips = QS.map((function(x, i) {
    var bt = document.createElement("button");
    bt.type = "button";
    bt.textContent = x.chip;
    bt.setAttribute("aria-pressed", "false");
    bt.addEventListener("click", (function() {
      if (!ready) return;
      if (lock) ask(i); else hold(i);
    }));
    box.appendChild(bt);
    return bt;
  }));
  ansEl.textContent = HINT;
  new MutationObserver((function() {
    if (ready) {
      readPalette();
      buildCache();
      lastKey = "";
      draw(performance.now());
    }
  })).observe(root, {
    attributes: true,
    attributeFilter: [ "data-theme" ]
  });
  if ("IntersectionObserver" in window) {
    new IntersectionObserver((function(es) {
      es.forEach((function(e) {
        visible = e.isIntersecting;
        if (visible) kick();
      }));
    })).observe(cv);
  }
  var tmr = 0;
  window.addEventListener("resize", (function() {
    clearTimeout(tmr);
    tmr = setTimeout((function() {
      if (lock) release();
      fit();
      buildCache();
      if (!user) place(performance.now());
      lastKey = "";
      draw(performance.now());
    }), 120);
  }));
  Promise.all([ pixels(T.grid), pixels(T.blob), pixels(T.col), new Promise((function(res) {
    photo.onload = res;
    photo.onerror = res;
    photo.src = cv.getAttribute("data-photo");
  })) ]).then((function(a) {
    var gr = a[0], bl = a[1], co = a[2];
    for (var k = 0; k < N; k++) {
      hgt[k] = gr[4 * k] * .25;
      gnd[k] = T.ground0 + gr[4 * k + 1] * .1;
      bid[k] = bl[4 * k] * 256 + bl[4 * k + 1];
      rgb[3 * k] = co[4 * k];
      rgb[3 * k + 1] = co[4 * k + 1];
      rgb[3 * k + 2] = co[4 * k + 2];
    }
    readPalette();
    fit();
    ready = true;
    buildCache();
    born = performance.now();
    place(born);
    kick();
    draw(born);
  })).catch((function(e) {
    console.error("twin lens:", e);
  }));
})();
