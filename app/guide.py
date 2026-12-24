"""Non-modal getting started guide. Reading it never starts a session."""
import sys
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QFrame, QPushButton, QCheckBox, QScrollArea)

SHOW_KEY = 'guide/show_at_startup'


def topics(audio_tip):
    mac=sys.platform=='darwin'
    if mac:
        audio_tip=audio_tip.split('显卡异常')[0]+'使用 CPU 转写，首次采集请允许麦克风权限。'
    return [
        ('初次使用', 'Play', '先用一道示例题熟悉界面', '无需麦克风、语音模型或 API 密钥。', [
            ('查看示例', '在「实时面试」右下角点击「示例练习」，用左右按钮切换问题。'),
            ('试着回答', '先读双语字幕，自己说一遍，再对照参考回答中的高亮词。'),
            ('换个问题', '在字幕下方输入英文问题，按 Enter 检索。示例练习不会启动音频采集。')]),
        ('音频设置', 'Headphones', '戴着耳机也能转写对方的英语', '打开侧栏「音频与检测」，先完成以下三步。', [
            ('选择设备', '安装 BlackHole 2ch，在音频 MIDI 设置中将它和耳机组合成多输出设备，设为系统与会议输出。应用中选择 BlackHole 2ch。' if mac else '选择会议软件正在使用的耳机。播放英文音频，点击「检测回环」观察电平。'),
            ('准备模型', audio_tip),
            ('检查状态', 'CPU 就绪表示模型已加载。回到「实时面试」点击「开始采集」，获得许可后确认。输出回环也会收到通知声。')]),
        ('翻译与 AI', 'Sparkles', '按需开启中文翻译和参考回答', '本地模式可转写英文。云端模式会发送文字，可能产生 API 费用。', [
            ('连接服务', '在「DeepSeek 设置」输入自己的 API 密钥，选择「仅本次使用」，再点击「检测连接」。'),
            ('选择模式', '在「实时面试」右上角选「云端翻译」。需要参考回答时选「云端翻译 + 题库 + AI」。'),
            ('控制分享', '检查资料、问答和技术示例的共享选项。开启片段预译会发送未定稿文字。切回本地可停止后续云端翻译。')]),
        ('准备资料', 'LibraryBig', '让回答贴合你的真实经历', '把个人事实、练习问答和专业知识分别管理。', [
            ('面试题库', '导入或粘贴已有问答。双击一道题进行本地练习，相近的问法可以合并。'),
            ('个人资料', '从题库进入个人资料库，核对材料并移除敏感内容。AI 提取会发送所选正文，保存前逐条核实。'),
            ('专业技术库', '选择适合自己的学科或导入技术卡。生成回答后查看依据，核对数字和个人贡献。')]),
        ('专业技术库', 'BookOpen', '创建你的专业与技术卡', '打开侧栏「专业技术库」。专业之间独立检索，编辑仅保存在本机。', [
            ('新建专业', '点击「新建专业」，输入学科名称。例如材料科学。也可以在当前专业直接添加内容。'),
            ('添加技术卡', '点击「添加技术卡」，输入方向、问题或标题、回答或知识内容。术语、提示与文献选填，保存后即可检索。'),
            ('使用与备份', '选定专业后可搜索、编辑、删除卡片或导出 JSON。开启共享后，云端回答可发送最多 2 条相关示例。')]),
        ('浮窗操作', 'Duplex', '把字幕和回答放在同一窗口', '使用快捷键时，请先让主窗口获得焦点。', [
            ('Alt + B', '打开或收起「字幕 + 回答」。拖动顶部移动浮窗，调整透明度和字号。'),
            ('Alt + L', '锁定当前回答，避免新问题打断阅读。读完后再次按下即可解锁。'),
            ('F1', '随时重新打开使用引导。结束后记得停止采集，共享屏幕前检查浮窗是否可见。')])
    ]


class Guide(QDialog):
    def __init__(self, owner, icon, audio_tip):
        super().__init__(owner)
        self.setWindowTitle('使用引导 · PhD Pilot')
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setModal(False)
        self.steps = topics(audio_tip)
        self.index = 0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(14)
        header = QHBoxLayout()
        header.addWidget(self.text('PhD Pilot   /   使用引导', 'heading'))
        header.addStretch()
        self.counter = self.text('', 'accent')
        header.addWidget(self.counter)
        layout.addLayout(header)
        tabs = QHBoxLayout()
        tabs.setSpacing(5)
        self.tabs = []
        for i, (name, glyph, *_) in enumerate(self.steps):
            tab = self.action(' '+name, lambda checked=False, pos=i: self.select(pos), 'flat')
            tab.setCheckable(True)
            tab.setIcon(icon(glyph))
            tab.setIconSize(QSize(16,16))
            tabs.addWidget(tab, 1)
            self.tabs.append(tab)
        layout.addLayout(tabs)
        self.scroll = QScrollArea()
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setWidgetResizable(True)
        panel = QFrame()
        panel.setObjectName('question')
        body = QVBoxLayout(panel)
        body.setContentsMargins(20, 20, 20, 20)
        body.setSpacing(14)
        self.title = self.text('', 'title')
        self.tip = self.text('', 'muted')
        body.addWidget(self.title)
        body.addWidget(self.tip)
        self.rows = []
        for i in range(3):
            row = QHBoxLayout()
            row.setSpacing(12)
            tag = self.text('', 'accent')
            tag.setFixedWidth(106)
            desc = self.text('', '')
            row.addWidget(tag, 0, Qt.AlignTop)
            row.addWidget(desc, 1)
            body.addLayout(row)
            self.rows.append((tag, desc))
        body.addStretch()
        self.scroll.setWidget(panel)
        layout.addWidget(self.scroll, 1)
        footer = QHBoxLayout()
        self.on_start = QCheckBox('下次启动时显示')
        self.on_start.setChecked(owner.ai_settings.value(SHOW_KEY, True, type=bool))
        self.on_start.toggled.connect(self.save_choice)
        footer.addWidget(self.on_start)
        self.check_updates = QCheckBox('启动时检查 GitHub 更新')
        self.check_updates.setToolTip('每天最多一次，仅查询 GitHub 正式版，不上传面试内容。')
        self.check_updates.setChecked(owner.updates.auto.isChecked())
        self.check_updates.toggled.connect(owner.updates.auto.setChecked)
        owner.updates.auto.toggled.connect(self.check_updates.setChecked)
        footer.addWidget(self.check_updates)
        footer.addStretch()
        self.skip = self.action('跳过本次', self.reject, 'flat')
        self.back = self.action('上一步', lambda: self.select(self.index-1))
        self.next_btn = self.action('下一步', self.advance, 'cta')
        self.next_btn.setDefault(True)
        for w in (self.skip, self.back, self.next_btn):
            footer.addWidget(w)
        layout.addLayout(footer)
        self.select(0)
        area = owner.screen().availableGeometry()
        self.resize(min(780, area.width()-28), min(464, area.height()-60))

    @staticmethod
    def action(title, fn, kind=''):
        b = QPushButton(title)
        b.setObjectName(kind)
        b.setAutoDefault(False)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(fn)
        return b

    @staticmethod
    def text(value, kind):
        label = QLabel(value)
        label.setObjectName(kind)
        label.setWordWrap(True)
        return label

    def save_choice(self, enabled):
        settings = self.parent().ai_settings
        settings.setValue(SHOW_KEY, enabled)
        settings.sync()

    def select(self, pos):
        self.index = pos
        _, _, title, tip, rows = self.steps[pos]
        self.counter.setText(f'{pos+1:02d}  /  {len(self.steps):02d}')
        self.title.setText(title)
        self.tip.setText(tip)
        for i, tab in enumerate(self.tabs):
            tab.setChecked(i == pos)
        for i, ((tag, desc), (name, detail)) in enumerate(zip(self.rows, rows)):
            tag.setText(f'{i+1:02d}   {name}')
            desc.setText(detail)
        self.back.setEnabled(pos > 0)
        self.next_btn.setText('完成' if pos == len(self.steps)-1 else '下一步')
        self.scroll.verticalScrollBar().setValue(0)

    def advance(self):
        if self.index == len(self.steps)-1:
            self.accept()
        else:
            self.select(self.index+1)
