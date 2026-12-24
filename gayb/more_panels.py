from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .documents import DocumentManager
from .files import FileManager
from .panels import Worker
from .search import WebSearch
from .vision import VisionAnalyzer


class DashboardPanel(QWidget):
    def __init__(self, store, task_manager, device_server, model_manager=None, parent=None):
        super().__init__(parent)
        self.store = store
        self.task_manager = task_manager
        self.device_server = device_server
        self.model_manager = model_manager
        root = QVBoxLayout(self)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        root.addWidget(self.output)
        refresh = QPushButton("Actualiser le tableau de bord")
        refresh.clicked.connect(self.refresh)
        root.addWidget(refresh)
        self.refresh()

    def refresh(self) -> None:
        preferences = self.model_manager.preferences() if self.model_manager is not None else {}
        lines = [
            f"Modèle principal : {preferences.get('main_model') or 'non défini'}",
            f"Messages conservés : {len(self.store.history(limit=200))}",
            f"Actions journalisées : {len(self.store.actions(limit=50))}",
            f"Tâches : {len(self.task_manager.list_tasks()) if self.task_manager is not None else 0}",
            f"Serveur appareils : {'démarré' if self.device_server is not None and self.device_server.running else 'arrêté'}",
        ]
        self.output.setPlainText("\n".join(lines))


class LivePanel(QWidget):
    def __init__(self, events, store, parent=None):
        super().__init__(parent)
        self.events = events
        self.store = store
        root = QVBoxLayout(self)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        root.addWidget(self.output)
        buttons = QHBoxLayout()
        refresh = QPushButton("Actualiser")
        refresh.clicked.connect(self.refresh)
        buttons.addWidget(refresh)
        root.addLayout(buttons)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1500)
        self.refresh()

    def refresh(self) -> None:
        lines = [
            f"{event.get('topic')} | {dict((key, value) for key, value in event.items() if key != 'topic')}"
            for event in self.events.history(limit=100)
        ]
        lines += [
            f"{action['created_at']} | {action['task']} | {action['status']} | {action.get('detail') or ''}"
            for action in self.store.actions(limit=50)
        ]
        self.output.setPlainText("\n".join(lines) if lines else "Aucune action LIVE.")


class HistoryPanel(QWidget):
    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.store = store
        root = QVBoxLayout(self)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        root.addWidget(self.output)
        buttons = QHBoxLayout()
        refresh = QPushButton("Actualiser")
        refresh.clicked.connect(self.refresh)
        export = QPushButton("Exporter en JSON")
        export.clicked.connect(self.export)
        buttons.addWidget(refresh)
        buttons.addWidget(export)
        root.addLayout(buttons)
        self.refresh()

    def refresh(self) -> None:
        history = self.store.history(limit=200)
        self.output.setPlainText(
            "\n".join(f"{message['role']}: {message['content']}" for message in history)
            if history
            else "Aucun historique."
        )

    def export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Exporter l’historique", "gayb-history.json", "JSON (*.json)")
        if not path:
            return
        payload = {
            "history": self.store.history(limit=1000),
            "actions": self.store.actions(limit=1000),
        }
        Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


class SettingsPanel(QWidget):
    floating_changed = Signal(bool)

    def __init__(self, services: dict, parent=None):
        super().__init__(parent)
        self.services = services
        self.autostart = services.get("autostart")
        root = QVBoxLayout(self)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        root.addWidget(self.output)
        selfboxes = {}

        def add_box(key: str, label: str, checked: bool, callback):
            box = QCheckBox(label)
            box.setChecked(checked)
            box.toggled.connect(callback)
            root.addWidget(box)
            selfboxes[key] = box

        if self.autostart is not None:
            try:
                autostart_enabled = self.autostart.is_enabled()
            except Exception:  # noqa: BLE001
                autostart_enabled = False
            add_box("autostart", "Démarrer avec Windows", autostart_enabled, self.toggle_autostart)
        add_box(
            "floating",
            "Avatar flottant permanent",
            bool(services.get("floating_avatar", False)),
            lambda checked: self.floating_changed.emit(checked),
        )
        tts = services.get("tts")
        if tts is not None:
            add_box("tts", "Synthèse vocale", tts.enabled, lambda checked: setattr(tts, "enabled", checked))
        stt = services.get("stt")
        if stt is not None:
            add_box("stt", "Reconnaissance vocale", stt.enabled, lambda checked: setattr(stt, "enabled", checked))
            add_box("wake", "Mot de réveil", stt.wake_enabled, lambda checked: setattr(stt, "wake_enabled", checked))
        server = services.get("device_server")
        if server is not None:
            add_box("devices", "Serveur appareils loopback", server.running, self.toggle_server)
        self.boxes = selfboxes

    def toggle_autostart(self, checked: bool) -> None:
        try:
            self.autostart.set_enabled(checked, self.services.get("autostart_command", ""))
            self.output.appendPlainText(f"Autostart : {'activé' if checked else 'désactivé'}.")
        except Exception as exc:  # noqa: BLE001
            box = self.boxes["autostart"]
            box.blockSignals(True)
            box.setChecked(not checked)
            box.blockSignals(False)
            self.output.appendPlainText(str(exc))

    def toggle_server(self, checked: bool) -> None:
        server = self.services["device_server"]
        try:
            if checked:
                server.start()
            else:
                server.stop()
        except Exception as exc:  # noqa: BLE001
            box = self.boxes["devices"]
            box.blockSignals(True)
            box.setChecked(not checked)
            box.blockSignals(False)
            self.output.appendPlainText(str(exc))


class ToolsPanel(QWidget):
    def __init__(self, services: dict, parent=None):
        super().__init__(parent)
        self.services = services
        self.files = services["files"]
        self.documents = services["documents"]
        self.vision = services["vision"]
        self.search = services["search"]
        self.permissions = services.get("permissions")
        self._worker: Worker | None = None
        tabs = QTabWidget()
        tabs.addTab(self._files_tab(), "Fichiers")
        tabs.addTab(self._documents_tab(), "Documents")
        tabs.addTab(self._vision_tab(), "Vision")
        tabs.addTab(self._search_tab(), "Recherche Web")
        root = QVBoxLayout(self)
        root.addWidget(tabs)

    def _run(self, callback, output: QPlainTextEdit) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = Worker(callback, self)
        self._worker.succeeded.connect(lambda result: output.appendPlainText(str(result)))
        self._worker.failed.connect(output.appendPlainText)
        self._worker.start()

    def _files_tab(self) -> QWidget:
        tab = QWidget()
        root = QVBoxLayout(tab)
        self.file_path = QLineEdit(".")
        root.addWidget(self.file_path)
        self.file_content = QPlainTextEdit()
        root.addWidget(self.file_content)
        self.file_output = QPlainTextEdit()
        self.file_output.setReadOnly(True)
        root.addWidget(self.file_output)
        buttons = QHBoxLayout()
        for label, callback in (
            ("Lister", self.list_files),
            ("Lire", self.read_file),
            ("Écrire", self.write_file),
            ("Supprimer", self.delete_file),
        ):
            button = QPushButton(label)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        root.addLayout(buttons)
        return tab

    def list_files(self) -> None:
        entries = self.files.list_files(self.file_path.text())
        self.file_output.setPlainText("\n".join(f"{entry['path']} ({'dossier' if entry['is_dir'] else entry['size']})" for entry in entries))

    def read_file(self) -> None:
        self.file_content.setPlainText(self.files.read_text(self.file_path.text()))

    def write_file(self) -> None:
        if self.permissions is not None and not self.permissions.request("file.write", self.file_path.text(), risk="sensitive"):
            self.file_output.appendPlainText("Écriture refusée.")
            return
        path = self.files.write_text(self.file_path.text(), self.file_content.toPlainText(), overwrite=True)
        self.file_output.appendPlainText(f"Écrit : {path}")

    def delete_file(self) -> None:
        if self.permissions is not None and not self.permissions.request("file.delete", self.file_path.text(), risk="dangerous"):
            self.file_output.appendPlainText("Suppression refusée.")
            return
        self.files.delete(self.file_path.text())
        self.file_output.appendPlainText("Supprimé.")

    def _documents_tab(self) -> QWidget:
        tab = QWidget()
        root = QVBoxLayout(tab)
        self.document_path = QLineEdit("document.txt")
        root.addWidget(self.document_path)
        self.document_content = QPlainTextEdit()
        root.addWidget(self.document_content)
        self.document_output = QPlainTextEdit()
        self.document_output.setReadOnly(True)
        root.addWidget(self.document_output)
        buttons = QHBoxLayout()
        create = QPushButton("Créer le document")
        create.clicked.connect(self.create_document)
        read = QPushButton("Lire le document")
        read.clicked.connect(self.read_document)
        buttons.addWidget(create)
        buttons.addWidget(read)
        root.addLayout(buttons)
        return tab

    def create_document(self) -> None:
        if self.permissions is not None and not self.permissions.request(
            "document.create", self.document_path.text(), risk="sensitive"
        ):
            self.document_output.appendPlainText("Création refusée.")
            return
        path = self.documents.create(self.document_path.text(), self.document_content.toPlainText())
        self.document_output.appendPlainText(f"Créé : {path}")

    def read_document(self) -> None:
        self.document_content.setPlainText(self.documents.read(self.document_path.text()))

    def _vision_tab(self) -> QWidget:
        tab = QWidget()
        root = QVBoxLayout(tab)
        self.vision_path = QLineEdit()
        root.addWidget(self.vision_path)
        self.vision_question = QLineEdit("Décris ce contenu.")
        root.addWidget(self.vision_question)
        self.vision_output = QPlainTextEdit()
        self.vision_output.setReadOnly(True)
        root.addWidget(self.vision_output)
        buttons = QHBoxLayout()
        image = QPushButton("Analyser l’image")
        image.clicked.connect(self.analyze_image)
        document = QPushButton("Analyser le document")
        document.clicked.connect(self.analyze_document)
        buttons.addWidget(image)
        buttons.addWidget(document)
        root.addLayout(buttons)
        return tab

    def analyze_image(self) -> None:
        self._run(lambda: self.vision.analyze_image(self.vision_path.text(), self.vision_question.text()), self.vision_output)

    def analyze_document(self) -> None:
        self._run(lambda: self.vision.analyze_document(self.vision_path.text(), self.vision_question.text()), self.vision_output)

    def _search_tab(self) -> QWidget:
        tab = QWidget()
        root = QVBoxLayout(tab)
        self.search_query = QLineEdit()
        self.search_query.setPlaceholderText("Recherche Internet facultative...")
        root.addWidget(self.search_query)
        self.search_output = QPlainTextEdit()
        self.search_output.setReadOnly(True)
        root.addWidget(self.search_output)
        button = QPushButton("Rechercher")
        button.clicked.connect(self.search_web)
        root.addWidget(button)
        return tab

    def search_web(self) -> None:
        def run():
            results = self.search.search(self.search_query.text())
            return "\n\n".join(f"{item['title']}\n{item['url']}\n{item['snippet']}" for item in results) or "Aucun résultat."

        self._run(run, self.search_output)
