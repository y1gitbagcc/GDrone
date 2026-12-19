#!/usr/bin/env python3
"""Small window for GDrone.py: pick the options, Start runs the script, Stop closes everything."""
import signal
import sys
from pathlib import Path

from PyQt5.QtCore import QProcess, Qt, QTimer
from PyQt5.QtGui import QIcon, QPixmap
from PyQt5.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                             QPushButton, QVBoxLayout, QWidget)

HERE = Path(__file__).resolve().parent
LOGO = str(HERE.parent / "assets" / "logo.png")
sys.path.insert(0, str(HERE))
import GDrone  # noqa: E402  the world and camera tables live in one place


def fill(box, values, default):
    """Refill a drop-down, keeping the old choice if it is still valid."""
    old = box.currentText()
    values = [str(v) for v in values]
    box.blockSignals(True)
    box.clear()
    box.addItems(values)
    box.setCurrentText(old if old in values else str(default))
    box.blockSignals(False)


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GDrone")
        self.setWindowIcon(QIcon(LOGO))
        self.stop_requested = self.close_requested = False

        self.world = QComboBox()
        worlds = GDrone.worlds()
        for name in sorted(worlds, key=lambda k: (not worlds[k]["textured"], k)):      # textured floors first
            self.world.addItem(name if worlds[name]["textured"] else f"{name}  (untextured floor)", name)
        self.world.setCurrentIndex(self.world.findData("indoor_corridor"))
        browse = QPushButton("Browse...")
        browse.setToolTip("Use your own world file (.sdf)")
        browse.setAutoDefault(False)
        browse.clicked.connect(self.browse)
        world_row = QHBoxLayout()
        world_row.addWidget(self.world, 1)
        world_row.addWidget(browse)

        self.mode, self.depth_res, self.depth_fps = QComboBox(), QComboBox(), QComboBox()
        self.color_res, self.color_fps = QComboBox(), QComboBox()
        for i, (mode, (_, description, _)) in enumerate(GDrone.DEPTH_MODES.items()):
            self.mode.addItem(mode)
            self.mode.setItemData(i, description, Qt.ToolTipRole)
        fill(self.color_res, GDrone.COLOR_HFOV, "1280x720")
        fill(self.color_fps, GDrone.COLOR_FPS, 30)
        self.gazebo = QCheckBox("Show Gazebo window")
        self.gazebo.setChecked(True)

        self.form = QWidget()
        form = QFormLayout(self.form)
        form.setContentsMargins(0, 0, 0, 0)
        form.addRow("World", world_row)
        for label, box in (("Depth mode", self.mode), ("Depth resolution", self.depth_res),
                           ("Depth FPS", self.depth_fps), ("Color resolution", self.color_res),
                           ("Color FPS", self.color_fps), ("", self.gazebo)):
            form.addRow(label, box)

        self.start_button, self.stop_button = QPushButton("Start"), QPushButton("Stop")
        buttons = QHBoxLayout()
        buttons.addWidget(self.start_button)
        buttons.addWidget(self.stop_button)

        self.status = QLabel()                       # one short line: state, or why it failed
        self.status.setWordWrap(True)
        self.status.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.status.setMinimumHeight(3 * self.fontMetrics().lineSpacing())

        picture = QLabel()
        picture.setPixmap(QPixmap(LOGO).scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        title = QLabel("<span style='font-size:20pt; font-weight:700'>GDrone</span><br>V1 simulation")
        header = QHBoxLayout()
        header.addStretch()
        header.addWidget(picture)
        header.addSpacing(12)
        header.addWidget(title)
        header.addStretch()

        layout = QVBoxLayout(self)
        layout.addLayout(header)
        layout.addSpacing(6)
        layout.addWidget(self.form)
        layout.addLayout(buttons)
        layout.addWidget(self.status)
        layout.addStretch()

        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.read)
        self.process.finished.connect(self.finished)

        self.mode.currentTextChanged.connect(self.mode_changed)
        self.depth_res.currentTextChanged.connect(self.mode_changed)
        self.start_button.clicked.connect(self.start)
        self.stop_button.clicked.connect(self.stop)
        self.mode_changed()
        self.set_running(False, "Stopped")
        self.start_button.setFocus()

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a world file", str(Path.home()),
                                              "Gazebo worlds (*.sdf *.world)")
        if path:
            self.add_world(path)

    def add_world(self, path):
        """Select a world file of the user's own, adding it to the list once."""
        index = self.world.findData(path)
        if index < 0:
            self.world.addItem(Path(path).name, path)
            index = self.world.count() - 1
        self.world.setCurrentIndex(index)

    def mode_changed(self, *_):
        table = GDrone.DEPTH_MODES[self.mode.currentText()][2]
        fill(self.depth_res, table, "640x400")
        fill(self.depth_fps, table[self.depth_res.currentText()], 30)

    def options(self):
        args = ["--world", self.world.currentData(), "--depth-mode", self.mode.currentText(),
                "--depth", f"{self.depth_res.currentText()}@{self.depth_fps.currentText()}",
                "--color", f"{self.color_res.currentText()}@{self.color_fps.currentText()}"]
        return args if self.gazebo.isChecked() else args + ["--headless"]

    def set_running(self, running, status):
        self.form.setEnabled(not running)
        self.start_button.setEnabled(not running)
        self.stop_button.setEnabled(running)
        self.status.setText(status)

    def start(self):
        self.stop_requested = False
        self.output, self.warnings = "", []
        self.set_running(True, "Starting...")
        self.process.start(sys.executable, ["-u", str(HERE / "GDrone.py"), *self.options()])

    def stop(self):
        if self.process.state() == QProcess.NotRunning or self.stop_requested:
            return
        self.stop_requested = True
        self.stop_button.setEnabled(False)
        self.status.setText("Stopping...")
        self.process.terminate()          # SIGTERM: GDrone.py closes everything it started

    def read(self):
        """Follow the script's output only to know the state; nothing is shown or saved as a log."""
        self.output += bytes(self.process.readAllStandardOutput()).decode("utf-8", "replace")
        lines = self.output.splitlines()
        self.warnings = [line for line in lines if line.startswith("WARNING:")]
        if not self.stop_requested and any(line.startswith("READY.") for line in lines):
            self.status.setText("\n".join(["Ready", *self.warnings[-1:]]))

    def finished(self, code, _):
        self.read()
        if self.stop_requested or code == 0:
            status = "Stopped"
        else:
            lines = [line for line in self.output.splitlines() if line.strip()]
            reason = lines[-1].replace("ERROR: ", "") if lines else f"exit code {code}"
            status = f"Failed: {reason}"
        self.set_running(False, status)
        if self.close_requested:
            self.close()

    def closeEvent(self, event):
        if self.process.state() == QProcess.NotRunning:
            event.accept()
        else:                             # close the simulation first, then the window
            self.close_requested = True
            self.stop()
            event.ignore()


def main():
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(LOGO))
    window = Window()
    window.show()
    signal.signal(signal.SIGINT, lambda *_: window.close())
    signal.signal(signal.SIGTERM, lambda *_: window.close())
    heartbeat = QTimer()                  # lets Python handle signals while Qt is looping
    heartbeat.timeout.connect(lambda: None)
    heartbeat.start(200)
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
