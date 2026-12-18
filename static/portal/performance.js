const canvas = document.querySelector('#kpi-chart');
if (canvas && window.Chart) {
  const payload = JSON.parse(document.querySelector('#kpi-chart-data')?.textContent || '{"labels":[],"values":[]}');
  new Chart(canvas, {
    type: 'line',
    data: { labels: payload.labels, datasets: payload.datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: payload.datasets.length > 1 } },
      scales: { y: { beginAtZero: true, suggestedMax: 100, ticks: { callback: (value) => `${value}%` } }, x: { grid: { display: false } } },
    },
  });
}
