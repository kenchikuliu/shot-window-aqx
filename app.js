"use strict";

const data = window.SHOT_WINDOW;
const get = id => document.getElementById(id);
const filters = ["team", "state", "period"].map(get);
const states = ["Trailing", "Level", "Leading"];
const width = 6;
const height = 4;
const canvas = get("heatmap");
const context = canvas.getContext("2d");

function aggregate(rows) {
  const total = { seconds: 0, shots: 0, goals: 0, xg: 0, bins: Array.from({ length: width * height }, () => [0, 0]) };
  for (const row of rows) {
    for (const field of ["seconds", "shots", "goals", "xg"]) total[field] += row[field];
    row.bins.forEach(([count, xg], index) => {
      total.bins[index][0] += count;
      total.bins[index][1] += xg;
    });
  }
  return total;
}

function subset(ignoreState = false) {
  const [team, state, half] = filters.map(element => element.value);
  return data.filter(row =>
    (!team || row.team === team)
    && (ignoreState || !state || row.state === state)
    && (!half || row.period === Number(half))
  );
}

function rates(total) {
  return {
    minutes: (total.seconds / 60).toFixed(1),
    per90: total.seconds ? (5400 * total.shots / total.seconds).toFixed(1) : "—",
    quality: total.shots ? (total.xg / total.shots).toFixed(3) : "—"
  };
}

function row(values) {
  const element = document.createElement("tr");
  values.forEach((value, index) => {
    const cell = document.createElement(index === 0 ? "th" : "td");
    if (index === 0) cell.scope = "row";
    cell.textContent = value;
    element.append(cell);
  });
  return element;
}

function zoneName(index) {
  const columns = ["Defensive end", "Defensive third", "Own midfield", "Opposition midfield", "Attacking third", "Attacking end"];
  const bands = ["Left flank", "Inside left", "Inside right", "Right flank"];
  return columns[index % width] + " · " + bands[Math.floor(index / width)];
}

function drawField(total) {
  const { width: fullWidth, height: fullHeight } = canvas;
  const bandWidth = fullWidth / width;
  const bandHeight = fullHeight / height;
  const topCount = Math.max(...total.bins.map(([count]) => count)) || 1;
  context.clearRect(0, 0, fullWidth, fullHeight);
  total.bins.forEach(([count], index) => {
    const x = bandWidth * (index % width);
    const y = bandHeight * Math.floor(index / width);
    context.fillStyle = count ? "rgba(248,201,112," + (0.15 + 0.77 * Math.sqrt(count / topCount)) + ")" : "#245541";
    context.fillRect(x, y, bandWidth, bandHeight);
    context.strokeStyle = "#104432";
    context.lineWidth = 1;
    context.strokeRect(x + .5, y + .5, bandWidth - 1, bandHeight - 1);
    if (count) {
      context.fillStyle = Math.sqrt(count / topCount) > .45 ? "#132a21" : "#fff";
      context.font = "bold 26px Segoe UI, sans-serif";
      context.textAlign = "center";
      context.textBaseline = "middle";
      context.fillText(String(count), x + bandWidth / 2, y + bandHeight / 2);
    }
  });
  context.strokeStyle = "#f2f9ee";
  context.lineWidth = 2;
  context.strokeRect(10, 10, fullWidth - 20, fullHeight - 20);
  context.beginPath();
  context.moveTo(fullWidth / 2, 10);
  context.lineTo(fullWidth / 2, fullHeight - 10);
  context.stroke();
  context.beginPath();
  context.arc(fullWidth / 2, fullHeight / 2, 57, 0, 2 * Math.PI);
  context.stroke();
  for (const inset of [10, fullWidth - 106]) {
    context.strokeRect(inset, (fullHeight - 230) / 2, 96, 230);
  }
  canvas.setAttribute("aria-label", "Pitch heat map for " + total.shots + " non-penalty shots. Zone totals follow.");
}

function render() {
  const total = aggregate(subset());
  const summary = rates(total);
  get("shots").textContent = total.shots;
  get("rate").textContent = summary.per90;
  get("quality").textContent = summary.quality;
  get("minutes").textContent = summary.minutes;
  get("note").textContent = total.shots
    ? "Colors scale to this selection." + (total.shots < 15 ? " Fewer than 15 shots in this view." : "")
    : "No shots in this selection.";
  const eligible = subset(true);
  get("comparison").replaceChildren(...states.map(state => {
    const detail = rates(aggregate(eligible.filter(record => record.state === state)));
    return row([state, detail.per90, detail.quality]);
  }));
  get("zones").replaceChildren(...total.bins.map(([count, xg], index) =>
    row([zoneName(index), count, xg.toFixed(2)])
  ));
  drawField(total);
}

function csvCell(value) {
  return '"' + String(value).replaceAll('"', '""') + '"';
}

get("export").addEventListener("click", () => {
  const total = aggregate(subset());
  const labels = filters.map(element => element.selectedOptions[0].textContent);
  const entries = total.bins.map(([count, xg], index) => [...labels, zoneName(index), count, xg.toFixed(6)]);
  const table = [["Team", "Score state", "Half", "Pitch zone", "Non-penalty shots", "StatsBomb xG"], ...entries];
  const contents = table.map(values => values.map(csvCell).join(",")).join("\r\n") + "\r\n";
  const url = URL.createObjectURL(new Blob([contents], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "shot-window-view.csv";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

for (const team of [...new Set(data.map(entry => entry.team))].sort((a, b) => a.localeCompare(b))) {
  get("team").add(new Option(team));
}
for (const filter of filters) filter.addEventListener("change", render);
render();
