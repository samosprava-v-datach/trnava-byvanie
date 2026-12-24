// Search and sorting of the street table. Without JavaScript the table shows every street.
const SHOWN = 15;
const form = document.getElementById("ulice");
const body = document.getElementById("zoznam");
const more = document.getElementById("viac");
const count = document.getElementById("pocet");
const fold = (text) => text.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().trim();
const value = (cell) => Number(cell.textContent.replace(/\D/g, ""));
const rows = [...body.rows].map((row) => ({
  row, name: row.cells[0].textContent, text: fold(row.cells[0].textContent), values: [...row.cells].map(value),
}));
const names = new Intl.Collator("sk");
let all = false;

function show() {
  const query = fold(form.elements.q.value);
  const column = Number(form.elements.zoradit.value);
  const found = rows
    .filter((r) => r.text.includes(query))
    .sort((a, b) => (column ? b.values[column] - a.values[column] : 0) || names.compare(a.name, b.name));
  body.replaceChildren(...(all ? found : found.slice(0, SHOWN)).map((r) => r.row));
  more.hidden = all || found.length <= SHOWN;
  const n = found.length;
  count.textContent = n ? `${n} ${n === 1 ? "ulica" : n < 5 ? "ulice" : "ulíc"}` : "Žiadna ulica nevyhovuje. Skúste kratší názov.";
}

form.addEventListener("input", () => { all = false; show(); });
form.addEventListener("submit", (event) => event.preventDefault());
more.addEventListener("click", () => { all = true; show(); });
show();
