# 🤖 Auto-Postulador de Empleos

Asistente personal que **busca ofertas de software en Computrabajo**, las
**puntúa con IA (Claude)** según tu perfil y se **postula de forma
semi-automática**, pidiéndote aprobación por **Telegram**. Si una oferta tiene
preguntas del reclutador, **pausa y te avisa** para que las respondas a mano.

Incluye un **panel web (glassmorphism)** para revisar el historial y encender o
apagar el bot, y **control completo por Telegram** con comandos.

> ⚠️ **Uso personal y responsable.** Respeta los Términos de Servicio de cada
> portal, usa límites de postulación por día y evita el spam. LinkedIn **no**
> está incluido porque prohíbe la automatización (riesgo de baneo de cuenta).

---

## ✨ Características

- 🔎 **Búsqueda automática** en Computrabajo (Colombia) por palabras clave y ciudades.
- 🧠 **Filtro en 2 capas:** un pre-filtro gratuito (palabras de exclusión + señales
  técnicas) y luego **Claude** puntúa de 0 a 100 la afinidad con tu perfil.
- 🙋 **Human-in-the-loop:** apruebas cada postulación por Telegram (✅/❌); si hay
  preguntas, las respondes tú.
- 📱 **Control por Telegram:** comandos `/buscar`, `/prueba`, `/estado`, `/sesion`.
- 🖥️ **Panel web:** dashboard para ver ofertas, responder preguntas y **encender/apagar**
  el bot con un botón.
- 🛡️ **Anti-bloqueo:** sesión persistente, User-Agent realista, pausas con jitter.
- 💾 **Historial en SQLite:** deduplica ofertas y guarda estado de cada una.

---

## 🏗️ Arquitectura

```
   Búsqueda (Playwright)
        │  ofertas
        ▼
   Pre-filtro (palabras) ──► descarta lo que no es software (gratis)
        │
        ▼
   Puntuación (Claude IA) ──► score 0-100
        │  score ≥ umbral
        ▼
   Aprobación (Telegram) ──► ✅ / ❌     ┌─ ¿preguntas? ─► requiere_manual
        │                                │
        ▼                                ▼
   Postulación (click "Aplicar") ──► verifica que quedó postulado
        │
        ▼
   Historial (SQLite)  ◄──►  Panel web (FastAPI)  ◄── encender/apagar bot
```

**Dos procesos desacoplados** que se comunican vía la base de datos:
- **Worker / Bot** (`src/bot.py`, `src/main.py`): busca, puntúa y postula.
- **Panel web** (`src/web/`): revisa, responde preguntas y controla el bot.

---

## 🛠️ Tecnologías

| Capa | Tecnología |
|------|-----------|
| Automatización navegador | **Playwright** (Chromium) |
| IA / matching | **Claude API** (`claude-sonnet-4-6`) |
| Backend web | **FastAPI** + **Uvicorn** |
| Frontend | HTML/CSS/JS vanilla · **Tabler Icons** · glassmorphism |
| Notificaciones / control | **Telegram Bot API** |
| Base de datos | **SQLite** |
| Lenguaje | **Python 3.13** |

---

## 📂 Estructura del proyecto

```
PROJECT-SEND-WORK/
├── README.md                 ← este archivo (descripción)
├── DESPLIEGUE.md             ← instrucciones de instalación y despliegue
├── requirements.txt
├── .env.example              ← plantilla de configuración
├── config/
│   └── perfil.json           ← tu perfil, palabras clave y filtros
├── src/
│   ├── config.py             ← carga .env + perfil
│   ├── models.py             ← Oferta, ResultadoPostulacion
│   ├── db.py                 ← SQLite (historial + dedup)
│   ├── matcher.py            ← puntuación con Claude
│   ├── notifier.py           ← Telegram (notificar + aprobar)
│   ├── main.py               ← orquestador (CLI) + correr_busqueda()
│   ├── login.py              ← inicio de sesión único (guarda la sesión)
│   ├── bot.py                ← bot de Telegram (comandos + aprobaciones)
│   ├── control.py            ← encender/apagar el bot (lo usa la web)
│   ├── adapters/
│   │   ├── base.py           ← contrato de portal
│   │   └── computrabajo.py   ← scraper + postulación (Playwright)
│   └── web/
│       ├── api.py            ← FastAPI (endpoints + estáticos)
│       ├── repositorio.py    ← consultas de la web
│       └── static/           ← index.html · styles.css · app.js
└── tools/                    ← utilidades (chat_id, exportar sesión, inspectores)
```

---

## 🚦 Estados de una oferta

| Estado | Significado |
|--------|-------------|
| `nueva` | Encontrada y puntuada, esperando decisión |
| `preview` | Coincidió en modo seguro (`--dry-run`), no se postuló |
| `requiere_manual` | Tiene preguntas: hay que responderlas a mano |
| `aprobada` | Aprobada (lista para postular) |
| `postulado` | Postulación enviada ✓ |
| `descartada` | Bajo puntaje, rechazada o filtrada |
| `error` | Falló la postulación |

---

## 📱 Comandos de Telegram

| Comando | Acción |
|---------|--------|
| `/buscar` | Busca y postula (apruebas cada oferta) |
| `/prueba` | Modo seguro: busca y puntúa, **no** postula |
| `/estado` | Resumen del historial |
| `/sesion` | Verifica si la sesión de Computrabajo sigue activa |
| `/ayuda` | Lista de comandos |

---

## 🚀 Instalación y uso

Toda la guía paso a paso (local y en servidor) está en 👉 **[DESPLIEGUE.md](DESPLIEGUE.md)**.

Resumen rápido:

```bash
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
copy .env.example .env        # completa tus claves
python -m src.login           # inicia sesión en Computrabajo (una vez)
python -m src.bot             # enciende el bot de Telegram
```

---

## 🗺️ Roadmap

- [x] MVP Computrabajo + IA + Telegram
- [x] Control por Telegram (comandos)
- [x] Modo seguro `--dry-run`
- [x] Panel web con encendido/apagado del bot
- [x] Diseño glassmorphism + Tabler Icons
- [ ] Verificación final de `postular()` en vivo
- [ ] Reutilizar respuestas guardadas a preguntas frecuentes
- [ ] LinkedIn en modo supervisado (Easy Apply con clic humano)
- [ ] Programar ejecuciones (cron / tarea programada)

---

## ⚖️ Aviso legal

Proyecto de uso personal con fines educativos y de productividad. El usuario es
responsable de cumplir los Términos de Servicio de cada plataforma. No se
almacenan contraseñas: la autenticación se hace mediante sesión del navegador.
