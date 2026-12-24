from __future__ import annotations

import html
import threading

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .avatar import AvatarWidget
from .core import GaybCore
from .model_ui import ModelManagerPanel
from .ollama import TaskStoppedError
from .panels import (
    BrowserPanel,
    CreativePanel,
    DevicesPanel,
    SecurityPanel,
    TasksPanel,
    VoicePanel,
    Worker,
)


class ChatWorker(QThread):
    succeeded = Signal(dict)
    failed = Signal(str)
    stopped = Signal()

    def __init__(self, core: GaybCore, message: str, task: str | None, cancel_event, parent=None):
        super().__init__(parent)
        self.core = core
        self.message = message
        self.task = task
        self.cancel_event = cancel_event

    def run(self) -> None:
        try:
            result = self.core.chat(
                self.message,
                task=self.task,
                cancel_event=self.cancel_event,
            )
        except TaskStoppedError:
            self.stopped.emit()
        except Exception as exc:
            self.failed.emit(str(exc))
        else:
            self.succeeded.emit(result)


class MainWindow(QMainWindow):
    def __init__(self, core: GaybCore, model_manager=None, services: dict | None = None):
        super().__init__()
        self.core = core
        self.model_manager = model_manager
        self.services = services or {}
        self.model_panel: ModelManagerPanel | None = None
        self.voice_panel: VoicePanel | None = None
        self.avatar: AvatarWidget | None = None
        self._worker: ChatWorker | None = None
        self._tts_worker: Worker | None = None
        self._cancel_event: threading.Event | None = None
        self.setWindowTitle("GAYB AI")
        self.resize(1100, 720)
        self._build_ui()
        self._refresh_actions()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        header = QHBoxLayout()
        title = QLabel("GAYB AI")
        title.setObjectName("title")
        self.status_label = QLabel("Prêt — Ollama local")
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self.status_label)
        root.addLayout(header)

        content = QHBoxLayout()
        conversation_panel = QVBoxLayout()
        self.conversation = QTextEdit()
        self.conversation.setReadOnly(True)
        self.conversation.setPlaceholderText("Conversation avec GAYB AI")
        conversation_panel.addWidget(self.conversation, 1)

        self.task_combo = QComboBox()
        self.task_combo.addItem("Détection automatique", "auto")
        self.task_combo.addItem("Conversation", "conversation")
        self.task_combo.addItem("Raisonnement", "reasoning")
        self.task_combo.addItem("Vision", "vision")
        self.input = QLineEdit()
        self.input.setPlaceholderText("Écris une demande pour GAYB...")
        self.send_button = QPushButton("Envoyer")
        self.stop_button = QPushButton("STOP")
        self.stop_button.setObjectName("stop")
        self.stop_button.setEnabled(False)
        self.send_button.clicked.connect(self.send_message)
        self.input.returnPressed.connect(self.send_message)
        self.stop_button.clicked.connect(self.stop_requested)
        controls = QHBoxLayout()
        controls.addWidget(self.task_combo)
        controls.addWidget(self.input, 1)
        controls.addWidget(self.send_button)
        controls.addWidget(self.stop_button)
        conversation_panel.addLayout(controls)

        side_panel = QVBoxLayout()
        side_panel.addWidget(QLabel("Modèle et état"))
        self.model_label = QLabel("Aucun modèle sélectionné")
        self.model_label.setWordWrap(True)
        side_panel.addWidget(self.model_label)
        if self.services.get("avatar_enabled", True):
            self.avatar = AvatarWidget(size=120, mode=self.services.get("avatar_mode", "3d"))
            side_panel.addWidget(self.avatar, alignment=Qt.AlignCenter)
        side_panel.addWidget(QLabel("Journal des actions"))
        self.actions = QPlainTextEdit()
        self.actions.setReadOnly(True)
        side_panel.addWidget(self.actions, 1)

        content.addLayout(conversation_panel, 3)
        content.addLayout(side_panel, 1)
        tabs = QTabWidget()
        conversation_tab = QWidget()
        conversation_tab.setLayout(content)
        tabs.addTab(conversation_tab, "Conversation")
        if self.model_manager is not None:
            self.model_panel = ModelManagerPanel(self.model_manager)
            tabs.addTab(self.model_panel, "Modèles IA")
        else:
            tabs.addTab(QLabel("Gestionnaire de modèles non configuré."), "Modèles IA")
        if self.services:
            permissions = self.services.get("permissions")
            if permissions is not None:
                permissions.set_confirm_callback(self._confirm_action)
                tabs.addTab(SecurityPanel(permissions), "Sécurité")
            task_manager = self.services.get("task_manager")
            if task_manager is not None:
                tabs.addTab(TasksPanel(task_manager), "Tâches")
            device_server = self.services.get("device_server")
            if device_server is not None:
                tabs.addTab(DevicesPanel(device_server), "Appareils")
            browser = self.services.get("browser")
            if browser is not None:
                tabs.addTab(BrowserPanel(browser), "Navigateur")
            blender = self.services.get("blender")
            image_gen = self.services.get("image_gen")
            if blender is not None and image_gen is not None:
                tabs.addTab(CreativePanel(blender, image_gen), "Création")
            stt = self.services.get("stt")
            tts = self.services.get("tts")
            if stt is not None and tts is not None:
                self.voice_panel = VoicePanel(stt, tts)
                self.voice_panel.voice_detected.connect(self.send_voice_message)
                tabs.addTab(self.voice_panel, "Voix")
        root.addWidget(tabs, 1)
        self.setStyleSheet(
            """
            QMainWindow, QWidget { background: #071018; color: #d9f7ff; }
            QLabel#title { color: #35d6ff; font-size: 26px; font-weight: 700; }
            QTextEdit, QPlainTextEdit, QLineEdit, QComboBox, QTableWidget, QTabWidget {
                background: #0d1d29; color: #e8fbff; border: 1px solid #174b63;
                border-radius: 6px; padding: 8px; selection-background-color: #087b9b;
            }
            QPushButton { background: #087b9b; color: white; border: 0; border-radius: 5px; padding: 9px 14px; }
            QPushButton:hover { background: #35d6ff; color: #071018; }
            QPushButton:disabled { background: #29404c; color: #8aa4af; }
            QPushButton#stop { background: #a32638; }
            QPushButton#stop:hover { background: #e04458; }
            """
        )

    def _append_message(self, role: str, text: str) -> None:
        speaker = "Vous" if role == "user" else "GAYB"
        self.conversation.append(
            f"<p><b style='color:#35d6ff'>{speaker}</b><br>{html.escape(text)}</p>"
        )

    def send_message(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        message = self.input.text().strip()
        if not message:
            return
        task = self.task_combo.currentData()
        self.input.clear()
        self._append_message("user", message)
        self._cancel_event = threading.Event()
        self._worker = ChatWorker(
            self.core,
            message,
            None if task == "auto" else task,
            self._cancel_event,
            self,
        )
        self._worker.succeeded.connect(self._on_succeeded)
        self._worker.failed.connect(self._on_failed)
        self._worker.stopped.connect(self._on_stopped)
        self.send_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.status_label.setText("GAYB traite la demande...")
        self.model_label.setText("Connexion à Ollama...")
        self._worker.start()

    def _finish_request(self) -> None:
        self.send_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self._refresh_actions()

    def _confirm_action(self, action: str, target: str) -> bool:
        answer = QMessageBox.question(
            self,
            "Confirmation GAYB",
            f"Autoriser l’action sensible « {action} »\nCible : {target or '—'} ?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        return answer == QMessageBox.Yes

    def send_voice_message(self, text: str) -> None:
        self.input.setText(text)
        self.send_message()

    def _speak_reply(self, text: str) -> None:
        tts = self.services.get("tts")
        if tts is None or not tts.enabled:
            return
        if self._tts_worker is not None and self._tts_worker.isRunning():
            return
        if self.avatar is not None:
            self.avatar.set_speaking(True)
        self._tts_worker = Worker(lambda: tts.speak(text), self)
        self._tts_worker.finished.connect(self._on_tts_finished)
        self._tts_worker.start()

    def _on_tts_finished(self) -> None:
        if self.avatar is not None:
            self.avatar.set_speaking(False)

    def _on_succeeded(self, result: dict) -> None:
        self._append_message("assistant", result["reply"])
        self.model_label.setText(f"Modèle : {result['model']} · Tâche : {result['task']}")
        self.status_label.setText("Réponse reçue")
        self._speak_reply(result["reply"])
        self._finish_request()

    def _on_failed(self, error: str) -> None:
        self._append_message("assistant", f"Erreur : {error}")
        self.model_label.setText("Aucune réponse reçue")
        self.status_label.setText("Échec — voir le journal")
        self._finish_request()

    def _on_stopped(self) -> None:
        self._append_message("assistant", "Traitement arrêté.")
        self.status_label.setText("Arrêté")
        self._finish_request()

    def stop_requested(self) -> None:
        if self._cancel_event is not None:
            self._cancel_event.set()
        self.status_label.setText("Arrêt demandé — attente d’Ollama...")
        self.stop_button.setEnabled(False)

    def _refresh_actions(self) -> None:
        try:
            actions = self.core.store.actions(limit=15)
        except Exception as exc:
            self.actions.setPlainText(f"Lecture du journal impossible : {exc}")
            return
        lines = [
            f"{action['created_at']} | {action['task']} | {action['status']} | "
            f"{action.get('model') or ''} | {action.get('detail') or ''}"
            for action in actions
        ]
        self.actions.setPlainText("\n".join(lines) if lines else "Aucune action.")

    def closeEvent(self, event) -> None:
        if self._tts_worker is not None and self._tts_worker.isRunning():
            if not self._tts_worker.wait(3000):
                self.status_label.setText("Fermeture annulée — synthèse vocale active.")
                event.ignore()
                return
        if self._worker is not None and self._worker.isRunning():
            if self._cancel_event is not None:
                self._cancel_event.set()
            if not self._worker.wait(3000):
                self.status_label.setText("Fermeture annulée — Ollama répond encore.")
                event.ignore()
                return
        if self.model_panel is not None and not self.model_panel.shutdown():
            self.status_label.setText("Fermeture annulée — gestion des modèles active.")
            event.ignore()
            return
        super().closeEvent(event)
