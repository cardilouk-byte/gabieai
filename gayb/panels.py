from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .devices import DeviceClient


class Worker(QThread):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, callback, parent=None):
        super().__init__(parent)
        self.callback = callback

    def run(self) -> None:
        try:
            result = self.callback()
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))
        else:
            self.succeeded.emit(result)


class TasksPanel(QWidget):
    def __init__(self, manager, parent=None):
        super().__init__(parent)
        self.manager = manager
        root = QVBoxLayout(self)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Nom", "Statut", "Identifiant", "Erreur"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        root.addWidget(self.table)
        buttons = QHBoxLayout()
        for label, callback in (
            ("Actualiser", self.refresh),
            ("Pause", self.pause),
            ("Reprendre", self.resume),
            ("Arrêter", self.stop),
        ):
            button = QPushButton(label)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        root.addLayout(buttons)
        self.refresh()

    def _selected_id(self) -> str:
        row = self.table.currentRow()
        if row < 0:
            return ""
        item = self.table.item(row, 2)
        return str(item.data(Qt.UserRole) or "") if item else ""

    def refresh(self) -> None:
        tasks = self.manager.list_tasks()
        self.table.setRowCount(len(tasks))
        for row, task in enumerate(tasks):
            for column, key in enumerate(("name", "status", "id", "error")):
                item = QTableWidgetItem(str(task.get(key, "")))
                if column == 2:
                    item.setData(Qt.UserRole, task["id"])
                self.table.setItem(row, column, item)

    def pause(self) -> None:
        task_id = self._selected_id()
        if task_id:
            self.manager.pause(task_id)
            self.refresh()

    def resume(self) -> None:
        task_id = self._selected_id()
        if task_id:
            self.manager.resume(task_id)
            self.refresh()

    def stop(self) -> None:
        task_id = self._selected_id()
        if task_id:
            self.manager.stop(task_id)
            self.refresh()


class SecurityPanel(QWidget):
    def __init__(self, permissions, parent=None):
        super().__init__(parent)
        self.permissions = permissions
        root = QVBoxLayout(self)
        self.confirm_box = QCheckBox("Demander confirmation avant une action sensible")
        self.confirm_box.setChecked(permissions.confirmation_required)
        self.confirm_box.toggled.connect(permissions.set_confirmation_required)
        root.addWidget(self.confirm_box)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        root.addWidget(self.output)
        refresh = QPushButton("Actualiser les décisions")
        refresh.clicked.connect(self.refresh)
        root.addWidget(refresh)
        self.refresh()

    def refresh(self) -> None:
        decisions = self.permissions.decisions()
        lines = ["Actions autorisées :"] + [f"  {item}" for item in decisions["allowed"]]
        lines += ["", "Actions refusées :"] + [f"  {item}" for item in decisions["denied"]]
        self.output.setPlainText("\n".join(lines) or "Aucune décision enregistrée.")


class DevicesPanel(QWidget):
    def __init__(self, server, parent=None):
        super().__init__(parent)
        self.server = server
        root = QVBoxLayout(self)
        self.status = QLabel()
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        buttons = QHBoxLayout()
        for label, callback in (
            ("Démarrer", self.start),
            ("Arrêter", self.stop),
            ("Tester le client loopback", self.test_client),
            ("Actualiser", self.refresh),
        ):
            button = QPushButton(label)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        root.addLayout(buttons)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        root.addWidget(self.output)
        self.refresh()

    def refresh(self) -> None:
        state = "démarré" if self.server.running else "arrêté"
        self.status.setText(
            f"Serveur {state} sur {self.server.host}:{self.server.port} — loopback uniquement.\n"
            f"Token : {self.server.token}"
        )

    def start(self) -> None:
        try:
            self.server.start()
            self.output.appendPlainText("Serveur appareils démarré en loopback.")
        except Exception as exc:  # noqa: BLE001
            self.output.appendPlainText(str(exc))
        self.refresh()

    def stop(self) -> None:
        self.server.stop()
        self.output.appendPlainText("Serveur appareils arrêté.")
        self.refresh()

    def test_client(self) -> None:
        try:
            client = DeviceClient(self.server.host, self.server.port, self.server.token)
            self.output.appendPlainText(str(client.status()))
        except Exception as exc:  # noqa: BLE001
            self.output.appendPlainText(str(exc))


class BrowserPanel(QWidget):
    def __init__(self, browser, parent=None):
        super().__init__(parent)
        self.browser = browser
        self._worker: Worker | None = None
        root = QVBoxLayout(self)
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://example.com")
        root.addWidget(self.url)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Recherche Web...")
        root.addWidget(self.query)
        self.output_path = QLineEdit(str(Path.home() / ".gayb" / "capture.png"))
        root.addWidget(self.output_path)
        buttons = QHBoxLayout()
        for label, callback in (
            ("Ouvrir", self.goto),
            ("Rechercher", self.search),
            ("Capturer", self.screenshot),
        ):
            button = QPushButton(label)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        root.addLayout(buttons)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        root.addWidget(self.output)

    def _run(self, callback) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = Worker(callback, self)
        self._worker.succeeded.connect(lambda result: self.output.appendPlainText(str(result)))
        self._worker.failed.connect(self.output.appendPlainText)
        self._worker.start()

    def goto(self) -> None:
        self._run(lambda: self.browser.goto(self.url.text()))

    def search(self) -> None:
        self._run(lambda: self.browser.search(self.query.text()))

    def screenshot(self) -> None:
        self._run(lambda: self.browser.screenshot(self.output_path.text(), self.url.text().strip() or None))


class CreativePanel(QWidget):
    def __init__(self, blender, image_generator, parent=None):
        super().__init__(parent)
        self.blender = blender
        self.image_generator = image_generator
        self._worker: Worker | None = None
        root = QVBoxLayout(self)
        root.addWidget(QLabel("Blender headless"))
        self.script = QPlainTextEdit()
        self.script.setPlainText(
            "import bpy\nbpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 0))\n"
        )
        root.addWidget(self.script)
        run_blender = QPushButton("Exécuter le script Blender")
        run_blender.clicked.connect(self.run_blender)
        root.addWidget(run_blender)
        root.addWidget(QLabel("Génération d’images AUTOMATIC1111"))
        self.prompt = QLineEdit()
        self.prompt.setPlaceholderText("Décris l’image à générer...")
        root.addWidget(self.prompt)
        self.image_path = QLineEdit(str(Path.home() / ".gayb" / "image.png"))
        root.addWidget(self.image_path)
        generate = QPushButton("Générer l’image")
        generate.clicked.connect(self.generate_image)
        root.addWidget(generate)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        root.addWidget(self.output)

    def _run(self, callback) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = Worker(callback, self)
        self._worker.succeeded.connect(lambda result: self.output.appendPlainText(str(result)))
        self._worker.failed.connect(self.output.appendPlainText)
        self._worker.start()

    def run_blender(self) -> None:
        self._run(lambda: self.blender.run_script(self.script.toPlainText()))

    def generate_image(self) -> None:
        self._run(
            lambda: self.image_generator.generate(
                self.prompt.text(), self.image_path.text()
            )
        )


class VoicePanel(QWidget):
    voice_detected = Signal(str)

    def __init__(self, stt, tts, parent=None):
        super().__init__(parent)
        self.stt = stt
        self.tts = tts
        self._worker: Worker | None = None
        root = QVBoxLayout(self)
        self.tts_box = QCheckBox("Synthèse vocale activée")
        self.tts_box.setChecked(tts.enabled)
        self.tts_box.toggled.connect(lambda checked: setattr(tts, "enabled", checked))
        root.addWidget(self.tts_box)
        self.wake_box = QCheckBox("Mot de réveil")
        self.wake_box.setChecked(stt.wake_enabled)
        self.wake_box.toggled.connect(lambda checked: setattr(stt, "wake_enabled", checked))
        root.addWidget(self.wake_box)
        buttons = QHBoxLayout()
        for label, callback in (
            ("Écouter une fois", self.listen_once),
            ("Démarrer la veille", self.start_listening),
            ("Arrêter la veille", self.stop_listening),
            ("Tester la voix", self.test_voice),
        ):
            button = QPushButton(label)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        root.addLayout(buttons)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        root.addWidget(self.output)

    def _run(self, callback) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = Worker(callback, self)
        self._worker.succeeded.connect(self._on_result)
        self._worker.failed.connect(self.output.appendPlainText)
        self._worker.start()

    def _on_result(self, result) -> None:
        if result:
            self.output.appendPlainText(str(result))
            if isinstance(result, str):
                self.voice_detected.emit(result)

    def listen_once(self) -> None:
        self._run(lambda: self.stt.listen_once())

    def start_listening(self) -> None:
        if not self.stt.available:
            self.output.appendPlainText(
                "STT indisponible : installe les dépendances audio et un modèle Whisper."
            )
            return
        self.stt.start()
        self.output.appendPlainText("Veille vocale démarrée.")

    def stop_listening(self) -> None:
        self.stt.stop()
        self.output.appendPlainText("Veille vocale arrêtée.")

    def test_voice(self) -> None:
        self._run(lambda: self.tts.speak("Bonjour, je suis GAYB AI."))
