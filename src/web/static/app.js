// SPA minima: lista ofertas por estado, permite responder preguntas / aprobar / descartar.
let estadoActual = "requiere_manual";

// fetch con manejo de sesion: si el backend responde 401, vuelve al login.
async function fetchAuth(url, opciones) {
  const r = await fetch(url, opciones);
  if (r.status === 401) { window.location.href = "/login"; throw new Error("401"); }
  return r;
}

const api = {
  async resumen() { return (await fetchAuth("/api/resumen")).json(); },
  async ofertas(estado) {
    const q = estado ? `?estado=${encodeURIComponent(estado)}` : "";
    return (await fetchAuth(`/api/ofertas${q}`)).json();
  },
  async oferta(clave) { return (await fetchAuth(`/api/ofertas/${encodeURIComponent(clave)}`)).json(); },
  async accion(clave, accion, body) {
    const r = await fetchAuth(`/api/ofertas/${encodeURIComponent(clave)}/${accion}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!r.ok) throw new Error(await r.text());
    return r.json();
  },
};

async function cerrarSesion() {
  await fetch("/api/logout", { method: "POST" });
  window.location.href = "/login";
}

function claseScore(s) { return s >= 80 ? "alto" : s >= 60 ? "medio" : "bajo"; }
function esc(t) { return (t ?? "").toString().replace(/[<>&]/g, c => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;" }[c])); }

function toast(msg) {
  const t = document.createElement("div");
  t.className = "toast"; t.textContent = msg;
  document.body.appendChild(t);
  requestAnimationFrame(() => t.classList.add("show"));
  setTimeout(() => { t.classList.remove("show"); setTimeout(() => t.remove(), 300); }, 2200);
}

async function cargarResumen() {
  const r = await api.resumen();
  const cont = document.getElementById("resumen");
  const etiquetas = {
    requiere_manual: ["ti-clipboard-text", "Pendientes"],
    aprobada: ["ti-checks", "Aprobadas"],
    postulada: ["ti-mail-fast", "Postuladas"],
    postulado: ["ti-mail-fast", "Postuladas"],
    preview: ["ti-eye", "Preview"],
    descartada: ["ti-trash", "Descartadas"],
    nueva: ["ti-sparkles", "Nuevas"],
    error: ["ti-alert-triangle", "Error"],
  };
  cont.innerHTML = Object.entries(r)
    .map(([k, v]) => {
      const [ic, lbl] = etiquetas[k] || ["ti-tag", esc(k)];
      return `<span class="chip"><i class="ti ${ic}"></i> ${lbl}: <b>${v}</b></span>`;
    })
    .join("") || '<span class="chip">Sin datos aún</span>';
}

function tarjeta(o) {
  const tienePreg = (o.preguntas || []).length > 0;
  const botones = [];
  if (estadoActual === "requiere_manual") {
    if (tienePreg) botones.push(`<button class="btn primario" onclick="abrirResponder('${o.clave}')"><i class="ti ti-message-2"></i> Responder ${o.preguntas.length}</button>`);
    else botones.push(`<button class="btn ok" onclick="accion('${o.clave}','aprobar')"><i class="ti ti-check"></i> Aprobar</button>`);
    botones.push(`<button class="btn danger" onclick="accion('${o.clave}','descartar')"><i class="ti ti-x"></i> Descartar</button>`);
  }
  return `
    <div class="card">
      <h3>${esc(o.titulo)}</h3>
      <div class="meta">
        <span><i class="ti ti-building"></i> ${esc(o.empresa)}</span>
        <span><i class="ti ti-map-pin"></i> ${esc(o.ciudad)}</span>
      </div>
      <div><span class="score ${claseScore(o.score || 0)}"><i class="ti ti-star-filled"></i> ${o.score ?? "—"}</span>
        ${tienePreg ? '<span class="badge preg"><i class="ti ti-help-circle"></i> Preguntas</span>' : ""}</div>
      ${o.razon_score ? `<div class="razon">${esc(o.razon_score)}</div>` : ""}
      <a class="link" href="${esc(o.url)}" target="_blank" rel="noopener"><i class="ti ti-external-link"></i> Ver oferta</a>
      <div class="acciones">${botones.join("")}</div>
    </div>`;
}

async function cargarLista() {
  const lista = document.getElementById("lista");
  lista.innerHTML = '<p class="vacio">Cargando…</p>';
  const ofertas = await api.ofertas(estadoActual);
  lista.innerHTML = ofertas.length
    ? ofertas.map(tarjeta).join("")
    : '<p class="vacio">No hay ofertas en este estado.</p>';
}

async function abrirResponder(clave) {
  const o = await api.oferta(clave);
  const cuerpo = document.getElementById("modal-cuerpo");
  const campos = o.preguntas.map((p, i) => `
    <div class="campo">
      <label>${esc(p)}</label>
      <textarea data-pregunta="${esc(p)}" id="resp_${i}"></textarea>
    </div>`).join("");
  cuerpo.innerHTML = `
    <h2>${esc(o.titulo)}</h2>
    <p class="razon">🏢 ${esc(o.empresa)} · 📍 ${esc(o.ciudad)}</p>
    <form onsubmit="return enviarRespuestas(event, '${o.clave}')">
      ${campos}
      <div class="acciones">
        <button type="submit" class="btn ok"><i class="ti ti-check"></i> Guardar y aprobar</button>
        <button type="button" class="btn ghost" onclick="cerrarModal()"><i class="ti ti-x"></i> Cancelar</button>
      </div>
    </form>`;
  document.getElementById("modal").classList.remove("oculto");
}

async function enviarRespuestas(ev, clave) {
  ev.preventDefault();
  const respuestas = {};
  document.querySelectorAll("#modal-cuerpo textarea").forEach(t => {
    respuestas[t.dataset.pregunta] = t.value.trim();
  });
  await api.accion(clave, "responder", { respuestas });
  cerrarModal();
  toast("Respuestas guardadas ✓ oferta aprobada");
  await refrescar();
  return false;
}

async function accion(clave, acc) {
  await api.accion(clave, acc);
  toast(acc === "aprobar" ? "Oferta aprobada ✓" : "Oferta descartada");
  await refrescar();
}

function cerrarModal() { document.getElementById("modal").classList.add("oculto"); }

async function refrescar() { await Promise.all([cargarResumen(), cargarLista()]); }

// ---------------- Control ON/OFF del bot ----------------
async function estadoBot() {
  try {
    const r = await (await fetchAuth("/api/sistema/estado")).json();
    const span = document.getElementById("estado-bot");
    const on = !!r.corriendo;
    span.innerHTML = `<i class="ti ti-point-filled"></i> ` +
      (on ? `Bot encendido · PID ${r.pid}` : "Bot apagado");
    span.className = "estado-bot " + (on ? "on" : "off");
    document.getElementById("btn-encender").disabled = on;
    document.getElementById("btn-apagar").disabled = !on;
  } catch (e) { /* ignora */ }
}

async function encenderBot() {
  await fetchAuth("/api/sistema/encender", { method: "POST" });
  toast("Encendiendo el bot…");
  setTimeout(estadoBot, 1500);
}

async function apagarBot() {
  await fetchAuth("/api/sistema/apagar", { method: "POST" });
  toast("Apagando el bot…");
  setTimeout(estadoBot, 1000);
}

document.querySelectorAll(".tab").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach(b => b.classList.remove("activo"));
    btn.classList.add("activo");
    estadoActual = btn.dataset.estado;
    cargarLista();
  });
});

document.getElementById("modal").addEventListener("click", e => {
  if (e.target.id === "modal") cerrarModal();
});

refrescar();
estadoBot();
setInterval(cargarResumen, 15000); // refresca metricas periodicamente
setInterval(estadoBot, 5000);      // refresca estado del bot
