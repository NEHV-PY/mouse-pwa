"""
Módulo: servidor_principal (main.py)
Propósito: Servidor FastAPI y canal WebSocket para control remoto del equipo
           mediante gestos táctiles, teclado, atajos, multimedia y suspensión.
Entradas: Mensajes JSON recibidos por el WebSocket en /ws/mouse y peticiones HTTP.
Salidas: Respuestas HTTP/FileResponse y acciones locales ejecutadas con PyAutoGUI / OS.
Dependencias: fastapi, pyautogui, json, os.
"""

# === [1] IMPORTACIONES Y CONFIGURACIÓN DEL SISTEMA ===
import json
import os
import pyautogui
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

# Desactiva el failsafe de esquina y elimina pausa artificial para baja latencia
pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0

app = FastAPI()


# === [2] RUTAS HTTP Y ARCHIVOS ESTÁTICOS ===
if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def get_index():
    """Entrega la aplicación web principal (index.html)."""
    return FileResponse("index.html")


@app.get("/manifest.json")
async def get_manifest():
    """Entrega el manifiesto de instalación PWA."""
    return FileResponse("manifest.json")


# === [3] MANEJADORES DE ACCIONES WEBSOCKET (SUB-BLOQUES POR CAPACIDAD) ===
async def _procesar_raton(event_type: str, data: dict) -> bool:
    """Ejecuta acciones de cursor, clics, scroll y arrastre; retorna True si aplica."""
    if event_type == "move":
        dx = data.get("dx", 0)
        dy = data.get("dy", 0)
        pyautogui.moveRel(dx, dy)
        return True

    if event_type == "click":
        btn = data.get("button", "left")
        clicks = data.get("clicks", 1)
        pyautogui.click(button=btn, clicks=clicks)
        return True

    if event_type == "scroll":
        clicks = data.get("clicks", 0)
        pyautogui.scroll(clicks)
        return True

    if event_type == "drag_start":
        pyautogui.mouseDown(button="left")
        return True

    if event_type == "drag_end":
        pyautogui.mouseUp(button="left")
        return True

    return False


async def _procesar_teclado_y_zoom(event_type: str, data: dict) -> bool:
    """Ejecuta zoom multitáctil, texto, teclas sueltas y atajos; retorna True si aplica."""
    if event_type == "zoom":
        direction = data.get("direction")
        if direction == "in":
            pyautogui.hotkey("ctrl", "+")
        elif direction == "out":
            pyautogui.hotkey("ctrl", "-")
        return True

    if event_type == "text":
        pyautogui.write(data.get("text", ""))
        return True

    if event_type == "key":
        pyautogui.press(data.get("key"))
        return True

    if event_type == "hotkey":
        pyautogui.hotkey(*data.get("keys", []))
        return True

    return False


async def _procesar_sistema(event_type: str, data: dict) -> bool:
    """Ejecuta comandos del sistema operativo; retorna True si aplica."""
    if event_type == "system":
        cmd = data.get("cmd")
        if cmd == "sleep":
            os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
        return True

    return False


# === [4] PUNTO DE ENTRADA WEBSOCKET (/ws/mouse) ===
@app.websocket("/ws/mouse")
async def websocket_endpoint(websocket: WebSocket):
    """Mantiene la sesión WebSocket activa y despacha cada mensaje a su bloque."""
    await websocket.accept()
    try:
        while True:
            data_text = await websocket.receive_text()
            data = json.loads(data_text)
            event_type = data.get("type")

            if await _procesar_raton(event_type, data):
                continue
            if await _procesar_teclado_y_zoom(event_type, data):
                continue
            await _procesar_sistema(event_type, data)

    except WebSocketDisconnect:
        pass
