// This post works as prose, video and tables without JavaScript.
(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  const movie = byId("mix-video"), play = byId("mix-play");
  function cover() {
    movie.controls = false;
    play.querySelector("span").textContent = movie.ended ? "Replay" : "Play";
    play.setAttribute("aria-label", (movie.ended ? "Replay" : "Play") + " the 29-second film");
    play.hidden = false;
  }
  function useControls() {
    movie.controls = true;
    play.hidden = true;
  }
  movie.addEventListener("playing", useControls);
  movie.addEventListener("error", useControls);
  movie.addEventListener("ended", cover);
  play.addEventListener("click", () => {
    if (movie.ended) movie.currentTime = 0;
    useControls();
    movie.focus({preventScroll: true});
    movie.play().catch(useControls);
  });
  if (movie.paused && !movie.error) cover();

  const budget = byId("budget");
  const slider = byId("decision-hour");
  function hours(n) {
    return n + (n === 1 ? " hour" : " hours");
  }
  function spend() {
    const first = slider.valueAsNumber;
    const full = Number(slider.max);
    const total = full + first;
    const difference = total - 12;
    const answer = difference === 0 ? "Exactly on budget." :
      hours(Math.abs(difference)) + (difference < 0 ? " left in the budget." : " over budget.");
    byId("cut-time").textContent = first + " h";
    budget.querySelector(".mix-cut b").textContent = first === full ? "Finish" : "Stop";
    byId("hour-label").textContent = hours(first);
    slider.setAttribute("aria-valuetext", hours(first) + " per run");
    budget.style.setProperty("--used", 100 * first / full + "%");
    byId("hour-cost").textContent = hours(total) + " used. " + answer +
      (first === full ? " Both runs finish." : " You skip " + hours(full - first) + " of training.");
  }
  slider.hidden = false;
  budget.querySelector("label").hidden = false;
  slider.addEventListener("input", spend);
  spend();

  const domains = {macro:"Average", dolma_books:"Books", dolma_stack:"Code · Stack",
    c4_en:"C4", "dolma_common-crawl":"Common Crawl", dolma_pes2o:"PeS2o",
    dolma_reddit:"Reddit", dolma_wiki:"Wiki", ice:"ICE", m2d2_s2orc:"S2ORC",
    pile:"Pile", wikitext_103:"WikiText"};
  const control = byId("mix-select"), reveal = byId("mix-reveal");
  const buttons = document.querySelectorAll("#replay [data-case]");
  // The two blend IDs can be in the opposite order to the alphabetical CSV.
  // The archived decision, final leader and excess loss are indexed by recipe name.
  function replay(d) {
    const name = id => d.labels[id];
    d.pairs.forEach(([a,b],i) => control.add(new Option(name(a) + " vs " + name(b), i)));
    let selected = d.cases.reversal, shown = false;
    function draw() {
      const [a,b] = d.pairs[selected], result = d.calls[selected];
      const letter = id => id === a ? "A" : "B";
      function lead(stage, field="macro") {
        const gap = d[stage][b][field] - d[stage][a][field];
        if (!gap) return "Tie";
        const amount = Math.abs(gap);
        return (gap > 0 ? "A" : "B") + " by " + (amount < .00005 ? "<0.0001" : amount.toFixed(4));
      }
      byId("recipe-a").textContent = name(a);
      byId("recipe-b").textContent = name(b);
      byId("first-score").textContent = lead("early");
      byId("early-choice").textContent = result.pick ? "Keep " + letter(result.pick) : "Wait";
      byId("last-score").textContent = shown ? lead("long") : "Hidden";
      reveal.setAttribute("aria-expanded", String(shown));
      reveal.textContent = shown ? "Hide the finish" : "Reveal the finish";
      const winner = letter(result.winner);
      let note = result.pick ? "The lead exceeds 0.01. Would you stop the other run?" :
        "The lead is within 0.01 nats per token. Both recipes keep training.";
      if (shown) {
        const cost = result.regret.toFixed(5) + " nats per token";
        if (!result.pick) note = "The agent waited. Picking the early leader would have cost " + cost + " in extra loss.";
        else if (result.pick === result.winner) note = winner + " kept the lead. The early choice cost no extra loss.";
        else note = winner + " overtook " + letter(result.pick) + ". The early choice cost " + cost + " in extra loss.";
      }
      byId("mix-explanation").textContent = note;
      control.value = String(selected);
      for (const btn of buttons) btn.setAttribute("aria-pressed", String(d.cases[btn.dataset.case] === selected));
      const table = byId("mix-scores");
      table.replaceChildren();
      for (const [id,label] of Object.entries(domains)) {
        const row = table.insertRow(), title = document.createElement("th");
        title.scope = "row";
        title.textContent = label;
        row.appendChild(title);
        row.insertCell().textContent = lead("early",id);
        row.insertCell().textContent = shown ? lead("long",id) : "Hidden";
      }
    }
    function choose(i) {
      selected = i;
      shown = false;
      draw();
    }
    for (const btn of buttons) btn.onclick = () => choose(d.cases[btn.dataset.case]);
    control.onchange = () => choose(Number(control.value));
    reveal.onclick = () => { shown = !shown; draw(); };
    draw();
    byId("mix-fallback").hidden = true;
    byId("mix-interactive").hidden = false;
  }
  fetch(byId("mix-data").href).then(response => {
    if (!response.ok) throw new Error("Missing replay data");
    return response.json();
  }).then(replay).catch(() => {
    // Keep both measured checkpoints readable if the optional data file is unavailable.
    byId("mix-fallback").hidden = false;
    byId("mix-interactive").hidden = true;
  });
})();
