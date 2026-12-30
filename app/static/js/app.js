function showToast(message, isError=false) {
  const toast = document.getElementById("toast");
  if (!toast) return;
  toast.textContent = message;
  toast.classList.remove("hidden", "error");
  if (isError) toast.classList.add("error");
  window.clearTimeout(window.opsPilotToastTimer);
  window.opsPilotToastTimer = window.setTimeout(() => toast.classList.add("hidden"), 4500);
}

async function postJson(url, payload={}) {
  const response = await fetch(url, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload)
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "A solicitação falhou.");
  return data;
}
