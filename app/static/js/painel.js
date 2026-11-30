/* Gráfico de barras dos gastos por categoria. A tabela ao lado do gráfico traz os mesmos
   dados, então a página continua útil se o script não carregar. */
(function () {
  var fonte = document.getElementById("dados-grafico");
  var canvas = document.getElementById("grafico-categorias");
  if (!fonte || !canvas || typeof Chart === "undefined") {
    return;
  }

  var dados = JSON.parse(fonte.textContent);
  var moeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
  var reduzirMovimento =
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  new Chart(canvas, {
    type: "bar",
    data: {
      labels: dados.rotulos,
      datasets: [{ data: dados.valores, backgroundColor: "#0b6e55", borderRadius: 4, maxBarThickness: 28 }],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      animation: reduzirMovimento ? false : {},
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: function (contexto) {
              return dados.textos[contexto.dataIndex];
            },
          },
        },
      },
      scales: {
        x: {
          beginAtZero: true,
          ticks: {
            callback: function (valor) {
              return moeda.format(valor / 100);
            },
          },
        },
        y: { ticks: { autoSkip: false } },
      },
    },
  });
})();
