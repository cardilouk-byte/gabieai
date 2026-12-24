from __future__ import annotations

import argparse
import sys

from .config import load_config
from .core import GaybCore
from .model_manager import ModelManager
from .model_router import ModelRouter
from .ollama import OllamaClient
from .resources import ResourceMonitor
from .storage import GaybStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Lancer le noyau desktop GAYB AI.")
    parser.add_argument("--config", help="Chemin vers un fichier JSON de configuration GAYB.")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    store = None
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
    except Exception as exc:
        if store is not None:
            store.close()
        print(f"GAYB AI : configuration impossible : {exc}", file=sys.stderr)
        return 2
    try:
        from PySide6.QtWidgets import QApplication

        from .ui import MainWindow
    except ImportError as exc:
        store.close()
        print(
            f"Interface PySide6 indisponible : {exc}. Installe requirements-desktop.txt "
            "et les bibliothèques système Qt.",
            file=sys.stderr,
        )
        return 3
    application = QApplication([sys.argv[0]])
    window = MainWindow(core, model_manager)
    window.show()
    try:
        return application.exec()
    finally:
        store.close()
