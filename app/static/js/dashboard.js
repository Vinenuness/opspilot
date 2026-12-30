async function loadStats() {
  const response = await fetch("/api/stats");
  if (!response.ok) throw new Error("Não foi possível carregar os indicadores.");
  const stats = await response.json();
  document.getElementById("metric-resolved").textContent = stats.resolved;
  document.getElementById("metric-success").textContent = stats.success_rate;
  document.getElementById("metric-pending").textContent = stats.pending_approval;
  document.getElementById("metric-hours").textContent = stats.hours_saved;
  const canvas = document.getElementById("runs-chart");
  if (!canvas || typeof Chart === "undefined") return;
  new Chart(canvas, {
    type: "bar",
    data: {
      labels: stats.recent.map(item => item.label),
      datasets: [{
        label: "Execuções",
        data: stats.recent.map(() => 1),
        backgroundColor: stats.recent.map(item => item.status === "Concluído" ? "rgba(16,185,129,.75)" : item.status === "Falhou" ? "rgba(244,63,94,.75)" : "rgba(14,165,233,.75)"),
        borderRadius: 5,
        barThickness: 18
      }]
    },
    options: {
      maintainAspectRatio: false,
      plugins: {legend: {display: false}, tooltip: {callbacks: {label: item => stats.recent[item.dataIndex].playbook + " · " + stats.recent[item.dataIndex].status}}},
      scales: {
        x: {grid: {display: false}, ticks: {color: "#64748b", maxRotation: 0, autoSkip: true}},
        y: {beginAtZero: true, ticks: {stepSize: 1, color: "#64748b"}, grid: {color: "rgba(51,65,85,.35)"}}
      }
    }
  });
}

document.getElementById("simulate-btn")?.addEventListener("click", async event => {
  const button = event.currentTarget;
  button.disabled = true;
  try {
    const item = await postJson("/api/incidents", {playbook_id: document.getElementById("playbook-select").value, triggered_by: "operator"});
    showToast(item.status === "Aguardando Aprovação" ? `Incidente #${item.id} enviado para aprovação.` : `Incidente #${item.id}: ${item.status}.`);
    window.setTimeout(() => window.location.reload(), 700);
  } catch (error) {
    showToast(error.message, true);
  } finally {
    button.disabled = false;
  }
});

document.getElementById("pending-list")?.addEventListener("click", async event => {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  const row = button.closest("[data-incident-id]");
  const action = button.dataset.action;
  if (action === "reject" && !window.confirm("Confirma recusar a execução deste playbook?")) return;
  button.disabled = true;
  try {
    const incident = await postJson(`/api/incidents/${row.dataset.incidentId}/${action}`, {actor: "ops-admin"});
    showToast(`Incidente #${incident.id}: ${incident.status}.`);
    window.setTimeout(() => window.location.reload(), 700);
  } catch (error) {
    showToast(error.message, true);
    button.disabled = false;
  }
});

loadStats().catch(error => showToast(error.message, true));
