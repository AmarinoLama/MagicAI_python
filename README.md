# MagicAI - Asistente de Magic: The Gathering

Aplicación de escritorio en Python que funciona como un chatbot experto en **Magic: The Gathering**, usando **OpenCode Big Pickle** a través del servidor local de OpenCode.

---

## Características

- Interfaz gráfica moderna estilo ChatGPT (tema oscuro, burbujas de chat).
- Historial de conversación persistente en `data/history.json`.
- Envío asíncrono de mensajes con **QThread** (la UI nunca se bloquea).
- Prompt del sistema especializado en reglas, cartas, deckbuilding y estrategia.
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

## Estructura del proyecto

```
MagicAI/
├── main.py                # Punto de entrada
├── requirements.txt       # Dependencias
│
├── config/
│   └── settings.py        # Configuración (host, puerto)
│
├── ai/
│   ├── client.py          # Cliente HTTP para OpenCode local
│   └── prompts.py         # Prompt del sistema
│
├── ui/
│   ├── main_window.py     # Ventana principal (PyQt6)
│   └── styles.qss         # Estilos de la interfaz
│
└── data/
    └── history.json       # Historial de conversaciones
```

---

## Arquitectura

```
┌─────────────┐     HTTP      ┌──────────────────┐
│  MagicAI    │ ────────────> │  opencode serve   │
│  (PyQt6)    │ <──────────── │  (localhost:4096) │
│             │               │  Modelo: Big Pickle│
└─────────────┘               └──────────────────┘
```

| Capa        | Responsabilidad                        |
|-------------|----------------------------------------|
| `config/`   | Rutas, host/puerto de OpenCode         |
| `ai/`       | Cliente HTTP, prompts, lógica de IA     |
| `ui/`       | Interfaz gráfica y estilos             |
| `data/`     | Persistencia local (JSON)              |

---

## Licencia

MIT
