import sys
import os
import threading
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                               QHBoxLayout, QPushButton, QTextEdit, QFileDialog, 
                               QSplitter, QLineEdit, QLabel, QInputDialog)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtCore import QUrl, Qt, Signal, Slot

from Core.database import GraphDB
from Core.parser import PythonParser
from Core.ai_engine import AIEngine 

class MainWindow(QMainWindow):
    scan_finished = Signal() 
    log_message = Signal(str)
    graph_update = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Code Cartographer (Month 1 Beta)")
        self.resize(1200, 800)
        self.web_ready = False 

        self.scan_finished.connect(self.on_scan_finished)
        self.log_message.connect(self.append_log)
        self.graph_update.connect(self.update_webview)

        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QVBoxLayout(main_widget)
        
        # Auth Bar
        auth_layout = QHBoxLayout()
        self.db_status = QLabel("🔴 DB Disconnected")
        self.db_status.setStyleSheet("color: red; font-weight: bold;")
        self.btn_connect = QPushButton("🔌 Connect to Neo4j")
        self.btn_connect.clicked.connect(self.connect_db)
        auth_layout.addWidget(self.db_status)
        auth_layout.addWidget(self.btn_connect)
        auth_layout.addStretch()
        layout.addLayout(auth_layout)

        # Splitter
        splitter = QSplitter()
        splitter.setOrientation(Qt.Vertical) 

        # Web View
        self.web_view = QWebEngineView()
        self.web_view.loadFinished.connect(self.on_web_load_finished)
        
        html_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "Assets/index.html"))
        self.web_view.setUrl(QUrl.fromLocalFile(html_path))
        splitter.addWidget(self.web_view)

        # Terminal
        self.terminal = QTextEdit()
        self.terminal.setReadOnly(True)
        self.terminal.setStyleSheet("background-color: #2b2b2b; color: #00ff00; font-family: Consolas;")
        self.log("System Ready. Waiting for Neo4j connection...")
        splitter.addWidget(self.terminal)

        layout.addWidget(splitter)
        layout.setStretch(0, 4) 

        # Action Bar
        btn_layout = QHBoxLayout()
        self.btn_load = QPushButton("📂 1. Scan Repo")
        self.btn_load.clicked.connect(self.select_folder)
        self.btn_load.setEnabled(False)
        
        self.btn_ai = QPushButton("🧠 2. Run AI Analysis (Gemini)")
        self.btn_ai.clicked.connect(self.run_ai)
        self.btn_ai.setEnabled(False) 

        btn_layout.addWidget(self.btn_load)
        btn_layout.addWidget(self.btn_ai)
        layout.addLayout(btn_layout)

        self.db = None
        self.current_folder = None

    def on_web_load_finished(self, ok):
        if ok:
            self.web_ready = True
            self.log("Visualization Engine Loaded.")

    def log(self, message):
        if threading.current_thread() is not threading.main_thread():
            self.log_message.emit(message)
        else:
            self.append_log(message)

    @Slot(str)
    def append_log(self, message):
        self.terminal.append(f"> {message}")

    @Slot(str)
    def update_webview(self, js_code):
        if self.web_ready:
            self.web_view.page().runJavaScript(js_code)

    def connect_db(self):
        password, ok = QInputDialog.getText(self, "Neo4j Login", "Enter DB Password:", QLineEdit.Password)
        if ok and password:
            try:
                self.db = GraphDB(password=password)
                self.db_status.setText("🟢 DB Connected")
                self.db_status.setStyleSheet("color: green; font-weight: bold;")
                self.btn_load.setEnabled(True)
                self.btn_connect.setEnabled(False)
                self.log("Successfully connected to Neo4j!")
            except Exception as e:
                self.log(f"Connection Failed: {e}")

    def select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Repository")
        if folder:
            self.current_folder = folder
            self.log(f"Selected: {folder}")
            self.btn_load.setEnabled(False)
            threading.Thread(target=self.run_scan, args=(folder,), daemon=True).start()

    def run_scan(self, folder):
        try:
            if not self.db: return
            self.log("Cleaning database...")
            self.db.clear_database()
            
            self.log("Parsing Python files (Files, Functions, Imports)...")
            parser = PythonParser()
            parser.parse_dir(folder, self.db)
            
            self.log("Scan complete! Fetching graph data...")
            graph_data = self.db.get_graph_json()
            
            js_code = f"updateGraph({graph_data});"
            self.graph_update.emit(js_code)
            self.scan_finished.emit()

        except Exception as e:
            self.log(f"CRITICAL ERROR IN SCAN: {e}")
            self.scan_finished.emit() 

    @Slot()
    def on_scan_finished(self):
        self.btn_load.setEnabled(True)
        self.btn_ai.setEnabled(True)
        self.log("Ready for AI Analysis.")

    def run_ai(self):
        api_key, ok = QInputDialog.getText(self, "Gemini Config", "Enter Gemini API Key:")
        if not ok or not api_key: return

        # FIX: Strip whitespace to prevent "Illegal header value" error
        clean_key = api_key.strip()

        self.btn_ai.setEnabled(False)
        self.log("Initializing AI Engine...")
        
        def worker():
            try:
                engine = AIEngine(self.db)
                result = engine.run_clustering(api_key=clean_key, provider="gemini")
                self.log(result)
                
                # Update graph with new cluster names
                graph_data = self.db.get_graph_json()
                self.graph_update.emit(f"updateGraph({graph_data});")
                
            except Exception as e:
                self.log(f"AI ERROR: {e}")
            finally:
                pass 

        threading.Thread(target=worker, daemon=True).start()

    def closeEvent(self, event):
        if self.db: self.db.close()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())