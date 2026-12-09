# -*- coding: utf-8 -*-
# @Time: 2026/08/19 10:51
# @Author: MrWu
# @File: test_main_window.py
# @Software: Codex


from collections.abc import Iterator

import pytest
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QWidget

from chatwithgirl_desktop.main import ChatWithGirlMainWindow
from chatwithgirl_version import __version__


# 创建使用离屏平台的 Qt 应用测试上下文。
@pytest.fixture
def qt_app(monkeypatch: pytest.MonkeyPatch) -> Iterator[QApplication]:
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    application = QApplication.instance()
    if application is None:
        application = QApplication([])
    assert isinstance(application, QApplication)
    yield application


# 验证窗口使用统一版本，主题切换更新外观并保留操作状态。
def test_theme_switch_preserves_user_state(qt_app: QApplication) -> None:
    window = ChatWithGirlMainWindow()
    window.show()
    qt_app.processEvents()
    try:
        assert window.windowTitle() == f"ChatWithGirl AI Copilot v{__version__} (Windows Desktop)"
        selector = window.findChild(QComboBox, "themeSelector")
        assert selector is not None
        assert selector.currentText() == "深色主题"
        assert window.property("theme") == "dark"
        assert "#181825" in window.styleSheet()

        window.search_input.setText("林")
        window.contact_list.setCurrentRow(2)
        window.stage_combo.setCurrentIndex(5)
        window.context_input.setPlainText("保留这段输入")
        selector.setCurrentText("温暖主题")
        qt_app.processEvents()

        assert selector.currentText() == "温暖主题"
        assert window.property("theme") == "warm"
        assert window.search_input.text() == "林"
        assert window.contact_list.currentRow() == 2
        assert window.stage_combo.currentIndex() == 5
        assert window.context_input.toPlainText() == "保留这段输入"

        title = window.findChild(QLabel, "appTitle")
        backend_status = window.findChild(QLabel, "backendStatus")
        prompt_version = window.findChild(QLabel, "promptVersion")
        assert title is not None
        assert backend_status is not None
        assert prompt_version is not None
        assert title.palette().color(QPalette.ColorRole.WindowText).name() == "#a93458"
        assert backend_status.palette().color(QPalette.ColorRole.WindowText).name() == "#2f745b"
        assert prompt_version.palette().color(QPalette.ColorRole.WindowText).name() == "#65575b"
        assert backend_status.styleSheet() == ""
    finally:
        window.close()


# 验证各子控件不再保存内联主题样式。
def test_theme_styles_are_only_loaded_from_external_qss(qt_app: QApplication) -> None:
    window = ChatWithGirlMainWindow()
    qt_app.processEvents()
    try:
        styled_children = [
            child.objectName() for child in window.findChildren(QWidget) if child.styleSheet()
        ]
        assert styled_children == []
        assert 'QMainWindow[theme="dark"]' in window.styleSheet()
        assert 'QMainWindow[theme="warm"]' in window.styleSheet()
    finally:
        window.close()
