const gate = document.getElementById("gate");
function showCurrent() {
  const [v, ...current] = curves[gate.value];
  const temps = [-20, 25, 60, 100];
  const spread = (Math.max(...current) - Math.min(...current)) / current[1];
  document.getElementById("voltage").textContent = v.toFixed(6) + " V";
  document.getElementById("values").innerHTML = current.map((i, n) =>
    `<div>${temps[n]} °C <b>${i.toFixed(2)} µA</b></div>`
  ).join("") + `<div>Spread <b>${(100 * spread).toFixed(2)}%</b></div>`;
}
gate.oninput = showCurrent;
showCurrent();

