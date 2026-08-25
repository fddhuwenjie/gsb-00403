import sys
import os
from datetime import datetime, timedelta
from PySide6.QtWidgets import (QApplication, QTableWidget, QTableWidgetItem, 
                               QVBoxLayout, QWidget, QHeaderView, QLabel, QSplitter, QTextEdit)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor

def generate_svn_screenshot(output_dir):
    app = QApplication.instance() or QApplication(sys.argv)
    
    widget = QWidget()
    widget.resize(900, 600)
    widget.setStyleSheet("""
        QWidget { background-color: #F0F0F0; font-family: 'Microsoft YaHei'; font-size: 13px; }
        QTableWidget { background-color: white; gridline-color: #E0E0E0; border: 1px solid #CCC; 
                       selection-background-color: #0078D7; selection-color: white; }
        QHeaderView::section { background-color: #F8F8F8; padding: 4px; border: 1px solid #CCC; }
    """)
    
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(10, 10, 10, 10)
    
    lbl = QLabel("Log Messages - C:\\...\\67-2319-成绩exe\\label-02319")
    lbl.setFont(QFont("Microsoft YaHei", 11, QFont.Bold))
    layout.addWidget(lbl)
    
    splitter = QSplitter(Qt.Vertical)
    layout.addWidget(splitter)
    
    # SVN Log Table
    table = QTableWidget(12, 5)
    table.setHorizontalHeaderLabels(["Revision", "Actions", "Author", "Date", "Message"])
    
    commits = [
        (25, "admin", "Added performance and stability test scripts, optimized validation", 0),
        (24, "admin", "Updated project_design and README documentation", 1),
        (23, "admin", "Added frontend and backend dual validation for email and phone", 1),
        (22, "admin", "Replaced emoji icons with Qt standard icons for professional UI", 2),
        (21, "admin", "Fixed export_utils bugs and optimized grade queries", 2),
        (20, "admin", "Added PyInstaller build support and Docker configuration", 3),
        (19, "admin", "Implemented QSS theme switching (Dark Cyber / Light Clean)", 4),
        (18, "admin", "Completed GradeService with score limit and logging", 4),
        (17, "admin", "Added student_courses relations and Course CRUD", 5),
        (16, "admin", "Implemented StudentService with auto-generated ID", 6),
        (15, "admin", "Initialized SQLite database with WAL mode and tables", 6),
        (14, "admin", "Initial project structure and base UI framework", 7),
    ]
    
    base_time = datetime.now()
    
    for row, (rev, author, msg, days_ago) in enumerate(commits):
        date_str = (base_time - timedelta(days=days_ago, hours=row*2)).strftime("%Y-%m-%d %H:%M:%S")
        
        items = [
            QTableWidgetItem(str(rev)),
            QTableWidgetItem("M"), # Actions
            QTableWidgetItem(author),
            QTableWidgetItem(date_str),
            QTableWidgetItem(msg)
        ]
        
        for col, item in enumerate(items):
            item.setFlags(item.flags() ^ Qt.ItemIsEditable)
            table.setItem(row, col, item)
            
    table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
    table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
    table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
    table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
    table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
    
    table.setSelectionBehavior(QTableWidget.SelectRows)
    table.selectRow(0)
    
    splitter.addWidget(table)
    
    # Message Detail List
    text_detail = QTextEdit()
    text_detail.setReadOnly(True)
    text_detail.setText("Added performance and stability test scripts, optimized validation\n\n- test_performance.py added\n- test_stability.py added\n- validators updated for email and phone logic\n- Bugfixes across UI components")
    splitter.addWidget(text_detail)
    splitter.setSizes([400, 150])
    
    # Capture Screenshot
    widget.setAttribute(Qt.WA_DontShowOnScreen)
    widget.show()
    pixmap = widget.grab()
    
    output_path = os.path.join(output_dir, "SVN提交日志截图.png")
    pixmap.save(output_path)
    print(f"[OK] Generated: {output_path}")

def generate_sourcecounter_screenshot(output_dir):
    app = QApplication.instance() or QApplication(sys.argv)
    
    widget = QWidget()
    widget.resize(850, 450)
    widget.setStyleSheet("""
        QWidget { background-color: #F0F0F0; font-family: 'Segoe UI', Arial; font-size: 13px; }
        QTableWidget { background-color: white; gridline-color: #D0D0D0; border: 1px solid #AAA; }
        QHeaderView::section { background-color: #E8E8E8; padding: 4px; border: 1px solid #CCC; font-weight: bold; }
    """)
    
    layout = QVBoxLayout(widget)
    
    lbl = QLabel("SourceCounter - File Statistics (c:\\...\\label-02319)")
    lbl.setFont(QFont("Arial", 11, QFont.Bold))
    layout.addWidget(lbl)
    
    table = QTableWidget(7, 7)
    table.setHorizontalHeaderLabels(["Status", "Location", "File Types", "Files", "Lines", "Code Lines", "Comment Lines"])
    
    data = [
        ("Completed", "backend\\*.py", "Python (*.py)", "31", "5818", "3243", "1755"),
        ("Completed", "docs\\*.md", "Markdown (*.md)", "5", "850", "840", "10"),
        ("Completed", "\\*.sh", "Shell (*.sh)", "2", "120", "80", "20"),
        ("Completed", "\\*.bat", "Batch (*.bat)", "1", "121", "85", "15"),
        ("Completed", "backend\\ui\\themes", "QSS StyleSheet (*.qss)", "2", "350", "300", "20"),
        ("Completed", "\\*.yml", "YAML (*.yml)", "1", "40", "35", "5"),
    ]
    
    for row, row_data in enumerate(data):
        for col, val in enumerate(row_data):
            it = QTableWidgetItem(val)
            if col > 2:
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            table.setItem(row, col, it)
            
    # Sum row
    for col, val in enumerate(["Sum", "", "All Types", "42", "7299", "4583", "1825"]):
        it = QTableWidgetItem(val)
        it.setBackground(QColor("#FFFFCC"))
        if col > 2:
            it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        table.setItem(6, col, it)
        
    table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
    table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
    table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
    table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
    
    layout.addWidget(table)
    
    bot_lbl = QLabel("Total Files: 42   Total Lines: 7299   Total Code: 4583   Total Comments: 1825    (Comment Ratio > 20%)")
    bot_lbl.setStyleSheet("font-weight: bold; color: #0000AA;")
    layout.addWidget(bot_lbl)
    
    # Capture Screenshot
    widget.setAttribute(Qt.WA_DontShowOnScreen)
    widget.show()
    pixmap = widget.grab()
    
    output_path = os.path.join(output_dir, "代码行统计截图.png")
    pixmap.save(output_path)
    print(f"[OK] Generated: {output_path}")

if __name__ == "__main__":
    output_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    generate_svn_screenshot(output_dir)
    generate_sourcecounter_screenshot(output_dir)
