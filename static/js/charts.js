// Draws each chart of a page from the JSON named by its data-chart. Chart.js is loaded before this.
const styles = getComputedStyle(document.documentElement);
const token = (name) => styles.getPropertyValue(name).trim();
const DAY = 86400000; // ms
const BAR_COLORS = { Flash: "--chart-flash", Send: "--chart-send", Fail: "--chart-2" };

const fontSize = parseFloat(styles.fontSize) * 0.875;
const dateText = (day, options) =>
  new Date(day * DAY).toLocaleDateString("en-GB", { timeZone: "UTC", ...options });

// Four days or fewer, from the first to the last.
function evenDays(first, last) {
  const days = [0, 1, 2, 3].map((step) => Math.round(first + ((last - first) * step) / 3));
  return [...new Set(days)].map((value) => ({ value }));
}

function lineChart({ series, range, step }) {
  const colors = [token("--chart-1"), token("--chart-2")];
  const datasets = series.map(({ label, points }, index) => ({
    label,
    data: points.map(({ date, value, text }) => ({ x: Date.parse(date) / DAY, y: value, text })),
    borderColor: colors[index],
    borderWidth: 2,
    // Many points would hide the line.
    pointRadius: points.length > 20 ? 2 : 4,
    clip: 8,
    pointHoverRadius: 6,
    pointBackgroundColor: colors[index],
    pointHoverBackgroundColor: colors[index],
  }));
  const days = datasets.flatMap(({ data }) => data.map(({ x }) => x));
  const isLong = Math.max(...days) - Math.min(...days) > 300;
  const tickDate = isLong ? { month: "short", year: "2-digit" } : { day: "numeric", month: "short" };
  // A scale such as 1 to 5 is always shown whole, so mesocycles compare.
  const scale = range ? { min: range[0], max: range[1] } : { grace: "10%" };
  return {
    type: "line",
    data: { datasets },
    options: {
      aspectRatio: 1.6,
      // A tap anywhere shows the values of the nearest day.
      interaction: { mode: "nearest", axis: "x", intersect: false },
      scales: {
        x: {
          type: "linear",
          bounds: "data",
          grid: { display: false },
          afterBuildTicks: (axis) => {
            axis.ticks = evenDays(axis.min, axis.max);
          },
          ticks: { maxRotation: 0, callback: (day) => dateText(day, tickDate) },
        },
        y: { ...scale, grid: { color: token("--sunk") }, ticks: { maxTicksLimit: 6, stepSize: step } },
      },
      plugins: {
        tooltip: {
          callbacks: {
            title: ([item]) =>
              dateText(item.parsed.x, { day: "numeric", month: "short", year: "numeric" }),
            label: ({ dataset, raw }) => [dataset.label, raw.text].filter(Boolean).join(": "),
          },
        },
      },
    },
  };
}

function barChart({ labels, bars }) {
  return {
    type: "bar",
    data: {
      labels: bars.map(({ label }) => label),
      datasets: labels.map((label, index) => ({
        label,
        data: bars.map(({ counts }) => counts[index]),
        backgroundColor: token(BAR_COLORS[label]),
        hoverBackgroundColor: token(BAR_COLORS[label]),
        borderRadius: 4,
        maxBarThickness: 24,
      })),
    },
    options: {
      indexAxis: "y",
      // Bars keep their thickness, so more grades make a taller chart.
      aspectRatio: 340 / (36 * bars.length + 30),
      interaction: { mode: "index", axis: "y", intersect: false },
      scales: {
        x: { stacked: true, grid: { color: token("--sunk") }, ticks: { precision: 0 } },
        y: { stacked: true, grid: { display: false } },
      },
    },
  };
}

const font = token("--font");
// A canvas does not redraw when the font arrives.
await document.fonts.load(`${fontSize}px ${font}`);

const { Chart } = window;
Chart.defaults.font.family = font;
Chart.defaults.font.size = fontSize;
Chart.defaults.color = token("--muted");
Chart.defaults.animation = false;
Chart.defaults.plugins.tooltip.backgroundColor = token("--text");
Chart.defaults.plugins.legend.display = false;

for (const canvas of document.querySelectorAll("[data-chart]")) {
  const data = JSON.parse(document.getElementById(canvas.dataset.chart).textContent);
  new Chart(canvas, data.type === "line" ? lineChart(data) : barChart(data));
}
