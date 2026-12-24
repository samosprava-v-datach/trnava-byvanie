// The map: what it shows, zoom, moving and the text about the chosen street or mark.
(() => {
  const box = document.querySelector(".map");
  const svg = box.querySelector("svg");
  const picked = document.querySelector(".picked");
  const [, , width, height] = svg.getAttribute("viewBox").split(" ").map(Number);
  const hint = picked.textContent;
  let view = { x: 0, y: 0, zoom: 1 };
  let chosen = null;

  const number = (n) => String(n).replace(/\B(?=(\d{3})+$)/g, "\u00a0");

  function draw() {
    const [w, h] = [width / view.zoom, height / view.zoom];
    view.x = Math.min(Math.max(view.x, 0), width - w);
    view.y = Math.min(Math.max(view.y, 0), height - h);
    svg.setAttribute("viewBox", `${view.x} ${view.y} ${w} ${h}`);
    svg.style.setProperty("--zoom", view.zoom);
    box.classList.toggle("near", view.zoom > 1); // names of small projects need room
    // Without zoom a finger scrolls the page, with zoom it moves the map.
    svg.style.touchAction = view.zoom > 1 ? "none" : "pan-y";
    box.querySelector('[data-zoom="out"]').disabled = view.zoom === 1;
    box.querySelector('[data-zoom="in"]').disabled = view.zoom === 8;
  }

  function zoom(factor) {
    const next = Math.min(Math.max(view.zoom * factor, 1), 8);
    view.x += width / view.zoom / 2 - width / next / 2;
    view.y += height / view.zoom / 2 - height / next / 2;
    view.zoom = next;
    draw();
  }

  function choose(item) {
    chosen?.classList.remove("chosen");
    chosen = item;
    if (!item) { picked.textContent = hint; return; }
    item.classList.add("chosen");
    item.parentNode.append(item); // the chosen street is drawn above the others
    const d = item.dataset;
    picked.textContent = d.text ?? `${d.name}: ${number(d.n)} obyvateľov, deti ${d.kids} %, seniori ${d.seniors} %`;
  }

  // Lines are thin, so a tap looks for the nearest street or mark around it.
  function near(x, y) {
    for (const distance of [0, 4, 8, 13]) {
      for (let step = 0; step < (distance ? 12 : 1); step++) {
        const angle = (step / 12) * 2 * Math.PI;
        const item = document.elementFromPoint(x + distance * Math.cos(angle), y + distance * Math.sin(angle))?.closest(".street, .spot, .school");
        if (item) return item;
      }
    }
    return null;
  }

  function mode(name) {
    box.dataset.mode = name;
    document.querySelectorAll(".legend").forEach((line) => { line.hidden = line.dataset.for !== name; });
    choose(null);
  }

  let start = null;
  svg.addEventListener("pointerdown", (event) => { start = { x: event.clientX, y: event.clientY, view: { ...view }, moved: false }; });
  addEventListener("pointermove", (event) => {
    if (!start) return;
    const [dx, dy] = [event.clientX - start.x, event.clientY - start.y];
    if (Math.hypot(dx, dy) > 6) start.moved = true;
    if (!start.moved || view.zoom === 1) return;
    const scale = width / view.zoom / svg.clientWidth;
    view.x = start.view.x - dx * scale;
    view.y = start.view.y - dy * scale;
    draw();
  });
  addEventListener("pointerup", (event) => {
    if (start && !start.moved) choose(near(event.clientX, event.clientY));
    start = null;
  });
  addEventListener("pointercancel", () => { start = null; });
  box.addEventListener("click", (event) => {
    const button = event.target.closest("[data-zoom]");
    if (button) zoom(button.dataset.zoom === "in" ? 2 : 0.5);
  });
  document.querySelectorAll('[name="mapa"]').forEach((input) => {
    input.addEventListener("change", () => mode(input.value));
    if (input.checked) mode(input.value); // a browser can restore the last choice
  });
  draw();
})();
