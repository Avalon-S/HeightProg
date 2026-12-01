(function() {
  "use strict";
  var D = window.HP;
  var $ = function(s, r) {
    return (r || document).querySelector(s);
  };
  var css = function(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  };
  var NS = "http://www.w3.org/2000/svg";
  var el = function(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  };
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var fmt = function(v, d) {
    d = d == null ? 1 : d;
    var p = Math.pow(10, d), s = v < 0 ? -1 : 1;
    return (s * Math.round(Math.abs(v) * p + 1e-7) / p).toFixed(d);
  };
  var get = function(path) {
    return path.split(".").reduce((function(o, k) {
      return o && o[k];
    }), D);
  };
  var redraws = [];
  $("#themeToggle").addEventListener("click", (function() {
    var root = document.documentElement;
    var dark = root.getAttribute("data-theme") === "dark" || !root.getAttribute("data-theme") && window.matchMedia("(prefers-color-scheme: dark)").matches;
    var next = dark ? "light" : "dark";
    root.setAttribute("data-theme", next);
    try {
      localStorage.setItem("heightprog-theme", next);
    } catch (e) {}
    redraws.forEach((function(f) {
      f();
    }));
  }));
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", (function() {
    redraws.forEach((function(f) {
      f();
    }));
  }));
  document.querySelectorAll("[data-text]").forEach((function(n) {
    var v = get(n.getAttribute("data-text")) != null ? get(n.getAttribute("data-text")) : get("headline." + n.getAttribute("data-text"));
    if (v != null) n.textContent = typeof v === "number" ? Math.abs(v) < 1 ? v.toFixed(2) : String(v) : v;
  }));
  (function() {
    var LOOK = [ "a", "b", "c", "d", "e" ], ROT = [ -4, 3, -2, 5, -3, 2, -5, 4 ], n = 0;
    document.querySelectorAll(".notice .cut").forEach((function(c) {
      var hot = c.classList.contains("hot");
      var nx = c.nextSibling, punct = nx && nx.nodeType === 3 && /^[,.;:]/.test(nx.nodeValue) ? nx.nodeValue.charAt(0) : "";
      if (punct) nx.nodeValue = nx.nodeValue.slice(1);
      var words = c.textContent.trim().split(/\s+/);
      c.innerHTML = words.map((function(w, j) {
        var k = n++, t = "<i class='" + (hot ? "h" : LOOK[k % LOOK.length]) + "' style='--r:" + ROT[k % ROT.length] + "deg'>" + w + "</i>";
        return j === words.length - 1 && punct ? "<span class='nw'>" + t + punct + "</span>" : t;
      })).join(" ");
    }));
  })();
  var tip = $("#tip");
  function showTip(html, ev) {
    tip.innerHTML = html;
    tip.classList.add("on");
    var x = Math.min(ev.clientX + 14, window.innerWidth - tip.offsetWidth - 10);
    var y = Math.min(ev.clientY + 14, window.innerHeight - tip.offsetHeight - 10);
    tip.style.left = x + "px";
    tip.style.top = y + "px";
  }
  function hideTip() {
    tip.classList.remove("on");
  }
  var sky = $("#skyCanvas"), wallH = $("#wallH"), wallD = $("#wallD"), canyon = false;
  function svf(h, d) {
    var b = Math.atan2(h, d);
    return canyon ? Math.cos(b) : (1 + Math.cos(b)) / 2;
  }
  function drawSky() {
    var dpr = window.devicePixelRatio || 1, w = sky.clientWidth, h = sky.clientHeight;
    sky.width = w * dpr;
    sky.height = h * dpr;
    var c = sky.getContext("2d");
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    c.clearRect(0, 0, w, h);
    var H = +wallH.value, Dd = +wallD.value, groundY = h - 46, ox = w / 2, scale = Math.min((w / 2 - 40) / 62, (groundY - 30) / 62);
    var beta = Math.atan2(H, Dd), R = Math.min(w / 2 - 30, groundY - 24);
    c.beginPath();
    c.arc(ox, groundY, R, Math.PI, 2 * Math.PI);
    c.closePath();
    c.fillStyle = css("--tank-soft");
    c.fill();
    c.fillStyle = css("--rabbit-soft");
    c.beginPath();
    c.moveTo(ox, groundY);
    c.arc(ox, groundY, R, -beta, 0);
    c.closePath();
    c.fill();
    if (canyon) {
      c.beginPath();
      c.moveTo(ox, groundY);
      c.arc(ox, groundY, R, Math.PI, Math.PI + beta);
      c.closePath();
      c.fill();
    }
    c.strokeStyle = css("--line");
    c.lineWidth = 1;
    c.setLineDash([ 3, 5 ]);
    c.beginPath();
    c.arc(ox, groundY, R, Math.PI, 2 * Math.PI);
    c.stroke();
    c.setLineDash([]);
    function wall(sign) {
      var x = ox + sign * Dd * scale, top = groundY - H * scale;
      c.fillStyle = css("--rabbit");
      c.globalAlpha = .9;
      c.fillRect(sign > 0 ? x : x - 18, top, 18, H * scale);
      c.globalAlpha = 1;
      c.strokeStyle = css("--rabbit");
      c.setLineDash([ 5, 5 ]);
      c.lineWidth = 1.4;
      c.beginPath();
      c.moveTo(ox, groundY - 1.6 * scale);
      c.lineTo(sign > 0 ? x : x, top);
      c.stroke();
      c.setLineDash([]);
      c.fillStyle = css("--ink-2");
      c.font = "500 12px " + css("--mono");
      c.fillText(H + " m", sign > 0 ? x + 24 : x - 66, top + 14);
    }
    if (H > 0) {
      wall(1);
      if (canyon) wall(-1);
    }
    c.strokeStyle = css("--tank");
    c.lineWidth = 3;
    c.beginPath();
    c.moveTo(10, groundY);
    c.lineTo(w - 10, groundY);
    c.stroke();
    c.fillStyle = css("--gold");
    c.beginPath();
    c.arc(ox, groundY - 1.6 * scale, 5, 0, 2 * Math.PI);
    c.fill();
    c.fillStyle = css("--ink-3");
    c.font = "500 12px " + css("--sans");
    c.fillText("you, eyes 1.6 m up", ox - 50, groundY + 22);
    c.fillText("β = " + (beta * 180 / Math.PI).toFixed(0) + "°", ox - 64, groundY - 14);
    var v = svf(H, Dd);
    $("#svfOut").textContent = v.toFixed(2);
    $("#wallHOut").textContent = H + " m";
    $("#wallDOut").textContent = Dd + " m";
  }
  [ wallH, wallD ].forEach((function(s) {
    s.addEventListener("input", drawSky);
  }));
  $("#oneWall").addEventListener("click", (function() {
    canyon = false;
    this.setAttribute("aria-pressed", "true");
    $("#twoWalls").setAttribute("aria-pressed", "false");
    drawSky();
  }));
  $("#twoWalls").addEventListener("click", (function() {
    canyon = true;
    this.setAttribute("aria-pressed", "true");
    $("#oneWall").setAttribute("aria-pressed", "false");
    drawSky();
  }));
  window.addEventListener("resize", drawSky);
  redraws.push(drawSky);
  drawSky();
  function countUp(n) {
    var to = +n.getAttribute("data-count"), dec = +n.getAttribute("data-dec"), t0 = null;
    if (reduced) {
      n.textContent = to.toLocaleString("en-US", {
        minimumFractionDigits: dec,
        maximumFractionDigits: dec
      });
      return;
    }
    function step(t) {
      if (!t0) t0 = t;
      var p = Math.min(1, (t - t0) / 1400), e = 1 - Math.pow(1 - p, 3);
      n.textContent = (to * e).toLocaleString("en-US", {
        minimumFractionDigits: dec,
        maximumFractionDigits: dec
      });
      if (p < 1) requestAnimationFrame(step); else {
        var st = n.closest(".stat");
        if (st) {
          st.classList.add("flash");
        }
      }
    }
    requestAnimationFrame(step);
  }
  var io = new IntersectionObserver((function(es) {
    es.forEach((function(e) {
      if (!e.isIntersecting) return;
      e.target.classList.add("in");
      if (e.target.id === "stats") e.target.querySelectorAll("[data-count]").forEach(countUp);
      if (e.target.classList.contains("stat")) e.target.classList.add("in");
      io.unobserve(e.target);
    }));
  }), {
    threshold: 0,
    rootMargin: "0px 0px -12% 0px"
  });
  document.querySelectorAll(".reveal, #stats, .stat, #lawPlot, #hazard").forEach((function(n) {
    io.observe(n);
  }));
  var links = [].slice.call(document.querySelectorAll(".nav li a")), mark = $(".brand-mark"), curSec = null;
  var CHAP = {
    finding: [ "01", "Results" ],
    method: [ "02", "Method" ],
    analysis: [ "03", "Analysis" ],
    street: [ "04", "Street level" ],
    bench: [ "05", "Benchmark" ],
    overview: [ "06", "Overview" ],
    limits: [ "07", "Limits" ],
    bibtex: [ ">>", "BibTeX" ]
  };
  var secIO = new IntersectionObserver((function(es) {
    es.forEach((function(e) {
      if (!e.isIntersecting || e.target.id === curSec) return;
      curSec = e.target.id;
      links.forEach((function(a) {
        a.classList.toggle("on", a.getAttribute("href") === "#" + curSec);
      }));
      var ch = CHAP[curSec], hud = $("#navHud");
      if (hud) {
        hud.classList.toggle("has", !!ch);
        if (ch) {
          $("#hudNo").textContent = ch[0];
          $("#hudName").textContent = ch[1];
          hud.classList.remove("flip");
          void hud.offsetWidth;
          hud.classList.add("flip");
        }
      }
      mark.classList.remove("turn");
      void mark.getBoundingClientRect();
      mark.classList.add("turn");
    }));
  }), {
    rootMargin: "-45% 0px -50% 0px"
  });
  document.querySelectorAll("header#top, section[id]").forEach((function(s) {
    secIO.observe(s);
  }));
  var narrowNow = function() {
    return document.documentElement.clientWidth < 620;
  };
  var hostW = function(host) {
    return Math.max(300, host.clientWidth || document.documentElement.clientWidth - 70);
  };
  function barChart(host, rows, opts) {
    host.innerHTML = "";
    var nw = narrowNow(), W = nw ? hostW(host) : 760, rowH = nw ? 44 : 34, gap = nw ? 6 : 10;
    var left = nw ? 0 : 250, right = nw ? 56 : 70, top = 10;
    var groups = [], cur = null;
    rows.forEach((function(r) {
      if (r.group !== cur) {
        groups.push(r.group);
        cur = r.group;
      }
    }));
    var H = top + rows.length * (rowH + gap) + groups.length * 26 + 30;
    var svg = el("svg", {
      viewBox: "0 0 " + W + " " + H,
      role: "img",
      "aria-label": opts.aria
    });
    var x = function(v) {
      return left + (W - left - right) * v / 100;
    };
    [ 0, 25, 50, 75, 100 ].forEach((function(t) {
      el("line", {
        x1: x(t),
        x2: x(t),
        y1: top,
        y2: H - 24,
        stroke: "var(--line-2)"
      }, svg);
      var tx = el("text", {
        x: x(t),
        y: H - 6,
        "text-anchor": "middle"
      }, svg);
      tx.textContent = t + "%";
    }));
    var y = top, last = null, bars = [], vals = [];
    rows.forEach((function(r) {
      if (r.group !== last) {
        var g = el("text", {
          x: 0,
          y: y + 16,
          class: "grp"
        }, svg);
        g.textContent = (opts.groups || {
          pred: "Predicted maps",
          ref: "Reference maps (LiDAR)"
        })[r.group];
        y += 26;
        last = r.group;
      }
      var by = nw ? y + 20 : y + 6, bh = nw ? 16 : rowH - 12, cy = by + bh / 2;
      var sel = el("polygon", {
        class: "rowsel",
        points: [ [ -6, y + rowH ], [ 6, y - 2 ], [ W + 6, y - 2 ], [ W - 6, y + rowH ] ].map(String).join(" ")
      }, svg);
      var lab = el("text", {
        x: 0,
        y: nw ? y + 13 : cy + 4,
        class: "lab"
      }, svg);
      lab.textContent = r.label;
      if (r.ours) lab.setAttribute("style", "fill:var(--ink);font-weight:600");
      var b = el("rect", {
        x: x(0),
        y: by,
        height: bh,
        width: 0,
        rx: 4,
        class: r.ours ? "bar-ours" : "bar-base"
      }, svg);
      bars.push([ b, x(r.acc) - x(0) ]);
      if (r.ci) {
        el("line", {
          x1: x(r.ci[0]),
          x2: x(r.ci[1]),
          y1: cy,
          y2: cy,
          class: "ci"
        }, svg);
        el("line", {
          x1: x(r.ci[0]),
          x2: x(r.ci[0]),
          y1: cy - 5,
          y2: cy + 5,
          class: "ci"
        }, svg);
        el("line", {
          x1: x(r.ci[1]),
          x2: x(r.ci[1]),
          y1: cy - 5,
          y2: cy + 5,
          class: "ci"
        }, svg);
      }
      var v = el("text", {
        x: x(Math.max(r.acc, r.ci ? r.ci[1] : 0)) + 8,
        y: cy + 4,
        class: "val"
      }, svg);
      v.textContent = fmt(r.acc);
      vals.push(v);
      var hit = el("rect", {
        x: 0,
        y: y,
        width: W,
        height: rowH,
        fill: "transparent"
      }, svg);
      hit.addEventListener("mouseenter", (function() {
        sel.classList.add("on");
      }));
      hit.addEventListener("mouseleave", (function() {
        sel.classList.remove("on");
      }));
      hit.addEventListener("mousemove", (function(ev) {
        showTip("<div>" + r.label + "</div><b>" + fmt(r.acc, 2) + "%</b>" + (r.ci ? " [" + r.ci[0] + ", " + r.ci[1] + "]" : "") + (r.note ? "<div style='color:var(--ink-3);margin-top:4px'>" + r.note + "</div>" : ""), ev);
      }));
      hit.addEventListener("mouseleave", hideTip);
      y += rowH + gap;
    }));
    host.appendChild(svg);
    charge(host, bars, vals);
  }
  var seen = new WeakSet;
  function charge(host, bars, vals) {
    var fire = function(now) {
      bars.forEach((function(b, i) {
        if (now || reduced) {
          b[0].setAttribute("width", b[1]);
          return;
        }
        b[0].style.transition = "width .75s cubic-bezier(.2,1.35,.45,1) " + (i * .035).toFixed(3) + "s";
        requestAnimationFrame((function() {
          b[0].setAttribute("width", b[1]);
        }));
      }));
      vals.forEach((function(v, i) {
        if (now || reduced) return;
        v.style.opacity = 0;
        v.style.transition = "opacity .3s " + (.35 + i * .035).toFixed(3) + "s";
        requestAnimationFrame((function() {
          v.style.opacity = 1;
        }));
      }));
    };
    if (seen.has(host) || !("IntersectionObserver" in window)) {
      fire(true);
      return;
    }
    var ob = new IntersectionObserver((function(es) {
      if (!es[0].isIntersecting) return;
      ob.disconnect();
      seen.add(host);
      fire(false);
    }), {
      threshold: 0,
      rootMargin: "0px 0px -15% 0px"
    });
    ob.observe(host);
  }
  (function() {
    var tabs = $("#findingTabs");
    [].forEach.call(tabs.children, (function(b) {
      b.addEventListener("click", (function() {
        [].forEach.call(tabs.children, (function(o) {
          o.setAttribute("aria-selected", String(o === b));
        }));
        document.querySelectorAll("#finding [data-panel]").forEach((function(p) {
          p.hidden = p.getAttribute("data-panel") !== b.getAttribute("data-k");
        }));
      }));
    }));
  })();
  function drawBars() {
    barChart($("#findingChart"), D.finding, {
      aria: "Accuracy on AltiBench of the constant answer, trained models, image-only VLMs, visual programs over our sensors, HeightProg and VLMs reading HeightProg's measurements",
      groups: {
        base: "Without the image",
        trained: "Fine-tuned on 3D or spatial questions",
        rs: "Remote sensing VLMs, image only",
        img: "Open-weight VLMs, image only",
        prop: "Proprietary VLMs, image only",
        prog: "Programs over our sensors",
        meas: "Reading HeightProg's measurements",
        ref: "Reference maps (LiDAR)"
      }
    });
    barChart($("#g3dChart"), D.g3d.bars, {
      aria: "Accuracy on the Geo3DVQA test set of the constant answer, fine-tuned models, image-only VLMs and HeightProg",
      groups: {
        base: "Without the image",
        trained: "Fine-tuned on Geo3DVQA",
        img: "Image only",
        prog: "Programs over our sensors"
      }
    });
    barChart($("#streetChart"), D.street.bars, {
      aria: "Accuracy on SpatialRGPT-Bench of four VLMs on the image, VLMs given the measurements, free Python and HeightProg",
      groups: {
        img: "Image only",
        meas: "Given the same depth measurements"
      }
    });
  }
  drawBars();
  if ($("#streetChart")) {
    (function() {
      var T = D.street.table, h = "<table class='types street'><thead><tr><th></th>" + T.cols.map((function(c) {
        return "<th>" + c + "</th>";
      })).join("") + "</tr></thead><tbody>";
      T.rows.forEach((function(r) {
        var best = r.v.map((function(v, i) {
          return T.rows.every((function(o) {
            return o.v[i] <= v;
          }));
        }));
        h += "<tr class='" + r.src + "'><td>" + r.name + (r.src === "published" ? " <sup>†</sup>" : "") + "</td>" + r.v.map((function(v, i) {
          return "<td" + (best[i] ? " class='best'" : "") + ">" + v.toFixed(1) + "</td>";
        })).join("") + "</tr>";
      }));
      $("#streetTable").innerHTML = h + "</tbody></table>";
    })();
  }
  (function() {
    var cell = function(v, best) {
      return "<td class='n" + (best ? " best" : "") + "'>" + (v == null ? "–" : v.toFixed(1)) + "</td>";
    };
    var F = D.street.full, h = "<thead><tr><th>Method</th><th class='c'>Trained</th>" + F.cols.map((function(c) {
      return "<th class='r'>" + c + "</th>";
    })).join("") + "</tr></thead><tbody>";
    var top = F.cols.map((function(c, i) {
      return Math.max.apply(null, F.rows.map((function(r) {
        return r.v[i] == null ? -1 : r.v[i];
      })));
    }));
    F.rows.forEach((function(r) {
      h += "<tr" + (r.ours ? " class='ours'" : "") + "><td>" + r.name + (r.pub ? " <sup>†</sup>" : "") + "</td><td class='c'>" + (r.ft ? "✓" : "–") + "</td>" + r.v.map((function(v, i) {
        return cell(v, v != null && v === top[i]);
      })).join("") + "</tr>";
    }));
    $("#streetFull").innerHTML = h + "</tbody>";
    var G = D.g3d, g = "<thead><tr class='grp'>" + G.groups.map((function(x, i) {
      return "<th colspan='" + x[1] + "'" + (i ? " class='r'" : "") + ">" + x[0] + "</th>";
    })).join("") + "</tr><tr><th>Category</th><th class='r'>n</th>" + G.cols.map((function(c) {
      return "<th class='r'>" + c + "</th>";
    })).join("") + "</tr></thead><tbody>";
    var row = function(r, cls) {
      var vals = r.slice(2), best = Math.max.apply(null, vals.slice(1).map((function(v) {
        return v == null ? -1 : v;
      })));
      return "<tr" + (cls ? " class='" + cls + "'" : "") + "><td>" + r[0] + "</td><td class='n'>" + r[1].toLocaleString("en") + "</td>" + vals.map((function(v, i) {
        return cell(v, i > 0 && v != null && v === best);
      })).join("") + "</tr>";
    };
    G.cats.forEach((function(r) {
      g += row(r);
    }));
    G.totals.forEach((function(r, i) {
      g += row(r, i ? "total" : "total first");
    }));
    $("#g3dTable").innerHTML = g + "</tbody>";
  })();
  (function() {
    var EXH = {};
    (window.HP_EXHIBIT || []).forEach((function(e) {
      EXH[e.type] = e;
    }));
    var MIS = [ {
      t: "T1",
      name: "Building height",
      deg: "1",
      form: "value",
      inv: false,
      why: "a value in metres moves with the height scale"
    }, {
      t: "T2",
      name: "Tallest building",
      deg: "1",
      form: "value",
      inv: false,
      why: "a value in metres moves with the height scale"
    }, {
      t: "T4",
      name: "Tree cover",
      deg: "0",
      form: "value",
      inv: true,
      why: "it reads no height at all"
    }, {
      t: "T5",
      name: "Building cover",
      deg: "0",
      form: "value",
      inv: true,
      why: "it reads no height at all"
    }, {
      t: "T6",
      name: "Most built-up",
      deg: "0",
      form: "pick",
      inv: true,
      why: "it reads no height at all"
    }, {
      t: "T7",
      name: "Building count",
      deg: "0",
      form: "value",
      inv: true,
      why: "a count of mask objects reads no height"
    }, {
      t: "T8",
      name: "Largest volume",
      deg: "1",
      form: "pick",
      inv: true,
      why: "every option is scaled alike, so the pick holds"
    }, {
      t: "T9",
      name: "Sky at a point",
      deg: "none",
      form: "value",
      inv: false,
      why: "the sky view factor mixes heights with distances"
    }, {
      t: "T10",
      name: "Open sky",
      deg: "none",
      form: "pick",
      inv: false,
      why: "the sky view factor mixes heights with distances"
    }, {
      t: "T11",
      name: "Solar roof",
      deg: "none",
      form: "pick",
      inv: false,
      why: "the sky view factor mixes heights with distances"
    }, {
      t: "T12",
      name: "Lowest ground",
      deg: "none",
      form: "pick",
      inv: false,
      why: "the ground subtracts blurred object heights"
    }, {
      t: "T13",
      name: "Slope order",
      deg: "none",
      form: "rank",
      inv: false,
      why: "the slope comes from that ground"
    }, {
      t: "T14",
      name: "Ground height",
      deg: "none",
      form: "value",
      inv: false,
      why: "the ground subtracts blurred object heights"
    }, {
      t: "T15",
      name: "Line of sight",
      deg: "none",
      form: "yes_no",
      inv: false,
      why: "a clearance mixes heights with the ground"
    } ].filter((function(m) {
      return EXH[m.t];
    }));
    var host = $("#console");
    if (!host || !MIS.length) return;
    var SENS = [ {
      n: "Height estimator",
      sub: "AltiMap v2",
      ly: [ "OBJECT_HEIGHT", "HEIGHT", "SVF" ],
      c: "h"
    }, {
      n: "Segmentation",
      sub: "same model's head",
      ly: [ "BUILDING", "TREE", "NATURE" ],
      c: "x"
    }, {
      n: "Elevation model",
      sub: "Copernicus GLO-30",
      ly: [ "GROUND", "SLOPE", "HEIGHT" ],
      c: "g"
    } ];
    var esc = function(t) {
      return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;");
    };
    var paint = function(prog) {
      return esc(prog).replace(/\b([a-z_]+)(?=\()/g, "<span class='fn'>$1</span>").replace(/\b([A-Z][A-Z_]{2,})\b/g, (function(m) {
        var c = /^(GROUND|SLOPE)$/.test(m) ? "ly-g" : /^(OBJECT_HEIGHT|HEIGHT|SVF)$/.test(m) ? "ly-h" : "ly-x";
        return "<span class='" + c + "'>" + m + "</span>";
      }));
    };
    var mk = $("#missions"), timers = [], cur = -1;
    MIS.forEach((function(m, i) {
      var b = document.createElement("button");
      b.type = "button";
      b.setAttribute("role", "tab");
      b.className = "mission";
      b.innerHTML = "<img src='static/img/s4/" + m.t + "_rgb_s.webp' alt='' width='64' height='64' loading='lazy' /><span class='mt'>" + m.t + "</span><span class='mn'>" + m.name + "</span>";
      b.addEventListener("click", (function() {
        run(i);
      }));
      mk.appendChild(b);
    }));
    var mPrev = $("#mPrev"), mNext = $("#mNext");
    function edges() {
      mPrev.hidden = mk.scrollLeft < 4;
      mNext.hidden = mk.scrollLeft + mk.clientWidth >= mk.scrollWidth - 4;
    }
    mk.addEventListener("scroll", edges, {
      passive: true
    });
    addEventListener("resize", edges);
    edges();
    mPrev.addEventListener("click", (function() {
      mk.scrollBy({
        left: -mk.clientWidth * .8,
        behavior: reduced ? "auto" : "smooth"
      });
    }));
    mNext.addEventListener("click", (function() {
      mk.scrollBy({
        left: mk.clientWidth * .8,
        behavior: reduced ? "auto" : "smooth"
      });
    }));
    var stages = [].slice.call(host.querySelectorAll(".stage"));
    function clear() {
      timers.forEach(clearTimeout);
      timers = [];
    }
    function at(ms, f) {
      timers.push(setTimeout(f, reduced ? 0 : ms));
    }
    function run(i) {
      clear();
      cur = i;
      var m = MIS[i], e = EXH[m.t], used = e.program.match(/\b[A-Z][A-Z_]{2,}\b/g) || [];
      [].forEach.call(mk.children, (function(b, j) {
        b.setAttribute("aria-selected", String(j === i));
      }));
      var sel = mk.children[i];
      if (sel.offsetLeft < mk.scrollLeft + 36 || sel.offsetLeft + sel.offsetWidth > mk.scrollLeft + mk.clientWidth - 36) mk.scrollTo({
        left: sel.offsetLeft - 56,
        behavior: reduced ? "auto" : "smooth"
      });
      stages.forEach((function(st) {
        st.classList.remove("on", "done");
      }));
      host.classList.remove("ran");
      void host.offsetWidth;
      $("#cQ").textContent = e.question;
      $("#cP").innerHTML = "";
      $("#cImg").src = "static/img/s4/" + m.t + "_rgb_s.webp";
      $("#cSen").innerHTML = SENS.map((function(sn) {
        var hit = sn.ly.filter((function(l) {
          return used.indexOf(l) >= 0;
        }));
        return "<div class='sen " + sn.c + (hit.length ? " hit" : "") + "'><b>" + sn.n + "</b><i>" + sn.sub + "</i>" + (hit.length ? "<span class='chips'>" + hit.map((function(l) {
          return "<em>" + l + "</em>";
        })).join("") + "</span>" : "") + "</div>";
      })).join("");
      $("#cWri").innerHTML = "<div class='blind'><svg viewBox='0 0 24 24' aria-hidden='true'><path d='M2 12s3.6-6 10-6 10 6 10 6-3.6 6-10 6S2 12 2 12z' fill='none' stroke='currentColor' stroke-width='1.8'/><circle cx='12' cy='12' r='2.8' fill='currentColor'/><path d='M4 20 20 4' stroke='currentColor' stroke-width='2.4'/></svg><span>never sees the image</span></div><div class='typing'><i></i><i></i><i></i></div>";
      $("#cChk").innerHTML = "<span class='stamp ok'>Types OK</span><span class='stamp " + (m.inv ? "inv" : "dep") + "'>" + (m.inv ? "Scale-invariant" : m.deg === "none" ? "Not marked" : "Depends on scale") + "</span>" + "<p class='why'>degree " + (m.deg === "none" ? "undefined" : m.deg) + " · " + m.form + ": " + m.why + "</p>";
      var ok = e.pred_ok, ref = e.answer;
      $("#cExe").innerHTML = "<div class='ans " + (ok ? "ok" : "no") + ((e.pred || "").length > 9 ? " long" : "") + "'>" + esc(e.pred || "–") + "</div>" + "<p class='ref'>reference " + esc(ref) + " <b>" + (ok ? "✓" : "✗") + "</b></p>" + (!ok && e.gt_ok ? "<p class='ref'>on LiDAR layers: " + esc(e.gt) + " <b>✓</b> · the sensor missed</p>" : "");
      var T = [ 0, 450, 950, 2050, 2650 ];
      stages.forEach((function(st, k) {
        at(T[k], (function() {
          st.classList.add("on");
          if (k) stages[k - 1].classList.add("done");
        }));
      }));
      var prog = e.program, n = 0, typeStart = T[2] + 250, dur = 900;
      if (reduced) $("#cP").innerHTML = paint(prog); else for (var c = 1; c <= 24; c++) (function(c) {
        at(typeStart + dur * c / 24, (function() {
          n = Math.round(prog.length * c / 24);
          $("#cP").innerHTML = c === 24 ? paint(prog) : esc(prog.slice(0, n)) + "<span class='caret'></span>";
        }));
      })(c);
      at(T[4] + 200, (function() {
        stages[4].classList.add("done");
        host.classList.add("ran");
      }));
    }
    $("#cRun").addEventListener("click", (function() {
      run(cur < 0 ? 0 : cur);
    }));
    var first = new IntersectionObserver((function(es) {
      if (!es[0].isIntersecting) return;
      first.disconnect();
      run(0);
    }), {
      rootMargin: "0px 0px -25% 0px"
    });
    first.observe(host);
  })();
  (function() {
    var esc = function(t) {
      return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;");
    };
    var paint = function(prog) {
      return esc(prog).replace(/\b([a-z_]+)(?=\()/g, "<span class='fn'>$1</span>").replace(/\b([A-Z][A-Z_]{2,})\b/g, (function(m) {
        var c = /^(GROUND|SLOPE)$/.test(m) ? "ly-g" : /^(OBJECT_HEIGHT|HEIGHT|SVF)$/.test(m) ? "ly-h" : "ly-x";
        return "<span class='" + c + "'>" + m + "</span>";
      }));
    };
    var dc = $("#dcards");
    if (dc && D.degrees) {
      dc.innerHTML = D.degrees.map((function(g) {
        return "<div class='card dc'><h4>" + esc(g.name) + "</h4><code class='prog'>" + paint(g.p) + "</code><div class='degs'>" + g.d.map((function(x) {
          return "<span>" + esc(x) + "</span>";
        })).join("") + "</div><span class='stamp " + g.stamp + "'>" + esc(g.word) + "</span><p>" + esc(g.t) + "</p></div>";
      })).join("");
      var hit = new IntersectionObserver((function(es) {
        es.forEach((function(e) {
          if (e.isIntersecting) {
            e.target.classList.add("hit");
            hit.unobserve(e.target);
          }
        }));
      }), {
        rootMargin: "0px 0px -15% 0px"
      });
      [].forEach.call(dc.children, (function(c, i) {
        c.style.setProperty("--d", i * .18 + "s");
        hit.observe(c);
      }));
    }
    var orn = $("#footOrn");
    if (orn && !reduced && "IntersectionObserver" in window) {
      orn.classList.add("wait");
      var footIO = new IntersectionObserver((function(es) {
        if (es[0].isIntersecting) {
          orn.classList.remove("wait");
          orn.classList.add("hit");
          footIO.disconnect();
        }
      }), {
        rootMargin: "0px 0px -10% 0px"
      });
      footIO.observe(orn);
    }
    var nt = $("#compositesGrid"), C = D.compose;
    if (nt && C) {
      $("#ntAll").textContent = fmt(C.all.pred) + "%";
      $("#ntDef").textContent = C.all.defined + " of " + C.all.n;
      nt.innerHTML = C.types.map((function(c) {
        return "<div class='card nt'><span class='tag'>New &middot; " + c.n + " questions</span><h4>" + esc(c.name) + "</h4><p class='q'>&ldquo;" + esc(c.q) + "&rdquo;</p>" + "<span class='pl'>" + (c.often ? "Defined program" : "Defined program, written every time") + "</span><code class='prog'>" + paint(c.def) + "</code>" + (c.often ? "<span class='pl'>Written most often (" + esc(c.oftenN) + ")</span><code class='prog off'>" + paint(c.often) + "</code>" : "") + "<div class='nts'><div class='o'><b>" + fmt(c.pred) + "</b><span>predicted</span></div><div><b>" + fmt(c.ref) + "</b><span>reference</span></div><div><b>" + esc(c.defined) + "</b><span>defined</span></div></div></div>";
      })).join("");
    }
  })();
  var LAYERS = [ [ "HEIGHT", "h", "Absolute height of the surface above sea level: ground plus object height." ], [ "OBJECT_HEIGHT", "h", "Height of buildings and trees above the ground, from the frozen monocular estimator." ], [ "SVF", "h", "Sky view factor: share of the sky dome left open, computed from the height map." ], [ "GROUND", "g", "Height of the bare ground. On predicted input it comes from a global 30 m elevation model (Copernicus DEM GLO-30), minus the share of the predicted objects that the model contains." ], [ "SLOPE", "g", "Slope of the ground, in degrees, after 5 × 5 m smoothing." ], [ "BUILDING", "x", "Building mask from the segmentation head." ], [ "TREE", "x", "Tree mask from the segmentation head." ], [ "NATURE", "x", "Vegetation, water and open land from the segmentation head." ], [ "EDGES", "x", "Canny edges of the RGB image." ], [ "GRADIENT", "x", "Sobel gradient magnitude of the RGB image." ], [ "BRIGHTNESS", "x", "Grey level of the RGB image." ] ];
  var FUNCS = [ [ "mean", "Mean of a layer over region o, or its value at point o." ], [ "at", "Value of a layer at point o." ], [ "std", "Standard deviation of a layer over region o." ], [ "masked_mean", "Mean of a layer over the pixels of o where a mask is set, e.g. heights over buildings only." ], [ "window_mean", "Mean of a layer in a square window around point o." ], [ "count", "Number of separate objects of a mask in region o (4-connected blobs of at least 20 m²)." ], [ "object_max", "Largest per-object median of a layer, e.g. the tallest building." ], [ "viewshed", "How far one can see from point o before the surface blocks the view." ], [ "clearance", "Highest point of the surface above the sight line between two points." ], [ "pick_max", "The option with the largest score." ], [ "rank_desc", "All options ordered from largest to smallest score." ], [ "value", "The score of the target, rounded to a given step and unit." ], [ "yes_no", "Yes when a condition on a score holds." ] ];
  function vial(name, kind, doc, host) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = "bottle";
    b.setAttribute("aria-pressed", "false");
    var c = kind === "h" ? "var(--rabbit)" : kind === "g" ? "var(--tank)" : kind === "f" ? "var(--gold)" : "var(--smoke)";
    b.style.setProperty("--c", c);
    b.innerHTML = "<i class='sw' aria-hidden='true'></i><span class='nm'>" + name + "</span>";
    b.addEventListener("click", (function() {
      document.querySelectorAll(".bottle").forEach((function(o) {
        o.setAttribute("aria-pressed", "false");
      }));
      b.setAttribute("aria-pressed", "true");
      var src = kind === "h" ? "height sensor" : kind === "g" ? "ground" : kind === "f" ? "function" : "image and segmentation";
      $("#bottleInfo").innerHTML = "<h4>" + name + " <span class='pending'>" + src + "</span></h4><p>" + doc + "</p>";
    }));
    host.appendChild(b);
  }
  LAYERS.forEach((function(l) {
    vial(l[0], l[1], l[2], $("#rackLayers"));
  }));
  FUNCS.forEach((function(f) {
    vial(f[0], "f", f[1], $("#rackFuncs"));
  }));
  $("#rackLayers .bottle").click();
  var lawSvg = $("#lawSvg"), REG = [ {
    n: "A",
    h: 7
  }, {
    n: "B",
    h: 14
  }, {
    n: "C",
    h: 22
  } ];
  function drawLaw() {
    var a = +$("#lawA").value, b = +$("#lawB").value;
    $("#lawAOut").textContent = a.toFixed(2);
    $("#lawBOut").textContent = (b > 0 ? "+" : "") + b + " m";
    lawSvg.innerHTML = "";
    var L = 60, R = 610, T = 20, B = 310, xmax = 30, ymax = 44;
    var X = function(v) {
      return L + (R - L) * v / xmax;
    }, Y = function(v) {
      return B - (B - T) * v / ymax;
    };
    var defs = el("defs", {}, lawSvg), g = el("linearGradient", {
      id: "vortex",
      x1: "0",
      x2: "1"
    }, defs);
    el("stop", {
      offset: "0",
      "stop-color": css("--tank")
    }, g);
    el("stop", {
      offset: ".5",
      "stop-color": css("--n8")
    }, g);
    el("stop", {
      offset: "1",
      "stop-color": css("--rabbit")
    }, g);
    for (var t = 0; t <= xmax; t += 5) {
      el("line", {
        x1: X(t),
        x2: X(t),
        y1: T,
        y2: B,
        stroke: "var(--grid-strong)"
      }, lawSvg);
      var tx = el("text", {
        x: X(t),
        y: B + 18,
        "text-anchor": "middle",
        fill: "var(--ink-3)",
        "font-size": "11"
      }, lawSvg);
      tx.textContent = t;
    }
    for (var u = 0; u <= ymax; u += 10) {
      el("line", {
        x1: L,
        x2: R,
        y1: Y(u),
        y2: Y(u),
        stroke: "var(--grid-strong)"
      }, lawSvg);
      var ty = el("text", {
        x: L - 8,
        y: Y(u) + 4,
        "text-anchor": "end",
        fill: "var(--ink-3)",
        "font-size": "11"
      }, lawSvg);
      ty.textContent = u;
    }
    var band = "M" + X(0) + " " + Y(2);
    for (var v = 0; v <= xmax; v += 1) band += " L" + X(v) + " " + Y(v + Math.max(2, .2 * v));
    for (var w = xmax; w >= 0; w -= 1) band += " L" + X(w) + " " + Y(Math.max(0, w - Math.max(2, .2 * w)));
    el("path", {
      d: band + "Z",
      class: "tol"
    }, lawSvg);
    el("line", {
      x1: X(0),
      y1: Y(0),
      x2: X(xmax),
      y2: Y(xmax),
      stroke: "var(--ink-3)",
      "stroke-dasharray": "5 5"
    }, lawSvg);
    el("line", {
      x1: L,
      x2: R,
      y1: B,
      y2: B,
      class: "axis"
    }, lawSvg);
    el("line", {
      x1: L,
      x2: L,
      y1: T,
      y2: B,
      class: "axis"
    }, lawSvg);
    var xl = el("text", {
      x: (L + R) / 2,
      y: B + 38,
      "text-anchor": "middle",
      fill: "var(--ink-2)",
      "font-size": "12"
    }, lawSvg);
    xl.textContent = "true height h (m)";
    var yl = el("text", {
      x: 16,
      y: (T + B) / 2,
      transform: "rotate(-90 16 " + (T + B) / 2 + ")",
      "text-anchor": "middle",
      fill: "var(--ink-2)",
      "font-size": "12"
    }, lawSvg);
    yl.textContent = "predicted ĥ (m)";
    var y0 = Math.max(0, Math.min(ymax, b)), y1 = Math.max(0, Math.min(ymax, a * xmax + b));
    el("path", {
      d: "M" + X(0) + " " + Y(y0) + " L" + X(xmax) + " " + Y(y1),
      class: "curve"
    }, lawSvg);
    REG.forEach((function(r) {
      var p = a * r.h + b;
      el("line", {
        x1: X(r.h),
        x2: X(r.h),
        y1: Y(r.h),
        y2: Y(Math.max(0, Math.min(ymax, p))),
        stroke: "var(--rabbit)",
        "stroke-width": 1.2,
        "stroke-dasharray": "3 3"
      }, lawSvg);
      el("circle", {
        cx: X(r.h),
        cy: Y(r.h),
        r: 5,
        class: "ref"
      }, lawSvg);
      el("circle", {
        cx: X(r.h),
        cy: Y(Math.max(0, Math.min(ymax, p))),
        r: r.n === "B" ? 8 : 6,
        class: "est"
      }, lawSvg);
      var tl = el("text", {
        x: X(r.h) + 10,
        y: Y(Math.max(0, Math.min(ymax, p))) - 8,
        fill: "var(--ink)",
        "font-weight": "700",
        "font-size": "13"
      }, lawSvg);
      tl.textContent = r.n;
    }));
    var top = REG.slice().sort((function(p, q) {
      return a * q.h + b - (a * p.h + b);
    }))[0].n;
    var pb = a * 14 + b, okVal = Math.abs(pb - 14) <= Math.max(2, .2 * 14);
    $("#lawVerdict").innerHTML = "<span class='" + (top === "C" ? "ok" : "no") + "'>Tallest region: " + top + (top === "C" ? " ✓" : "") + "</span>" + "<span class='" + (okVal ? "ok" : "no") + "'>Height of B: " + pb.toFixed(1) + " m (true 14 m)" + (okVal ? " ✓" : "") + "</span>";
  }
  [ "#lawA", "#lawB" ].forEach((function(s) {
    $(s).addEventListener("input", drawLaw);
  }));
  redraws.push(drawLaw);
  drawLaw();
  var tt = $("#typesTable");
  tt.innerHTML = "<thead><tr><th>Type</th><th>Question</th><th class='barcell'></th><th style='text-align:right'>Ours</th><th style='text-align:right'>VLM</th><th style='text-align:right'>n</th></tr></thead>";
  var tb = document.createElement("tbody");
  D.types.slice().sort((function(p, q) {
    return q.ours - q.vlm - (p.ours - p.vlm);
  })).forEach((function(r) {
    var tr = document.createElement("tr");
    if (r.ground) tr.className = "ground";
    tr.innerHTML = "<td class='mono'>" + r.t + "</td><td>" + r.q + "</td><td class='barcell'><div class='tb'><i class='o' style='width:" + r.ours + "%'></i><i class='v' style='width:" + r.vlm + "%'></i></div></td>" + "<td class='n'>" + fmt(r.ours) + "</td><td class='n'>" + fmt(r.vlm) + "</td><td class='n'>" + r.n + "</td>";
    tb.appendChild(tr);
  }));
  tt.appendChild(tb);
  function hazardChart() {
    var host = $("#hazardChart");
    host.innerHTML = "";
    var nw = narrowNow(), W = nw ? hostW(host) : 760, left = nw ? 8 : 280, right = nw ? 10 : 40;
    var rowH = nw ? 44 : 34, gap = nw ? 6 : 12, top = 10, H = top + D.hazard.length * (rowH + gap) + 30;
    var svg = el("svg", {
      viewBox: "0 0 " + W + " " + H,
      role: "img",
      "aria-label": "Paired differences of VisProg-style and ViperGPT-style programs against HeightProg"
    });
    var x = function(v) {
      return left + (W - left - right) * (v + 44) / 48;
    };
    [ -40, -35, -30, -25, -20, -15, -10, -5, 0 ].forEach((function(t) {
      el("line", {
        x1: x(t),
        x2: x(t),
        y1: top,
        y2: H - 24,
        stroke: "var(--line-2)"
      }, svg);
      var tx = el("text", {
        x: x(t),
        y: H - 6,
        "text-anchor": "middle"
      }, svg);
      tx.textContent = t;
    }));
    el("line", {
      x1: x(0),
      x2: x(0),
      y1: top,
      y2: H - 24,
      class: "zero"
    }, svg);
    D.hazard.forEach((function(r, i) {
      var y = top + i * (rowH + gap);
      var by = nw ? y + 20 : y + 7, bh = nw ? 16 : rowH - 14, cy = by + bh / 2;
      var lab = el("text", {
        x: 0,
        y: nw ? y + 13 : cy + 4,
        class: "lab"
      }, svg);
      lab.textContent = r.label;
      el("rect", {
        x: x(r.d),
        y: by,
        width: x(0) - x(r.d),
        height: bh,
        rx: 4,
        class: "diff-bar"
      }, svg);
      el("line", {
        x1: x(r.ci[0]),
        x2: x(r.ci[1]),
        y1: cy,
        y2: cy,
        class: "ci"
      }, svg);
      var v = el("text", {
        x: x(r.ci[0]) - 8,
        y: cy + 4,
        "text-anchor": "end",
        class: "val"
      }, svg);
      v.textContent = fmt(r.d);
      var hit = el("rect", {
        x: 0,
        y: y,
        width: W,
        height: rowH,
        fill: "transparent"
      }, svg);
      hit.addEventListener("mousemove", (function(ev) {
        showTip(r.label + "<br><b>" + fmt(r.d, 2) + "</b> [" + r.ci[0] + ", " + r.ci[1] + "] points", ev);
      }));
      hit.addEventListener("mouseleave", hideTip);
    }));
    host.appendChild(svg);
  }
  hazardChart();
  (function() {
    var was = narrowNow();
    window.addEventListener("resize", (function() {
      if (narrowNow() === was) return;
      was = narrowNow();
      drawBars();
      hazardChart();
    }));
  })();
  (function() {
    var s = $("#swissMap"), A = D.bench.areas, W = 100, H = 62, L = 12, R = 96, T = 6, B = 52;
    var X = function(i) {
      return L + (R - L) * (i + .5) / A.length;
    }, Y = function(z) {
      return B - (B - T) * z / 2600;
    };
    [ 0, 1e3, 2e3 ].forEach((function(z) {
      el("line", {
        x1: L,
        x2: R,
        y1: Y(z),
        y2: Y(z),
        stroke: "var(--line-2)",
        "stroke-width": .3
      }, s);
      var t = el("text", {
        x: L - 1.5,
        y: Y(z) + 1,
        "text-anchor": "end",
        class: "ax"
      }, s);
      t.textContent = z + " m";
    }));
    var ridge = "M" + L + " " + B;
    A.forEach((function(a, i) {
      ridge += " L" + (X(i) - 4) + " " + Y(a.lo) + " L" + X(i) + " " + Y(a.hi) + " L" + (X(i) + 4) + " " + Y(a.lo);
    }));
    el("path", {
      d: ridge + " L" + R + " " + B + " Z",
      class: "ridge"
    }, s);
    A.forEach((function(a, i) {
      el("line", {
        x1: X(i),
        x2: X(i),
        y1: Y(a.lo),
        y2: Y(a.hi),
        class: "span"
      }, s);
      el("circle", {
        cx: X(i),
        cy: Y(a.z),
        r: 1.5,
        class: "pinz"
      }, s);
      var t = el("text", {
        x: X(i),
        y: B + 4.5,
        "text-anchor": "middle",
        class: "nm"
      }, s);
      t.textContent = a.name;
      var q = el("text", {
        x: X(i),
        y: B + 8.2,
        "text-anchor": "middle",
        class: "q"
      }, s);
      q.textContent = a.q + " q";
      var z = el("text", {
        x: X(i) + 2.2,
        y: Y(a.z) - 1.6,
        class: "z"
      }, s);
      z.textContent = a.z + " m";
    }));
    $("#qcard").innerHTML = "<div class='qt'>T15 · line of sight · development split</div>" + "<pre>Is there an uninterrupted view from (19.5%, 35.0%) to (23.9%, 26.6%) for someone standing there?\n" + "Image scale: the image covers 1 km × 1 km on the ground (1 m per pixel).\n" + "Definition: both people have their eyes 1.6 m above the ground; the view is blocked if buildings, trees or terrain rise above the straight line between their eyes.\n" + "Please answer Yes or No.</pre>" + "<div>Program: <span class='mono'>yes_no(clearance(1.6) &lt;= 0)</span></div><div style='margin-top:6px'>Reference answer: <span class='ans'>Yes</span></div>" + "<p class='note'>15 types: building and tree heights, counts and coverage, sky view, terrain, line of sight.</p>";
  })();
  (function() {
    var EXH = window.HP_EXHIBIT || [], gal = $("#gallery"), tabs = $("#galleryTabs"), IMG = "static/img/s4/";
    var touch = window.matchMedia("(hover: none)").matches;
    if (touch) $("#galleryHint").textContent = "Tap one to see its reference layer.";
    var GROUP = {
      T1: "h",
      T2: "h",
      T3: "h",
      T8: "h",
      T15: "h",
      T4: "x",
      T5: "x",
      T6: "x",
      T7: "x",
      T9: "h",
      T10: "h",
      T11: "h",
      T12: "g",
      T13: "g",
      T14: "g"
    };
    var GN = {
      all: "All",
      height: "Heights",
      cover: "Coverage & counts",
      sky: "Sky",
      ground: "Terrain",
      sight: "Sight"
    };
    var SET = {
      height: [ "T1", "T2", "T3", "T8" ],
      cover: [ "T4", "T5", "T6", "T7" ],
      sky: [ "T9", "T10", "T11" ],
      ground: [ "T12", "T13", "T14" ],
      sight: [ "T15" ]
    };
    var QN = {};
    D.types.forEach((function(t) {
      QN[t.t] = t.q;
    }));
    var mark = function(ok) {
      return ok ? "<span class='ok'>✓</span>" : "<span class='no'>✗</span>";
    };
    var esc = function(s) {
      return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
    };
    var more = $("#galleryMore"), all = false;
    more.addEventListener("click", (function() {
      all = true;
      render("all");
    }));
    function render(filter) {
      gal.innerHTML = "";
      var list = EXH.filter((function(e) {
        return filter === "all" || SET[filter].indexOf(e.type) >= 0;
      }));
      var n = filter === "all" && !all ? 8 : list.length;
      more.hidden = n >= list.length;
      list.slice(0, n).forEach((function(e) {
        var b = document.createElement("button");
        b.type = "button";
        b.className = "spec reveal in";
        var g = GROUP[e.type], gl = g === "h" ? "height sensor" : g === "g" ? "ground" : "masks";
        b.innerHTML = "<div class='pic'><img class='rgb' loading='lazy' decoding='async' width='320' height='320' src='" + IMG + e.type + "_rgb_s.webp' alt='Aerial tile with the question drawn on it' />" + "<img class='layer' decoding='async' width='320' height='320' alt='Reference layer' />" + "<span class='badge'>" + e.type + "</span>" + (touch ? "" : "<span class='swap'>hover: reference layer</span>") + "</div>" + "<div class='body'><div class='grp " + g + "'>" + QN[e.type] + " · " + gl + "</div><div class='q'>" + esc(e.question) + "</div>" + "<div class='ans'><span>reference</span><b>" + esc(e.answer) + "</b>" + "<span>ours, predicted maps</span><b>" + esc(e.pred || "–") + " " + mark(e.pred_ok) + "</b>" + "<span>ours, reference maps</span><b>" + esc(e.gt || "–") + " " + mark(e.gt_ok) + "</b></div></div>";
        b.addEventListener("click", (function() {
          openLb(e);
        }));
        var ly = b.querySelector("img.layer"), load = function() {
          if (!ly.src) ly.src = IMG + e.type + "_layer_s.webp";
        };
        b.addEventListener("pointerenter", load);
        b.addEventListener("focus", load);
        gal.appendChild(b);
      }));
      [].forEach.call(tabs.children, (function(t) {
        t.setAttribute("aria-selected", t.dataset.k === filter ? "true" : "false");
      }));
    }
    Object.keys(GN).forEach((function(k) {
      var t = document.createElement("button");
      t.type = "button";
      t.dataset.k = k;
      t.textContent = GN[k];
      t.setAttribute("role", "tab");
      t.addEventListener("click", (function() {
        render(k);
      }));
      tabs.appendChild(t);
    }));
    var lb = $("#lightbox");
    function openLb(e) {
      $("#lbRgb").src = IMG + e.type + "_rgb.webp";
      $("#lbLayer").src = IMG + e.type + "_layer.webp";
      $("#lbLayerCap").textContent = "Reference: " + e.layer;
      $("#lbText").innerHTML = "<div class='lbl'>" + e.type + " · " + QN[e.type] + " · " + e.area.charAt(0).toUpperCase() + e.area.slice(1) + "</div>" + "<p style='color:var(--ink)'>" + esc(e.question) + "</p>" + "<p>Program: <code>" + esc(e.program) + "</code></p>" + "<p>Reference answer <b>" + esc(e.answer) + "</b>; ours on predicted maps <b>" + esc(e.pred || "–") + "</b> " + mark(e.pred_ok) + ", on reference maps <b>" + esc(e.gt || "–") + "</b> " + mark(e.gt_ok) + ". Lime outlines mark the reference answer.</p>";
      lb.hidden = false;
      $("#lbClose").focus();
    }
    function closeLb() {
      lb.hidden = true;
    }
    $("#lbClose").addEventListener("click", closeLb);
    lb.addEventListener("click", (function(ev) {
      if (ev.target === lb) closeLb();
    }));
    document.addEventListener("keydown", (function(ev) {
      if (ev.key === "Escape" && !lb.hidden) closeLb();
    }));
    render("all");
    if (!reduced && window.matchMedia("(hover: hover)").matches) {
      gal.addEventListener("pointermove", (function(e) {
        var c = e.target.closest(".spec");
        if (!c) return;
        var r = c.getBoundingClientRect(), px = (e.clientX - r.left) / r.width, py = (e.clientY - r.top) / r.height;
        c.style.setProperty("--rx", ((.5 - py) * 9).toFixed(2) + "deg");
        c.style.setProperty("--ry", ((px - .5) * 11).toFixed(2) + "deg");
        c.style.setProperty("--gx", (px * 100).toFixed(1) + "%");
        c.style.setProperty("--gy", (py * 100).toFixed(1) + "%");
      }));
      gal.addEventListener("pointerout", (function(e) {
        var c = e.target.closest(".spec");
        if (c && !c.contains(e.relatedTarget)) {
          c.style.removeProperty("--rx");
          c.style.removeProperty("--ry");
        }
      }));
    }
  })();
  (function() {
    var G = D.overview, board = $("#overviewBoard"), card = $("#overviewCard");
    if (!G || !board) return;
    var groups = [ {
      name: "AltiBench",
      sub: "Swiss and French aerial",
      items: D.types.map((function(t) {
        return {
          s: t.t,
          q: t.q,
          acc: t.ours,
          n: t.n,
          vlm: t.vlm,
          ground: G.chGround.indexOf(t.t) >= 0
        };
      }))
    }, {
      name: "Geo3DVQA",
      sub: "German aerial",
      items: G.g3d
    }, {
      name: "SpatialRGPT-Bench",
      sub: "street level",
      items: G.street,
      depth: true
    } ];
    var bottles = [];
    groups.forEach((function(g) {
      var wrap = document.createElement("div");
      wrap.className = "bgroup";
      wrap.style.setProperty("--n", g.items.length);
      wrap.innerHTML = "<span class='lbl'>" + g.name + " <i>" + g.sub + " · " + g.items.length + "</i></span>";
      var row = document.createElement("div");
      row.className = "brow";
      wrap.appendChild(row);
      g.items.forEach((function(it) {
        var b = document.createElement("div");
        b.className = "fb" + (it.ground ? " ground" : "");
        b.tabIndex = 0;
        b.setAttribute("role", "img");
        b.setAttribute("aria-label", g.name + ", " + it.q + ": " + fmt(it.acc) + "% correct");
        b.innerHTML = "<span class='cap'></span><span class='neck'></span><span class='body'><span class='fill' style='height:" + it.acc + "%'></span></span><span class='tag'>" + it.s + "</span>";
        b.addEventListener("mousemove", (function(ev) {
          showTip("<div>" + g.name + " · " + it.q + "</div><b>" + fmt(it.acc) + "%</b> of " + it.n.toLocaleString("en") + " test questions" + (it.vlm != null ? "<div style='color:var(--ink-3);margin-top:4px'>VLM with the same measurements: " + fmt(it.vlm) + "%</div>" : "") + "<div style='color:var(--ink-3)'>" + (it.ground ? "Reads the estimated height and the ground" : "Reads the estimated " + (g.depth ? "depth" : "height") + " alone") + "</div>", ev);
        }));
        b.addEventListener("mouseleave", hideTip);
        row.appendChild(b);
        bottles.push({
          el: b,
          it: it,
          g: g
        });
      }));
      board.appendChild(wrap);
    }));
    var gear = $("#overviewGear"), core = gear.parentNode;
    el("circle", {
      r: 47
    }, gear);
    el("circle", {
      r: 40,
      class: "cone"
    }, gear);
    var voice = $("#overviewVoice"), cnt = $("#overviewCount"), out = $("#overviewReadout"), deg = 0;
    var VOICE = {
      one: "IMAGE ONLY",
      rev: "WITH GROUND",
      all: "ALL TYPES"
    };
    var fx = $("#overviewFx");
    var aoa = document.createElement("div"), CUT = [ "w f1", "k f3", "r f2", "", "w f4", "k f1", "r f3", "w f2", "k f4" ];
    aoa.className = "aoa";
    aoa.setAttribute("aria-hidden", "true");
    aoa.innerHTML = "<i class='slab k'></i><i class='slab r'><i class='tone'></i></i><div class='word'>" + "ALL TYPES".split("").map((function(ch, i) {
      return ch === " " ? "<b></b>" : "<i class='" + CUT[i] + "' style='--i:" + i + ";--r:" + [ -6, 4, -3, 0, 6, -4, 3, -5, 5 ][i] + "deg'>" + ch + "</i>";
    })).join("") + "</div><div class='scores'></div>";
    card.appendChild(aoa);
    function finish(lit, reads) {
      var W = card.clientWidth, H = card.clientHeight, c = card.getBoundingClientRect();
      fx.setAttribute("viewBox", "0 0 " + W + " " + H);
      fx.setAttribute("preserveAspectRatio", "none");
      fx.innerHTML = "";
      lit.forEach((function(b) {
        var r = b.el.getBoundingClientRect();
        b.el.classList.remove("hit");
        void b.el.offsetWidth;
        b.el.style.setProperty("--d", ((r.left - c.left) / W * .5).toFixed(2) + "s");
        b.el.classList.add("hit");
      }));
      var ANG = [ -28, 22, -12, 34, -40, 14 ], ORD = [ 2, 5, 0, 4, 1, 3 ], cuts = [];
      ORD.forEach((function(o, k) {
        var b = lit[Math.round((o + .5) / 6 * (lit.length - 1))], r = b.el.querySelector(".body").getBoundingClientRect();
        var px = r.left - c.left + r.width / 2, py = r.top - c.top + r.height * .45, a = ANG[k] * Math.PI / 180;
        var L = Math.max(W, H) * .75, ux = Math.cos(a), uy = Math.sin(a);
        cuts.push({
          t: .06 + k * .085,
          px: px,
          py: py,
          ux: ux,
          uy: uy,
          L: L,
          edge: el("polygon", {
            style: "fill:var(--paper)"
          }, fx),
          blade: el("polygon", {
            style: "fill:var(--gold)"
          }, fx),
          burst: el("polygon", {
            style: "fill:var(--paper);stroke:var(--gold);stroke-width:3;stroke-linejoin:miter"
          }, fx)
        });
      }));
      var flash = el("rect", {
        x: 0,
        y: 0,
        width: W,
        height: H,
        style: "fill:#fff",
        opacity: 0
      }, fx);
      var star = function(x, y, R, sc, rot) {
        var pts = [];
        for (var i = 0; i < 14; i++) {
          var rr = (i % 2 ? .48 : 1) * R * sc * (i % 4 === 0 ? 1.18 : 1), an = rot + i * Math.PI / 7;
          pts.push((x + rr * Math.cos(an)).toFixed(1) + "," + (y + rr * Math.sin(an)).toFixed(1));
        }
        return pts.join(" ");
      };
      var blade = function(q, grow, w) {
        var ax = q.px - q.ux * q.L * .5, ay = q.py - q.uy * q.L * .5, bx = ax + q.ux * q.L * grow, by = ay + q.uy * q.L * grow;
        var nx = -q.uy, ny = q.ux;
        return [ ax + nx * w / 2 + "," + (ay + ny * w / 2), bx + "," + by, ax - nx * w / 2 + "," + (ay - ny * w / 2) ].join(" ");
      };
      card.classList.remove("shake");
      void card.offsetWidth;
      card.classList.add("shake");
      var t0 = performance.now(), splashed = false;
      (function step(now) {
        var s = (now - t0) / 1e3;
        cuts.forEach((function(q, k) {
          var u = s - q.t;
          if (u < 0) {
            q.edge.setAttribute("points", "");
            q.blade.setAttribute("points", "");
            q.burst.setAttribute("points", "");
            return;
          }
          var grow = Math.min(1, u / .07), fade = Math.max(0, 1 - Math.max(0, u - .14) / .22), w = 22 * fade + 2;
          q.edge.setAttribute("points", blade(q, grow, w + 8));
          q.blade.setAttribute("points", blade(q, grow, w));
          q.edge.setAttribute("opacity", fade);
          q.blade.setAttribute("opacity", fade);
          var bu = u - .04, sc = bu < 0 ? 0 : bu < .07 ? 1.3 * bu / .07 : Math.max(1, 1.3 - (bu - .07) * 3);
          q.burst.setAttribute("points", sc ? star(q.px, q.py, 30 + k % 3 * 8, sc, k) : "");
          q.burst.setAttribute("opacity", Math.max(0, 1 - Math.max(0, bu - .18) / .2));
        }));
        flash.setAttribute("opacity", s < .62 ? 0 : Math.max(0, .55 * (1 - (s - .62) / .18)));
        if (!splashed && s > .66) {
          splashed = true;
          aoa.querySelector(".scores").innerHTML = reads.map((function(r, k) {
            return "<div class='sc" + (r.acc == null ? " none" : "") + "' style='--k:" + k + "'><span>" + r.name + "</span><b>" + (r.acc == null ? "–" : fmt(r.acc) + "%") + "</b></div>";
          })).join("");
          aoa.classList.remove("go");
          void aoa.offsetWidth;
          aoa.classList.add("go");
        }
        if (s < .9) requestAnimationFrame(step); else fx.innerHTML = "";
      })(t0);
    }
    function select(side, animate) {
      document.querySelectorAll("#overviewLever button").forEach((function(b) {
        b.setAttribute("aria-pressed", String(b.getAttribute("data-side") === side));
      }));
      var lit = bottles.filter((function(b) {
        return side === "all" || (side === "one" ? !b.it.ground : b.it.ground);
      }));
      bottles.forEach((function(b) {
        b.el.classList.toggle("off", lit.indexOf(b) < 0);
      }));
      cnt.textContent = lit.length;
      voice.textContent = VOICE[side];
      var reads = [];
      out.innerHTML = groups.map((function(g) {
        var s = lit.filter((function(b) {
          return b.g === g;
        })), n = s.reduce((function(a, b) {
          return a + b.it.n;
        }), 0);
        var acc = n ? s.reduce((function(a, b) {
          return a + b.it.acc * b.it.n;
        }), 0) / n : null;
        reads.push({
          name: g.name,
          acc: acc
        });
        return "<div class='ro" + (n ? "" : " none") + "'><span>" + g.name + "</span><b>" + (n ? fmt(acc) + "%" : "–") + "</b><i>" + (n ? s.length + " types · " + n.toLocaleString("en") + " questions" : "no type in this set") + "</i></div>";
      })).join("");
      if (!animate || reduced) return;
      deg += 40;
      $("#overviewGear").style.transform = "rotate(" + deg + "deg)";
      core.classList.remove("thump");
      void core.offsetWidth;
      core.classList.add("thump");
      voice.classList.remove("pop");
      void voice.offsetWidth;
      voice.classList.add("pop");
      if (side === "all") finish(lit, reads); else lit.forEach((function(b, k) {
        b.el.classList.remove("hit");
        void b.el.offsetWidth;
        b.el.style.setProperty("--d", (k * .03).toFixed(2) + "s");
        b.el.classList.add("hit");
      }));
    }
    document.querySelectorAll("#overviewLever button").forEach((function(b) {
      b.addEventListener("click", (function() {
        select(b.getAttribute("data-side"), true);
      }));
    }));
    select("all", false);
    var once = new IntersectionObserver((function(es) {
      if (es[0].isIntersecting) {
        once.disconnect();
        setTimeout((function() {
          select("all", true);
        }), 500);
      }
    }), {
      threshold: .55
    });
    if (!/[?&]still/.test(location.search)) once.observe(card);
  })();
  (function() {
    var bar = $("#progressBar");
    function on() {
      var h = document.documentElement.scrollHeight - window.innerHeight, p = h > 0 ? window.scrollY / h : 0;
      bar.style.width = (p * 100).toFixed(2) + "%";
    }
    window.addEventListener("scroll", on, {
      passive: true
    });
    on();
  })();
  function terrain(g, w, h, col, k) {
    var NX = 56, NZ = 22, F = h * 1.1, horizon = h * .08, camH = 3.2, xs = 26;
    var hf = function(x, z) {
      return 1.6 * Math.exp(-Math.pow((x + 4) / 5, 2)) * (1 + .4 * Math.sin(z * .7)) + 2.4 * Math.exp(-Math.pow((x - 9) / 4, 2)) * (1 + .3 * Math.cos(z * .5 + 1)) + .35 * Math.sin(x * .9 + z * .4) + .25 * Math.cos(x * .4 - z * .9);
    };
    var P = function(x, z) {
      var zz = 1.2 + z * .9;
      return [ w / 2 + x * F / zz / xs * 6, horizon + (camH - hf(x, z) * k) * F / zz / 4 ];
    };
    g.strokeStyle = col;
    g.lineWidth = 1;
    for (var j = 0; j <= NZ; j++) {
      g.globalAlpha = .25 + .75 * (1 - j / NZ);
      g.beginPath();
      for (var i = 0; i <= NX; i++) {
        var p = P((i - NX / 2) * .75, NZ - j);
        if (i) g.lineTo(p[0], p[1]); else g.moveTo(p[0], p[1]);
      }
      g.stroke();
    }
    for (var i2 = 0; i2 <= NX; i2 += 2) {
      g.beginPath();
      for (var j2 = 0; j2 <= NZ; j2++) {
        var q = P((i2 - NX / 2) * .75, NZ - j2);
        if (j2) g.lineTo(q[0], q[1]); else g.moveTo(q[0], q[1]);
      }
      g.globalAlpha = .45;
      g.stroke();
    }
    g.globalAlpha = 1;
  }
  (function() {
    var cv = $("#voidTerrain");
    if (!cv) return;
    function draw() {
      var dpr = window.devicePixelRatio || 1, w = cv.clientWidth, h = cv.clientHeight;
      if (!w || !h) return;
      cv.width = w * dpr;
      cv.height = h * dpr;
      var g = cv.getContext("2d");
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.clearRect(0, 0, w, h);
      terrain(g, w, h, css("--wire"), 1);
    }
    window.addEventListener("resize", draw);
    redraws.push(draw);
    draw();
  })();
  (function() {
    var wipe = $("#wipe"), busy = false;
    function go(hash, covered) {
      var t = document.querySelector(hash);
      if (!t) return;
      var top = hash === "#top" ? 0 : t.getBoundingClientRect().top + window.scrollY - 66;
      if (covered || reduced || !wipe) {
        window.scrollTo(0, top);
        history.replaceState(null, "", hash);
        return;
      }
      if (busy) return;
      busy = true;
      wipe.classList.remove("out", "reset");
      void wipe.offsetWidth;
      wipe.classList.add("in");
      setTimeout((function() {
        window.scrollTo(0, top);
        history.replaceState(null, "", hash);
        wipe.classList.remove("in");
        wipe.classList.add("out");
        setTimeout((function() {
          wipe.classList.remove("out");
          wipe.classList.add("reset");
          busy = false;
        }), 420);
      }), 330);
    }
    document.querySelectorAll('.nav a[href^="#"], .hero a[href^="#"]').forEach((function(a) {
      a.addEventListener("click", (function(e) {
        e.preventDefault();
        go(a.getAttribute("href"));
      }));
    }));
    var menu = $("#menu"), btn = $("#menuBtn"), open = false;
    function show() {
      if (open) return;
      open = true;
      menu.querySelectorAll(".m-list a").forEach((function(a) {
        a.classList.toggle("cur", a.getAttribute("href") === "#" + (curSec || "top"));
      }));
      menu.hidden = false;
      btn.setAttribute("aria-expanded", "true");
      document.body.classList.add("menu-open");
      menu.classList.remove("out");
      void menu.offsetWidth;
      menu.classList.add("in");
      setTimeout((function() {
        (menu.querySelector(".m-list a.cur") || menu.querySelector(".m-list a")).focus();
      }), reduced ? 0 : 260);
    }
    function hide(then) {
      if (!open) {
        if (then) then();
        return;
      }
      open = false;
      btn.setAttribute("aria-expanded", "false");
      document.body.classList.remove("menu-open");
      menu.classList.remove("in");
      menu.classList.add("out");
      setTimeout((function() {
        menu.hidden = true;
        menu.classList.remove("out");
        if (then) then(); else btn.focus();
      }), reduced ? 0 : 280);
    }
    btn.addEventListener("click", (function() {
      if (open) hide(); else show();
    }));
    menu.addEventListener("click", (function(e) {
      if (e.target === menu) hide();
    }));
    menu.querySelectorAll(".m-list a").forEach((function(a) {
      a.addEventListener("click", (function(e) {
        e.preventDefault();
        go(a.getAttribute("href"), true);
        hide();
      }));
    }));
    var CH = [ "#finding", "#method", "#analysis", "#street", "#bench", "#overview", "#limits" ];
    document.addEventListener("keydown", (function(e) {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      var t = e.target, tag = t && t.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || tag === "CANVAS" || t && t.isContentEditable) return;
      if (!$("#lightbox").hidden) return;
      if (e.key === "Escape" && open) {
        e.preventDefault();
        hide();
        return;
      }
      if (/^[1-7]$/.test(e.key)) {
        e.preventDefault();
        if (open) {
          go(CH[+e.key - 1], true);
          hide();
        } else go(CH[+e.key - 1]);
      }
    }));
    document.addEventListener("keydown", (function(e) {
      if (e.key !== "Tab" || !open) return;
      var f = [].slice.call(menu.querySelectorAll("a")).concat([ btn ]), i = f.indexOf(document.activeElement);
      if (e.shiftKey && i <= 0) {
        e.preventDefault();
        f[f.length - 1].focus();
      } else if (!e.shiftKey && i === f.length - 1) {
        e.preventDefault();
        f[0].focus();
      }
    }));
  })();
  (function() {
    var cv = $("#fxIntro"), title = $("#heroTitle");
    if (!cv || !title) return;
    var clamp = function(v, a, b) {
      return Math.max(a, Math.min(b, v));
    };
    var ease = function(k) {
      return 1 - Math.pow(1 - k, 3);
    };
    var easeIO = function(k) {
      return k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
    };
    var back = function(k) {
      var c = 2.2;
      return 1 + (c + 1) * Math.pow(k - 1, 3) + c * Math.pow(k - 1, 2);
    };
    var lerp = function(a, b, k) {
      return a + (b - a) * k;
    };
    var seg = function(s, a, b) {
      return clamp((s - a) / (b - a), 0, 1);
    };
    var TAU = Math.PI * 2, DEG = Math.PI / 180;
    var HINT = window.matchMedia("(hover: none)").matches ? "Tap anywhere to skip" : "Click anywhere to skip";
    var RED = "#ff3344", CYAN = "#14c0d8", PAPER = "#f4f1ea", INK = "#0c0c0e", PALE = "#bdb9b0";
    var F = {
      an: "'Anton', Impact, sans-serif",
      ar: "'Archivo Black', 'Arial Black', sans-serif",
      ab: "'Abril Fatface', Georgia, serif",
      mo: "'JetBrains Mono', monospace",
      sans: "Inter, 'Segoe UI', sans-serif"
    };
    var PROG = [ [ "value", RED ], [ "(", INK ], [ "object_max", RED ], [ "(", INK ], [ "OBJECT_HEIGHT", "#007f92" ], [ ", ", INK ], [ "BUILDING", "#5a5853" ], [ ', o), step=1, unit="m")', INK ] ];
    var PLEN = PROG.reduce((function(a, t) {
      return a + t[0].length;
    }), 0);
    var WORDS = "What is the height of the tallest building in the region?".toUpperCase().split(" ");
    var KEY = {
      HEIGHT: 1,
      TALLEST: 1,
      BUILDING: 1
    };
    var CUT = [ [ F.an, 1, PAPER, INK ], [ F.ar, .82, INK, PAPER ], [ F.ab, .98, PAPER, INK ], [ F.mo, .78, INK, PAPER ], [ F.an, .92, PAPER, INK ] ];
    var ROT = [ -4, 3, -2, 5, -3, 2, -5, 4, -1, 3, -4 ];
    var T_TYPE = [ 2.5, 3.15 ];
    function at(ch) {
      return T_TYPE[0] + (T_TYPE[1] - T_TYPE[0]) * ch / PLEN;
    }
    var T_B = at(40), T_O = at(43), T_LOCK = 3.18, T_SLASH = 3.3, T_ANS = 3.4, T_FLY = [ 4, 4.45 ], T_WIPE = [ 4.12, 4.7 ], DUR = 4.8;
    var REG_M = [ 380, 110, 580, 310 ];
    var photo = new Image;
    photo.src = "static/img/twin_rgb.webp";
    var strip = null, raf = 0, endRun = null;
    function arm() {
      title.classList.remove("armed");
      void title.offsetWidth;
      title.classList.add("armed");
    }
    function decode() {
      var T = window.HP_TWIN;
      if (strip || !T) return Promise.resolve(strip);
      var px = function(src) {
        return new Promise((function(res, rej) {
          var im = new Image;
          im.onload = function() {
            var c = document.createElement("canvas");
            c.width = T.W;
            c.height = T.H;
            var g = c.getContext("2d");
            g.drawImage(im, 0, 0);
            try {
              res(g.getImageData(0, 0, T.W, T.H).data);
            } catch (e) {
              rej(e);
            }
          };
          im.onerror = rej;
          im.src = src;
        }));
      };
      var fonts = document.fonts && document.fonts.load ? Promise.all([ "400 24px Anton", "400 24px 'Archivo Black'", "400 24px 'Abril Fatface'", "700 16px 'JetBrains Mono'" ].map((function(f) {
        return document.fonts.load(f);
      }))).catch((function() {})) : null;
      return Promise.all([ px(T.grid), px(T.blob), fonts ]).then((function(a) {
        var W = T.W, H = T.H, N = W * H, hg = new Float32Array(N), bid = new Int32Array(N), k;
        for (k = 0; k < N; k++) {
          hg[k] = a[0][4 * k] * .25;
          bid[k] = a[1][4 * k] * 256 + a[1][4 * k + 1];
        }
        var C = T.cell, i0 = REG_M[0] / C, j0 = REG_M[1] / C, i1 = REG_M[2] / C, j1 = REG_M[3] / C, inside = {};
        for (var jj = j0; jj < j1; jj++) for (var ii = i0; ii < i1; ii++) {
          var b0 = bid[jj * W + ii];
          if (b0) inside[b0] = (inside[b0] || 0) + 1;
        }
        var best = 0, top = 0;
        Object.keys(inside).forEach((function(key) {
          var b = +key, ar = T.blobs[b - 1][0], md = T.blobs[b - 1][1];
          if (ar >= 50 && inside[b] * C * C >= .5 * ar && md > top) {
            top = md;
            best = b;
          }
        }));
        var sx = 0, sy = 0, n = 0;
        for (k = 0; k < N; k++) if (bid[k] === best) {
          sx += k % W;
          sy += k / W | 0;
          n++;
        }
        strip = {
          W: W,
          H: H,
          hg: hg,
          bid: bid,
          best: best,
          ans: Math.round(top) + " m",
          bx: n ? (sx / n + .5) / W : .5,
          by: n ? (sy / n + .5) / H : .5,
          reg: [ REG_M[0] / (W * C), REG_M[1] / (H * C), REG_M[2] / (W * C), REG_M[3] / (H * C) ]
        };
        return strip;
      })).catch((function(e) {
        console.error("opening:", e);
        return null;
      }));
    }
    function play() {
      if (reduced) {
        arm();
        return;
      }
      if (endRun) endRun();
      cancelAnimationFrame(raf);
      cv.classList.remove("done");
      decode().then((function(L) {
        if (!L) {
          cv.classList.add("done");
          arm();
          return;
        }
        run(L);
      }));
    }
    function para(g, x0, y0, w, h, sk) {
      g.beginPath();
      g.moveTo(x0 + sk, y0);
      g.lineTo(x0 + w + sk, y0);
      g.lineTo(x0 + w, y0 + h);
      g.lineTo(x0, y0 + h);
      g.closePath();
    }
    function run(L) {
      var dpr = window.devicePixelRatio || 1, w = window.innerWidth, h = window.innerHeight;
      cv.width = w * dpr;
      cv.height = h * dpr;
      var g = cv.getContext("2d");
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      var tr = title.getBoundingClientRect(), tx = tr.left + tr.width / 2, ty = tr.top + tr.height / 2;
      var Pw = Math.min(w * .86, 1e3, h * .46 * L.W / L.H), Ph = Pw * L.H / L.W, cx = w / 2, cy = h * .43;
      var X0 = cx - Pw / 2, Y0 = cy - Ph / 2, BX = X0 + L.bx * Pw, BY = Y0 + L.by * Ph;
      var RX0 = X0 + L.reg[0] * Pw, RY0 = Y0 + L.reg[1] * Ph, RX1 = X0 + L.reg[2] * Pw, RY1 = Y0 + L.reg[3] * Ph;
      var RCX = (RX0 + RX1) / 2, RCY = (RY0 + RY1) / 2, TILT = -2 * DEG;
      function dots(keep, color, st, minA) {
        var c = document.createElement("canvas");
        c.width = Math.ceil(Pw * dpr);
        c.height = Math.ceil(Ph * dpr);
        var e = c.getContext("2d");
        e.scale(dpr, dpr);
        e.fillStyle = color;
        var cw = Pw / L.W;
        for (var j = st >> 1; j < L.H; j += st) for (var i = st >> 1; i < L.W; i += st) {
          var k = j * L.W + i, hh = L.hg[k];
          if (hh < 1.5 || !keep(L.bid[k])) continue;
          var t = Math.min(1, hh / 40);
          e.globalAlpha = L.bid[k] ? .55 + .45 * t : minA;
          e.beginPath();
          e.arc((i + .5) * cw, (j + .5) * cw, cw * st * (.13 + .37 * Math.sqrt(t)), 0, TAU);
          e.fill();
        }
        return c;
      }
      var DA = dots((function() {
        return true;
      }), CYAN, 3, .4), DB = dots((function(b) {
        return b > 0;
      }), CYAN, 3, .4);
      var DT = dots((function(b) {
        return b === L.best;
      }), RED, 2, 1);
      var SW = w * .55, SH = h * .8, SK = SH * .36, slab = document.createElement("canvas");
      slab.width = Math.ceil((SW + SK) * dpr);
      slab.height = Math.ceil(SH * dpr);
      (function() {
        var e = slab.getContext("2d");
        e.scale(dpr, dpr);
        e.fillStyle = RED;
        para(e, 0, 0, SW, SH, SK);
        e.fill();
        e.save();
        e.clip();
        e.fillStyle = "rgba(0,0,0,.3)";
        for (var y = 4; y < SH; y += 10) for (var x = 4 + y / 10 % 2 * 5; x < SW + SK; x += 10) {
          var r = 2.4 * clamp(1 - y / SH * 1.2 + (x - SK) / (SW * 2.5), 0, 1);
          if (r > .3) {
            e.beginPath();
            e.arc(x, y, r, 0, TAU);
            e.fill();
          }
        }
        e.restore();
      })();
      var fsW = clamp(Pw / 30, 15, 28), tiles = [], lineW = 0, line = [], lines = [], gapX = fsW * .35;
      WORDS.forEach((function(word, i) {
        var st = KEY[word] ? [ i % 2 ? F.ar : F.an, 1.12, RED, PAPER ] : CUT[i % CUT.length], size = fsW * st[1];
        g.font = "400 " + size.toFixed(1) + "px " + st[0];
        var tw = g.measureText(word).width + size * .5, th = size * 1.32;
        var tile = {
          word: word,
          font: "400 " + size.toFixed(1) + "px " + st[0],
          bg: st[2],
          ink: st[3],
          w: tw,
          h: th,
          r: ROT[i % ROT.length] * DEG,
          i: i
        };
        if (line.length && lineW + gapX + tw > Pw) {
          lines.push({
            t: line,
            w: lineW
          });
          line = [];
          lineW = 0;
        }
        lineW += (line.length ? gapX : 0) + tw;
        line.push(tile);
        tiles.push(tile);
      }));
      lines.push({
        t: line,
        w: lineW
      });
      var wy = Y0 + Ph + fsW * 1.6;
      lines.forEach((function(ln) {
        var x = cx - ln.w / 2, lh = 0;
        ln.t.forEach((function(t) {
          t.x = x + t.w / 2;
          x += t.w + gapX;
          lh = Math.max(lh, t.h);
        }));
        ln.t.forEach((function(t) {
          t.y = wy + lh / 2;
        }));
        wy += lh + fsW * .4;
      }));
      var fs = clamp(Pw / (PLEN * .64), 10, 15), monoF = "600 " + fs.toFixed(1) + "px " + F.mo;
      g.font = monoF;
      var progW = g.measureText(PROG.map((function(t) {
        return t[0];
      })).join("")).width;
      var bandY = wy + fs * .9, bandH = fs * 2.3;
      var t0 = performance.now(), armed = false, SKIP = [ "pointerdown", "keydown", "wheel", "touchstart" ];
      function finish() {
        endRun = null;
        cancelAnimationFrame(raf);
        g.clearRect(0, 0, w, h);
        cv.classList.add("done");
        SKIP.forEach((function(ev) {
          window.removeEventListener(ev, finish, true);
        }));
        if (!armed) {
          armed = true;
          arm();
        }
      }
      function tag(txt, sub, x, y, a, s) {
        if (a <= 0) return;
        var size = clamp(Pw / 34, 17, 28);
        g.save();
        g.globalAlpha = a;
        g.translate(x - 30 * (1 - ease(s)), y);
        g.font = "400 " + size + "px " + F.an;
        var tw = g.measureText(txt).width + size * .9, th = size * 1.35;
        g.fillStyle = RED;
        para(g, 6, -th + 8, tw, th, th * .3);
        g.fill();
        g.fillStyle = PAPER;
        para(g, 0, -th, tw, th, th * .3);
        g.fill();
        g.fillStyle = INK;
        g.textBaseline = "middle";
        g.fillText(txt, size * .45 + th * .15, -th / 2 + 1);
        g.font = "500 " + clamp(Pw / 68, 12, 14.5).toFixed(1) + "px " + F.sans;
        g.fillStyle = PALE;
        if (tw + th * .3 + 16 + g.measureText(sub).width <= Pw) g.fillText(sub, tw + th * .3 + 16, -th / 2 + 1); else {
          var lines = [], cur = "";
          sub.split(" ").forEach((function(wd) {
            var t = cur ? cur + " " + wd : wd;
            if (g.measureText(t).width > Pw && cur) {
              lines.push(cur);
              cur = wd;
            } else cur = t;
          }));
          lines.push(cur);
          lines.forEach((function(l, n) {
            g.fillText(l, 0, -th - 12 - (lines.length - 1 - n) * 17);
          }));
        }
        g.restore();
      }
      function frame(now) {
        var s = (now - t0) / 1e3;
        g.clearRect(0, 0, w, h);
        var wk = easeIO(seg(s, T_WIPE[0], T_WIPE[1])), lean = h * .42, xw = lerp(-120, w + lean + 120, wk);
        g.save();
        if (wk > 0) {
          g.beginPath();
          g.moveTo(xw, 0);
          g.lineTo(w + 1, 0);
          g.lineTo(w + 1, h);
          g.lineTo(xw - lean, h);
          g.closePath();
          g.clip();
        }
        g.fillStyle = INK;
        g.fillRect(0, 0, w, h);
        var sin = back(seg(s, 0, .4));
        g.drawImage(slab, w - SW * .82 + (1 - sin) * SW, -SH * .14, SW + SK, SH);
        g.restore();
        if (wk > 0 && wk < 1) {
          g.fillStyle = RED;
          g.beginPath();
          g.moveTo(xw - 70, 0);
          g.lineTo(xw, 0);
          g.lineTo(xw - lean, h);
          g.lineTo(xw - lean - 70, h);
          g.closePath();
          g.fill();
        }
        var words = 1 - seg(s, 3.9, 4.05);
        var fly = easeIO(seg(s, T_FLY[0], T_FLY[1])), pin = seg(s, .18, .5), pa = seg(s, .18, .26) * (1 - seg(s, T_FLY[1] - .12, T_FLY[1]));
        var sc = lerp(1.28, 1, back(pin)) * lerp(1, .07, fly), rot = lerp(-10 * DEG, TILT, back(pin)) * (1 - fly);
        var shake = s > T_SLASH && s < T_SLASH + .16 ? (1 - seg(s, T_SLASH, T_SLASH + .16)) * 7 : 0;
        if (pa > 0) {
          g.save();
          g.translate(lerp(cx, tx, fly) + (shake ? (Math.random() - .5) * shake : 0), lerp(cy, ty, fly) + (shake ? (Math.random() - .5) * shake : 0));
          g.rotate(rot);
          g.scale(sc, sc);
          g.translate(-cx, -cy);
          g.globalAlpha = pa;
          g.fillStyle = RED;
          para(g, X0 + 14, Y0 + 14, Pw, Ph, -10);
          g.fill();
          g.fillStyle = PAPER;
          g.fillRect(X0 - 5, Y0 - 5, Pw + 10, Ph + 10);
          g.fillStyle = INK;
          g.fillRect(X0, Y0, Pw, Ph);
          var dark = easeIO(seg(s, 1.1, 1.45)), after = ease(seg(s, T_SLASH + .05, T_SLASH + .5));
          var phA = s < T_SLASH ? 1 - .84 * dark : lerp(.16, .5, after);
          if (photo.complete && photo.naturalWidth) {
            g.save();
            g.globalAlpha = pa * phA;
            if ("filter" in g && dark > 0) g.filter = "grayscale(" + (s < T_SLASH ? dark : 1 - after * .6).toFixed(2) + ")";
            g.drawImage(photo, X0, Y0, Pw, Ph);
            g.restore();
          }
          var sk = seg(s, .5, 1.05);
          if (sk > 0 && sk < 1) {
            var sx = X0 + Pw * easeIO(sk), grd = g.createLinearGradient(sx - 60, 0, sx, 0);
            grd.addColorStop(0, "rgba(20,192,216,0)");
            grd.addColorStop(1, "rgba(20,192,216,.45)");
            g.fillStyle = grd;
            g.fillRect(Math.max(X0, sx - 60), Y0, Math.min(60, sx - X0), Ph);
            g.fillStyle = PAPER;
            g.fillRect(sx - 1.5, Y0 - 10, 3, Ph + 20);
          }
          var df = seg(s, 1.15, 1.9);
          if (df > 0) {
            var front = lerp(X0 - Ph * .6, X0 + Pw + 10, ease(df)), eb = ease(seg(s, T_B, T_B + .25)), rg = ease(seg(s, T_O, T_O + .25));
            var lk = ease(seg(s, T_LOCK, T_LOCK + .2)), cut = 1 - .55 * ease(seg(s, T_SLASH, T_SLASH + .4));
            g.save();
            g.beginPath();
            g.moveTo(X0, Y0);
            g.lineTo(front + Ph * .6, Y0);
            g.lineTo(front, Y0 + Ph);
            g.lineTo(X0, Y0 + Ph);
            g.closePath();
            g.clip();
            if (eb < 1) {
              g.globalAlpha = pa * (1 - eb) * cut;
              g.drawImage(DA, X0, Y0, Pw, Ph);
            }
            if (eb > 0) {
              g.globalAlpha = pa * eb * cut * (1 - .75 * rg) * (1 - .5 * lk);
              g.drawImage(DB, X0, Y0, Pw, Ph);
              if (rg > 0) {
                g.save();
                g.beginPath();
                g.rect(RX0, RY0, RX1 - RX0, RY1 - RY0);
                g.clip();
                g.globalAlpha = pa * eb * cut * .75 * rg * (1 - .5 * lk);
                g.drawImage(DB, X0, Y0, Pw, Ph);
                g.restore();
              }
            }
            if (lk > 0) {
              g.globalAlpha = pa * lk;
              g.drawImage(DT, X0, Y0, Pw, Ph);
            }
            g.restore();
            if (df < 1) {
              g.save();
              g.globalAlpha = pa * .9;
              g.fillStyle = CYAN;
              g.beginPath();
              g.moveTo(front + Ph * .6, Y0);
              g.lineTo(front + Ph * .6 + 4, Y0);
              g.lineTo(front + 4, Y0 + Ph);
              g.lineTo(front, Y0 + Ph);
              g.closePath();
              g.fill();
              g.restore();
            }
          }
          var ba = ease(seg(s, 2.3, 2.5)) * words;
          if (ba > 0) {
            var bk = Math.min(18, (RX1 - RX0) * .2);
            g.save();
            g.globalAlpha = pa * ba;
            g.strokeStyle = PAPER;
            g.lineWidth = 3;
            g.lineCap = "square";
            g.beginPath();
            [ [ RX0, RY0, 1, 1 ], [ RX1, RY0, -1, 1 ], [ RX0, RY1, 1, -1 ], [ RX1, RY1, -1, -1 ] ].forEach((function(c) {
              g.moveTo(c[0], c[1] + c[3] * bk);
              g.lineTo(c[0], c[1]);
              g.lineTo(c[0] + c[2] * bk, c[1]);
            }));
            g.stroke();
            g.fillStyle = RED;
            para(g, RX0 - 2, RY0 - 24, 24, 18, 5);
            g.fill();
            g.font = "700 13px " + F.mo;
            g.fillStyle = PAPER;
            g.textBaseline = "middle";
            g.fillText("o", RX0 + 8, RY0 - 14.5);
            g.restore();
          }
          var ha = ease(seg(s, 2.4, 2.6)) * (1 - seg(s, T_SLASH, T_SLASH + .05));
          if (ha > 0) {
            var lk2 = easeIO(seg(s, T_LOCK - .25, T_LOCK + .05));
            var hx = lerp(RCX + Math.sin(s * 2.1) * (RX1 - RX0) * .28, BX, lk2), hy = lerp(RCY + Math.sin(s * 2.9 + 1) * (RY1 - RY0) * .28, BY, lk2);
            var hr = lerp(22, 13, lk2);
            g.save();
            g.globalAlpha = pa * ha;
            g.translate(hx, hy);
            g.rotate(Math.PI / 4 + s * (1 - lk2) * 2);
            g.strokeStyle = RED;
            g.lineWidth = 3;
            g.strokeRect(-hr, -hr, 2 * hr, 2 * hr);
            g.strokeStyle = PAPER;
            g.lineWidth = 1.5;
            g.strokeRect(-hr * .45, -hr * .45, hr * .9, hr * .9);
            g.restore();
          }
          if (s >= T_SLASH) {
            var sl = ease(seg(s, T_SLASH, T_SLASH + .1)), sw = 30 * (1 - .8 * ease(seg(s, T_SLASH + .1, T_SLASH + .6)));
            var ang = -24 * DEG, Lx = Math.cos(ang), Ly = Math.sin(ang), len = Pw * .75;
            var ax = BX - Lx * len / 2, ay = BY - Ly * len / 2, bx2 = ax + Lx * len * sl, by2 = ay + Ly * len * sl, nx = -Ly, ny = Lx;
            var sa = 1 - seg(s, T_SLASH + .45, T_SLASH + .7);
            if (sa > 0) {
              g.save();
              g.globalAlpha = pa * sa;
              g.fillStyle = PAPER;
              g.beginPath();
              g.moveTo(ax + nx * (sw / 2 + 4), ay + ny * (sw / 2 + 4));
              g.lineTo(bx2 + nx * 2, by2 + ny * 2);
              g.lineTo(ax - nx * (sw / 2 + 4), ay - ny * (sw / 2 + 4));
              g.closePath();
              g.fill();
              g.fillStyle = RED;
              g.beginPath();
              g.moveTo(ax + nx * sw / 2, ay + ny * sw / 2);
              g.lineTo(bx2, by2);
              g.lineTo(ax - nx * sw / 2, ay - ny * sw / 2);
              g.closePath();
              g.fill();
              g.restore();
            }
            var an = seg(s, T_ANS, T_ANS + .22);
            if (an > 0) {
              var size = clamp(Pw / 13, 34, 72), k2 = back(an);
              g.save();
              g.font = "400 " + size.toFixed(0) + "px " + F.an;
              var aw = g.measureText(L.ans).width + size * .6, ah = size * 1.25;
              var axp = clamp(BX + aw * .75 + 18, X0 + aw / 2 + 10, X0 + Pw - aw / 2 - 10), ayp = clamp(BY - ah * .9, Y0 + ah / 2 + 8, Y0 + Ph - ah / 2 - 8);
              g.globalAlpha = pa * Math.min(1, an * 3);
              g.strokeStyle = PAPER;
              g.lineWidth = 2.5;
              g.beginPath();
              g.moveTo(BX, BY);
              g.lineTo(axp - aw * .45, ayp + ah * .45);
              g.stroke();
              g.translate(axp, ayp);
              g.rotate(-6 * DEG);
              g.scale(lerp(2.1, 1, k2), lerp(2.1, 1, k2));
              g.fillStyle = INK;
              para(g, -aw / 2 + 7, -ah / 2 + 7, aw, ah, ah * .22);
              g.fill();
              g.fillStyle = RED;
              para(g, -aw / 2, -ah / 2, aw, ah, ah * .22);
              g.fill();
              g.fillStyle = PAPER;
              g.textAlign = "center";
              g.textBaseline = "middle";
              g.fillText(L.ans, ah * .11, 2);
              g.restore();
            }
          }
          g.restore();
        }
        var acts = [ [ "01  SEEN", "the frozen sensors read the image once", .25, 1.1 ], [ "02  MEASURED", "the writer never sees it; only the measured heights remain", 1.1, 1.95 ], [ "03  ASKED", "the program is written from the question alone", 1.95, T_SLASH - .02 ], [ "04  REVEALED", "the executor computes the answer from the layers", T_SLASH, 3.95 ] ];
        acts.forEach((function(a) {
          var al = Math.min(seg(s, a[2], a[2] + .12), 1 - seg(s, a[3] - .1, a[3]));
          tag(a[0], a[1], X0, Y0 - 22, al * words, seg(s, a[2], a[2] + .25));
        }));
        tiles.forEach((function(t) {
          var ti = 1.98 + t.i * .05, k = seg(s, ti, ti + .14);
          if (k <= 0 || words <= 0) return;
          g.save();
          g.globalAlpha = Math.min(1, k * 2.5) * words;
          g.translate(t.x, t.y);
          g.rotate(t.r);
          var z = lerp(1.9, 1, back(k));
          g.scale(z, z);
          g.fillStyle = t.bg;
          g.fillRect(-t.w / 2, -t.h / 2, t.w, t.h);
          if (t.bg === INK) {
            g.strokeStyle = PAPER;
            g.lineWidth = 1.5;
            g.strokeRect(-t.w / 2 + .75, -t.h / 2 + .75, t.w - 1.5, t.h - 1.5);
          }
          g.font = t.font;
          g.fillStyle = t.ink;
          g.textAlign = "center";
          g.textBaseline = "middle";
          g.fillText(t.word, 0, 1);
          g.restore();
        }));
        var pb = ease(seg(s, T_TYPE[0] - .12, T_TYPE[0] + .05)) * words;
        if (pb > 0) {
          var bw = progW + fs * 3;
          g.save();
          g.globalAlpha = pb;
          g.fillStyle = RED;
          para(g, cx - bw / 2 + 6, bandY + 6, bw, bandH, bandH * .35);
          g.fill();
          g.fillStyle = PAPER;
          para(g, cx - bw / 2 - 30 * (1 - pb), bandY, bw, bandH, bandH * .35);
          g.fill();
          var c = Math.floor(PLEN * seg(s, T_TYPE[0], T_TYPE[1])), x = cx - progW / 2 + bandH * .17, y = bandY + bandH / 2 + 1, left = c;
          g.font = monoF;
          g.textBaseline = "middle";
          PROG.forEach((function(t) {
            if (left <= 0) return;
            var part = t[0].slice(0, left);
            left -= part.length;
            g.fillStyle = t[1];
            g.fillText(part, x, y);
            x += g.measureText(part).width;
          }));
          if (s < T_TYPE[1] + .3 && Math.floor(s * 4) % 2 === 0) {
            g.fillStyle = RED;
            g.fillRect(x + 1, y - fs * .6, fs * .55, fs * 1.2);
          }
          g.restore();
        }
        if (s > T_SLASH && s < T_SLASH + .12) {
          g.fillStyle = "rgba(255,255,255," + (.22 * (1 - seg(s, T_SLASH, T_SLASH + .12))).toFixed(3) + ")";
          g.fillRect(0, 0, w, h);
        }
        if (fly >= 1 && !armed) {
          armed = true;
          arm();
        }
        if (wk < .2) {
          g.font = "400 15px " + F.an;
          g.textAlign = "center";
          g.fillStyle = "rgba(244,241,234,.5)";
          g.fillText(HINT.toUpperCase().split("").join(String.fromCharCode(8202)), cx, h - 26);
          g.textAlign = "left";
        }
        if (s < DUR) raf = requestAnimationFrame(frame); else finish();
      }
      SKIP.forEach((function(ev) {
        window.addEventListener(ev, finish, {
          capture: true,
          passive: true
        });
      }));
      endRun = finish;
      raf = requestAnimationFrame(frame);
    }
    title.addEventListener("click", (function() {
      window.scrollTo(0, 0);
      play();
    }));
    if (/[?&]still/.test(location.search)) {
      cv.classList.add("done");
      arm();
    } else window.addEventListener("load", (function() {
      setTimeout(play, 120);
    }));
  })();
  $("#costTable").innerHTML = D.cost.map((function(c) {
    return "<tr><td>" + c.stage + "</td><td>" + c.per + "</td></tr>";
  })).join("");
  $("#copyBib").addEventListener("click", (function() {
    var b = this;
    try {
      navigator.clipboard.writeText($("#bibText").textContent).then((function() {
        b.textContent = "Copied";
        setTimeout((function() {
          b.textContent = "Copy";
        }), 1400);
      }));
    } catch (e) {}
  }));
})();
