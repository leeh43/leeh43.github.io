/*
  Interactive figures for posts and the featured board preview (SPEC 7.3 and 5.5).

  In a post, a figure is a data table inside <figure class="poster" data-figure="KIND">. This
  script draws a chart from the table, lets the reader point at any mark for its value, and
  keeps the table one click away. Without the script the table itself is the figure, so nothing
  here is needed to read the numbers. Labels are written with textContent, never as HTML.

  Kinds: matrix, bars, pairs, strip, shares, sequence, board. Colours are the site's tokens
  (docs/DESIGN.md).

  A figure in stages (bars over several columns, a board or a sequence) plays by itself while
  it is in view. The reader can pause it or pick a stage. A scan pauses for a selection
  or keyboard focus. Other staged plots also pause on hover. Reduced motion starts
  each figure paused at its resting stage.
*/
(function () {
  "use strict";

  var doc = document;
  var SVG = "http://www.w3.org/2000/svg";
  /* Read the six-digit hex values once. The label contrast calculation uses these too. */
  var palette = window.getComputedStyle(doc.documentElement);
  var INK = palette.getPropertyValue("--ink").trim();
  var SOFT = palette.getPropertyValue("--ink-soft").trim();
  var MUTED = palette.getPropertyValue("--ink-muted").trim();
  var LINE = palette.getPropertyValue("--line").trim();
  var PAPER = palette.getPropertyValue("--paper").trim();
  var ACCENT = palette.getPropertyValue("--accent").trim();
  var GREY = palette.getPropertyValue("--chart-neutral").trim();
  var HOLD = 3200;         /* ms a stage stays on while the figure plays */
  var HOLD_LAST = 5200;    /* the last stage stays longer before the figure starts again */
  var motion = window.matchMedia("(prefers-reduced-motion: reduce)");
  /* One hue, light to dark: magnitude in the matrix. */
  var RAMP = ["#ecf0ff", "#dbe4ff", "#c5d2fc", "#adbef7", "#94a9f0", "#778bd8", "#5367cc", ACCENT, palette.getPropertyValue("--accent-strong").trim()];
  /* One hue in ordered steps: the parts of a whole, and before and after. */
  var STEPS = { 2: [RAMP[5], ACCENT], 3: [RAMP[3], RAMP[5], ACCENT] };

  var svg = function (name, attrs, parent) {
    var node = doc.createElementNS(SVG, name);
    for (var key in attrs) {
      if (Object.prototype.hasOwnProperty.call(attrs, key)) {
        node.setAttribute(key, attrs[key]);
      }
    }
    if (parent) {
      parent.appendChild(node);
    }
    return node;
  };
  var html = function (name, className, text, parent) {
    var node = doc.createElement(name);
    if (className) {
      node.className = className;
    }
    if (text) {
      node.textContent = text;
    }
    if (parent) {
      parent.appendChild(node);
    }
    return node;
  };
  /* A touch emits pointerleave on release. Keep its readout until the next selection. */
  var onLeave = function (node, clear) {
    node.addEventListener("pointerleave", function (event) {
      if (event.pointerType !== "touch") { clear(); }
    });
  };
  var label = function (parent, x, y, text, attrs) {
    var node = svg("text", { x: x, y: y, fill: SOFT, "font-size": 13 }, parent);
    for (var key in attrs || {}) {
      if (Object.prototype.hasOwnProperty.call(attrs, key)) {
        node.setAttribute(key, attrs[key]);
      }
    }
    node.textContent = text;
    return node;
  };
  /* The first number in a cell. A percentage becomes a share between 0 and 1. A cell may add
     a note in brackets after its number, as in "0.0712 (+58%)": the note is kept as text. */
  var NUMBER = /[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?/;
  var NOTE = /\s*\(([^()]*)\)\s*$/;
  var number = function (text) {
    var plain = String(text).replace(/(\d),(?=\d{3}(?!\d))/g, "$1");
    var found = NUMBER.exec(plain);
    if (!found) {
      return null;
    }
    var value = parseFloat(found[0]);
    return /^\s*%/.test(plain.slice(found.index + found[0].length)) ? value / 100 : value;
  };
  var clean = function (node) {
    return node ? node.textContent.replace(/\s+/g, " ").trim() : "";
  };
  var luminance = function (hex) {
    var parts = [1, 3, 5].map(function (at) {
      var c = parseInt(hex.slice(at, at + 2), 16) / 255;
      return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2];
  };
  var onDark = function (hex) {
    var light = luminance(hex) + 0.05;
    return (luminance(PAPER) + 0.05) / light > light / (luminance(INK) + 0.05);
  };
  var ticks = function (low, high, count) {
    var raw = (high - low) / count;
    var power = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10));
    var unit = [1, 2, 2.5, 5, 10].map(function (m) { return m * power; }).filter(function (s) { return s >= raw; })[0];
    var out = [];
    for (var v = Math.ceil(low / unit - 1e-9) * unit; v <= high + 1e-9; v += unit) {
      out.push(Math.round(v * 1e6) / 1e6);
    }
    return out;
  };

  /* A table as data: its caption, its column names, and one entry for each row. For a board
     the table also names the groups its units fall into ("name:count|name:count") and gives a
     number for each unit, and each row gives the state of every unit as one letter. */
  var read = function (table) {
    var headers = [].slice.call(table.querySelectorAll("thead th"));
    var head = headers.map(clean);
    var list = function (name, split) {
      var text = table.getAttribute(name);
      return text ? text.split(split).map(function (part) { return part.trim(); }).filter(Boolean) : [];
    };
    return {
      name: table.getAttribute("data-name") || "",
      cover: table.getAttribute("data-cover"),
      title: clean(table.querySelector("caption")),
      corner: head[0] || "",
      cols: head.slice(1),
      stories: headers.slice(1).map(function (th) { return th.getAttribute("data-story"); }),
      groups: list("data-groups", "|").map(function (part) {
        var at = part.lastIndexOf(":");
        return { name: part.slice(0, at), size: parseInt(part.slice(at + 1), 10) || 0 };
      }),
      unitValues: list("data-values", /\s+/),
      rows: [].map.call(table.querySelectorAll("tbody tr"), function (row) {
        var cells = [].slice.call(row.children);
        var texts = cells.slice(1).map(clean);
        return {
          name: clean(cells[0]),
          story: row.getAttribute("data-story"),
          label: row.getAttribute("data-label"),
          main: row.hasAttribute("data-main"),
          states: row.getAttribute("data-states") || "",
          values: texts.map(number),
          texts: texts.map(function (text) { return text.replace(NOTE, ""); }),
          notes: texts.map(function (text) {
            var note = NOTE.exec(text);
            return note ? note[1] : "";
          })
        };
      })
    };
  };

  /* ---- The kinds. Each draws into `plot` at `width` px. `say` puts a sentence under the
          chart, `opt` holds the figure's data attributes and `stat` sets one large number
          above the chart. A kind may return the keys of its legend, and, when it has stages,
          their names with a function that shows one of them. ---- */

  var kinds = {};
  var clamp = function (x) { return Math.min(1, Math.max(0, x)); };
  var smooth = function (x) { x = clamp(x); return x * x * (3 - 2 * x); };

  /* Brief entrances for charts without playback. Readable immediately on focus,
     with reduced motion, and on subsequent visits to a diagram or its table. */
  var reveal = "IntersectionObserver" in window && new window.IntersectionObserver(function (entries, observer) {
    entries.forEach(function (entry) {
      if (!entry.isIntersecting) { return; }
      observer.unobserve(entry.target);
      entry.target.classList.add("poster__plot--seen");
    });
  }, { threshold: .25 });
  var entrance = function (node, delay, trace) {
    node.classList.add(trace ? "figure-trace" : "figure-rise");
    node.style.setProperty("--delay", Math.min(650, delay) + "ms");
  };

  /* matrix: rows against columns, one number in each cell, darker for more. Pointing at a
     cell also marks the cell the other way round, which is the point of a transfer matrix. */
  kinds.matrix = function (plot, data, width, say, opt) {
    var n = data.rows.length;
    var m = data.cols.length;
    var narrow = width < 520;
    var left = narrow ? 62 : 96;
    var top = narrow ? 50 : 56;
    var cellW = Math.min((width - left) / m, 84);
    var cellH = Math.max(30, Math.min(cellW * 0.62, 46));
    var height = top + n * cellH + 6;
    var root = svg("svg", { width: width, height: height, viewBox: "0 0 " + width + " " + height, role: "group", tabindex: 0,
      "aria-label": data.title + ". Use the arrow keys to move between cells." }, plot);
    var max = 0;
    data.rows.forEach(function (row) {
      row.values.forEach(function (value) { max = Math.max(max, value || 0); });
    });
    label(root, left + (m * cellW) / 2, 14, opt.colLabel || data.corner, { "text-anchor": "middle", fill: MUTED, "font-size": 12 });
    data.cols.forEach(function (col, c) {
      var words = col.split(" ");
      words.forEach(function (word, at) {
        label(root, left + c * cellW + cellW / 2, top - 8 - (words.length - 1 - at) * 14, word, { "text-anchor": "middle", "font-size": narrow ? 11 : 12.5 });
      });
    });
    if (opt.rowLabel) {
      label(root, 0, top - 8, opt.rowLabel, { fill: MUTED, "font-size": 12 });
    }
    var cells = [];
    data.rows.forEach(function (row, r) {
      label(root, left - 10, top + r * cellH + cellH / 2 + 4, row.name, { "text-anchor": "end", "font-size": narrow ? 11 : 12.5 });
      cells.push([]);
      row.values.forEach(function (value, c) {
        var shade = RAMP[Math.max(0, Math.min(RAMP.length - 1, Math.round(((value || 0) / (max || 1)) * (RAMP.length - 1))))];
        var group = svg("g", {}, root);
        var rect = svg("rect", { x: left + c * cellW + 1, y: top + r * cellH + 1, width: cellW - 2, height: cellH - 2, rx: 4, fill: shade }, group);
        label(group, left + c * cellW + cellW / 2, top + r * cellH + cellH / 2 + 4.5, row.texts[c],
          { "text-anchor": "middle", fill: onDark(shade) ? PAPER : INK, "font-size": narrow ? 11.5 : 13, "font-family": "var(--font-mono)" });
        entrance(group, Math.abs(c - r) * 95);
        cells[r].push({ group: group, rect: rect });
        group.addEventListener("pointerenter", function () { pick(r, c); });
        group.addEventListener("pointerdown", function () { pick(r, c); });
      });
    });
    var at = null;
    var pick = function (r, c) {
      at = r === null ? null : [r, c];
      cells.forEach(function (line, i) {
        line.forEach(function (cell, j) {
          var here = at && i === r && j === c;
          var mirror = at && n === m && i === c && j === r && r !== c;
          cell.group.setAttribute("opacity", !at || here || mirror ? 1 : 0.45);
          cell.rect.setAttribute("stroke", here || mirror ? INK : "none");
          cell.rect.setAttribute("stroke-width", here ? 2 : 1.5);
          cell.rect.setAttribute("stroke-dasharray", mirror ? "4 3" : "none");
        });
      });
      if (!at) {
        say("");
        return;
      }
      var text = (opt.colLabel || "Column") + " " + data.cols[c] + ", " + (opt.rowLabel || "row").toLowerCase() + " " + data.rows[r].name + ": " + data.rows[r].texts[c] + ".";
      if (n === m && r !== c) {
        text += " The other way round: " + data.rows[c].texts[r] + ".";
      }
      say(text);
    };
    onLeave(root, function () { pick(null); });
    root.addEventListener("keydown", function (event) {
      var move = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[event.key];
      if (!move) {
        return;
      }
      event.preventDefault();
      var from = at || [0, 0];
      pick(Math.max(0, Math.min(n - 1, from[0] + (at ? move[0] : 0))), Math.max(0, Math.min(m - 1, from[1] + (at ? move[1] : 0))));
    });
    root.addEventListener("blur", function () { pick(null); });
  };

  /* bars: one number for each row. With one column of numbers it is a bar from zero with the
     number at its tip. With several columns each column is a stage, and the marks move from
     one stage to the next on a scale that stays the same. A row marked data-main is drawn in
     the accent and the others in grey. When data-min is above zero a bar would lie about the
     size of the differences, so the mark is a dot: position carries the value, not length.
     With data-span the scale of a stage is a window of that width around the values of the
     stage: every stage is magnified by the same amount, and the numbers on the scale change. */
  kinds.bars = function (plot, data, width, say, opt) {
    var narrow = width < 520;
    var staged = data.cols.length > 1;
    var windowed = opt.span !== null && opt.span > 0;
    var dotted = windowed || (opt.min !== null && opt.min > 0);
    var marked = data.rows.some(function (row) { return row.main; });
    var noted = data.rows.some(function (row) { return row.notes.some(Boolean); });
    var longest = Math.max.apply(null, data.rows.map(function (row) { return row.name.length; }));
    var ranked = staged && opt.rank;
    var stacked = narrow && longest > 10;               /* a long name goes above its mark */
    var left = stacked ? (dotted ? 16 : 0) : Math.max(narrow ? 84 : 120, Math.min(170, 26 + longest * 7.2));
    var right = noted ? 104 : 58;
    if (ranked && !stacked) { left += 28; }
    var rowH = stacked ? 50 : ranked ? 47 : 34;
    var body = data.rows.length * rowH;
    var all = [];
    data.rows.forEach(function (row) {
      row.values.forEach(function (value) {
        if (value !== null) {
          all.push(value);
        }
      });
    });
    var low = dotted && !windowed ? opt.min : 0;
    var high = opt.max !== null ? opt.max : Math.max.apply(null, all);
    var marks;
    if (windowed) {
      var unit = opt.span / 4;
      marks = [0, 1, 2, 3, 4].map(function (k) { return k * unit; });
      high = opt.span;
    } else {
      marks = ticks(low, high, dotted ? (narrow ? 4 : 6) : (narrow ? 3 : 4));
      if (!dotted && marks[marks.length - 1] < high) {
        marks.push(Math.round((marks[marks.length - 1] + (marks[1] - marks[0])) * 1e6) / 1e6);   /* the scale ends on a tick past the longest bar */
      }
      low = Math.min(low, marks[0]);
      high = Math.max(high, marks[marks.length - 1]);
    }
    /* Where the scale of a stage starts. It moves only when the scale is a window. */
    var starts = data.cols.map(function (col, c) {
      if (!windowed) {
        return low;
      }
      var values = data.rows.map(function (row) { return row.values[c]; }).filter(function (value) { return value !== null; });
      var least = Math.min.apply(null, values);
      var most = Math.max.apply(null, values);
      var unit = opt.span / 4;
      return Math.round(Math.floor((least - (opt.span - (most - least)) / 2) / unit + 1e-9) * unit * 1e6) / 1e6;
    });
    var places = Math.max.apply(null, marks.concat(starts).map(function (value) { return (String(Math.round(value * 1e6) / 1e6).split(".")[1] || "").length; }));
    var x = function (value, c) { return left + ((value - starts[c]) / (high - low)) * (width - left - right); };
    var root = svg("svg", { width: width, height: body + 30, viewBox: "0 0 " + width + " " + (body + 30), role: "img", "aria-label": data.title }, plot);
    var scale = marks.map(function (value) {
      var at = x(windowed ? value + starts[0] : value, 0);
      if (stacked) {
        data.rows.forEach(function (row, r) {       /* beside the marks only, not through the names above them */
          svg("line", { x1: at, x2: at, y1: r * rowH + 22, y2: r * rowH + 48, stroke: LINE }, root);
        });
      } else {
        svg("line", { x1: at, x2: at, y1: 0, y2: body, stroke: LINE }, root);
      }
      return label(root, at, body + 18, "", { "text-anchor": "middle", fill: MUTED, "font-size": 12, "font-family": "var(--font-mono)" });
    });
    if (ranked) {
      for (var rank = 0; rank < data.rows.length; rank++) {
        label(root, 0, rank * rowH + (stacked ? 16 : rowH / 2 + 4), String(rank + 1),
          { "font-family": "var(--font-mono)", fill: MUTED, "font-size": 12 });
      }
    }
    var column = 0;                                                  /* the stage that is drawn */
    var drawn = data.rows.map(function () { return left; });         /* where each mark is now, in px */
    var parts = data.rows.map(function (row, r) {
      var mid = r * rowH + (stacked ? 35 : rowH / 2);
      var group = svg("g", {}, root);
      var weight = { fill: row.main ? INK : SOFT, "font-weight": row.main ? 600 : 400 };
      svg("rect", { x: 0, y: r * rowH, width: width, height: rowH, fill: "transparent" }, group);
      if (stacked) {
        label(group, ranked ? 19 : 0, r * rowH + 16, row.name, weight);
      } else {
        weight["text-anchor"] = "end";
        weight["font-size"] = narrow ? 12 : 13;
        label(group, left - (dotted ? 14 : 10), mid + 4.5, row.name, weight);
      }
      var colour = marked && !row.main ? GREY : ACCENT;
      if (ranked) {
        group.setAttribute("class", "ranked-row");
        svg("line", { x1: left, x2: width - right, y1: mid, y2: mid, stroke: LINE, "stroke-width": 1.5 }, group);
      }
      var part = {
        offset: 0,
        halo: ranked ? svg("circle", { cy: mid, r: 12, fill: colour, opacity: .17 }, group) : null,
        group: group,
        mid: mid,
        mark: dotted ? svg("circle", { cy: mid, r: 6.5, fill: colour, stroke: PAPER, "stroke-width": 2 }, group) : svg("path", { fill: colour }, group),
        value: label(group, 0, mid + 4.5, "", { fill: INK, "font-family": "var(--font-mono)" }),
        note: label(group, 0, mid + 4.5, "", { fill: MUTED, "font-size": 12, "font-family": "var(--font-mono)" })
      };
      var on = function () {
        parts.forEach(function (other, i) { other.group.setAttribute("opacity", i === r ? 1 : 0.45); });
        say(row.name + (staged ? ", " + data.cols[column] : "") + ": " + row.texts[column] + (opt.unit ? " " + opt.unit : "") + (row.notes[column] ? " (" + row.notes[column] + ")" : "") + ".");
      };
      group.addEventListener("pointerenter", on);
      group.addEventListener("pointerdown", on);
      return part;
    });
    var place = function (r, tip) {
      var part = parts[r];
      if (dotted) {
        if (part.halo) { part.halo.setAttribute("cx", tip); }
        part.mark.setAttribute("cx", tip);
        tip += 13;
      } else {
        var w = Math.max(2, tip - left);
        var e = Math.min(4, w / 2);
        part.mark.setAttribute("d", "M" + left + " " + (part.mid - 9) + "h" + (w - e) + "a" + e + " " + e + " 0 0 1 " + e + " " + e + "v" + (18 - 2 * e) + "a" + e + " " + e + " 0 0 1-" + e + " " + e + "h-" + (w - e) + "z");
        tip = left + w + 8;
      }
      part.value.setAttribute("x", tip);
      part.note.setAttribute("x", tip + part.value.textContent.length * 7.85 + 7);
    };
    var frame = 0;
    var show = function (c, animate) {
      column = c;
      var from = drawn.slice();
      var order = parts.map(function (part, i) { return i; });
      if (ranked) { order.sort(function (a, b) { return data.rows[b].values[c] - data.rows[a].values[c]; }); }
      var oldOffsets = parts.map(function (part) { return part.offset; });
      var to = data.rows.map(function (row) { return row.values[c] === null ? left : x(row.values[c], c); });
      parts.forEach(function (part, r) {
        part.value.textContent = data.rows[r].texts[c];
        part.note.textContent = data.rows[r].notes[c];
      });
      scale.forEach(function (node, k) {
        var value = marks[k] + (windowed ? starts[c] : 0);
        node.textContent = value === 0 ? "0" : value.toFixed(places);
      });
      window.cancelAnimationFrame(frame);
      var started = null;
      var step = function (now) {
        if (started === null) {
          started = now;
        }
        var u = animate ? Math.min(1, (now - started) / (ranked ? 1050 : 650)) : 1;
        var eased = u < 0.5 ? 2 * u * u : 1 - Math.pow(2 - 2 * u, 2) / 2;
        drawn = from.map(function (value, r) { return value + (to[r] - value) * eased; });
        drawn.forEach(function (value, r) {
          place(r, value);
          if (ranked) {
            var part = parts[r];
            var target = (order.indexOf(r) - r) * rowH;
            part.offset = oldOffsets[r] + (target - oldOffsets[r]) * eased;
            part.group.setAttribute("transform", "translate(0 " + part.offset + ")");
          }
        });
        frame = u < 1 ? window.requestAnimationFrame(step) : 0;
      };
      if (animate) {
        frame = window.requestAnimationFrame(step);
      } else {
        step(0);
      }
    };
    onLeave(root, function () {
      parts.forEach(function (part) { part.group.setAttribute("opacity", 1); });
      say("");
    });
    if (!staged) {
      show(0, false);
      parts.forEach(function (part, i) { entrance(part.group, i * 75, true); });
      return {};
    }
    return {
      stages: data.cols,
      stories: data.stories,
      show: show,
      stop: function () { window.cancelAnimationFrame(frame); },
      finish: function (c) { if (frame) { show(c, false); } }
    };
  };

  /* A moving cursor across a set of aligned histories. Columns are discrete
     checkpoints. The line joins measurements, but labels only show source cells. */
  var historyId = 0;
  var historyPlot = function (plot, data, width, say) {
    var narrow = width < 575;
    var left = narrow ? 18 : 146;
    var right = width - (narrow ? 20 : 143);
    var rowH = narrow ? 86 : 69;
    var top = narrow ? 31 : 9;
    var bottom = rowH * data.rows.length;
    var root = svg("svg", { "class": "history", viewBox: "0 0 " + width + " " + (bottom + 32),
      width: width, height: bottom + 32, role: "img", "aria-label": data.title }, plot);
    var max = Math.max.apply(null, data.rows.reduce(function (values, row) { return values.concat(row.values); }, []));
    var x = function (c) { return left + c * (right - left) / (data.cols.length - 1); };
    var id = "history-" + (++historyId);
    var clip = svg("clipPath", { id: id }, svg("defs", {}, root));
    var mask = svg("rect", { height: bottom }, clip);
    var axis = data.cols.map(function (col, c) {
      if (!narrow) {
        svg("line", { x1: x(c), x2: x(c), y1: 0, y2: bottom, stroke: LINE, "stroke-dasharray": "3 4" }, root);
      }
      return label(root, x(c), bottom + 21, col, { "text-anchor": "middle", fill: MUTED });
    });
    var current = 0;
    var rows = data.rows.map(function (row, r) {
      var base = (r + 1) * rowH - 7;
      var y = function (v) { return base - v / max * (rowH - top - 11); };
      var tone = row.main ? ACCENT : SOFT;
      var group = svg("g", {}, root);
      svg("rect", { width: width, height: rowH, y: r * rowH, fill: "transparent" }, group);
      var mid = r * rowH + (narrow ? 17 : rowH / 2 + 4);
      label(group, 0, mid, row.name, { "font-size": narrow ? 12.5 : 15, "font-weight": row.main ? 600 : 500, fill: tone });
      var value = label(group, width - 1, mid, "", { "text-anchor": "end", "font-family": "var(--font-mono)",
        "font-size": narrow ? 12 : 14, "font-weight": row.main ? 600 : 500, fill: tone });
      var path = row.values.map(function (v, c) { return (c ? "L" : "M") + x(c) + " " + y(v); }).join(" ");
      svg("path", { d: path, fill: "none", stroke: "var(--line-strong)", "stroke-width": 1.5, "stroke-dasharray": "4 4" }, group);
      svg("line", { x1: left, x2: right, y1: base, y2: base, stroke: LINE }, group);
      var drawn = svg("g", { "clip-path": "url(#" + id + ")" }, group);
      svg("path", { d: path + "L" + right + " " + base + "H" + left + "Z", fill: tone, opacity: row.main ? .15 : .06 }, drawn);
      svg("path", { d: path, fill: "none", stroke: tone, "stroke-width": row.main ? 3 : 2, "stroke-linejoin": "round" }, drawn);
      var dots = row.values.map(function (v, c) {
        return svg("circle", { cx: x(c), cy: y(v), r: 3.5, stroke: PAPER, "stroke-width": 1.5 }, group);
      });
      var cursor = svg("g", {}, group);
      svg("line", { y1: r * rowH + top - 4, y2: base, stroke: tone, opacity: .65 }, cursor);
      var pulse = svg("circle", { r: 10, fill: tone, opacity: .16 }, cursor);
      var dot = svg("circle", { r: 5, stroke: PAPER, "stroke-width": 1.5, fill: tone }, cursor);
      var inspect = function () {
        rows.forEach(function (other, i) { other.group.setAttribute("opacity", i === r ? 1 : .4); });
        say(row.name + " at " + data.cols[current] + ". " + row.texts[current] + (row.notes[current] ? " (" + row.notes[current] + ")" : "") + ".");
      };
      group.addEventListener("pointerenter", inspect);
      group.addEventListener("pointerdown", inspect);
      return { group: group, move: function (pos) {
        var i = Math.floor(pos);
        var h = y(row.values[i]) + (y(row.values[Math.ceil(pos)]) - y(row.values[i])) * (pos - i);
        cursor.setAttribute("transform", "translate(" + x(pos) + " 0)");
        pulse.setAttribute("cy", h);
        dot.setAttribute("cy", h);
      }, select: function (c) {
        value.textContent = row.texts[c] + (row.notes[c] ? " (" + row.notes[c] + ")" : "");
        dots.forEach(function (point, i) { point.setAttribute("fill", i <= c ? tone : GREY); });
      } };
    });
    onLeave(root, function () {
      rows.forEach(function (row) { row.group.setAttribute("opacity", 1); });
      say("");
    });
    var frame = 0;
    var stop = function () { window.cancelAnimationFrame(frame); frame = 0; };
    var show = function (c, animate) {
      stop();
      var last = current;
      current = c;
      rows.forEach(function (row) { row.select(c); });
      axis.forEach(function (tick, i) {
        tick.setAttribute("fill", i === c ? ACCENT : MUTED);
        tick.setAttribute("font-weight", i === c ? 600 : 400);
      });
      var start = window.performance.now();
      var draw = function (now) {
        var u = animate && c > last ? clamp((now - start) / 1080) : 1;
        var pos = last + (c - last) * smooth(u);
        mask.setAttribute("width", x(pos));
        rows.forEach(function (row) { row.move(pos); });
        frame = u === 1 ? 0 : window.requestAnimationFrame(draw);
      };
      draw(start);
    };
    return { stages: data.cols, stories: data.stories, show: show, stop: stop,
      finish: function (c) { if (frame) { show(c, false); } } };
  };

  /* pairs: two numbers for each row, before and after, as two dots on one scale. Position,
     not length, carries the value, so the scale may start above zero; it says so. */
  kinds.pairs = function (plot, data, width, say, opt) {
    var narrow = width < 520;
    var left = narrow ? 96 : 150;
    var right = 54;
    var rowH = 38;
    var all = [];
    data.rows.forEach(function (row) { all = all.concat(row.values.slice(0, 2)); });
    var low = opt.min !== null ? opt.min : Math.min.apply(null, all);
    var high = opt.max !== null ? opt.max : Math.max.apply(null, all);
    var marks = ticks(low, high, narrow ? 4 : 6);
    low = Math.min(low, marks[0]);
    high = Math.max(high, marks[marks.length - 1]);
    var x = function (value) { return left + ((value - low) / (high - low)) * (width - left - right); };
    var height = data.rows.length * rowH + 34;
    var root = svg("svg", { width: width, height: height, viewBox: "0 0 " + width + " " + height, role: "img", "aria-label": data.title }, plot);
    marks.forEach(function (value) {
      svg("line", { x1: x(value), x2: x(value), y1: 0, y2: data.rows.length * rowH, stroke: LINE }, root);
      label(root, x(value), data.rows.length * rowH + 18, value.toFixed(2), { "text-anchor": "middle", fill: MUTED, "font-size": 12, "font-family": "var(--font-mono)" });
    });
    var colours = STEPS[2];
    var groups = data.rows.map(function (row, r) {
      var y = r * rowH + rowH / 2;
      var group = svg("g", {}, root);
      svg("rect", { x: 0, y: r * rowH, width: width, height: rowH, fill: "transparent" }, group);
      entrance(group, r * 80, true);
      label(group, left - 14, y + 4.5, row.name, { "text-anchor": "end", "font-size": narrow ? 12 : 13 });
      svg("line", { x1: x(row.values[0]), x2: x(row.values[1]), y1: y, y2: y, stroke: GREY, "stroke-width": 2 }, group);
      row.values.slice(0, 2).forEach(function (value, s) {
        svg("circle", { cx: x(value), cy: y, r: 6.5, fill: colours[s], stroke: PAPER, "stroke-width": 2 }, group);
      });
      label(group, x(Math.max(row.values[0], row.values[1])) + 12, y + 4.5, row.texts[1], { fill: INK, "font-family": "var(--font-mono)" });
      var on = function () {
        groups.forEach(function (other, i) { other.setAttribute("opacity", i === r ? 1 : 0.4); });
        say(row.name + ": " + data.cols[0].toLowerCase() + " " + row.texts[0] + ", " + data.cols[1].toLowerCase() + " " + row.texts[1] + ".");
      };
      group.addEventListener("pointerenter", on);
      group.addEventListener("pointerdown", on);
      return group;
    });
    onLeave(root, function () {
      groups.forEach(function (group) { group.setAttribute("opacity", 1); });
      say("");
    });
    return { keys: data.cols.slice(0, 2).map(function (name, s) { return { name: name, colour: colours[s], shape: "dot" }; }) };
  };

  /* strip: many rows measured in the same few columns. Every row is a grey dot in each column;
     the row marked data-main is drawn in the accent with its line. Pointing at any dot picks
     out that row across all columns. */
  kinds.strip = function (plot, data, width, say, opt) {
    var narrow = width < 520;
    var left = 44;
    var right = 14;
    var top = 16;
    var bottom = 46;
    var height = narrow ? 300 : 340;
    var m = data.cols.length;
    var band = (width - left - right) / m;
    var y = function (value) { return top + (1 - value) * (height - top - bottom); };
    var xc = function (c) { return left + band * c + band / 2; };
    var root = svg("svg", { width: width, height: height, viewBox: "0 0 " + width + " " + height, role: "img", "aria-label": data.title }, plot);
    [0, 0.25, 0.5, 0.75, 1].forEach(function (value) {
      svg("line", { x1: left, x2: width - right, y1: y(value), y2: y(value), stroke: LINE }, root);
      label(root, left - 8, y(value) + 4, Math.round(value * 100) + "%", { "text-anchor": "end", fill: MUTED, "font-size": 12, "font-family": "var(--font-mono)" });
    });
    data.cols.forEach(function (col, c) {
      label(root, xc(c), height - bottom + 20, col, { "text-anchor": "middle", "font-size": narrow ? 11.5 : 13 });
    });
    if (opt.axis) {
      label(root, left + (width - left - right) / 2, height - 6, opt.axis, { "text-anchor": "middle", fill: MUTED, "font-size": 12 });
    }
    var others = data.rows.filter(function (row) { return !row.main; });
    var main = data.rows.filter(function (row) { return row.main; })[0];
    var spread = Math.min(7, (band - 30) / others.length);
    var dotX = function (c, i) { return xc(c) + (i - (others.length - 1) / 2) * spread; };
    var trace = svg("path", { d: "", fill: "none", stroke: INK, "stroke-width": 1.5, opacity: 0 }, root);
    var layer = svg("g", {}, root);
    var dots = others.map(function (row, i) {
      return row.values.map(function (value, c) {
        return svg("circle", { cx: dotX(c, i), cy: y(value), r: 4.5, fill: GREY, stroke: PAPER, "stroke-width": 1.5 }, layer);
      });
    });
    if (main) {
      svg("path", { d: main.values.map(function (value, c) { return (c ? "L" : "M") + xc(c) + " " + y(value); }).join(""), fill: "none", stroke: ACCENT, "stroke-width": 2, "stroke-linejoin": "round" }, root);
      entrance(root.lastChild, 120, true);
      main.values.forEach(function (value, c) {
        var mark = svg("g", {}, root);
        entrance(mark, 100 + c * 115);
        svg("circle", { cx: xc(c), cy: y(value), r: 6.5, fill: ACCENT, stroke: PAPER, "stroke-width": 2 }, mark);
        label(mark, xc(c), y(value) - 13, Math.round(value * 100) + "%", { "text-anchor": "middle", fill: INK, "font-size": 12.5, "font-weight": 600, "font-family": "var(--font-mono)" });
      });
    }
    var describe = function (row) {
      return row.name + ": " + row.values.map(function (value, c) { return data.cols[c] + " " + Math.round(value * 100) + "%"; }).join(", ") + ".";
    };
    var pick = function (i) {
      dots.forEach(function (set, j) {
        set.forEach(function (dot) {
          dot.setAttribute("fill", j === i ? INK : GREY);
          dot.setAttribute("r", j === i ? 5.5 : 4.5);
          dot.setAttribute("opacity", i === null || j === i ? 1 : 0.4);
        });
      });
      if (i === null) {
        trace.setAttribute("opacity", 0);
        say(main ? describe(main) : "");
        return;
      }
      trace.setAttribute("d", others[i].values.map(function (value, c) { return (c ? "L" : "M") + dotX(c, i) + " " + y(value); }).join(""));
      trace.setAttribute("opacity", 1);
      dots[i].forEach(function (dot) { layer.appendChild(dot); });
      say(describe(others[i]));
    };
    /* A dot is small: the nearest one to the pointer, within reach, is the one picked. */
    var nearest = function (event) {
      var box = root.getBoundingClientRect();
      var px = event.clientX - box.left;
      var py = event.clientY - box.top;
      var best = null;
      var bestD = 26 * 26;
      others.forEach(function (row, i) {
        row.values.forEach(function (value, c) {
          var dx = dotX(c, i) - px;
          var dy = y(value) - py;
          if (dx * dx + dy * dy < bestD) {
            bestD = dx * dx + dy * dy;
            best = i;
          }
        });
      });
      pick(best);
    };
    root.addEventListener("pointermove", nearest);
    root.addEventListener("pointerdown", nearest);
    onLeave(root, function () { pick(null); });
    pick(null);
    var keys = [{ name: opt.others || "Others", colour: GREY, shape: "dot" }];
    if (main) {
      keys.unshift({ name: main.name, colour: ACCENT, shape: "dot" });
    }
    return { keys: keys, rest: main ? describe(main) : "" };
  };

  /* shares: each row is one whole, split into the parts named by the columns. */
  kinds.shares = function (plot, data, width, say) {
    var rowH = 58;
    var height = data.rows.length * rowH;
    var colours = STEPS[data.cols.length] || STEPS[3];
    var root = svg("svg", { width: width, height: height, viewBox: "0 0 " + width + " " + height, role: "img", "aria-label": data.title }, plot);
    var parts = [];
    data.rows.forEach(function (row, r) {
      var total = row.values.reduce(function (sum, value) { return sum + (value || 0); }, 0) || 1;
      label(root, 0, r * rowH + 15, row.name, { fill: row.main ? INK : SOFT, "font-weight": row.main ? 600 : 400 });
      var x = 0;
      row.values.forEach(function (value, c) {
        var w = ((value || 0) / total) * width;
        if (w <= 0.5) {
          return;
        }
        var group = svg("g", {}, root);
        svg("rect", { x: x + 1, y: r * rowH + 22, width: Math.max(1, w - 2), height: 28, rx: 4, fill: colours[c] }, group);
        var text = Math.round(((value || 0) / total) * 100) + "%";
        if (w > 44) {
          label(group, x + 9, r * rowH + 41, text, { fill: onDark(colours[c]) ? PAPER : INK, "font-size": 12.5, "font-family": "var(--font-mono)" });
        }
        entrance(group, r * 140 + c * 90, true);
        parts.push(group);
        var on = function () {
          parts.forEach(function (other) { other.setAttribute("opacity", other === group ? 1 : 0.45); });
          say(row.name + ": " + data.cols[c].toLowerCase() + " " + text + ".");
        };
        group.addEventListener("pointerenter", on);
        group.addEventListener("pointerdown", on);
        x += w;
      });
    });
    onLeave(root, function () {
      parts.forEach(function (group) { group.setAttribute("opacity", 1); });
      say("");
    });
    return { keys: data.cols.map(function (name, c) { return { name: name, colour: colours[c], shape: "box" }; }) };
  };

  /* Trace a short exchange. The order comes from the rows. The bends are
     equally spaced for legibility and carry no timing or magnitude information. */
  kinds.sequence = function (plot, data, width, say, opt) {
    var narrow = width < 520;
    var height = narrow ? 188 : 216;
    var margin = narrow ? 32 : 56;
    var pitch = (width - 2 * margin) / (data.rows.length - 1);
    var root = svg("svg", { width: width, height: height, viewBox: "0 0 " + width + " " + height,
      role: "img", "aria-label": data.title, "text-anchor": "middle" }, plot);
    var nodes = svg("g", {});
    var path = "";
    var points = data.rows.map(function (row, i) {
      var x = margin + i * pitch;
      var y = i % 2 ? height - 58 : 58;
      var mid = x - pitch / 2;
      path += i ? " C" + mid + " " + (height - y) + " " + mid + " " + y + " " : "M";
      path += x + " " + y;
      var node = svg("g", { "class": row.main ? "exchange__step exchange__step--key" : "exchange__step", transform: "translate(" + x + " " + y + ")" }, nodes);
      svg("circle", { r: 13, "class": "exchange__halo" }, node);
      svg("circle", { r: 6, "class": "exchange__point" }, node);
      label(node, 0, i % 2 ? 29 : -18, row.name, { "font-size": narrow ? 13 : 17, "font-weight": 600, fill: "currentColor" });
      label(node, 0, i % 2 ? 47 : -39, row.texts[0], { "font-size": narrow ? 12 : 14, fill: MUTED });
      node.addEventListener("pointerenter", function () { say(row.texts[1]); });
      node.addEventListener("click", function () { opt.choose(i); });
      onLeave(node, function () { say(""); });
      return node;
    });
    svg("path", { d: path, fill: "none", stroke: LINE, "stroke-width": 2 }, root);
    var line = svg("path", { d: path, fill: "none", stroke: ACCENT, "stroke-width": 2.5,
      pathLength: 1, "stroke-dasharray": 1 }, root);
    var packet = svg("g", { "pointer-events": "none", opacity: 0 }, root);
    svg("circle", { r: 13, fill: ACCENT, opacity: .2 }, packet);
    svg("circle", { r: 6, fill: ACCENT, stroke: PAPER, "stroke-width": 2 }, packet);
    var length = line.getTotalLength();
    var flight = 0;
    var stop = function () {
      window.cancelAnimationFrame(flight);
      packet.setAttribute("opacity", 0);
      line.classList.remove("exchange__trace");
    };
    root.appendChild(nodes);
    return {
      stages: data.rows.map(function (row) { return row.name; }),
      embeddedLabels: true,
      stories: data.rows.map(function (row) { return row.texts[1]; }),
      stop: stop, finish: stop,
      show: function (stage, animate) {
        stop();
        if (animate && stage > 0) {
          var start = window.performance.now();
          line.classList.add("exchange__trace");
          var fly = function (now) {
            var u = clamp((now - start) / 1100);
            var point = line.getPointAtLength(length * (stage - 1 + smooth(u)) / (points.length - 1));
            packet.setAttribute("transform", "translate(" + point.x + " " + point.y + ")");
            packet.setAttribute("opacity", Math.min(1, (1 - u) * 6));
            if (u < 1) { flight = window.requestAnimationFrame(fly); }
          };
          fly(start);
        }
        line.style.strokeDashoffset = 1 - stage / (points.length - 1);
        points.forEach(function (node, i) {
          node.classList.toggle("is-past", i < stage);
          node.classList.toggle("is-current", i === stage);
        });
      }
    };
  };
  kinds.sequence.check = function (data) {
    return data.cols.length === 2 && data.rows.length >= 2 && data.rows.length <= 5 &&
      data.rows.every(function (row) { return row.name && row.texts[0] && row.texts[1]; });
  };

  /* A unit keeps its index in both views and at every stage. */
  var boardDetail = function (data, opt, i) {
    var value = data.unitValues[i];
    var what = (value ? value + (opt.valueUnit ? " " + opt.valueUnit : "") + " " : "") + (opt.item || "unit");
    return what.charAt(0).toUpperCase() + what.slice(1) + ". " + data.rows.map(function (row) {
      return (row.label || row.name) + ": " + data.cols[row.states.charCodeAt(i) - 97].toLowerCase();
    }).join(". ") + ".";
  };

  /* A single tab stop serves all marks. Left and right visit every item in source
     order. Up and down move between rows or to a similar angle in the next ring. */
  var inspectBoard = function (root, data, opt, units, vertical, say) {
    var halo = svg("circle", { r: 9.5, fill: "none", stroke: INK, "stroke-width": 1.5,
      opacity: 0, "pointer-events": "none" }, root);
    var selected = -1;
    var pick = function (i) {
      if (i === selected) { return; }
      if (selected >= 0) { units[selected].node.classList.remove("is-selected"); }
      selected = i;
      halo.setAttribute("opacity", i < 0 ? 0 : 1);
      if (i >= 0) {
        units[i].node.classList.add("is-selected");
        halo.setAttribute("cx", units[i].x);
        halo.setAttribute("cy", units[i].y);
      }
      say(i < 0 ? "" : boardDetail(data, opt, i));
    };
    var clear = function () { pick(-1); };
    var nearest = function (event) {
      var box = root.getBoundingClientRect();
      var view = root.viewBox.baseVal;
      var x = view.x + (event.clientX - box.left) * view.width / box.width;
      var y = view.y + (event.clientY - box.top) * view.height / box.height;
      var best = -1;
      var distance = 14 * 14;
      units.forEach(function (unit, i) {
        var dx = unit.x - x;
        var dy = unit.y - y;
        var d = dx * dx + dy * dy;
        if (d < distance) {
          distance = d;
          best = i;
        }
      });
      pick(best);
    };
    root.setAttribute("role", "group");
    root.setAttribute("tabindex", "0");
    root.setAttribute("aria-label", data.title + ". Use the arrow keys to inspect individual items.");
    root.addEventListener("pointermove", function (event) {
      if (!opt.scanning()) { nearest(event); }
    });
    root.addEventListener("pointerdown", function (event) {
      if (opt.scanning()) { opt.pause(); }
      nearest(event);
    });
    root.addEventListener("keydown", function (event) {
      var horizontal = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
      var direction = { ArrowUp: -1, ArrowDown: 1 }[event.key];
      if (horizontal || direction) {
        event.preventDefault();
        var next = selected < 0 ? 0 : horizontal ? selected + horizontal : vertical(selected, direction);
        pick(Math.max(0, Math.min(units.length - 1, next)));
      } else if (event.key === "Escape") {
        clear();
      }
    });
    root.addEventListener("blur", clear);
    onLeave(root, clear);
    return clear;
  };

  var boardLegend = function (data) {
    return data.cols.map(function (name, i) {
      if (i === 0) { return { name: name, colour: GREY, shape: "point" }; }
      if (i === data.cols.length - 1) { return { name: name, colour: ACCENT, shape: "dot" }; }
      return { name: name, colour: "var(--board-part)", shape: "ring" };
    });
  };

  /* Four optical discs grouped by volume. The layout is a counting aid, not scan
     coordinates. The entire frame is a function of (version, time) so a reader
     can scrub in either direction without changing any outcome. */
  var scanId = 0;
  var scan = function (plot, data, width, say, opt) {
    var compact = opt.preview;
    var cols = !compact && width < 550 ? 2 : 4;
    var cell = 212;
    var height = compact ? 248 : cols === 2 ? 292 : 302;
    var root = svg("svg", {
      "class": cols === 2 ? "scan scan--stacked" : "scan",
      viewBox: "0 0 " + cell * cols + " " + height * (4 / cols),
      role: "img", "aria-label": data.title + ". Four volume groups, smallest first."
    }, plot);
    var defs = svg("defs", {}, root);
    var prefix = "scan-" + (++scanId) + "-";
    var ref = function (id) { return "url(#" + prefix + id + ")"; };
    var gradient = function (id, stops, radial) {
      var grad = svg(radial ? "radialGradient" : "linearGradient", {
        id: prefix + id, x2: "100%", y2: id === "light" ? "0%" : "90%"
      }, defs);
      stops.forEach(function (s) {
        svg("stop", { offset: s[0], "stop-color": s[1], "stop-opacity": s[2] === undefined ? 1 : s[2] }, grad);
      });
    };
    gradient("glass", [[0, "#bfd7ff", .77], [.32, "#eff7ff", .62], [.6, PAPER, .76], [1, "#cfdbff", .86]]);
    gradient("rim", [[0, "#7489d1"], [.26, "#eaf6ff"], [.55, "#98b0f3"], [.82, "#4254af"], [1, "#8aa2f6"]]);
    gradient("shadow", [[0, "#354895", .22], [1, "#354895", 0]], true);
    gradient("light", [[0, ACCENT, 0], [.66, "#649cff", .52], [.82, PAPER], [1, "#64c9ff", 0]]);
    gradient("bead", [[0, "#aecaff"], [.33, "#5c82f5"], [.72, ACCENT], [1, "#213084"]], true);
    defs.lastChild.setAttribute("cx", ".34");
    defs.lastChild.setAttribute("cy", ".27");
    defs.lastChild.setAttribute("r", ".77");
    var clip = svg("clipPath", { id: prefix + "face" }, defs);
    svg("circle", { r: 99 }, clip);

    /* A bevel, index marks and a specular reflection shared by all four lenses. */
    var glass = svg("g", { id: prefix + "dial" }, defs);
    svg("circle", { r: 100, fill: ref("glass"), stroke: ref("rim"), "stroke-width": 2 }, glass);
    svg("circle", { r: 96, stroke: PAPER, "stroke-width": 1.5, fill: "none" }, glass);
    var ticks = "";
    for (var i = 0; i < 72; i++) {
      var angle = i * Math.PI / 36;
      var dx = Math.cos(angle), dy = Math.sin(angle);
      var inner = i % 6 === 0 ? 88 : 92;
      ticks += "M" + (inner * dx) + " " + (inner * dy) + "L" + (95 * dx) + " " + (95 * dy);
    }
    svg("path", { d: ticks, stroke: "#6e86ce", "stroke-width": .95, opacity: .75 }, glass);
    svg("path", { d: "M-89 -12A90 90 0 0 1 25 -86 Q-53 -66 -89 -12", fill: PAPER, opacity: .92 }, glass);
    svg("path", { d: "M-84 0H84M0 -84V84", stroke: "#a2b3dc", "stroke-dasharray": "2 4", opacity: .62 }, glass);

    /* Centre a triangular lattice inside each disc. Use one stable position per
       table item. The left-to-right sweep works in local plate coordinates. */
    var lattice = function (n) {
      var points = [];
      var limit = Math.ceil(Math.sqrt(n));
      for (var j = -limit; j <= limit; j++) {
        for (var k = -limit; k <= limit; k++) {
          var x = k + j % 2 * .5;
          var y = j * Math.sqrt(.75);
          points.push({ x: x, y: y, r: Math.hypot(x, y) });
        }
      }
      points.sort(function (a, b) { return a.r - b.r; });
      var pitch = Math.min(38, 77 / (points[n - 1].r || 1));
      return points.slice(0, n).map(function (pt) {
        return { x: pt.x * pitch, y: pt.y * pitch };
      });
    };

    var units = [];
    var labels = svg("g", {}, root);
    var plates = data.groups.map(function (group, g) {
      var cx = (g % cols + .5) * cell;
      var cy = Math.floor(g / cols) * height + (cols === 2 ? 110 : 119);
      var layer = svg("g", { "class": "scan__layer" }, root);
      var shadow = svg("ellipse", { rx: 96, ry: 10, fill: ref("shadow") }, layer);
      var back = svg("circle", { r: 100, fill: "#c2d2fa", "fill-opacity": .44, stroke: ref("rim"), "stroke-width": 2 }, layer);
      var face = svg("g", {}, layer);
      svg("use", { href: "#" + prefix + "dial" }, face);
      var light = svg("g", { "clip-path": ref("face") }, face);
      var beam = svg("g", {}, light);
      svg("rect", { x: -58, y: -100, width: 72, height: 200, fill: ref("light") }, beam);
      svg("path", { d: "M0 -100V100", stroke: "#4d83ff", "stroke-width": 2 }, beam);
      var edge = svg("circle", { r: 100, fill: "none", stroke: "#5576fb", "stroke-width": 2.5 }, face);
      var offset = units.length;
      var marks = lattice(group.size).map(function (pt) {
        var node = svg("g", { "class": "scan__mark" }, layer);
        var halo = svg("circle", { r: 10, fill: "#7297ff", opacity: 0 }, node);
        var dot = svg("circle", { r: 6.4 }, node);
        var unit = { node: node, dot: dot, halo: halo, point: pt, index: units.length, group: g };
        units.push(unit);
        return unit;
      });
      var textY = Math.floor(g / cols + 1) * height;
      var tally;
      if (!compact) {
        label(labels, cx, textY - 33, group.name, { "class": "scan__size" });
        tally = label(labels, cx, textY - 10, "", { "class": "scan__subtotal" });
      }
      return { layer: layer, shadow: shadow, back: back, face: face, beam: beam, edge: edge,
        marks: marks, tally: tally, offset: offset, cx: cx, cy: cy };
    });
    /* The nearer plates should cover the farther ones when the stack closes. */
    plates.slice().reverse().forEach(function (p) { root.appendChild(p.layer); });
    var vertical = function (i, dir) {
      var g = units[i].group;
      var target = plates[g + dir];
      return target ? target.offset + Math.min(i - plates[g].offset, target.marks.length - 1) : i;
    };
    var clear = compact ? null : inspectBoard(root, data, opt, units, vertical, say);
    var states = { a: "missed", b: "partial", c: "kept" };
    var paint = function (stage, t, loop) {
      var row = data.rows[stage];
      var opening = smooth(t / .195);
      var closing = stage === 2 && !loop ? 0 : smooth((t - .895) / .105);
      var spread = opening - closing;
      var cursor = (t - .135) / .54 * 4;
      var angle = [0, 148, 34][stage];
      var cos = Math.cos(angle * Math.PI / 180);
      var sin = Math.sin(angle * Math.PI / 180);
      labels.setAttribute("opacity", smooth((spread - .55) / .45));
      var count = 0;
      plates.forEach(function (p, g) {
        var local = cursor - (stage === 1 ? 3 - g : g);
        var lit = smooth((local + .17) * 4) * (1 - smooth((local - .96) * 4));
        var beamX = -110 + local * 220;
        var depth = (g - 1.5);
        var scale = .85 + .15 * spread - depth * .022 + lit * .045;
        var cx = p.cx + (cell * cols / 2 + depth * 26 - p.cx) * (1 - spread);
        var cy = p.cy + (cols === 2 ? (1.5 - g) * 4 : -depth * 8) * spread - 5 * lit;
        /* Orthographic projection of the disc's two axes and its normal. */
        var yaw = .98 - .21 * spread - .40 * lit + .044 * depth - .17 * spread * smooth((t - .55) / .28);
        var pitch = .42 - .20 * lit - .06 * spread;
        if (stage === 1) { pitch -= .59 * spread * (1 - smooth((t - .6) / .25)); }
        var a = Math.cos(yaw) * scale, b = Math.sin(yaw) * Math.sin(pitch) * scale;
        var d = Math.cos(pitch) * scale, nx = Math.sin(yaw) * scale, ny = -Math.cos(yaw) * Math.sin(pitch) * scale;
        var matrix = function (z) { return "matrix(" + [a, b, 0, d, cx + nx * z, cy + ny * z].join(" ") + ")"; };
        p.back.setAttribute("transform", matrix(-9));
        p.face.setAttribute("transform", matrix(0));
        p.shadow.setAttribute("cx", cx);
        p.shadow.setAttribute("cy", cy + 103 * scale);
        p.edge.setAttribute("opacity", lit);
        p.beam.setAttribute("transform", "rotate(" + angle + ") translate(" + beamX + " 0)");
        var kept = 0;
        p.marks.forEach(function (m) {
          var age = (beamX - m.point.x * cos - m.point.y * sin) / 220;
          var state = age < 0 ? "waiting" : states[row.states[m.index]];
          if (m.node.dataset.state !== state) {
            m.node.dataset.state = state;
            m.dot.setAttribute("fill", state === "kept" ? ref("bead") : state === "missed" ? GREY : PAPER);
            m.dot.setAttribute("r", state === "missed" ? 3.6 : state === "waiting" ? 4 : 6.6);
          }
          if (state === "kept") { kept++; }
          var pulse = age < 0 || age > .42 ? 0 : Math.sin(Math.PI * age / .42);
          var z = state === "kept" ? 4 + 12 * pulse : 0;
          m.x = cx + a * m.point.x + z * nx;
          m.y = cy + b * m.point.x + d * m.point.y + z * ny;
          m.node.setAttribute("transform", "translate(" + m.x + " " + m.y + ") scale(" + scale * (1 + pulse * .34) + ")");
          if (pulse || m.lit) { m.halo.setAttribute("opacity", .38 * pulse); }
          m.lit = pulse > 0;
        });
        count += kept;
        if (p.tally) {
          var text = (local < 0 ? "–" : kept) + " / " + p.marks.length;
          if (p.tally.textContent !== text) { p.tally.textContent = text; }
        }
      });
      return count;
    };
    return {
      keys: compact ? [] : boardLegend(data),
      stages: data.rows.map(function (row) { return row.label || row.name; }),
      stories: data.rows.map(function (row) { return row.story; }),
      clear: clear,
      paint: paint
    };
  };

  /* One ring per volume group, smallest lesions outside. Keep the table's original
     order within a group so a lesion occupies the same angle at every stage. */
  var rings = function (plot, data, width, say, opt) {
    var total = data.rows[0].states.length;
    var groups = data.groups.length ? data.groups : [{ size: total }];
    var top = data.cols.length - 1;
    var root = svg("svg", {
      "class": "rings", viewBox: "-158 -158 316 316", role: "img", "aria-label": data.title
    }, plot);
    var count = label(root, 0, 8, "", { "class": "rings__count" });
    label(root, 0, 39, "of " + total, { "class": "rings__total" });
    var units = [];
    var offsets = [];
    var pitch = 69 / Math.max(groups.length - 1, 1);
    groups.forEach(function (group, g) {
      var radius = 147 - pitch * g;
      var size = Math.min(6, pitch * 0.3, Math.PI * radius * 0.72 / group.size);
      offsets.push(units.length);
      svg("circle", { r: radius, "class": "rings__guide" }, root);
      for (var k = 0; k < group.size; k++) {
        var turn = (k + 0.5) / group.size;
        var x = radius * Math.sin(turn * Math.PI * 2);
        var y = -radius * Math.cos(turn * Math.PI * 2);
        var node = svg("circle", { cx: x, cy: y, r: size, "class": "poster__unit rings__mark" }, root);
        units.push({ node: node, x: x, y: y, turn: turn, group: g, index: units.length });
      }
    });
    var vertical = function (i, direction) {
      var g = units[i].group + direction;
      return groups[g] ? offsets[g] + Math.floor(groups[g].size * units[i].turn) : i;
    };
    var clear = opt.preview ? null : inspectBoard(root, data, opt, units, vertical, say);
    /* Sweep in angular order, leaving the original order intact for inspection. Count
       only the filled marks actually on screen, including during a change of version. */
    var clockwise = units.slice().sort(function (a, b) { return a.turn - b.turn; });
    var sweep = svg("circle", { r: 156, "class": "rings__sweep", pathLength: 1,
      transform: "rotate(-90)", "stroke-dasharray": 1, opacity: 0 }, root);
    var frame = 0;
    var kept = 0;
    var stop = function () { window.cancelAnimationFrame(frame); };
    var show = function (s, animate) {
      stop();
      if (clear) { clear(); }
      var row = data.rows[s];
      plot.classList.toggle("poster__plot--still", !animate);
      var cursor = 0;
      var start = window.performance.now();
      var tick = function (now) {
        var progress = animate ? Math.max(0, Math.min(1, (now - start) / 1100)) : 1;
        while (cursor < clockwise.length && clockwise[cursor].turn <= progress) {
          var unit = clockwise[cursor++];
          var state = row.states.charCodeAt(unit.index) - 97;
          if (state === unit.state) { continue; }
          kept += Number(state === top) - Number(unit.state === top);
          unit.state = state;
          unit.node.dataset.state = state === top ? "kept" : state ? "partial" : "missed";
          unit.node.classList.toggle("is-part", state > 0 && state < top);
          unit.node.classList.toggle("is-none", !state);
        }
        if (count.textContent !== String(kept)) { count.textContent = kept; }
        sweep.setAttribute("stroke-dashoffset", 1 - progress);
        sweep.setAttribute("opacity", Math.min(1, 5 * (1 - progress)));
        frame = progress < 1 ? window.requestAnimationFrame(tick) : 0;
      };
      tick(start);
    };
    return {
      keys: opt.preview ? [] : boardLegend(data),
      stages: data.rows.map(function (row) { return row.name; }),
      stories: data.rows.map(function (row) { return row.story; }),
      hint: "Hover, tap or use the arrow keys to follow one " + (opt.item || "unit") + " across versions.",
      stop: stop,
      finish: function (s) { if (frame) { show(s, false); } },
      show: show
    };
  };

  /* board: every unit is drawn, one mark each. The table has one row for each stage and one
     column for each state, from least to most. data-states on a row gives the state of every
     unit at that stage as one letter (a for the first column, b for the second, and so on).
     A unit keeps its place from stage to stage, so the reader can follow it: a small grey
     point in the first state, a ring in a middle one, a full dot in the last. */
  kinds.board = function (plot, data, width, say, opt, stat) {
    var stages = data.rows;
    var total = stages[0].states.length;
    var top = data.cols.length - 1;                                  /* the state that counts */
    var groups = data.groups.length ? data.groups : [{ name: "", size: total }];
    var named = groups.some(function (group) { return group.name; });
    var narrow = width < 520;
    var pitch = narrow ? 15 : 16;
    var left = narrow || !named ? 0 : 92;
    var right = narrow ? 0 : 78;
    var perRow = Math.max(6, Math.floor((width - left - right) / pitch));
    var root = svg("svg", { width: width, height: 10, role: "img", "aria-label": data.title }, plot);
    var layer = svg("g", {}, root);
    var units = [];
    var tallies = [];
    var y = 2;
    var small = { "text-anchor": "end", fill: MUTED, "font-size": 12, "font-family": "var(--font-mono)" };
    groups.forEach(function (group, g) {
      if (narrow) {
        label(root, 0, y + 12, group.name, { "font-size": 12.5 });
        tallies.push(label(root, width, y + 12, "", small));
        y += 21;
      } else {
        label(root, 0, y + pitch / 2 + 4.5, group.name, {});
        tallies.push(label(root, width, y + pitch / 2 + 4.5, "", small));
      }
      for (var k = 0; k < group.size; k += 1) {
        var cx = left + (k % perRow) * pitch + pitch / 2;
        var cy = y + Math.floor(k / perRow) * pitch + pitch / 2;
        units.push({ node: svg("circle", { cx: cx, cy: cy, r: narrow ? 5 : 5.5, "class": "poster__unit" }, layer), x: cx, y: cy, group: g });
      }
      y += Math.ceil(group.size / perRow) * pitch + 14;
    });
    var height = y - 10;
    root.setAttribute("height", height);
    root.setAttribute("viewBox", "0 0 " + width + " " + height);
    var clear = inspectBoard(root, data, opt, units, function (i, direction) {
      return i + direction * perRow;
    }, say);
    var state = function (s, i) {
      return stages[s].states.charCodeAt(i) - 97;
    };
    var show = function (s, animate) {
      var kept = groups.map(function () { return 0; });
      clear();
      var sum = 0;
      plot.classList.toggle("poster__plot--still", !animate);
      units.forEach(function (unit, i) {
        var k = state(s, i);
        /* The change sweeps across the board from the left. */
        unit.node.style.transitionDelay = animate ? Math.round(((unit.x - left) / (perRow * pitch)) * 420) + "ms" : "";
        unit.node.setAttribute("class", "poster__unit " + (k >= top ? "is-full" : k <= 0 ? "is-none" : "is-part"));
        if (k >= top) {
          kept[unit.group] += 1;
          sum += 1;
        }
      });
      groups.forEach(function (group, g) { tallies[g].textContent = kept[g] + " of " + group.size; });
      stat(sum + " of " + total, (opt.unit ? opt.unit + " " : "") + data.cols[top].toLowerCase() + ", " + Math.round((sum / total) * 100) + "%");
    };
    return {
      keys: boardLegend(data),
      hint: "Point at a mark, or tap it, to follow one " + (opt.item || "unit") + " through the stages.",
      stages: stages.map(function (row) { return row.name; }),
      show: show
    };
  };
  /* Fall back to the source table if the individual outcomes disagree with its totals. */
  kinds.board.check = function (data) {
    var total = data.rows.length ? data.rows[0].states.length : 0;
    var grouped = data.groups.reduce(function (sum, group) { return sum + group.size; }, 0);
    return total > 0 && data.cols.length > 1 && (!data.groups.length || grouped === total) &&
      (!data.unitValues.length || data.unitValues.length === total) && data.rows.every(function (row) {
      var counts = data.cols.map(function () { return 0; });
      for (var i = 0; i < row.states.length; i++) {
        var state = row.states.charCodeAt(i) - 97;
        if (state < 0 || state >= counts.length) { return false; }
        counts[state]++;
      }
      return row.states.length === total && counts.every(function (count, k) { return count === row.values[k]; });
    });
  };

  /* ---- The card around a chart: title, switches, the stages of a figure that plays, legend,
          the chart, a line of text, and the table. ---- */

  var PLAY = "M4 2.5v11l9.5-5.5z";
  var PAUSE = "M3.5 2.5h3.2v11H3.5zM9.3 2.5h3.2v11H9.3z";
  var HINT = "Point at the chart, or tap it, to read a value.";

  var build = function (figure) {
    var draw = kinds[figure.getAttribute("data-figure")];
    var tables = [].slice.call(figure.querySelectorAll("table"));
    if (!draw || !tables.length) {
      return;
    }
    var sets = tables.map(read);
    if (draw.check && !sets.every(draw.check)) {
      return;
    }
    var attr = function (name) {
      return figure.getAttribute("data-" + name);
    };
    var board = draw === kinds.board;
    var preview = figure.classList.contains("poster--preview");
    var opt = {
      preview: preview, rank: attr("rank") === "high",
      rowLabel: attr("row-label"), colLabel: attr("col-label"), unit: attr("unit"), axis: attr("axis"), others: attr("others"),
      item: attr("item"), valueUnit: attr("value-unit"), span: attr("span") === null ? null : Number(attr("span")),
      min: attr("min") === null ? null : Number(attr("min")), max: attr("max") === null ? null : Number(attr("max"))
    };
    var card = html("div", "poster__card");
    var head = html("div", "poster__head", "", card);
    var title = html("p", "poster__title", sets[0].title, head);
    if (preview) {
      html("span", "poster__subject", [sets[0].name, opt.unit, sets[0].cols.slice(-1)[0].toLowerCase()].join(" "), head);
    }
    if (attr("dek")) {
      html("p", "poster__dek", attr("dek"), head);
    }
    var bar = html("div", "poster__bar", "", card);
    var current = 0;
    var showTable = false;
    var canScan = board && sets.every(function (set, i) {
      return tables[i].hasAttribute("data-scan") && set.cols.length === 3 && set.rows.length === 3 &&
        set.groups.length === 4 && set.groups.every(function (g) { return g.size > 0 && g.size <= 60; });
    });
    var canShowHistory = draw === kinds.bars && attr("history") !== null && sets.every(function (set) {
      return set.cols.length > 1 && set.rows.every(function (row) {
        return row.values.length === set.cols.length && row.values.every(function (value) { return value > 0; });
      });
    });
    var showHistory = canShowHistory;
    var showScan = canScan;
    var showRings = board && !showScan;
    var switches = function (names, pressed, choose, labelText) {
      var group = html("div", "poster__switch", "", bar);
      group.setAttribute("role", "group");
      group.setAttribute("aria-label", labelText);
      return names.map(function (name, i) {
        var button = html("button", "", name, group);
        button.type = "button";
        button.setAttribute("aria-pressed", i === pressed ? "true" : "false");
        button.addEventListener("click", function () {
          [].forEach.call(group.children, function (other, j) { other.setAttribute("aria-pressed", j === i ? "true" : "false"); });
          choose(i);
        });
        return button;
      });
    };
    if (sets.length > 1) {
      switches(sets.map(function (set) { return set.name; }), 0, function (i) { current = i; render(); }, "Data shown");
    }
    if (!preview) {
      var views = board ? ["Rings", "By size", "Table"] : [draw === kinds.sequence ? "Diagram" : "Chart", "Table"];
      if (canScan) { views.unshift("Scan"); }
      if (canShowHistory) { views = ["Trends", "Bars", "Table"]; }
      switches(views, 0, function (i) {
        showTable = i === views.length - 1;
        showScan = canScan && i === 0;
        showHistory = canShowHistory && i === 0;
        showRings = board && i === (canScan ? 1 : 0);
        render();
      }, "View");
    }

    /* The stages of a figure that plays: a play button, one button for each stage, and the
       name of the stage that is on when the buttons only carry numbers. */
    var steps = html("div", "poster__steps", "", card);
    var play = html("button", "poster__play", "", steps);
    play.type = "button";
    var glyph = svg("path", {}, svg("svg", { viewBox: "0 0 16 16", "aria-hidden": "true", focusable: "false" }, play));
    if (board) {
      var timerRing = svg("svg", { "class": "rings__timer", viewBox: "0 0 36 36", "aria-hidden": "true" }, play);
      svg("circle", { cx: 18, cy: 18, r: 17, pathLength: 1 }, timerRing);
    }
    html("span", "poster__steps-label", attr("stage") || "Stage", steps);
    var pills = html("div", "poster__switch poster__switch--steps", "", steps);
    pills.setAttribute("role", "group");
    pills.setAttribute("aria-label", attr("stage") || "Stage");
    var stageName = html("p", "poster__stage", "", steps);
    var track, elapsed, scrub;
    var duration = 5000;
    var still = .82;
    if (canScan && !preview) {
      track = html("div", "scan__transport", "", card);
      scrub = html("input", "scan__scrub", "", track);
      scrub.type = "range";
      scrub.min = 0;
      scrub.max = duration * 3;
      scrub.step = 10;
      scrub.setAttribute("aria-label", "Scan playback position");
      elapsed = html("span", "scan__time", "", track);
    }
    var statLine = html("p", "poster__stat", "", card);
    var statBig = html("b", "", "", statLine);
    var statRest = html("span", "", "", statLine);
    var legend = html("div", "poster__legend", "", card);
    var plot = html("div", "poster__plot", "", card);
    var readout = html("p", "poster__readout", "", card);
    readout.setAttribute("aria-live", "polite");
    var holder = html("div", "poster__tables", "", card);
    tables.forEach(function (table) {
      var wrap = html("div", "table-wrap", "", holder);
      wrap.appendChild(table);
    });
    figure.insertBefore(card, figure.firstChild);
    figure.classList.add("poster--drawn");
    figure.hidden = false;

    var made = null;           /* what the kind returned for the chart that is drawn */
    var stage = null;          /* the stage that is on */
    var playing = !motion.matches;      /* the reader's choice */
    var inView = false;
    var hovering = false;
    var watching = false;
    var timer = 0;
    var filmFrame = 0;
    var playhead = null;
    var hint = HINT;           /* what the line under the chart says when nothing is pointed at */
    var quiet = true;          /* whether that is only a hint, not a reading */
    var say = function (text) {
      var story = made && made.stories && made.stories[stage];
      readout.setAttribute("aria-live", playing && !text ? "off" : "polite");
      readout.textContent = text || story || hint;
      readout.classList.toggle("poster__readout--quiet", !text && !story && quiet);
    };
    var stat = function (big, rest) {
      statLine.hidden = false;
      statBig.textContent = big + " ";
      statRest.textContent = rest;
    };
    /* A single 15-second clock drives the camera, the beam and every counter.
       A version button jumps to its fully open frame. Pausing holds the exact frame. */
    var clock = function (ms) {
      var seconds = Math.floor(ms / 1000);
      return "0:" + (seconds < 10 ? "0" : "") + seconds;
    };
    var seek = function (ms) {
      playhead = ms;
      var index = Math.min(2, Math.floor(ms / duration));
      var fraction = ms / duration - index;
      var data = sets[current];
      var changed = stage !== index;
      stage = index;
      if (changed) { say(""); }
      var count = made.paint(index, fraction, playing);
      [].forEach.call(pills.children, function (button, j) {
        var active = j === index;
        var value = button.querySelector(".scan__count");
        var amount = active ? count : data.rows[j].values[2];
        var before = j > index;
        var text = before ? "–" : String(amount);
        if (value.textContent !== text) {
          value.textContent = text;
          button.style.setProperty("--kept", before ? 0 : amount / data.rows[j].states.length);
        }
        var aria = preview ? "aria-current" : "aria-pressed";
        if (button.getAttribute(aria) !== String(active)) { button.setAttribute(aria, String(active)); }
      });
      if (scrub) {
        scrub.value = Math.round(ms);
        scrub.style.setProperty("--progress", ms / (duration * 3) * 100 + "%");
        var stamp = clock(ms) + " / " + clock(3 * duration);
        if (elapsed.textContent !== stamp) {
          elapsed.textContent = stamp;
          scrub.setAttribute("aria-valuetext", clock(ms) + " of " + clock(3 * duration) + ", " + made.stages[index]);
        }
      }
    };
    /* The figure moves on by itself only while it plays, is in view, and is not being read. */
    var schedule = function () {
      window.clearTimeout(timer);
      window.cancelAnimationFrame(filmFrame);
      steps.classList.remove("is-running");
      if (!made || !made.stages || !playing || !inView || (!showScan && hovering) || plot.contains(doc.activeElement) || showTable || doc.hidden) {
        if (made && made.finish) { made.finish(stage); }
        return;
      }
      if (showScan) {
        steps.classList.add("is-running");
        var base = window.performance.now() - playhead;
        var advance = function (now) {
          seek(Math.max(0, now - base) % (duration * 3));
          filmFrame = window.requestAnimationFrame(advance);
        };
        filmFrame = window.requestAnimationFrame(advance);
        return;
      }
      var hold = stage === made.stages.length - 1 ? HOLD_LAST : HOLD;
      var story = made.stories && made.stories[stage];
      if (story && !preview) { hold = Math.max(hold, 1100 + story.length * 40); }
      steps.style.setProperty("--hold", hold + "ms");
      void play.offsetWidth;             /* Restart the timer animation for this stage. */
      steps.classList.add("is-running");
      timer = window.setTimeout(function () { go((stage + 1) % made.stages.length, true); }, hold);
    };
    var go = function (i, animate) {
      if (showScan) {
        if (made.clear) { made.clear(); }
        seek((i === 2 ? 3 : i + still) * duration);
        say("");
        schedule();
        return;
      }
      stage = i;
      [].forEach.call(pills.children, function (button, j) {
        button.setAttribute(preview ? "aria-current" : "aria-pressed", j === i ? "true" : "false");
      });
      stageName.textContent = made.stages[i];
      made.show(i, animate && !motion.matches);
      say("");
      schedule();
    };
    var setPlaying = function (on) {
      playing = on;
      glyph.setAttribute("d", on ? PAUSE : PLAY);
      play.setAttribute("aria-label", on ? "Pause" : "Play");
      play.title = on ? "Pause" : "Play";
      if (on && made && made.paint && playhead !== null) {
        if (made.clear) { made.clear(); }
        seek(playhead);
      }
      schedule();
    };
    play.addEventListener("click", function () {
      if (showScan && !playing && playhead >= 3 * duration) { playhead = 0; }
      setPlaying(!playing);
    });
    opt.scanning = function () { return showScan && playing; };
    opt.pause = function () { setPlaying(false); };
    if (scrub) {
      scrub.addEventListener("input", function () {
        var ms = Number(scrub.value);
        if (playing) { setPlaying(false); }
        made.clear();
        seek(ms);
        say("");
      });
      scrub.addEventListener("keydown", function (event) {
        var dir = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1 }[event.key];
        if (!dir) { return; }
        event.preventDefault();
        scrub.value = Number(scrub.value) + dir * 250;
        scrub.dispatchEvent(new Event("input"));
      });
    }
    opt.choose = function (i) {
      setPlaying(false);
      go(i, false);
    };
    plot.addEventListener("pointerenter", function () { hovering = true; schedule(); });
    plot.addEventListener("pointerleave", function () { hovering = false; schedule(); });
    plot.addEventListener("focusin", function () {
      if (showScan) { setPlaying(false); }
      else { schedule(); }
    });
    plot.addEventListener("focusout", function () { window.requestAnimationFrame(schedule); });
    plot.addEventListener("pointerdown", function (event) {
      if (event.pointerType === "touch" && made && made.stages) { setPlaying(false); }
    });
    var watch = function () {
      if (watching) {
        return;
      }
      watching = true;
      doc.addEventListener("visibilitychange", schedule);
      motion.addEventListener("change", function () {
        if (motion.matches) {
          setPlaying(false);
          if (made && made.stages) { go(stage, false); }
        }
      });
      if (!("IntersectionObserver" in window)) {
        inView = true;
        return;
      }
      new window.IntersectionObserver(function (entries) {
        inView = entries[entries.length - 1].intersectionRatio >= 0.35;
        schedule();
      }, { threshold: 0.35 }).observe(plot);
    };

    var render = function () {
      var data = sets[current];
      if (made && made.stop) {
        made.stop();
      }
      made = null;
      window.clearTimeout(timer);
      window.cancelAnimationFrame(filmFrame);
      if (track) { track.hidden = !showScan; }
      if (!showScan) { playhead = null; }
      figure.classList.toggle("poster--scan", showScan);
      title.textContent = preview ? data.cover : data.title;
      figure.classList.toggle("poster--rings", showRings);
      if ((showRings || showScan) && !preview && opt.unit) {
        title.textContent = opt.unit[0].toUpperCase() + opt.unit.slice(1) + " " + data.cols.slice(-1)[0].toLowerCase();
      }
      plot.textContent = "";
      legend.textContent = "";
      plot.hidden = showTable;
      legend.hidden = true;
      steps.hidden = true;
      statLine.hidden = true;
      readout.hidden = showTable || preview;
      holder.hidden = !showTable;
      [].forEach.call(holder.children, function (wrap, i) { wrap.hidden = i !== current; });
      if (showTable) {
        return;
      }
      var width = Math.max(280, Math.floor(plot.getBoundingClientRect().width));
      var renderPlot = showScan ? scan : showRings ? rings : showHistory ? historyPlot : draw;
      made = renderPlot(plot, data, width, say, opt, stat) || {};
      (made.keys || []).forEach(function (key) {
        var item = html("span", "poster__key", "", legend);
        var swatch = html("i", "poster__swatch poster__swatch--" + (key.shape || "box"), "", item);
        swatch.style[key.shape === "ring" ? "borderColor" : "background"] = key.colour;
        item.appendChild(doc.createTextNode(key.name));
      });
      legend.hidden = !(made.keys || []).length;
      if (showRings && !preview && data.groups.length > 1 && attr("group-note")) {
        html("span", "rings__note", attr("group-note"), legend);
      }
      hint = made.rest || made.hint || HINT;
      quiet = !made.rest;
      if (!made.stages) {
        if (reveal && !motion.matches && !showTable && !plot.classList.contains("poster__plot--seen")) {
          reveal.observe(plot);
        }
        say("");
        return;
      }
      var names = made.stages;
      var short = names.join("").length <= 24;         /* short names go on the buttons themselves */
      if (stage === null) {
        var rest = parseInt(attr("rest"), 10);
        stage = motion.matches ? Math.max(1, Math.min(names.length, rest || names.length)) - 1 : 0;
        setPlaying(playing);
      }
      pills.textContent = "";
      names.forEach(function (name, i) {
        var button = html(preview ? "div" : "button", "", "", pills);
        if (showScan) {
          var version = data.rows[i];
          html("span", "scan__version", version.label || name, button);
          var score = html("span", "scan__score", "", button);
          html("b", "scan__count", "", score);
          html("span", "scan__of", " / " + version.states.length, score);
          button.setAttribute("aria-label", name + ", " + version.values[2] + " of " + version.states.length + " kept");
        } else if (showRings) {
          var row = data.rows[i];
          var count = row.texts[row.texts.length - 1];
          html("span", "rings__label", row.label || name, button);
          html("span", "rings__value", count, button);
          var track = html("span", "rings__track", "", button);
          html("span", "", "", track).style.width = (row.values[row.values.length - 1] / row.states.length * 100) + "%";
          button.title = name;
          if (preview) { button.setAttribute("role", "group"); }
          button.setAttribute("aria-label", name + ", " + count + " of " + row.states.length + " " + data.cols.slice(-1)[0].toLowerCase());
        } else {
          button.textContent = short ? name : String(i + 1);
        }
        if (preview) { return; }
        button.type = "button";
        if (!short && !showRings && !showScan) {
          button.setAttribute("aria-label", (i + 1) + ": " + name);
          button.title = name;
        }
        button.addEventListener("click", function () { opt.choose(i); });
      });
      stageName.hidden = short || showRings || showScan || made.embeddedLabels;
      steps.hidden = false;
      watch();
      if (showScan) {
        var start = playing ? stage : stage === 2 ? 3 : stage + still;
        seek(playhead === null ? start * duration : playhead);
        say("");
        schedule();
      } else {
        go(Math.min(stage, names.length - 1), false);
      }
    };
    render();
    var queued = 0;
    var lastWidth = plot.getBoundingClientRect().width;
    window.addEventListener("resize", function () {
      window.clearTimeout(queued);
      queued = window.setTimeout(function () {
        var now = plot.getBoundingClientRect().width;
        if (!showTable && Math.abs(now - lastWidth) > 1) {
          lastWidth = now;
          render();
        }
      }, 120);
    }, { passive: true });
  };

  [].forEach.call(doc.querySelectorAll(".poster[data-figure]"), build);
})();
