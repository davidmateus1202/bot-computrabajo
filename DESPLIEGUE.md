# 🚀 Guía de despliegue

Instrucciones para instalar y ejecutar el **Auto-Postulador**, tanto en tu PC
(local) como en un servidor (producción 24/7).

---

## 📋 Requisitos previos

- **Python 3.11+** (probado en 3.13)
- **Git** (opcional)
- Una cuenta de **Computrabajo** (el login puede ser con Google)
- Una **API key de Claude** → [console.anthropic.com](https://console.anthropic.com)
- Un **bot de Telegram** (lo creas gratis con @BotFather)

---

## 🖥️ PARTE 1 — Instalación local

### 1. Clonar / abrir el proyecto

```powershell
cd C:\Projects\PROJECT-SEND-WORK
```

### 2. Crear el entorno virtual e instalar dependencias

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

> En Linux/Mac: `source .venv/bin/activate` en vez de `.\.venv\Scripts\activate`.

### 3. Configurar las credenciales (`.env`)

```powershell
copy .env.example .env
notepad .env
```

Completa estas variables:

| Variable | Cómo obtenerla |
|----------|----------------|
| `ANTHROPIC_API_KEY` | console.anthropic.com → API Keys (empieza con `sk-ant-`) |
| `ANTHROPIC_MODEL` | déjalo en `claude-sonnet-4-6` |
| `TELEGRAM_BOT_TOKEN` | escribe a [@BotFather](https://t.me/BotFather) → `/newbot` |
| `TELEGRAM_CHAT_ID` | ver paso 4 |

Parámetros de comportamiento (opcionales):

```ini
SCORE_MINIMO=70                 # puntaje mínimo para postular (0-100)
MAX_POSTULACIONES_POR_RUN=10    # tope por ejecución (anti-spam)
REQUIERE_APROBACION=true        # pide aprobación por Telegram antes de postular
```

### 4. Obtener tu `TELEGRAM_CHAT_ID`

1. Escríbele cualquier mensaje (ej. `hola`) a **tu** bot en Telegram.
2. Ejecuta:
   ```powershell
   .\.venv\Scripts\python.exe -m tools.obtener_chat_id
   ```
3. Copia el número que imprime en `TELEGRAM_CHAT_ID` dentro de `.env`.

### 5. Iniciar sesión en Computrabajo (una sola vez)

```powershell
.\.venv\Scripts\python.exe -m src.login
```

Se abre Chromium → inicia sesión (incluido Google/2FA si aplica) → vuelve a la
terminal y presiona **ENTER**. La sesión queda guardada en `playwright_user_data/`.

### 6. Personalizar tu perfil y filtros

Edita `config/perfil.json`:
- `palabras_clave_busqueda`: los cargos a buscar.
- `ciudades`: dónde buscar.
- `preferencias.evitar_palabras`: términos que descartan una oferta.
- `preferencias.senales_tecnicas`: palabras que confirman que es de software.

---

## ▶️ PARTE 2 — Formas de ejecutar

Tienes **tres modos**, según lo que necesites:

### A) Línea de comandos (corrida única)

```powershell
# Modo seguro: busca y puntúa, NO postula (ideal para probar)
.\.venv\Scripts\python.exe -m src.main --dry-run

# Corrida real: busca y postula (pide aprobación por Telegram)
.\.venv\Scripts\python.exe -m src.main
```

### B) Bot de Telegram (control por chat)

```powershell
.\.venv\Scripts\python.exe -m src.bot
```

Deja la ventana abierta y controla todo desde Telegram:
`/buscar` · `/prueba` · `/estado` · `/sesion` · `/ayuda`

### C) Panel web (dashboard + encender/apagar)

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.web.api:app --port 8000
```

Abre **http://localhost:8000**. Desde ahí puedes:
- Ver el resumen y las ofertas por estado.
- Responder preguntas y aprobar/descartar ofertas.
- **Encender / apagar el bot** con un botón.

> El panel también puede arrancar/parar el bot por línea de comandos:
> `python -m src.control iniciar | detener | estado`

---

## ☁️ PARTE 3 — Despliegue en servidor (producción 24/7)

> El login de Computrabajo suele ser **con Google (OAuth)**. **No** se automatiza
> con usuario/contraseña (Google bloquea bots y puede suspender la cuenta). La
> estrategia correcta es **reutilizar la sesión** del navegador. **No se guarda
> ninguna contraseña en el servidor.**

### 1. Preparar el servidor (ej. DigitalOcean, Ubuntu)

```bash
sudo apt update && sudo apt install -y python3 python3-venv git
git clone <tu-repo> && cd PROJECT-SEND-WORK
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install --with-deps chromium
```

### 2. Llevar la sesión al servidor

**Opción A — copiar la carpeta de sesión (recomendado):**
1. En tu PC, tras hacer `python -m src.login`, respáldala:
   ```powershell
   .\.venv\Scripts\python.exe -m tools.exportar_sesion
   ```
2. Copia toda la carpeta `playwright_user_data/` a la misma ruta del servidor
   (con `scp`, `rsync` o similar):
   ```bash
   scp -r playwright_user_data/ usuario@servidor:/ruta/PROJECT-SEND-WORK/
   ```

**Opción B — login remoto por VNC:** conéctate al escritorio del servidor e inicia
sesión una vez con `python -m src.login` (headful).

### 3. Configurar el `.env` en el servidor

Sube tu `.env` (o créalo de nuevo). **No** lo subas a Git (ya está en `.gitignore`).

### 4. Dejar el panel web corriendo con systemd

Crea `/etc/systemd/system/autopostulador-web.service`:

```ini
[Unit]
Description=Auto-Postulador Web
After=network.target

[Service]
WorkingDirectory=/ruta/PROJECT-SEND-WORK
ExecStart=/ruta/PROJECT-SEND-WORK/.venv/bin/python -m uvicorn src.web.api:app --host 0.0.0.0 --port 8000
Restart=always
User=tu_usuario

[Install]
WantedBy=multi-user.target
```

Activa el servicio:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now autopostulador-web
```

Ahora entras a `http://IP_DEL_SERVIDOR:8000` y **enciendes/apagas el bot** desde la web.

> 🔒 **Recomendado:** pon la web detrás de **Nginx + HTTPS** y protégela con
> autenticación básica (no la dejes pública sin clave).

### 5. Mantener la sesión viva

- Cuando la sesión expire, el bot avisa por Telegram. Verifícala con `/sesion`.
- Para renovarla: repite el login en tu PC y vuelve a copiar `playwright_user_data/`,
  o haz login por VNC en el servidor.

---

## 🩺 Solución de problemas

| Problema | Causa probable | Solución |
|----------|----------------|----------|
| **403 Forbidden** en el navegador o el bot | Tu IP fue limitada por demasiadas solicitudes | Espera unas horas; reduce la frecuencia; ya hay pausas con jitter |
| `/sesion` da 🔴 o "redirige a login" | Sesión expirada | Vuelve a correr `python -m src.login` |
| La búsqueda no trae ofertas | Cambió el HTML de Computrabajo | Re-mapea selectores con `tools/inspeccionar.py` |
| "Configuración incompleta" | Falta una clave en `.env` | Completa `ANTHROPIC_API_KEY`, `TELEGRAM_*` |
| Error 401 de Telegram | Token incorrecto | Verifica `TELEGRAM_BOT_TOKEN` |
| Los iconos no se ven en la web | Sin internet (CDN de Tabler) | Conéctate o descarga la fuente al proyecto |

---

## 🔐 Buenas prácticas de seguridad

- **Nunca** subas `.env` ni `playwright_user_data/` a un repositorio público.
- No compartas tu `TELEGRAM_BOT_TOKEN` ni tu `ANTHROPIC_API_KEY`.
- Si expones el panel web, ponlo siempre detrás de HTTPS y con autenticación.
- Mantén `MAX_POSTULACIONES_POR_RUN` en un valor sensato para no generar spam.

---

## ✅ Checklist de primera ejecución

- [ ] `.venv` creado y dependencias instaladas
- [ ] `playwright install chromium` ejecutado
- [ ] `.env` con las 3 claves reales
- [ ] `TELEGRAM_CHAT_ID` obtenido y configurado
- [ ] `python -m src.login` completado (sesión guardada)
- [ ] `config/perfil.json` ajustado a tu perfil
- [ ] Prueba segura: `python -m src.main --dry-run` funciona
- [ ] Primera postulación real con `MAX_POSTULACIONES_POR_RUN=1`
