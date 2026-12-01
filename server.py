"""Servidor HTTP con Python nativo para servir la web y exponer el modelo Keras."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse
import json
import math
import os
from pathlib import Path
import sys
import threading
from typing import Any

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

BASE_DIR = Path(__file__).resolve().parent
CHAT_DIR = BASE_DIR / "modelo" / "chat"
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
    """Carga el modelo entrenado (.keras) usando TensorFlow/Keras."""
    if not model_path.exists():
        raise FileNotFoundError(f"No se encontró el archivo del modelo: {model_path}")

    try:
        import numpy as np  # type: ignore[import-not-found]  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "Falta la librería 'numpy'. Instálala con: pip install numpy"
        ) from exc

    try:
        import tensorflow as tf  # type: ignore[import-not-found]

        return tf.keras.models.load_model(model_path)
    except ImportError:
        try:
            import keras  # type: ignore[import-not-found]

            return keras.saving.load_model(model_path)
        except ImportError as exc:
            raise RuntimeError(
                "No se encontró 'tensorflow' ni 'keras' en este entorno de Python. "
                "Instala TensorFlow con: pip install tensorflow"
            ) from exc


def predict_fahrenheit(celsius: float) -> float:
    """Ejecuta la predicción del modelo Keras para un valor en grados Celsius."""
    if MODEL is None:
        raise RuntimeError("El modelo no está cargado.")

    import numpy as np  # type: ignore[import-not-found]

    entrada = np.array([[celsius]], dtype=np.float32)
    with MODEL_LOCK:
        prediccion = MODEL.predict(entrada, verbose=0)
    return float(prediccion[0][0])


class ConversorHandler(BaseHTTPRequestHandler):
    """Manejador de peticiones HTTP nativo para archivos estáticos y API REST."""

    server_version = "ConversorPythonNativo/1.0"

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

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        route = self.path.split("?", 1)[0]

        if route == "/api/health":
            self._send_json(
                200,
                {
                    "status": "ok",
                    "model": MODEL_NAME,
                    "loaded": MODEL is not None,
                },
            )
            return

        if route in STATIC_FILES:
            file_path, content_type = STATIC_FILES[route]
            self._send_static(file_path, content_type)
            return

        self._send_json(404, {"error": "Ruta no encontrada"})

    def do_POST(self) -> None:  # noqa: N802
        route = self.path.split("?", 1)[0]
        if route != "/api/convert":
            self._send_json(404, {"error": "Endpoint no encontrado"})
            return

        content_length_raw = self.headers.get("Content-Length")
        if content_length_raw is None:
            self._send_json(411, {"error": "Falta la cabecera Content-Length"})
            return

        try:
            content_length = int(content_length_raw)
        except ValueError:
            self._send_json(400, {"error": "Content-Length inválido"})
            return

        if content_length <= 0 or content_length > MAX_BODY_BYTES:
            self._send_json(
                400, {"error": "El cuerpo de la solicitud está vacío o excede el límite"}
            )
            return

        try:
            raw_body = self.rfile.read(content_length).decode("utf-8")
            data = json.loads(raw_body)
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "El cuerpo debe ser un JSON válido"})
            return

        if not isinstance(data, dict):
            self._send_json(400, {"error": "Se esperaba un objeto JSON"})
            return

        raw_value = data.get("celsius", data.get("celcius"))
        if raw_value is None or isinstance(raw_value, bool):
            self._send_json(
                400, {"error": "Debes enviar un número válido en el campo 'celsius'"}
            )
            return

        try:
            celsius = float(raw_value)
        except (TypeError, ValueError):
            self._send_json(
                400, {"error": "El valor de 'celsius' debe ser numérico"}
            )
            return

        if not math.isfinite(celsius):
            self._send_json(
                400, {"error": "El valor de 'celsius' debe ser un número finito"}
            )
            return

        try:
            fahrenheit = predict_fahrenheit(celsius)
        except Exception as exc:  # pragma: no cover - runtime safety
            self._send_json(
                500, {"error": f"Error al ejecutar la predicción del modelo: {exc}"}
            )
            return

        exact_fahrenheit = (celsius * 9.0 / 5.0) + 32.0
        self._send_json(
            200,
            {
                "celsius": celsius,
                "fahrenheit": round(fahrenheit, 4),
                "fahrenheit_raw": fahrenheit,
                "exact_fahrenheit": round(exact_fahrenheit, 4),
                "model": MODEL_NAME,
            },
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Servidor HTTP con Python nativo para el modelo conversor Celsius a Fahrenheit."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Dirección IP de escucha")
    parser.add_argument("--port", type=int, default=8000, help="Puerto HTTP")
    parser.add_argument(
        "--model",
        type=Path,
        default=DEFAULT_MODEL_PATH,
        help="Ruta al archivo .keras del modelo entrenado",
    )
    return parser.parse_args()


def main() -> int:
    global MODEL, MODEL_NAME

    args = parse_args()
    model_path = args.model.resolve()
    MODEL_NAME = model_path.name

    print(f"Cargando modelo desde: {model_path}")
    try:
        MODEL = load_keras_model(model_path)
    except Exception as exc:
        print(f"[ERROR] No se pudo cargar el modelo: {exc}", file=sys.stderr)
        return 1

    server = ThreadingHTTPServer((args.host, args.port), ConversorHandler)
    url = f"http://{args.host}:{args.port}"
    print(f"Modelo '{MODEL_NAME}' cargado correctamente.")
    print(f"Servidor Python nativo escuchando en: {url}")
    print("Presiona Ctrl+C para detener el servidor.")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDeteniendo el servidor...")
    finally:
        server.server_close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
