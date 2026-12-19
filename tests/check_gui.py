#!/usr/bin/env python3
"""Drive the launcher window: Start a real simulation, wait for Ready, Stop, and save screenshots."""
import os
import subprocess
import sys
import time

from PyQt5.QtCore import QProcess
from PyQt5.QtWidgets import QApplication

sys.path.insert(0, os.environ.get("GDRONE_SCRIPTS") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gdrone_v1_sim", "scripts"))
app = QApplication([])
import GDrone_gui  # noqa: E402

out = sys.argv[1]
window = GDrone_gui.Window()
window.show()
assert not window.windowIcon().isNull(), "logo not loaded"


def wait(condition, seconds):
    end = time.time() + seconds
    while time.time() < end and not condition():
        app.processEvents()
        time.sleep(0.05)
    return condition()


wait(lambda: False, 1)
window.grab().save(f"{out}/gui_stopped.png")
window.gazebo.setChecked(False)
window.depth_res.setCurrentText("320x200")
window.depth_fps.setCurrentText("10")
window.color_res.setCurrentText("640x360")
window.color_fps.setCurrentText("10")
window.start_button.click()
ready = wait(lambda: window.status.text().startswith("Ready") or window.process.state() == QProcess.NotRunning, 300)
print("status after Start:", window.status.text())
assert ready and window.status.text().startswith("Ready")
window.grab().save(f"{out}/gui_ready.png")
window.stop_button.click()
assert wait(lambda: window.process.state() == QProcess.NotRunning, 60), "did not stop"
print("status after Stop:", window.status.text())
assert window.status.text() == "Stopped"
time.sleep(2)
left = subprocess.run(["pgrep", "-af", "bin/px4|gz sim|parameter_bridge"], capture_output=True, text=True).stdout
assert not left, f"processes left behind: {left}"
print("window OK")
