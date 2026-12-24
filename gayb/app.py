from __future__ import annotations

import argparse
import sys

from .automation import WindowsController
from .browser import BrowserController
from .config import load_config
from .core import GaybCore
from .creative import BlenderController, ImageGenerator
from .devices import DeviceServer
from .events import EventBus
from .model_manager import ModelManager
from .model_router import ModelRouter
from .ollama import OllamaClient
from .resources import ResourceMonitor
from .security import PermissionManager
from .storage import GaybStore
from .stt import STTEngine
from .tasks import TaskManager
from .tts import TTSEngine


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Lancer le desktop GAYB AI.")
    parser.add_argument("--config", help="Chemin vers un fichier JSON de configuration GAYB.")
    return parser


def _feature(config, key: str, default):
    return config.features.get(key, default)


def _cleanup(services: dict) -> None:
    for key in ("stt", "tts", "device_server"):
        service = services.get(key)
        if service is not None:
            try:
                service.stop()
            except Exception:  # noqa: BLE001
                pass
    task_manager = services.get("task_manager")
    if task_manager is not None:
        task_manager.shutdown()


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    store = None
    services: dict = {}
    try:
        config = load_config(args.config)
        store = GaybStore(config.database)
        client = OllamaClient(config.ollama_url)
        router = ModelRouter(config.model_roles)
        model_manager = ModelManager(
            client,
            store,
            gguf_directories=config.gguf_directories,
            resources=ResourceMonitor(),
            router=router,
        )
        core = GaybCore(client, store, router, model_manager=model_manager)
        events = EventBus()
        task_manager = TaskManager()
        permissions = PermissionManager()
        permissions.set_confirmation_required(
            bool(_feature(config, "confirm_dangerous_actions", True))
        )
        stt = STTEngine(
            language=str(_feature(config, "stt_language", "fr")),
            model_size=str(_feature(config, "stt_model_size", "small")),
            enabled=bool(_feature(config, "stt_enabled", True)),
            wake_phrase=str(_feature(config, "wake_phrase", "reveille toi gayb")),
            wake_enabled=bool(_feature(config, "wake_word_enabled", False)),
            on_status=lambda message: events.emit("stt_status", message=message),
        )
        tts = TTSEngine(
            voice_name=str(_feature(config, "tts_voice", "fr_FR-siwis-medium")),
            enabled=bool(_feature(config, "tts_enabled", True)),
            on_status=lambda message: events.emit("tts_status", message=message),
        )
        device_server = DeviceServer(
            port=int(_feature(config, "device_server_port", 8765)),
            task_manager=task_manager,
            permissions=permissions,
        )
        services = {
            "events": events,
            "task_manager": task_manager,
            "permissions": permissions,
            "stt": stt,
            "tts": tts,
            "browser": BrowserController(
                headless=bool(_feature(config, "browser_headless", False))
            ),
            "blender": BlenderController(str(_feature(config, "blender_path", ""))),
            "image_gen": ImageGenerator(str(_feature(config, "image_gen_url", "http://127.0.0.1:7860"))),
            "windows": WindowsController(),
            "device_server": device_server,
            "avatar_enabled": bool(_feature(config, "avatar_enabled", True)),
            "avatar_mode": str(_feature(config, "avatar_mode", "3d")),
        }
        if bool(_feature(config, "device_server_enabled", False)):
            device_server.start()
    except Exception as exc:
        _cleanup(services)
        if store is not None:
            store.close()
        print(f"GAYB AI : configuration impossible : {exc}", file=sys.stderr)
        return 2
    try:
        from PySide6.QtWidgets import QApplication

        from .ui import MainWindow
    except ImportError as exc:
        _cleanup(services)
        store.close()
        print(
            f"Interface PySide6 indisponible : {exc}. Installe requirements-desktop.txt "
            "et les bibliothèques système Qt.",
            file=sys.stderr,
        )
        return 3
    application = QApplication([sys.argv[0]])
    window = MainWindow(core, model_manager, services=services)
    window.show()
    try:
        return application.exec()
    finally:
        _cleanup(services)
        store.close()
