/*
  Shared page interactions (SPEC 7.3). Every page reads and navigates without this script.
  Elements are found by data attributes, never by class, so the markup can be restyled freely.
*/
(function () {
  "use strict";

  var doc = document;
  doc.documentElement.classList.add("js");

  /* Older profile links point at the full biography. */
  var bio = doc.getElementById("about");
  if (bio) {
    var openBio = function () {
      if (window.location.hash === "#about") { bio.open = true; }
    };
    window.addEventListener("hashchange", openBio);
    openBio();
  }

  /* 1. Mobile navigation toggle: [data-nav-toggle] controls the list named by aria-controls.
        The button is hidden in the HTML, so without this script the list is simply open. */
  var toggle = doc.querySelector("[data-nav-toggle]");
  if (toggle) {
    var isOpen = function () {
      return toggle.getAttribute("aria-expanded") === "true";
    };
    var setOpen = function (open) {
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    };
    toggle.hidden = false;
    setOpen(false);
    toggle.addEventListener("click", function () {
      setOpen(!isOpen());
    });
    doc.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && isOpen()) {
        setOpen(false);
        toggle.focus();
      }
    });
  }

  /* 2. Email reveal (SPEC 7.4). The address is split over data-user and data-domain and is put
        together only here. [data-email] gets a link with the address as its text;
        [data-email-link] keeps its content and only gets the address as its target. */
  var scheme = "mai" + "lto:";
  var address = function (el) {
    return el.getAttribute("data-user") + "@" + el.getAttribute("data-domain");
  };
  doc.querySelectorAll("[data-email]").forEach(function (el) {
    var link = doc.createElement("a");
    link.href = scheme + address(el);
    link.textContent = address(el);
    el.textContent = "";
    el.appendChild(link);
  });
  doc.querySelectorAll("[data-email-link]").forEach(function (el) {
    el.setAttribute("href", scheme + address(el));
  });

  /* 3. Copy button: [data-copy="id"] copies the text of the element with that id. */
  doc.querySelectorAll("[data-copy]").forEach(function (button) {
    var source = doc.getElementById(button.getAttribute("data-copy"));
    if (!source || !navigator.clipboard) {
      return;
    }
    var label = button.textContent;
    var timer = 0;
    button.hidden = false;
    button.addEventListener("click", function () {
      navigator.clipboard.writeText(source.textContent.trim() + "\n").then(function () {
        button.textContent = "Copied";
        clearTimeout(timer);
        timer = setTimeout(function () {
          button.textContent = label;
        }, 2000);
      });
    });
  });

  /* 4. Contents highlighting: in [data-toc], the link of the section being read gets
        aria-current="location". That is the last section whose heading has passed the reading
        line, which sits near the top of the window. Over the last screen of the page the line
        moves down to the bottom edge: a short closing section never reaches the top, and this
        way every section has its turn, the last one at the very end of the page.
        A section the reader has just gone to, by a contents link or by the address, is the
        current one while its heading is on screen, until the reader scrolls by hand. */
  var toc = doc.querySelector("[data-toc]");
  if (toc) {
    var entries = [];
    toc.querySelectorAll('a[href^="#"]').forEach(function (link) {
      var heading = doc.getElementById(decodeURIComponent(link.getAttribute("href").slice(1)));
      if (heading) {
        entries.push({ heading: heading, link: link });
      }
    });
    var current = null;
    var followed = null;
    var queued = false;
    var update = function () {
      queued = false;
      var view = window.innerHeight;
      var farthest = doc.documentElement.scrollHeight - view;
      var span = Math.min(view, farthest);
      var left = Math.max(farthest - window.scrollY, 0);
      var line = span > 0 && left < span ? 120 + (view - 120) * (1 - left / span) : 120;
      var active = null;
      entries.forEach(function (entry) {
        if (entry.heading.getBoundingClientRect().top <= line) {
          active = entry.link;
        }
      });
      if (followed) {
        var position = followed.heading.getBoundingClientRect().top;
        if (position > -2 && position < view) {
          active = followed.link;
        }
      }
      if (active !== current) {
        if (current) {
          current.removeAttribute("aria-current");
        }
        if (active) {
          active.setAttribute("aria-current", "location");
        }
        current = active;
      }
    };
    var later = function () {
      if (!queued) {
        queued = true;
        window.requestAnimationFrame(update);
      }
    };
    if (entries.length) {
      entries.forEach(function (entry) {
        if (window.location.hash === entry.link.getAttribute("href")) {
          followed = entry;
        }
        entry.link.addEventListener("click", function () {
          followed = entry;
          later();
        });
      });
      ["wheel", "touchmove", "keydown"].forEach(function (type) {
        window.addEventListener(type, function () {
          followed = null;
        }, { passive: true });
      });
      window.addEventListener("scroll", later, { passive: true });
      window.addEventListener("resize", later, { passive: true });
      update();
    }
  }

  /* 5. Math, on posts with math: true. The build wraps each formula in [data-math] with the TeX
        as its text, and the page loads KaTeX from its pinned URL. Until KaTeX has run, and
        whenever it cannot load, the TeX itself stays readable. */
  var renderMath = function () {
    if (!window.katex) {
      return;
    }
    doc.querySelectorAll("[data-math]").forEach(function (el) {
      var display = el.getAttribute("data-math") === "display";
      try {
        window.katex.render(el.textContent, el, { displayMode: display, throwOnError: false });
        el.removeAttribute("data-math");
      } catch (error) {
        /* Leave the TeX as it is. */
      }
    });
  };
  var katexScript = doc.querySelector("script[data-katex]");
  if (window.katex) {
    renderMath();
  } else if (katexScript) {
    katexScript.addEventListener("load", renderMath);
  }

  /* 6. The mark. img[data-logo] shows a Moebius strip at rest, drawn by tools/make_logo.py.
        Here the picture is swapped for a canvas on which the same strip turns: towards the
        pointer when the pointer comes near, steadily about its upright axis while its link is
        hovered or focused, with a flick when it is pressed, and once when a visit begins. The
        numbers are read from the picture's data attributes and the formulas mirror
        make_logo.py. Nothing is swapped for a reader who asks for reduced motion, and without
        this script the picture simply stays. */
  var mark = doc.querySelector("img[data-logo]");
  var calm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var surface = mark && !calm && window.requestAnimationFrame ? doc.createElement("canvas") : null;
  var pen = surface && surface.getContext ? surface.getContext("2d") : null;
  if (pen) {
    var value = function (name) {
      return mark.getAttribute("data-" + name);
    };
    var RADIUS = Number(value("radius"));
    var HALF = Number(value("half"));
    var YAW = Number(value("yaw"));
    var ELEV = Number(value("elev"));
    var SWAY = Number(value("sway"));
    var frameBox = value("box").split(" ").map(Number);
    var lightFrom = value("light-from").split(" ").map(Number);
    var PIECES = 48;
    var TURN = 2 * Math.PI;

    /* Thirty-two tones from shadow to light, and the edge colour. */
    var channels = function (hex) {
      return [1, 3, 5].map(function (at) {
        return parseInt(hex.slice(at, at + 2), 16);
      });
    };
    var shadow = channels(value("dark"));
    var bright = channels(value("light"));
    var tones = [];
    for (var tone = 0; tone < 32; tone++) {
      tones.push("rgb(" + shadow.map(function (from, at) {
        return Math.round(from + (bright[at] - from) * tone / 31);
      }).join(",") + ")");
    }
    var edgeColour = value("edge");

    /* The band is cut into pieces. For each one: its four corners on the page, how near it
       is, and how much light falls on it. The farthest piece is painted first. */
    var pieces = [];
    for (var piece = 0; piece < PIECES; piece++) {
      pieces.push({ depth: 0, tone: 0, xs: new Float32Array(4), ys: new Float32Array(4) });
    }
    var place = [0, 0, 0];
    var see = function (u, v, cy, sy, ce, se) {
      var twist = u / 2;
      var r = RADIUS + v * Math.cos(twist);
      var x = r * Math.cos(u);
      var y = v * Math.sin(twist);
      var z = r * Math.sin(u);
      var z1 = -x * sy + z * cy;
      place[0] = x * cy + z * sy;      /* right */
      place[1] = y * ce - z1 * se;     /* up */
      place[2] = y * se + z1 * ce;     /* towards the reader */
    };
    var scale = 1;
    var paint = function (yaw, elev) {
      var cy = Math.cos(yaw), sy = Math.sin(yaw), ce = Math.cos(elev), se = Math.sin(elev);
      var n, c;
      for (n = 0; n < PIECES; n++) {
        var u0 = TURN * n / PIECES;
        var u1 = TURN * (n + 1) / PIECES;
        var um = (u0 + u1) / 2;
        var item = pieces[n];
        var corners = [[u0, -HALF], [u0, HALF], [u1, HALF], [u1, -HALF]];
        var depth = 0;
        for (c = 0; c < 4; c++) {
          see(corners[c][0], corners[c][1], cy, sy, ce, se);
          item.xs[c] = place[0];
          item.ys[c] = -place[1];
          depth += place[2];
        }
        item.depth = depth / 4;
        see(u0, 0, cy, sy, ce, se);
        var px = place[0], py = place[1], pz = place[2];
        see(u1, 0, cy, sy, ce, se);
        var ax = place[0] - px, ay = place[1] - py, az = place[2] - pz;
        see(um, -HALF, cy, sy, ce, se);
        px = place[0];
        py = place[1];
        pz = place[2];
        see(um, HALF, cy, sy, ce, se);
        var bx = place[0] - px, by = place[1] - py, bz = place[2] - pz;
        var nx = ay * bz - az * by, ny = az * bx - ax * bz, nz = ax * by - ay * bx;
        var lit = Math.abs(nx * lightFrom[0] + ny * lightFrom[1] + nz * lightFrom[2]) / (Math.sqrt(nx * nx + ny * ny + nz * nz) || 1);
        item.tone = Math.round(31 * Math.min(1, Math.max(0, 0.08 + 0.95 * Math.pow(lit, 0.9))));
      }
      pieces.sort(function (one, other) {
        return one.depth - other.depth;
      });
      pen.setTransform(scale, 0, 0, scale, surface.width / 2, surface.height / 2);
      pen.clearRect(-frameBox[0], -frameBox[1], 2 * frameBox[0], 2 * frameBox[1]);
      pen.lineJoin = "round";
      pen.lineCap = "round";
      for (n = 0; n < PIECES; n++) {
        var part = pieces[n];
        pen.beginPath();
        pen.moveTo(part.xs[0], part.ys[0]);
        pen.lineTo(part.xs[1], part.ys[1]);
        pen.lineTo(part.xs[2], part.ys[2]);
        pen.lineTo(part.xs[3], part.ys[3]);
        pen.closePath();
        pen.fillStyle = tones[part.tone];
        pen.strokeStyle = tones[part.tone];
        pen.lineWidth = 0.35;
        pen.fill();
        pen.stroke();
        pen.beginPath();
        pen.moveTo(part.xs[0], part.ys[0]);
        pen.lineTo(part.xs[3], part.ys[3]);
        pen.moveTo(part.xs[1], part.ys[1]);
        pen.lineTo(part.xs[2], part.ys[2]);
        pen.strokeStyle = edgeColour;
        pen.lineWidth = 0.55;
        pen.stroke();
      }
    };

    /* The pose is the rest pose plus three parts: a steady turn (spin), a lean towards the
       pointer, and the unwinding with which a visit begins. At rest all three are zero. */
    var spin = 0;
    var speed = 0;
    var leanX = 0;
    var leanY = 0;
    var leanXTo = 0;
    var leanYTo = 0;
    var unwind = 0;
    var held = false;
    var running = false;
    var before = 0;
    var show = function () {
      paint(YAW + spin + leanX + unwind, ELEV + leanY);
    };
    var fit = function () {
      var shown = surface.getBoundingClientRect();
      var ratio = window.devicePixelRatio || 1;
      var high = Math.max(1, Math.round(shown.height * ratio));
      surface.height = high;
      surface.width = Math.round(high * frameBox[0] / frameBox[1]);
      scale = high / frameBox[1];
      show();
    };
    var frame = function (now) {
      var dt = Math.min((now - before) / 1000, 0.05);
      before = now;
      speed += ((held ? 1.75 : 0) - speed) * (1 - Math.exp(-dt * 4));
      spin += speed * dt;
      var rest = Math.round(spin / TURN) * TURN;
      if (!held && Math.abs(speed) < 0.9) {
        spin += (rest - spin) * (1 - Math.exp(-dt * 6));
      }
      var ease = 1 - Math.exp(-dt * 9);
      leanX += (leanXTo - leanX) * ease;
      leanY += (leanYTo - leanY) * ease;
      unwind *= Math.exp(-dt * 3);
      var settled = !held && Math.abs(speed) < 0.02 && Math.abs(spin - rest) < 0.002 && Math.abs(unwind) < 0.002 &&
        Math.abs(leanX - leanXTo) < 0.002 && Math.abs(leanY - leanYTo) < 0.002;
      if (settled) {
        spin = 0;
        speed = 0;
        unwind = 0;
        leanX = leanXTo;
        leanY = leanYTo;
        running = false;
      }
      show();
      if (running) {
        window.requestAnimationFrame(frame);
      }
    };
    var wake = function () {
      if (!running) {
        running = true;
        before = window.performance.now();
        window.requestAnimationFrame(frame);
      }
    };

    /* Swap the picture for the canvas. The canvas has the picture's classes and proportions,
       so the layout does not move. */
    surface.className = mark.className;
    surface.width = frameBox[0] * 4;
    surface.height = frameBox[1] * 4;
    surface.setAttribute("aria-hidden", "true");
    var link = mark.closest ? (mark.closest("a") || surface) : surface;
    mark.parentNode.replaceChild(surface, mark);
    fit();
    window.addEventListener("resize", fit, { passive: true });

    var hold = function () {
      held = true;
      wake();
    };
    var release = function () {
      held = false;
      wake();
    };
    link.addEventListener("focus", hold);
    link.addEventListener("blur", release);
    link.addEventListener("pointerdown", function () {
      speed += 7;
      wake();
    });
    if (window.matchMedia("(hover: hover) and (pointer: fine)").matches) {
      link.addEventListener("pointerenter", hold);
      link.addEventListener("pointerleave", release);
      doc.addEventListener("pointermove", function (event) {
        var shown = surface.getBoundingClientRect();
        var mx = event.clientX - (shown.left + shown.width / 2);
        var my = event.clientY - (shown.top + shown.height / 2);
        var far = Math.sqrt(mx * mx + my * my);
        var near = far > 280 ? 0 : (far < 40 ? 1 : 1 - (far - 40) / 240);
        near = near * near * (3 - 2 * near);
        /* Up to about 45 degrees round, and a little up or down, never past what the frame holds. */
        var toX = near * Math.max(-1, Math.min(1, mx / 150)) * 0.8;
        var toY = near * Math.max(-1, Math.min(1, my / 150)) * SWAY;
        if (Math.abs(toX - leanXTo) > 0.001 || Math.abs(toY - leanYTo) > 0.001) {
          leanXTo = toX;
          leanYTo = toY;
          wake();
        }
      }, { passive: true });
      doc.documentElement.addEventListener("pointerleave", function () {
        leanXTo = 0;
        leanYTo = 0;
        wake();
      });
    }
    try {
      if (!window.sessionStorage.getItem("mark-turned")) {
        window.sessionStorage.setItem("mark-turned", "1");
        unwind = -0.75 * TURN;
        wake();
      }
    } catch (error) {
      /* No storage: the mark starts at rest. */
    }
  }
})();
