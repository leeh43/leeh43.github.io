/* Figure 1 of the Rep3D post. Inspect any slice of a 21³ filter, then
   follow the same weights through the volume view and deployment. */
(function () {
  "use strict";
  var figure = document.querySelector("figure[data-rep3d]");
  if (!figure) { return; }
  var canvas = document.createElement("canvas");
  var ctx = canvas.getContext("2d");
  if (!ctx) { return; }

  var n = 21, radius = 10;
  var sin = Math.sin, cos = Math.cos, pi = Math.PI;
  var clamp = function (x) { return Math.max(0, Math.min(1, x)); };
  var ease = function (x) { x = clamp(x); return x * x * (3 - 2 * x); };
  var mix = function (a, b, t) { return a + (b - a) * t; };
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  var phases = [
    { name: "Build mask", start: 0, still: 5100,
      note: "Select a column to see how the prior and correction add up." },
    { name: "Apply mask", start: 6000, still: 9900,
      note: "Select a column to see how the mask scales that weight." },
    { name: "All slices", start: 11000, still: 16000,
      note: "All 9,261 weights are scaled. Select a slice to inspect it." },
    { name: "Deploy", start: 16700, still: 19700,
      note: "Inference uses all 9,261 scaled weights without the generator." }
  ];
  var duration = 21000;
  var elapsed = reduced.matches ? phases[0].still : 0;
  var playing = !reduced.matches, visible = false, frame = 0;
  var width, height, narrow, layout, font, labelSize, deployed;
  var stage = -1, selected = -1, probe = null;
  var slice = radius, shownSlice = -1, grid, cursor = -1;

  /* The post and feed have a static rendering. Only replace it once the
     interactive version is ready, so a missing canvas leaves a readable figure. */
  var add = function (parent, tag, cls, text) {
    var node = document.createElement(tag);
    node.className = cls;
    if (text) { node.textContent = text; }
    parent.appendChild(node);
    return node;
  };
  var button = function (parent, cls, text) {
    var node = add(parent, "button", cls, text);
    node.type = "button";
    return node;
  };
  var slider = function (parent, name, min, max, step, value) {
    var node = add(parent, "input", "scan__scrub");
    node.type = "range";
    node.min = min;
    node.max = max;
    node.step = step;
    node.value = value;
    node.setAttribute("aria-label", name);
    return node;
  };
  var fill = function (input) {
    input.style.setProperty("--progress", (input.valueAsNumber - input.min) / (input.max - input.min) * 100 + "%");
  };
  var card = document.createElement("div");
  card.className = "poster__card kernel__card";
  var header = add(card, "div", "kernel__head");
  var title = add(header, "p", "poster__title");
  var tabs = add(header, "div", "poster__switch");
  tabs.setAttribute("role", "group");
  tabs.setAttribute("aria-label", "Rep3D method");
  phases.forEach(function (phase) {
    button(tabs, "", phase.name).addEventListener("click", function () { stopAt(phase.still); });
  });
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-keyshortcuts", "ArrowLeft ArrowRight ArrowUp ArrowDown Enter Escape");
  card.appendChild(canvas);
  var note = add(card, "p", "kernel__note");
  var controls = add(card, "div", "scan__transport");
  var play = button(controls, "poster__play", "");
  var timeline = slider(controls, "Rep3D playback position", 0, duration, 10, 0);
  var timer = add(controls, "span", "scan__time");
  var settings = add(card, "div", "kernel__settings");
  var parameter = function (label, min, max, step, initial) {
    var holder = add(settings, "label", "kernel__param");
    add(holder, "span", "", label);
    var count = add(holder, "span", "kernel__number");
    var range = slider(holder, label, min, max, step, initial);
    range.addEventListener("input", refresh);
    return { range: range, count: count };
  };
  var beta = parameter("Prior decay β", .5, 6, .1, 2);
  var gain = parameter("Correction", 0, 100, 1, 100);
  var reset = button(settings, "kernel__reset", "Reset");
  reset.addEventListener("click", function () {
    selected = -1;
    slice = radius;
    cursor = -1;
    beta.range.value = 2;
    gain.range.value = 100;
    refresh();
  });

  /* P is the reciprocal distance prior from Rep3D. The correction is a
     schematic, asymmetric example. The weight field is deterministic so
     the same weight can be followed through playback, seeking and resizing. */
  var cells, layers, textures, decay, strength;
  var sample = function (x, y, z) {
    var d = Math.hypot(x, y, z);
    var prior = decay / (decay + d);
    var lobe = Math.exp(-((x - 6) ** 2 + (y + 3) ** 2) / 42);
    var bias = .23 + .4 * lobe + .115 * sin(.35 * x + .18 * y) + .085 * cos(.52 * y - .16 * z);
    var correction = strength * (1 - prior) * bias;
    var mask = prior + correction;
    var weight = .18 + .47 * Math.abs(sin(.42 * x - .11 * z) * cos(.35 * y + .06 * z)) +
      .28 * Math.abs(cos(x * 35.7 + y * 12.9 + z * 54.2));
    return { x: x, y: y, z: z, prior: prior, correction: correction, mask: mask,
      weight: weight, effective: weight * mask };
  };
  var compute = function () {
    decay = beta.range.valueAsNumber;
    strength = gain.range.valueAsNumber / 100;
    beta.count.textContent = decay.toFixed(1);
    gain.count.textContent = gain.range.value + "%";
    gain.range.setAttribute("aria-valuetext", gain.count.textContent);
    fill(beta.range);
    fill(gain.range);
    textures = null;
    layers = [];
    for (var z = -radius; z <= radius; z++) {
      var layer = [];
      for (var y = -radius; y <= radius; y++) {
        for (var x = -radius; x <= radius; x++) { layer.push(sample(x, y, z)); }
      }
      layers.push(layer);
    }
    cells = layers[slice];
  };
  function refresh() {
    compute();
    stopAt(phases[stage].still);
  }

  /* Each column has a lit top and two shaded sides. Precompute the ramps
     once instead of allocating CSS colours for every face on every frame. */
  var palette = function (light, mid, dark) {
    var ramp = [];
    for (var i = 0; i <= 100; i++) {
      var t = i / 100;
      var shade = function (factor) {
        return "rgb(" + light.map(function (v, j) {
          var c = t < .47 ? mix(v, mid[j], t / .47) : mix(mid[j], dark[j], (t - .47) / .53);
          return Math.round(c * factor);
        }).join(",") + ")";
      };
      ramp.push([shade(1), shade(.72), shade(.87)]);
    }
    return ramp;
  };
  var blue = palette([228, 241, 255], [96, 161, 249], [29, 69, 203]);
  var amber = palette([255, 242, 215], [255, 163, 78], [194, 66, 26]);
  var violet = palette([231, 237, 255], [124, 137, 255], [54, 38, 176]);
  var teal = palette([219, 249, 246], [79, 198, 194], [12, 104, 129]);
  var flash = ["#fffede", "#eea03e", "#ffc967"];

  var text = function (str, x, y, size, color, weight) {
    ctx.font = (weight || 500) + " " + size + "px " + font;
    ctx.fillStyle = color || "#19223a";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(str, x, y);
  };
  var shadow = function (x, y, span) {
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(span, span * .26);
    var grad = ctx.createRadialGradient(0, 0, .03, 0, 0, .55);
    grad.addColorStop(0, "rgba(43,63,147,.23)");
    grad.addColorStop(1, "rgba(43,63,147,0)");
    ctx.fillStyle = grad;
    ctx.fillRect(-.56, -.56, 1.12, 1.12);
    ctx.restore();
  };

  /* Orthographic camera. With the azimuth between 0 and π/2 both positive
     axes point toward the reader, so a row-major traversal draws back to front. */
  var project = function (span, angle, tilt) {
    var step = span / (n * Math.SQRT2);
    return { ax: step * cos(angle), ay: step * sin(angle) * tilt,
      bx: -step * sin(angle), by: step * cos(angle) * tilt };
  };
  var column = function (p, x, y, h, colors) {
    var u = x + .47 * (p.ax + p.bx), v = y + .47 * (p.ay + p.by) - h;
    var lx = u - .94 * p.ax, ly = v - .94 * p.ay;
    var rx = u - .94 * p.bx, ry = v - .94 * p.by;
    ctx.fillStyle = colors[1];
    ctx.beginPath();
    ctx.moveTo(lx, ly); ctx.lineTo(u, v); ctx.lineTo(u, v + h); ctx.lineTo(lx, ly + h);
    ctx.fill();
    ctx.fillStyle = colors[2];
    ctx.beginPath();
    ctx.moveTo(u, v); ctx.lineTo(rx, ry); ctx.lineTo(rx, ry + h); ctx.lineTo(u, v + h);
    ctx.fill();
    ctx.fillStyle = colors[0];
    ctx.beginPath();
    ctx.moveTo(lx, ly); ctx.lineTo(lx + rx - u, ly + ry - v); ctx.lineTo(rx, ry); ctx.lineTo(u, v);
    ctx.fill();
  };
  var fields = {
    prior: ["Fixed prior", "P", blue],
    correction: ["Correction", "fθ(P)", amber],
    mask: ["Mask", "M", violet],
    weight: ["Weights", "|W|", teal],
    effective: ["Scaled weights", "|W ⊙ M|", blue]
  };
  /* Pin the same offset on both sides of the equation. Resolve a tap in
     projected coordinates before settling on the completed expression. */
  var pin = function (x, y) {
    var length = y < 24 ? -17 : 17;
    ctx.beginPath();
    ctx.moveTo(x, y); ctx.lineTo(x, y - length);
    ctx.lineWidth = 3;
    ctx.strokeStyle = "white";
    ctx.stroke();
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = "#19223a";
    ctx.stroke();
    [0, length].forEach(function (dy) {
      ctx.beginPath();
      ctx.arc(x, y - dy, dy ? 4.5 : 3, 0, 2 * pi);
      ctx.fillStyle = "#19223a";
      ctx.fill();
      ctx.lineWidth = 1.6;
      ctx.strokeStyle = "white";
      ctx.stroke();
    });
  };
  var field = function (key, box, angle, progress, opacity, flatten, prior) {
    if (opacity <= 0) { return; }
    var info = fields[key], span = box.size;
    var p = project(span, angle, mix(.54, .42, flatten || 0));
    var cx = box.x, cy = box.y, pinX, pinY;
    ctx.globalAlpha = opacity;
    shadow(cx, cy + span * .19, span);
    for (var i = 0; i < cells.length; i++) {
      var c = cells[i];
      var wave = key === "effective" || key === "weight" ? (c.x + c.y + 20) / 40 : Math.hypot(c.x, c.y) / Math.sqrt(200);
      var age = progress * 1.26 - wave;
      var value = c[key];
      var rise = ease(age / .24);
      if (key === "mask") {
        var base = prior < 1 ? ease((prior * 1.26 - wave) / .24) : 1;
        value = c.prior * base + c.correction * rise;
      } else {
        value *= rise;
      }
      var lit = age > 0 && age < .055 && value > .005 && (key !== "mask" || strength > 0);
      var colors = lit ? flash : colorsFor(key, value);
      var h = span * mix(.012 + .345 * value, .030, flatten || 0);
      var x = cx + c.x * p.ax + c.y * p.bx, y = cy + c.x * p.ay + c.y * p.by;
      if (probe) {
        var distance = Math.hypot(x - probe.x, y - h - probe.y);
        if (distance < probe.distance) { probe.distance = distance; probe.index = i; }
      } else {
        column(p, x, y, h, colors);
        if (i === selected) { pinX = x; pinY = y - h; }
      }
    }
    if (selected >= 0 && !probe) { pin(pinX, pinY); }
    if (box.label) {
      var size = labelSize;
      text(info[0], cx, box.label, size, "#19223a", 650);
      var ty = box.label + size + 5;
      if (key === "correction") {
        text("f", cx - .86 * size, ty, size, "#29378e", 600);
        text("θ", cx - .49 * size, ty + size * .21, size * .78, "#29378e", 600);
        text("(P)", cx + .38 * size, ty, size, "#29378e", 600);
      } else { text(info[1], cx, ty, size, "#29378e", 600); }
    }
    ctx.globalAlpha = 1;
  };

  var colorsFor = function (key, value) {
    var gain = key === "correction" || key === "effective" ? 1.5 : 1;
    return fields[key][2][Math.round(clamp(value * gain) * 100)];
  };

  /* Cache three views of the same 9,261 offsets. An atlas contains all
     21 planes in depth order, with one pixel per weight. The two shaded
     edge strips give the planes thickness when they come back together. */
  var atlas = function (key) {
    var image = document.createElement("canvas");
    image.width = n + 1;
    image.height = n * (n + 1);
    var brush = image.getContext("2d");
    layers.forEach(function (layer, index) {
      var base = index * (n + 1);
      layer.forEach(function (c) {
        var colors = colorsFor(key, c[key]);
        var x = c.x + radius, y = c.y + radius;
        brush.fillStyle = colors[0];
        brush.fillRect(x, base + y, 1, 1);
        if (y === n - 1) {
          brush.fillStyle = colors[1];
          brush.fillRect(x, base + n, 1, 1);
        }
        if (x === n - 1) {
          brush.fillStyle = colors[2];
          brush.fillRect(n, base + y, 1, 1);
        }
      });
    });
    return image;
  };

  /* The moving band reveals a single element-wise product. It passes
     through the same columns of every plane at the same time. */
  var reveal = function (t) {
    var front = Math.floor(clamp((t - 13000) / 2600) * (n + 5));
    return { masked: Math.min(n, front), scaled: Math.max(0, front - 5) };
  };
  var plane = function (index, x, y, span, angle, tilt, thick, band) {
    var p = project(span, angle, tilt);
    var base = (n + 1) * index;
    var x0 = x - n * (p.ax + p.bx) / 2;
    var y0 = y - n * (p.ay + p.by) / 2 - thick / 2;
    var strip = function (image, start, end) {
      if (end <= start) { return; }
      var count = end - start;
      ctx.save();
      ctx.transform(p.ax, p.ay, p.bx, p.by, x0, y0);
      ctx.drawImage(image, start, base, count, n, start, 0, count, n);
      ctx.restore();
      ctx.save();
      ctx.transform(p.ax, p.ay, 0, thick, x0 + n * p.bx, y0 + n * p.by);
      ctx.drawImage(image, start, base + n, count, 1, start, 0, count, 1);
      ctx.restore();
      if (end === n) {
        ctx.save();
        ctx.transform(0, thick, p.bx, p.by, x0 + n * p.ax, y0 + n * p.ay);
        ctx.drawImage(image, n, base, 1, n, 0, 0, 1, n);
        ctx.restore();
      }
    };
    strip(textures.effective, 0, band.scaled);
    strip(textures.mask, band.scaled, band.masked);
    strip(textures.weight, band.masked, n);
    if (band.masked !== band.scaled) {
      ctx.beginPath();
      ctx.moveTo(x0 + band.scaled * p.ax, y0 + band.scaled * p.ay);
      ctx.lineTo(x0 + band.scaled * p.ax + n * p.bx, y0 + band.scaled * p.ay + n * p.by);
      ctx.strokeStyle = "#ffb450";
      ctx.lineWidth = 2;
      ctx.stroke();
    }
  };

  var volume = function (t, angle) {
    if (!textures) { textures = { weight: atlas("weight"), mask: atlas("mask"), effective: atlas("effective") }; }
    var band = reveal(t);
    var close = t - phases[3].start;
    var assembled = ease(close / 2250);
    var labels = ease((t - 12700) / 270) * (1 - ease(close / 155));
    var step = deployed.size * .030;
    var spacing = step * (1 + .85 * sin(assembled * pi));
    ctx.save();
    ctx.imageSmoothingEnabled = false;
    if (assembled) {
      ctx.globalAlpha = assembled;
      shadow(deployed.x, deployed.y + deployed.size * .50, deployed.size * 1.32);
    }
    grid.boxes.forEach(function (box, index) {
      var depth = index - radius;
      var opened = ease((t - 11600 - Math.abs(index - slice) * 16) / 1060);
      var folded = ease((close - index * 50) / 1250);
      var spread = opened * (1 - folded);
      var x = mix(deployed.x, box.x, spread);
      var y = mix(deployed.y - depth * spacing * folded, box.y, spread);
      var size = mix(deployed.size, grid.size, spread);
      ctx.globalAlpha = index === slice ? 1 : ease(opened * 2);
      if (!ctx.globalAlpha) { return; }
      plane(index, x, y, size, angle, mix(.42, grid.tilt, spread), mix(step, 3, spread), band);
      if (labels) {
        ctx.globalAlpha = labels;
        if (cursor === index) {
          ctx.strokeStyle = "#4054c7";
          ctx.lineWidth = 2;
          ctx.strokeRect(box.left + 2, box.top + 2, grid.w - 4, grid.h - 4);
        }
        text(String(index + 1), box.tx, box.ty, grid.font, "#29378e", 600);
      }
    });
    if (close > 1400) {
      ctx.globalAlpha = ease((close - 1400) / 750);
      text("21³ depthwise convolution", width / 2, deployed.label, labelSize + 2, "#19223a", 650);
    }
    ctx.restore();
  };

  var sliceGrid = function () {
    var cols = narrow ? 3 : 7;
    var w = width / cols, h = (height - 4) / (n / cols);
    var size = Math.min(narrow ? w - 27 : w * .91, (h - (narrow ? 9 : 29)) / .54);
    var boxes = layers.map(function (_, i) {
      var left = (i % cols) * w, top = 2 + Math.floor(i / cols) * h;
      var cx = left + w / 2, cy = top + h / 2;
      return { left: left, top: top, x: cx + (narrow ? 11 : 0), y: cy - (narrow ? 0 : 11),
        tx: narrow ? left + 12 : cx, ty: narrow ? cy : top + h - 13 };
    });
    return { cols: cols, w: w, h: h, size: size, tilt: .54, boxes: boxes, font: Math.min(20, labelSize - 1) };
  };

  var sizeCanvas = function () {
    width = canvas.clientWidth;
    if (!width) { return; }
    var style = window.getComputedStyle(canvas);
    font = style.fontFamily;
    labelSize = Math.round(parseFloat(style.fontSize));
    narrow = width < 550;
    var span = narrow ? Math.min(width * .435, 186) : width * .28;
    var base = .58 * span + 6;
    var line = base + .29 * span + labelSize;
    var box = function (x) { return { x: x, y: base, size: span, label: line }; };
    if (narrow) {
      var big = span * 1.31;
      var second = line + labelSize * 3.5 + big * .56;
      layout = [box(width * .223), box(width * .777),
        { x: width / 2, y: second, size: big, label: second + .29 * big + labelSize }];
    } else {
      layout = [box(width * .143), box(width * .5), box(width * .857)];
    }
    height = Math.ceil(layout[2].label + 1.65 * labelSize + 10);
    grid = sliceGrid();
    var cubeArea = height - 2 * labelSize;
    deployed = { x: width / 2, y: cubeArea * .52, size: Math.min(cubeArea * .73, width * .5),
      label: height - labelSize };
    var ratio = Math.min(3, Math.max(2, window.devicePixelRatio || 1));
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    canvas.style.height = height + "px";
    ctx.setTransform(canvas.width / width, 0, 0, canvas.height / height, 0, 0);
    draw();
  };
  var signs = function (multiply, alpha) {
    var a = layout[0], b = layout[1], c = layout[2];
    var y = a.y - .08 * a.size;
    var size = Math.round(labelSize * 1.55);
    ctx.globalAlpha = alpha;
    text(multiply ? "⊙" : "+", (a.x + b.x) / 2, y, size, "#5e6881");
    text("=", narrow ? c.x : (b.x + c.x) / 2, narrow ? a.label + labelSize * 2.95 : y, size, "#404c66");
    ctx.globalAlpha = 1;
  };
  var travel = function (a, b, f) {
    var arc = sin(f * pi);
    return { x: mix(a.x, b.x, f), y: mix(a.y, b.y, f) - arc * a.size * .06,
      size: mix(a.size, b.size, f) * (1 + .14 * arc) };
  };
  var scene = function (t) {
    var a = layout[0], b = layout[1], c = layout[2];
    var angle = .76 - .27 * cos(t / 8000 * 2 * pi);
    /* Carry the result of one expression to the next. Seeking uses the
       same function as playback, including in the two camera moves. */
    if (t < 6000) {
      var clear = 1 - ease((t - 5500) / 500);
      var prior = .26 + .74 * clamp(t / 1400);
      var correction = clamp((t - 1400) / 2760);
      signs(false, clear);
      field("prior", a, angle, prior, clear);
      field("correction", b, angle, correction, clear);
      field("mask", c, angle, correction, 1, 0, prior);
    } else if (t < 6900) {
      field("mask", travel(c, a, ease((t - 6000) / 900)), angle, 1, 1);
    } else if (t < phases[2].start) {
      var opacity = ease((t - 6900) / 330) * (1 - ease((t - 10500) / 500));
      signs(true, opacity);
      field("mask", a, angle, 1, 1 - ease((t - 10500) / 500));
      var sweep = clamp((t - 7050) / 2200);
      field("weight", b, angle, sweep, ease((t - 6900) / 330));
      field("effective", c, angle, sweep, opacity);
    } else if (t < 11600) {
      var focus = ease((t - phases[2].start) / 600);
      field("weight", travel(b, deployed, focus), angle, 1, 1, focus);
    } else {
      volume(t, angle);
    }
  };

  var stamp = function (ms) { return "0:" + String(Math.floor(ms / 1000)).padStart(2, "0"); };
  function draw() {
    if (!width) { return; }
    var index = phases.length - 1;
    while (elapsed < phases[index].start) { index--; }
    if (index !== stage || slice !== shownSlice) {
      stage = index;
      shownSlice = slice;
      phases.forEach(function (phase, i) {
        tabs.children[i].setAttribute("aria-pressed", String(i === stage));
      });
      var which = "Slice " + (slice + 1) + " of " + n;
      title.textContent = stage < 2 ? "21³ kernel · " + which :
        stage === 2 ? "21 slices × 441 weights" : "21 × 21 × 21 kernel";
      canvas.setAttribute("aria-label", [
        which + ". Fixed prior plus an example correction gives the modulation mask.",
        which + ". The mask scales each weight at the same position.",
        "All 21 planes of one filter. The mask scales every weight. Use the arrows and Enter to inspect a slice.",
        "All 21 scaled slices form a full filter. Inference uses all 9,261 weights without the mask generator."
      ][stage]);
      canvas.tabIndex = stage === 3 ? -1 : 0;
      canvas.classList.toggle("kernel__slices", stage === 2);
      if (stage !== 2) { cursor = -1; }
    }
    var reading = phases[stage].note;
    if (stage === 2) {
      var count = reveal(elapsed).scaled * n * n;
      if (!count) {
        reading = "The teal weights turn blue as the mask scales them.";
      } else if (count < n * n * n) {
        reading = "Mask applied to " + count.toLocaleString("en-US") + " of 9,261 weights";
      } else if (cursor >= 0) {
        reading = "Slice " + (cursor + 1) + " of 21 · Press Enter to inspect.";
      }
    }
    if (stage === 0 && strength === 0) { reading = "With no correction, the mask is exactly the fixed prior."; }
    if (selected >= 0) {
      var c = cells[selected];
      var equation = stage === 0 ? c.prior.toFixed(3) + " + " + c.correction.toFixed(3) + " ≈ " + c.mask.toFixed(3) :
        c.mask.toFixed(3) + " × " + c.weight.toFixed(3) + " ≈ " + c.effective.toFixed(3);
      reading = "Offset (" + c.x + ", " + c.y + ", " + c.z + ") · " + equation;
    }
    if (note.textContent !== reading) { note.textContent = reading; }
    timeline.value = elapsed;
    fill(timeline);
    var time = stamp(elapsed) + " / " + stamp(duration);
    if (time !== timer.textContent) {
      timer.textContent = time;
      timeline.setAttribute("aria-valuetext", time + ", " + phases[stage].name);
    }
    ctx.clearRect(0, 0, width, height);
    scene(elapsed);
  }
  function schedule() {
    window.cancelAnimationFrame(frame);
    var action = playing ? "Pause" : "Play";
    play.setAttribute("aria-label", action);
    play.title = action;
    play.classList.toggle("is-playing", playing);
    note.setAttribute("aria-live", playing ? "off" : "polite");
    if (!playing || !visible || document.hidden) { return; }
    var start = performance.now() - elapsed;
    var tick = function (now) {
      elapsed = Math.max(0, now - start) % duration;
      draw();
      frame = window.requestAnimationFrame(tick);
    };
    frame = window.requestAnimationFrame(tick);
  }
  function stopAt(ms) {
    playing = false;
    if (ms >= phases[2].start) { selected = -1; }
    elapsed = ms;
    schedule();
    draw();
  }
  play.addEventListener("click", function () {
    selected = -1;
    cursor = -1;
    playing = !playing;
    schedule();
  });
  canvas.addEventListener("focus", function () {
    if (canvas.matches(":focus-visible")) { stopAt(phases[stage].still); }
  });
  var inspectSlice = function (index) {
    slice = index;
    cells = layers[slice];
    stopAt(phases[1].still);
  };
  canvas.addEventListener("click", function (event) {
    if (stage === 3) { return; }
    var rect = canvas.getBoundingClientRect();
    if (stage === 2) {
      var col = Math.floor((event.clientX - rect.left) / grid.w);
      var row = Math.floor((event.clientY - rect.top - 2) / grid.h);
      var index = row * grid.cols + col;
      if (index >= 0 && index < n) { inspectSlice(index); }
      return;
    }
    probe = { x: event.clientX - rect.left, y: event.clientY - rect.top, distance: 24, index: -1 };
    scene(elapsed);
    selected = selected === probe.index ? -1 : probe.index;
    probe = null;
    stopAt(phases[stage].still);
  });
  canvas.addEventListener("keydown", function (event) {
    if (stage === 3) { return; }
    if (stage === 2) {
      var move = { ArrowLeft: -1, ArrowRight: 1, ArrowDown: grid.cols, ArrowUp: -grid.cols }[event.key];
      if (event.key === "Enter") { inspectSlice(cursor < 0 ? slice : cursor); return; }
      if (!move && event.key !== "Escape") { return; }
      event.preventDefault();
      cursor = move ? Math.max(0, Math.min(n - 1, (cursor < 0 ? slice : cursor) + move)) : -1;
      stopAt(phases[2].still);
      return;
    }
    var delta = { ArrowLeft: -1, ArrowRight: 1, ArrowDown: n, ArrowUp: -n }[event.key];
    if (!delta && event.key !== "Escape") { return; }
    event.preventDefault();
    if (event.key === "Escape") { selected = -1; }
    else if (selected < 0) { selected = (n * n - 1) / 2; }
    else if (Math.abs(delta) === n || Math.abs(cells[selected].x + delta) <= radius) {
      var next = selected + delta;
      if (next >= 0 && next < cells.length) { selected = next; }
    }
    stopAt(phases[stage].still);
  });
  timeline.addEventListener("input", function () { selected = cursor = -1; stopAt(timeline.valueAsNumber); });
  timeline.addEventListener("keydown", function (event) {
    var dir = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1 }[event.key];
    if (!dir) { return; }
    event.preventDefault();
    selected = cursor = -1;
    stopAt(Math.min(duration, Math.max(0, elapsed + dir * 250)));
  });
  reduced.addEventListener("change", function () {
    if (reduced.matches) { stopAt(phases[stage].still); }
  });
  document.addEventListener("visibilitychange", schedule);
  figure.insertBefore(card, figure.firstChild);
  compute();
  sizeCanvas();
  figure.classList.add("kernel--drawn");
  if (document.fonts) { document.fonts.ready.then(draw); }
  window.addEventListener("resize", sizeCanvas, { passive: true });
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(function (entries) {
      visible = entries[entries.length - 1].intersectionRatio >= .35;
      schedule();
    }, { threshold: .35 }).observe(canvas);
  } else { visible = true; }
  schedule();
})();
