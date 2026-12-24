from __future__ import annotations

from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .model_manager import MODEL_ROLES, ModelManager


class ManagerWorker(QThread):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, callback, parent=None):
        super().__init__(parent)
        self.callback = callback

    def run(self) -> None:
        try:
            result = self.callback()
        except Exception as exc:
            self.failed.emit(str(exc))
        else:
            self.succeeded.emit(result)


class ModelManagerPanel(QWidget):
    def __init__(self, manager: ModelManager, parent=None):
        super().__init__(parent)
        self.manager = manager
        self._worker: ManagerWorker | None = None
        self._refresh_after = False
        self._build_ui()
        self.refresh()

    @staticmethod
    def _table(headers: list[str]) -> QTableWidget:
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setSelectionMode(QAbstractItemView.SingleSelection)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        return table

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        header = QHBoxLayout()
        header.addWidget(QLabel("Gestion des modèles IA"))
        header.addStretch(1)
        self.refresh_button = QPushButton("Actualiser")
        self.refresh_button.clicked.connect(self.refresh)
        header.addWidget(self.refresh_button)
        root.addLayout(header)
        self.resource_label = QLabel("Ressources : lecture en cours...")
        self.resource_label.setWordWrap(True)
        root.addWidget(self.resource_label)

        root.addWidget(QLabel("Modèles enregistrés dans Ollama"))
        self.model_table = self._table(["Modèle", "Source", "Taille", "État", "Attributions"])
        root.addWidget(self.model_table)
        root.addWidget(QLabel("Fichiers GGUF détectés — lecture seule"))
        self.gguf_table = self._table(["Fichier", "Taille", "Chemin", "Statut"])
        root.addWidget(self.gguf_table)

        actions = QHBoxLayout()
        self.load_button = QPushButton("Charger")
        self.unload_button = QPushButton("Arrêter")
        self.test_button = QPushButton("Tester")
        self.install_input = QLineEdit()
        self.install_input.setPlaceholderText("Modèle à installer, ex. qwen3.5:4b")
        self.install_button = QPushButton("Installer le modèle")
        self.load_button.clicked.connect(self.load_selected)
        self.unload_button.clicked.connect(self.unload_selected)
        self.test_button.clicked.connect(self.test_selected)
        self.install_button.clicked.connect(self.install_selected)
        actions.addWidget(self.load_button)
        actions.addWidget(self.unload_button)
        actions.addWidget(self.test_button)
        actions.addWidget(self.install_input)
        actions.addWidget(self.install_button)
        root.addLayout(actions)

        preferences = QHBoxLayout()
        self.role_combo = QComboBox()
        for role in MODEL_ROLES:
            self.role_combo.addItem(role, role)
        self.apply_role_button = QPushButton("Affecter la spécialité")
        self.main_button = QPushButton("Définir comme modèle principal")
        self.apply_role_button.clicked.connect(self.apply_role)
        self.main_button.clicked.connect(self.set_main_model)
        preferences.addWidget(self.role_combo)
        preferences.addWidget(self.apply_role_button)
        preferences.addWidget(self.main_button)
        root.addLayout(preferences)

        test_row = QHBoxLayout()
        self.test_input = QLineEdit()
        self.test_input.setPlaceholderText("Message de test pour le modèle sélectionné...")
        self.test_input.returnPressed.connect(self.test_selected)
        test_row.addWidget(self.test_input, 1)
        root.addLayout(test_row)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText("Résultats des opérations et tests")
        root.addWidget(self.output, 1)
        self.status_label = QLabel("Prêt")
        root.addWidget(self.status_label)

    def _set_busy(self, busy: bool) -> None:
        for button in (
            self.refresh_button,
            self.load_button,
            self.unload_button,
            self.test_button,
            self.install_button,
            self.apply_role_button,
            self.main_button,
        ):
            button.setEnabled(not busy)

    def _run(self, callback, on_success=None, refresh_after: bool = False) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self._refresh_after = refresh_after
        self._set_busy(True)
        self._worker = ManagerWorker(callback, self)
        if on_success is not None:
            self._worker.succeeded.connect(on_success)
        self._worker.failed.connect(self._on_error)
        self._worker.finished.connect(self._on_finished)
        self._worker.start()

    def _on_finished(self) -> None:
        self._set_busy(False)
        if self._refresh_after:
            self._refresh_after = False
            QTimer.singleShot(0, self.refresh)

    def _on_error(self, message: str) -> None:
        self.status_label.setText("Erreur")
        self.output.appendPlainText(message)

    def refresh(self) -> None:
        self._run(self.manager.refresh, self._on_refresh)

    def _on_refresh(self, data: dict) -> None:
        models = data["ollama_models"]
        running = {model.get("name") for model in data["running_models"]}
        preferences = data["preferences"]
        self.model_table.setRowCount(len(models))
        for row, model in enumerate(models):
            name = model["name"]
            roles = [
                role
                for role, assigned in preferences["roles"].items()
                if assigned == name
            ]
            if preferences["main_model"] == name:
                roles.insert(0, "principal")
            values = [
                name,
                "Ollama",
                self.manager.format_size(model.get("size", model.get("size_bytes"))),
                "chargé" if name in running else "installé",
                ", ".join(roles) if roles else "—",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.UserRole, name)
                self.model_table.setItem(row, column, item)

        files = data["gguf_files"]
        self.gguf_table.setRowCount(len(files))
        for row, file in enumerate(files):
            status = str(file["status"])
            if file.get("ollama_match"):
                status += " — correspondant Ollama"
            values = [
                file["name"],
                self.manager.format_size(file["size_bytes"]),
                file["path"],
                status,
            ]
            for column, value in enumerate(values):
                self.gguf_table.setItem(row, column, QTableWidgetItem(str(value)))

        resources = data["resources"]
        gpu = resources["gpu"]
        gpu_text = ", ".join(str(device["name"]) for device in gpu) if gpu else "non détecté"
        self.resource_label.setText(
            f"RAM disponible : {self.manager.format_size(resources['ram_available'])} / "
            f"{self.manager.format_size(resources['ram_total'])} · GPU : {gpu_text} · "
            f"Modèles actifs : {len(data['running_models'])}"
        )
        self.status_label.setText(
            " ; ".join(data["errors"]) if data["errors"] else "Données actualisées"
        )

    def _selected_name(self) -> str:
        row = self.model_table.currentRow()
        if row < 0:
            return ""
        item = self.model_table.item(row, 0)
        return str(item.data(Qt.UserRole) or "") if item else ""

    def _show_result(self, result: dict) -> None:
        self.output.appendPlainText(str(result))

    def install_selected(self) -> None:
        name = self.install_input.text().strip()
        if not name:
            self.status_label.setText("Écris le nom exact du modèle Ollama à installer.")
            return
        answer = QMessageBox.question(
            self,
            "Installer un modèle Ollama",
            f"Télécharger le modèle '{name}' ? Cela peut occuper plusieurs Go.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self._run(
            lambda: self.manager.install_model(name),
            self._show_result,
            refresh_after=True,
        )

    def load_selected(self) -> None:
        name = self._selected_name()
        if not name:
            self.status_label.setText("Sélectionnez d’abord un modèle Ollama.")
            return
        self._run(lambda: self.manager.load_model(name), self._show_result, refresh_after=True)

    def unload_selected(self) -> None:
        name = self._selected_name()
        if not name:
            self.status_label.setText("Sélectionnez d’abord un modèle Ollama.")
            return
        self._run(lambda: self.manager.unload_model(name), self._show_result, refresh_after=True)

    def set_main_model(self) -> None:
        name = self._selected_name()
        if not name:
            self.status_label.setText("Sélectionnez d’abord un modèle Ollama.")
            return
        self._run(lambda: self.manager.set_main_model(name), self._show_result, refresh_after=True)

    def apply_role(self) -> None:
        name = self._selected_name()
        role = self.role_combo.currentData()
        if not name:
            self.status_label.setText("Sélectionnez d’abord un modèle Ollama.")
            return
        self._run(
            lambda: self.manager.set_role(role, name),
            self._show_result,
            refresh_after=True,
        )

    def test_selected(self) -> None:
        name = self._selected_name()
        message = self.test_input.text().strip()
        if not name or not message:
            self.status_label.setText("Sélectionnez un modèle et écrivez un message de test.")
            return
        self._run(
            lambda: self.manager.test_model(name, message),
            lambda result: self.output.setPlainText(result["reply"]),
            refresh_after=True,
        )

    def shutdown(self) -> bool:
        if self._worker is not None and self._worker.isRunning():
            return self._worker.wait(3000)
        return True
