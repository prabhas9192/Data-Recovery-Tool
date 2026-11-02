"""
PySide6 Desktop Application Launcher for Data Recovery Tool.
Runs the internal HTTP server in a background thread and presents
the application interface inside a dedicated native desktop window.
"""

from __future__ import annotations
import sys
import os
import threading
import socket
from PySide6.QtWidgets import QApplication, QMainWindow, QVBoxLayout, QWidget
from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWebEngineWidgets import QWebEngineView

from datarecover.web.server import run_server


def find_free_port(start_port: int = 8080) -> int:
    """Find an available port starting from start_port."""
    for port in range(start_port, start_port + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return start_port


class RecoveryMainWindow(QMainWindow):
    """Main desktop window hosting the Data Recovery interface."""

    def __init__(self, url: str):
        super().__init__()
        self.setWindowTitle("Data Recovery Tool - Forensic Edition")
        self.resize(1240, 840)
        self.setMinimumSize(960, 640)

        # Container
        container = QWidget(self)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # WebEngine View
        self.web_view = QWebEngineView()
        self.web_view.setUrl(QUrl(url))
        layout.addWidget(self.web_view)

        self.setCentralWidget(container)


def launch_desktop(port: int = 8080) -> None:
    """Launch backend server thread and PySide6 desktop window."""
    free_port = find_free_port(port)

    # Start backend server in daemon thread
    server = run_server("127.0.0.1", free_port)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    app = QApplication(sys.argv)
    app.setApplicationName("Data Recovery Tool")

    url = f"http://127.0.0.1:{free_port}"
    print(f"[*] Data Recovery Tool Desktop GUI running at: {url}")
    window = RecoveryMainWindow(url)
    window.show()

    try:
        sys.exit(app.exec())
    finally:
        server.shutdown()


if __name__ == "__main__":
    launch_desktop()
