# MagicAI - Asistente de Magic: The Gathering

Aplicación de escritorio en Python que funciona como un chatbot experto en **Magic: The Gathering**, usando **OpenCode Big Pickle** a través del servidor local de OpenCode.

---

## Características

- Interfaz gráfica moderna estilo ChatGPT (tema oscuro, burbujas de chat).
- Imágenes de cartas inline: la IA responde con fotos de cartas de Scryfall que se cargan directamente en el chat.
- Sistema de favoritos: marca cartas con "Guardar favorito" y accede a ellas desde el panel lateral.
- Historial de conversación persistente en `data/history.json`.
- Envío asíncrono de mensajes con **QThread** (la UI nunca se bloquea).
- Prompt del sistema especializado en reglas, cartas, deckbuilding y estrategia.
- Caché local de imágenes para carga rápida en consultas repetidas.
- Conexión HTTP persistente con **httpx** para menor latencia.
- Usa el modelo **Big Pickle** de OpenCode sin necesidad de API key externa.

---

## Requisitos

- Python 3.12+
- pip
- [OpenCode](https://opencode.ai) instalado

---

## Instalación

```powershell
# 1. Clonar o copiar el proyecto
cd MagicAI

# 2. Crear entorno virtual
python -m venv .venv

# 3. Activar el entorno virtual
.venv\Scripts\Activate.ps1

# 4. Instalar dependencias
pip install -r requirements.txt
```

---

## Cómo ejecutar

Necesitas **dos terminales** abiertas:

### Terminal 1 - Servidor OpenCode

```powershell
opencode serve
```

Esto levanta el servidor local en `http://127.0.0.1:4096`

### Terminal 2 - MagicAI

```powershell
cd MagicAI
.venv\Scripts\Activate.ps1
python main.py
```

---

## Uso

### Chat con imágenes

Cuando preguntas por cartas o mazos, Arcanum incluye automáticamente imágenes de Scryfall en sus respuestas. Las imágenes se descargan en segundo plano y se muestran inline en el chat.

```
Tú: Dame un mazo de Yuriko

Arcanum: # Mazo de Yuriko, the Tiger's Shadow
  ...
  ![Yuriko, the Tiger's Shadow](https://cards.scryfall.io/...)
  ...
```

### Sistema de favoritos

1. Cuando Arcanum responde con cartas, haz clic en **"Guardar favorito"** en la burbuja del mensaje.
2. Las cartas favoritas aparecen en el **panel lateral derecho** con su nombre, set y miniatura.
3. Puedes eliminar favoritos con el botón **"✕"** en cada tarjeta.
4. Usa **"Limpiar favoritos"** para borrar todos los favoritos de una vez.

### Atajos de teclado

| Atajo | Acción |
|-------|--------|
| `Enter` | Enviar mensaje |
| `Shift+Enter` | Nueva línea sin enviar |

---

## Estructura del proyecto

```
MagicAI/
├── main.py                # Punto de entrada
├── requirements.txt       # Dependencias
├── .env                   # Variables de entorno (opcional)
│
├── config/
│   └── settings.py        # Configuración global
│
├── ai/
│   ├── client.py          # Cliente HTTP persistente para OpenCode
│   ├── prompts.py         # Prompt del sistema "Arcanum"
│   ├── image_worker.py    # Descarga de imágenes en segundo plano
│   └── favorites.py       # Gestión de cartas favoritas
│
├── ui/
│   ├── main_window.py     # Ventana principal (PyQt6)
│   └── styles.qss         # Estilos de la interfaz (tema oscuro)
│
└── data/
    ├── history.json       # Historial de conversaciones
    ├── favorites.json     # Cartas favoritas guardadas
    └── image_cache/       # Caché local de imágenes descargadas
```

---

## Arquitectura

```
┌─────────────────┐     HTTP persistente     ┌──────────────────┐
│    MagicAI      │ ──────────────────────>  │  opencode serve   │
│    (PyQt6)      │ <──────────────────────  │  (localhost:4096) │
│                 │                           │  Modelo: Big Pickle│
└────────┬────────┘                           └──────────────────┘
         │
         ├── ChatWorker (QThread)    → llamadas API sin bloquear UI
         ├── ImageDownloader (QThread) → descarga imágenes Scryfall
         ├── FavoritesManager         → CRUD de favoritos en JSON
         └── Image Cache              → caché local en data/image_cache/
```

| Capa           | Responsabilidad                              |
|----------------|----------------------------------------------|
| `config/`      | Rutas, host/puerto, configuración de imágenes|
| `ai/client.py` | Cliente HTTP con conexión persistente (httpx) |
| `ai/prompts.py`| Prompt del sistema "Arcanum" con soporte URLs |
| `ai/image_worker.py` | Descarga asíncrona y caché de imágenes |
| `ai/favorites.py`   | Gestión de cartas favoritas (CRUD JSON)  |
| `ui/`          | Interfaz gráfica, estilos, componentes       |
| `data/`        | Persistencia local (historial, favoritos, caché)|

---

## Rendimiento

- **Conexión HTTP persistente**: httpx.Client reutiliza conexiones TCP entre llamadas.
- **Caché de imágenes**: Las imágenes descargadas se almacenan en `data/image_cache/` y se cargan directamente del disco en consultas repetidas.
- **Hilos separados**: Las llamadas a la API y descargas de imágenes corren en QThread, manteniendo la UI responsiva.
- **Splitter redimensionable**: El panel de favoritos se puede ajustar o contraer según necesidad.

---

## Dependencias

```
PyQt6>=6.6        # Interfaz gráfica
httpx>=0.27       # Cliente HTTP persistente
python-dotenv>=1.0 # Variables de entorno
```

No se necesitan API keys externas. OpenCode se ejecuta localmente.

---

## Licencia

MIT
