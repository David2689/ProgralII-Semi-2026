"""Servidor HTTP con Python nativo para servir la web y exponer el modelo Keras multi-conversión."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse
import json
import os
from pathlib import Path
import sys
import threading
from typing import Any

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

BASE_DIR = Path(__file__).resolve().parent
# Ruta corregida: apunta a modelo/chat donde están tu html, css y js
CHAT_DIR = BASE_DIR / "modelo" / "chat" 
# Ruta corregida: nombre exacto del archivo y su ubicación real
DEFAULT_MODEL_PATH = BASE_DIR / "modelo" / "chat" / "datos_temperatura.keras" 
MAX_BODY_BYTES = 10_240

STATIC_FILES = {
    "/": (CHAT_DIR / "index.html", "text/html; charset=utf-8"),
    "/index.html": (CHAT_DIR / "index.html", "text/html; charset=utf-8"),
    "/styles.css": (CHAT_DIR / "styles.css", "text/css; charset=utf-8"),
    "/app.js": (CHAT_DIR / "app.js", "application/javascript; charset=utf-8"),
}

MODEL_LOCK = threading.Lock()
MODEL: Any = None
MODEL_NAME = DEFAULT_MODEL_PATH.name

def load_keras_model(model_path: Path) -> Any:
    if not model_path.exists():
        raise FileNotFoundError(f"No se encontró el archivo del modelo: {model_path}")
    try:
        import tensorflow as tf
        return tf.keras.models.load_model(model_path)
    except ImportError:
        try:
            import keras
            return keras.saving.load_model(model_path)
        except ImportError as exc:
            raise RuntimeError("No se encontró 'tensorflow' ni 'keras'.") from exc

def predict_temperaturas(valor_norm: float) -> tuple[float, float]:
    """Ejecuta la predicción y devuelve (Fahrenheit, Kelvin) normalizados."""
    if MODEL is None:
        raise RuntimeError("El modelo no está cargado.")

    import numpy as np
    entrada = np.array([[valor_norm]], dtype=np.float32)
    with MODEL_LOCK:
        prediccion = MODEL.predict(entrada, verbose=0)
    return float(prediccion[0][0]), float(prediccion[0][1])

class ConversorHandler(BaseHTTPRequestHandler):
    server_version = "ConversorMultiPython/1.0"

    def _send_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, status_code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def _send_static(self, file_path: Path, content_type: str) -> None:
        if not file_path.exists():
            self._send_json(404, {"error": f"Archivo no encontrado: {file_path.name}"})
            return
        content = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self) -> None:
        route = self.path.split("?", 1)[0]
        if route == "/api/health":
            self._send_json(200, {"status": "ok", "model": MODEL_NAME, "loaded": MODEL is not None})
            return
        if route in STATIC_FILES:
            file_path, content_type = STATIC_FILES[route]
            self._send_static(file_path, content_type)
            return
        self._send_json(404, {"error": "Ruta no encontrada"})

    def do_POST(self) -> None:
        route = self.path.split("?", 1)[0]
        if route != "/api/convert":
            self._send_json(404, {"error": "Endpoint no encontrado"})
            return

        content_length = int(self.headers.get("Content-Length", 0))
        if content_length <= 0 or content_length > MAX_BODY_BYTES:
            self._send_json(400, {"error": "Cuerpo vacío o excede límite"})
            return

        try:
            raw_body = self.rfile.read(content_length).decode("utf-8")
            data = json.loads(raw_body)
            valor = float(data.get("valor"))
            origen = data.get("origen")
            destino = data.get("destino")
        except Exception:
            self._send_json(400, {"error": "JSON inválido o faltan campos (valor, origen, destino)"})
            return

        try:
            # 1. Convertir de la unidad origen a Celsius (Base)
            if origen == "celsius":
                c = valor
            elif origen == "fahrenheit":
                c = (valor - 32) / 1.8
            elif origen == "kelvin":
                c = valor - 273.15
            else:
                raise ValueError("Origen no válido")

            # 2. Normalizar para el modelo
            c_norm = c / 100.0
            
            if destino == "celsius":
                resultado = c
            else:
                f_norm, k_norm = predict_temperaturas(c_norm)
                if destino == "fahrenheit":
                    resultado = (f_norm * 180.0) + 32
                elif destino == "kelvin":
                    resultado = (k_norm * 100.0) + 273.15
                else:
                    raise ValueError("Destino no válido")

            self._send_json(200, {
                "valor_original": valor,
                "origen": origen,
                "destino": destino,
                "resultado": round(resultado, 2),
                "model": MODEL_NAME
            })

        except Exception as exc:
            self._send_json(500, {"error": f"Error al procesar: {exc}"})

def main() -> int:
    global MODEL
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    print(f"Cargando modelo desde: {DEFAULT_MODEL_PATH}")
    try:
        MODEL = load_keras_model(DEFAULT_MODEL_PATH)
    except Exception as exc:
        print(f"[ERROR] No se pudo cargar el modelo: {exc}", file=sys.stderr)
        return 1

    server = ThreadingHTTPServer((args.host, args.port), ConversorHandler)
    print(f"Servidor escuchando en: http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDeteniendo...")
    finally:
        server.server_close()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())