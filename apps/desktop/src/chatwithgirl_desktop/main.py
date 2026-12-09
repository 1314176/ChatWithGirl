# -*- coding: utf-8 -*-
# @Time: 2026/08/18 14:00
# @Author: MrWu
# @File: main.py
# @Software: PyCharm


import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from chatwithgirl_version import __version__

_THEME_KEYS = {
    "深色主题": "dark",
    "温暖主题": "warm",
}
_DEFAULT_THEME_NAME = "深色主题"
_THEME_STYLESHEET_PATH = Path(__file__).with_name("presentation") / "themes.qss"

RELATIONSHIP_STAGES = [
    "0 - 陌生 (克制自然，不越级)",
    "1 - 初识 (轻松，围绕共同话题)",
    "2 - 熟悉 (允许调侃与强表达)",
    "3 - 好感 (适度情绪回应与推进)",
    "4 - 暧昧 (允许亲密表达，不套话)",
    "5 - 约会期 (结合真实共同经历)",
    "6 - 稳定关系 (高上下文与个人习惯)",
]


# 读取桌面端唯一的外部主题样式文件。
def _load_theme_stylesheet() -> str:
    return _THEME_STYLESHEET_PATH.read_text(encoding="utf-8")


# 自定义卡片组件：候选回复展示卡
class CandidateCard(QFrame):
    # 初始化候选回复卡片组件
    def __init__(
        self,
        title: str,
        content: str,
        score: int,
        style_tag: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.title = title
        self.content_text = content
        self.score = score
        self.style_tag = style_tag
        self._init_ui()

    # 构建候选回复卡片的布局与控件标识。
    def _init_ui(self) -> None:
        self.setObjectName("candidateCard")
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        # 头部：风格标签与真人度得分
        header_layout = QHBoxLayout()
        tag_label = QLabel(f"<b>[{self.style_tag}] {self.title}</b>")
        tag_label.setObjectName("candidateTitle")

        score_label = QLabel(f"真人度: {self.score}%")
        score_label.setObjectName("candidateScore")
        score_label.setProperty("scoreLevel", "success" if self.score >= 90 else "warning")

        header_layout.addWidget(tag_label)
        header_layout.addStretch()
        header_layout.addWidget(score_label)
        layout.addLayout(header_layout)

        # 内容区域
        self.text_display = QTextEdit()
        self.text_display.setObjectName("candidateText")
        self.text_display.setPlainText(self.content_text)
        self.text_display.setMaximumHeight(70)
        layout.addWidget(self.text_display)

        # 底部操作栏
        action_layout = QHBoxLayout()
        action_layout.setSpacing(6)

        btn_copy = QPushButton("复制")
        btn_adopt = QPushButton("采用并发送")
        btn_edit = QPushButton("修改")
        btn_dislike = QPushButton("不喜欢")

        for btn in [btn_copy, btn_edit, btn_dislike]:
            btn.setProperty("buttonRole", "secondary")

        btn_adopt.setProperty("buttonRole", "primary")

        action_layout.addWidget(btn_copy)
        action_layout.addWidget(btn_adopt)
        action_layout.addWidget(btn_edit)
        action_layout.addWidget(btn_dislike)
        action_layout.addStretch()

        layout.addLayout(action_layout)


# 主界面窗口类
class ChatWithGirlMainWindow(QMainWindow):
    # 初始化主窗口并加载外部主题样式表。
    def __init__(self) -> None:
        super().__init__()
        self._theme_name = _DEFAULT_THEME_NAME
        self._theme_stylesheet = _load_theme_stylesheet()
        self.setObjectName("mainWindow")
        self.setProperty("theme", _THEME_KEYS[self._theme_name])
        self.setWindowTitle(f"ChatWithGirl AI Copilot v{__version__} (Windows Desktop)")
        self.resize(1280, 800)
        self._init_ui()
        self.setStyleSheet(self._theme_stylesheet)

    # 重新应用外部 QSS，使窗口主题属性立即生效。
    def _apply_theme_stylesheet(self) -> None:
        self.setProperty("theme", _THEME_KEYS[self._theme_name])
        self.setStyleSheet("")
        self.setStyleSheet(self._theme_stylesheet)

    # 切换主题且不重建界面，保留当前用户输入与选中状态。
    def _change_theme(self, theme_name: str) -> None:
        if theme_name == self._theme_name or theme_name not in _THEME_KEYS:
            return
        self._theme_name = theme_name
        self._apply_theme_stylesheet()

    # 构建主界面整体布局架构
    def _init_ui(self) -> None:
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        root_layout = QVBoxLayout(main_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 顶部导航状态栏
        top_bar = self._create_top_bar()
        root_layout.addWidget(top_bar)

        # 中间三栏可调节分隔视图
        splitter = QSplitter(Qt.Orientation.Horizontal)

        left_panel = self._create_contact_sidebar()
        center_panel = self._create_chat_panel()
        right_panel = self._create_ai_copilot_panel()

        splitter.addWidget(left_panel)
        splitter.addWidget(center_panel)
        splitter.addWidget(right_panel)

        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 4)
        splitter.setStretchFactor(2, 4)

        root_layout.addWidget(splitter)

    # 创建显示应用版本和服务连接状态的顶部导航栏。
    def _create_top_bar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("topBar")
        bar.setFixedHeight(50)

        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 0, 16, 0)

        title = QLabel(" ChatWithGirl 聊天辅助")
        title.setObjectName("appTitle")

        app_version = QLabel(f"v{__version__}")
        app_version.setObjectName("appVersion")

        status_tag = QLabel("● Backend: Connected (127.0.0.1:8000)")
        status_tag.setObjectName("backendStatus")

        prompt_ver = QLabel("Prompt: v2.1-default")
        prompt_ver.setObjectName("promptVersion")

        btn_privacy = QPushButton("🔒 隐私脱敏预览")
        btn_privacy.setObjectName("privacyButton")
        btn_privacy.clicked.connect(self._show_privacy_preview)

        theme_label = QLabel("主题")
        theme_label.setObjectName("themeLabel")
        self.theme_selector = QComboBox()
        self.theme_selector.setObjectName("themeSelector")
        self.theme_selector.addItems(list(_THEME_KEYS))
        self.theme_selector.setCurrentText(self._theme_name)
        self.theme_selector.currentTextChanged.connect(self._change_theme)

        layout.addWidget(title)
        layout.addWidget(app_version)
        layout.addWidget(status_tag)
        layout.addWidget(prompt_ver)
        layout.addStretch()
        layout.addWidget(btn_privacy)
        layout.addSpacing(10)
        layout.addWidget(theme_label)
        layout.addWidget(self.theme_selector)

        return bar

    # 创建左侧联系人与关系阶段管理面板
    def _create_contact_sidebar(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("contactSidebar")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 10, 10, 10)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText("搜索联系人...")
        layout.addWidget(self.search_input)

        self.contact_list = QListWidget()
        self.contact_list.setObjectName("contactList")

        contacts = [
            ("林小鹿", "阶段 4: 暧昧", "上次交流: 10分钟前"),
            ("沈清月", "阶段 2: 熟悉", "上次交流: 2小时前"),
            ("陈悦", "阶段 5: 约会期", "上次交流: 昨天"),
        ]

        for name, stage, time_str in contacts:
            item = QListWidgetItem(f"{name}\n[{stage}] - {time_str}")
            self.contact_list.addItem(item)

        self.contact_list.setCurrentRow(0)
        layout.addWidget(self.contact_list)

        # 关系阶段配置区
        stage_group = QFrame()
        stage_group.setObjectName("stageGroup")
        stage_layout = QVBoxLayout(stage_group)
        stage_layout.setContentsMargins(6, 6, 6, 6)

        stage_label = QLabel("当前关系阶段设定:")
        stage_label.setObjectName("stageLabel")

        self.stage_combo = QComboBox()
        self.stage_combo.setObjectName("stageCombo")
        self.stage_combo.addItems(RELATIONSHIP_STAGES)
        self.stage_combo.setCurrentIndex(4)  # 默认暧昧

        stage_layout.addWidget(stage_label)
        stage_layout.addWidget(self.stage_combo)
        layout.addWidget(stage_group)

        return panel

    # 创建中间对话与上下文输入面板
    def _create_chat_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("chatPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 12, 12, 12)

        header = QLabel("与 [林小鹿] 的聊天记录与上下文")
        header.setObjectName("chatHeader")
        layout.addWidget(header)

        # 聊天历史流
        self.chat_history_display = QTextEdit()
        self.chat_history_display.setObjectName("chatHistory")
        self.chat_history_display.setReadOnly(True)
        self.chat_history_display.setHtml(
            """
            <p><i>[14:20] 林小鹿:</i>
            今晚那家餐厅感觉环境不错，不过不知道人多不多~</p>
            <p><i>[14:22] 我:</i>
            听说要提前取号，我下班早的话先过去排着。</p>
            <p><i>[14:30] 林小鹿:</i>
            哇，那你可太靠谱啦！不过你别太赶，安全第一呀~ (附表情包)</p>
            """
        )
        layout.addWidget(self.chat_history_display, stretch=3)

        # 上下文快速粘贴与构建
        context_box_label = QLabel("粘贴最新聊天文本/补充上下文:")
        context_box_label.setObjectName("contextLabel")
        layout.addWidget(context_box_label)

        self.context_input = QTextEdit()
        self.context_input.setObjectName("contextInput")
        self.context_input.setPlaceholderText(
            "粘贴对方最新发送的消息，或补充当下聊天场景（如：对方刚刚分享了一张宠物照片）..."
        )
        self.context_input.setMaximumHeight(90)
        layout.addWidget(self.context_input, stretch=1)

        # 工具按钮行
        tool_layout = QHBoxLayout()
        btn_paste = QPushButton("📋 快速粘贴剪贴板")
        btn_clear = QPushButton("清空")
        tool_layout.addWidget(btn_paste)
        tool_layout.addWidget(btn_clear)
        tool_layout.addStretch()

        for btn in [btn_paste, btn_clear]:
            btn.setProperty("buttonRole", "secondary")

        layout.addLayout(tool_layout)
        return panel

    # 创建右侧 AI 分析与候选回复生成面板
    def _create_ai_copilot_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("aiPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 12, 12, 12)

        # 核心触发按钮
        btn_generate = QPushButton("✨ 生成候选回复 (DeepSeek)")
        btn_generate.setObjectName("generateButton")
        btn_generate.setFixedHeight(40)
        layout.addWidget(btn_generate)

        # AI 结构化分析卡片
        analysis_card = QFrame()
        analysis_card.setObjectName("analysisCard")
        analysis_layout = QVBoxLayout(analysis_card)
        analysis_layout.setSpacing(4)

        analysis_title = QLabel("🧠 AI 意图与情绪结构化分析 (Analyze Step):")
        analysis_title.setObjectName("analysisTitle")

        analysis_detail = QLabel(
            "• 对方情绪: 期待、体贴、带有轻微撒娇互动\n"
            "• 互动意图: 表达关心并测试你的情绪反馈\n"
            "• 回复策略: 轻松接梗、拉近关系，避免机械说教或客套"
        )
        analysis_detail.setObjectName("analysisDetail")

        analysis_layout.addWidget(analysis_title)
        analysis_layout.addWidget(analysis_detail)
        layout.addWidget(analysis_card)

        # 候选回复列表区域 (Scroll Area)
        scroll = QScrollArea()
        scroll.setObjectName("candidatesScroll")
        scroll.setWidgetResizable(True)

        candidates_container = QWidget()
        candidates_container.setObjectName("candidatesContainer")
        candidates_layout = QVBoxLayout(candidates_container)
        candidates_layout.setSpacing(10)
        candidates_layout.setContentsMargins(0, 0, 0, 0)

        # 3 个不同风格候选回复
        c1 = CandidateCard(
            title="幽默拉扯 / 轻松调侃",
            content="那必须的~ 要是我迟到了，今晚的奶茶我包了！你路上也慢点。",
            score=96,
            style_tag="自然风",
        )
        c2 = CandidateCard(
            title="温暖体贴 / 情绪价值",
            content="好哒听你的，不着急。一会儿到了我提前把菜单发你，你先挑喜欢的~",
            score=94,
            style_tag="贴心风",
        )
        c3 = CandidateCard(
            title="简洁直接 / 顺畅推进",
            content="嗯嗯放心吧！一会儿见，到了微信你。",
            score=98,
            style_tag="高真风",
        )

        candidates_layout.addWidget(c1)
        candidates_layout.addWidget(c2)
        candidates_layout.addWidget(c3)
        candidates_layout.addStretch()

        scroll.setWidget(candidates_container)
        layout.addWidget(scroll)

        return panel

    # 弹出脱敏预览对话框
    def _show_privacy_preview(self) -> None:
        dialog = QDialog(self)
        dialog.setObjectName("privacyDialog")
        dialog.setWindowTitle("数据脱敏与上下文预览 (Context Preview)")
        dialog.resize(500, 350)

        dlg_layout = QVBoxLayout(dialog)

        info = QLabel("发送给 DeepSeek 前的最终上下文（已自动脱敏敏感字段）:")
        info.setObjectName("privacyInfo")
        dlg_layout.addWidget(info)

        preview_text = QTextEdit()
        preview_text.setObjectName("privacyPreview")
        preview_text.setReadOnly(True)
        preview_text.setPlainText(
            "{\n"
            '  "contact_alias": "Contact_001",\n'
            '  "relationship_stage": "Stage 4 - Ambiguous",\n'
            '  "recent_context": [\n'
            '    {"role": "user", "text": "今晚那家餐厅感觉环境不错..."},\n'
            '    {"role": "owner", "text": "听说要提前取号..."}\n'
            "  ],\n"
            '  "user_style_sample": ["好哒听你的", "一会儿见"]\n'
            "}"
        )
        dlg_layout.addWidget(preview_text)

        btn_close = QPushButton("确认无误")
        btn_close.setObjectName("privacyClose")
        btn_close.clicked.connect(dialog.accept)
        dlg_layout.addWidget(btn_close)

        dialog.exec()


# 启动桌面应用并保持主窗口生命周期。
def main() -> int:
    app = QApplication(sys.argv)
    window = ChatWithGirlMainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
