<p align="center"><img src="docs/rocket.png" width="88" alt="PhD Pilot 启航火箭"></p>

# PhD Pilot Community

**在 Windows 上进行英文面试实时翻译程序。**

戴上耳机也能转写对方的英语。开启 DeepSeek 翻译后，可在同一浮窗里查看中英字幕和参考回答。语音识别在本机完成，中文翻译需要联网和自己的 API 密钥。

[**下载 Windows x64 免安装启动器**](https://github.com/rwang7368-mz/PhD-Pilot-Community/releases/download/v1.1.1/PhD-Pilot-Community.exe) · [英文语音模型 ZIP](https://github.com/rwang7368-mz/PhD-Pilot-Community/releases/download/v1.1.1/PhD-Pilot-English-base.en.zip) · [版本与校验值](https://github.com/rwang7368-mz/PhD-Pilot-Community/releases/tag/v1.1.1) · [使用引导](#使用引导) · [快速开始](#快速开始) · [隐私说明](PRIVACY.md) · [MIT](LICENSE)

![实时面试主界面，展示中英字幕、会话记录及分段参考回答](docs/interview.png)

PhD Pilot provides real-time English transcription and optional Chinese translation for interviews on Windows. Speech recognition runs locally. Translation and AI answer drafts require your own DeepSeek API key.

<details>
<summary>查看 9 秒动态演示与字幕浮窗</summary>

下图使用内置示例逐题切换，展示问题、译文、回答和历史记录。播放节奏不代表实际识别或 API 响应速度。

![三个内置问题依次切换](docs/demo.gif)

按 **Alt+B** 切换「字幕 + 回答」浮窗。拖动透明度滑块可调整背景，保留上文便于回看。

![字幕与回答合并浮窗](docs/overlay.png)

</details>

| 想做什么 | 需要准备什么 |
| --- | --- |
| 整理问答、合并相似题、检索关键词、练习示例 | 安装依赖即可 |
| 转写耳机里的英文、按语义查找相似问题 | 下载本地模型 |
| 查看中文翻译、提取材料信息、生成参考回答 | 自备 DeepSeek API 密钥，按需开启相应功能 |

启动器不含预装模型、个人资料或 API 密钥。首次启动为本地模式。请只在获得参与方许可、且符合面试或会议规则时使用录音、转写和 AI 辅助功能。

## 使用引导

启动时会打开五页使用引导。可以按「下一步」顺序阅读，也可以点击顶部标签，直接查看音频设置、翻译与 AI、准备资料或浮窗操作。

![使用引导首页，底部提供下次启动时显示、跳过本次和翻页按钮](docs/guide.png)

| 想做什么 | 操作 |
| --- | --- |
| 这次直接进入主界面 | 点击「跳过本次」或按 Esc。默认下次启动仍会显示。 |
| 以后不再自动弹出 | 取消勾选「下次启动时显示」。设置立即保存，随时可重新勾选。 |
| 面试中查看帮助 | 点击左侧栏「使用引导」，或在主窗口按 F1。打开、翻页和关闭引导不会停止采集或清空会话。 |

引导只展示说明，不会自动录音、下载模型或向 DeepSeek 发送资料。刚开始使用时，建议先用内置示例熟悉界面，再准备语音模型。

## 快速开始

### 方式一 · 免安装启动器

1. 从上方发行页下载 EXE。在 Windows x64 上双击运行，无需自行安装 Python。启动器未签名，运行前请核对发行页 SHA-256。首次运行会从 Python 官网和 PyPI 下载并校验约 200 MB 的运行环境。请保留控制台窗口，完成后会打开主界面。
2. 点击「开始采集」。若显示「缺少语音模型」，确认从 Hugging Face 下载约 148 MB 英文模型。完成后自动预热，无需重启。也可以在「音频与检测」中下载或校验。
3. 「CPU · 就绪」表示语音模型已加载，「待采集」表示设备还没开始录音。选择与会议软件相同的耳机并测试回环。再次点击「开始采集」并确认授权，看到「采集中」和计时后再播放英文语音。
4. 需要中文时，在「DeepSeek 设置」中检测自己的密钥，切换到云端翻译模式。只想体验界面时可直接点击「示例练习」。

运行环境保存在 `%LOCALAPPDATA%\PhDPilotCommunity\portable`。退出后可单独移除此目录以清理运行环境。个人资料和模型分开存放，详见[隐私说明](PRIVACY.md)。

### 方式二 · 从源码运行

推荐 Windows x64、Python 3.12 和 PowerShell。解压后进入包含本文件的项目根目录。以下命令不需要激活虚拟环境。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt -c constraints-windows-py312.txt
.\.venv\Scripts\python.exe app\desktop.py
```

下次启动只需在同一目录运行最后一行。若系统找不到 `py`，请检查 Python 3.12 是否已安装，并用对应的 Python 可执行文件创建虚拟环境。

## 第一次练习

无需麦克风或 API 密钥，先用一道统计学问题试试。

1. 进入「专业技术库」，选择「导入专业库」，打开 [examples/statistics.json](examples/statistics.json)。
2. 找到 **Data leakage（数据泄漏）**，先用英语回答 *How would you prevent data leakage during cross-validation?*
3. 对照示例检查两个要点。预处理参数应在每一折的训练集上拟合，最终测试集应保留到模型选择结束。
4. 在「面试题库」中新增这道问题，用你实际做过的实验改写答案。双击题目进行本地练习。

### 三个库分别放什么

| 位置 | 适合保存 | 例子 |
| --- | --- | --- |
| 面试题库 | 常见问法和练过的回答 | 为什么选择这个研究方向？ |
| 个人资料库 | 已核实的个人事实 | 项目职责、实验条件和实际结果 |
| 专业技术库 | 可复用的方法、术语和解释 | 交叉验证、网格收敛性、混杂因素 |

内置通用研究方法和计算流体力学。其他专业可以从[示例格式](examples/README.md)开始制作 JSON 卡片。请把个人贡献留在资料库，避免随专业卡片一起导出。

## 语音识别和语义检索

启动器可在界面内下载语音模型。如还需要 MiniLM 语义检索，请在 EXE 所在目录运行 `.\PhD-Pilot-Community.exe --models` 并重启。从源码运行时，使用以下命令从 Hugging Face 获取英文语音识别模型和 MiniLM 检索模型。下载脚本按上游模型元数据核对文件大小与摘要。以后运行软件会使用本地文件。

```powershell
.\.venv\Scripts\python.exe app\get_model.py
```

重启后，进入「音频与检测」，选择与会议软件相同的输出设备，先测试回环。本人麦克风可关闭。若显卡环境不兼容请选择 CPU 模式。单击开始采集后需确认授权。系统回环可能包含通知声和其他应用的声音。

### 模型下载较慢时

遇到 `URLError` 或进度长时间停在 0 MB 时，可以先取消下载，再[从 GitHub 下载英文模型 ZIP](https://github.com/rwang7368-mz/PhD-Pilot-Community/releases/download/v1.1.1/PhD-Pilot-English-base.en.zip)。在 1.1.1 的「音频与检测」中点击「导入离线模型」，直接选择 ZIP，无需解压。校验成功后自动预热，看到「待采集」后再点击「开始采集」。旧版没有此按钮，请先更新启动器。

从 1.1.1 开始，「音频与检测」会显示当前文件、已接收数据量和等待时间。取消后可重试，服务器支持时会从断点继续。下载完成后程序会核对 SHA-256。

如果另一台电脑已经装好英文模型，可将其模型目录中的 `base.en` 文件夹压缩为 ZIP。压缩包内第一层应为 `base.en/`，其中包含 `config.json`、`tokenizer.json`、`vocabulary.txt` 和 `model.bin`。在「音频与检测」点击「导入离线模型」选择 ZIP，无需解压。仅模型导入支持离线操作，启动器首次准备运行环境仍需联网。

### 听不到声音或没有字幕

| 现象 | 先检查 |
| --- | --- |
| 耳机有声音，回环电平不动 | 播放一段英文材料，确认播放应用和回环使用同一输出设备。切换耳机后刷新设备列表。 |
| 有电平，没有英文转写 | 确认模型下载完成，重启后预热语音模型。显卡初始化失败时切换到 CPU。 |
| 有英文，没有中文 | 本地转写只负责英文。检查云端翻译模式和 API 连接。 |

练习时可在独立浮窗中同时查看字幕和参考回答，按背景亮度调节透明度。开始屏幕共享前请检查共享范围。

## 可选云端功能

在 DeepSeek 设置中填写自己的 API 密钥。建议先选「仅本次使用」。检测连接会查询模型列表，具体可用模型以账户返回为准。启用云端模式需要确认，并可能产生费用。个人资料共享、问答共享、自动回答、片段预译和专业库共享默认关闭。详情见 [隐私说明](PRIVACY.md)。

「查看依据」可检查生成回答时附带的参考内容。模型可能生成不准确的陈述，请自行核对数字、术语、个人贡献和引用。部分 CFD 表述有本地规则修订，不能替代学术审核。

### 数据保存在何处

默认数据目录为 `%LOCALAPPDATA%\PhDPilotCommunity`。本地数据库和设置没有应用层加密，删除源码不会清除它们。请勿将该目录提交到 Git。选择保存密钥时，程序使用 Windows 凭据管理器。

云端翻译会发送英文文本。资料提取需另行确认，会发送所选材料的正文。上传前请移除不需处理的个人信息和未公开数据。详见[联网行为与清理方法](PRIVACY.md)。

## 开发与测试

要构建启动器，请在 Windows x64 上克隆仓库，使用带有 .NET Framework 4.8 编译器的 PowerShell 运行 `./portable/build.ps1`。脚本通过 Git 打包 HEAD 中的应用文件，输出到 `dist/`。运行 `./dist/PhD-Pilot-Community.exe --check` 可准备运行环境。

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

- `app/desktop.py` 为启动入口，`app/pilot.py` 管理会话和 UI。
- `app/core.py`、`app/personal.py` 和 `app/retrieval.py` 负责云端请求与资料检索。
- `app/subjects.py` 和 `app/cfd.py` 管理专业技术库。自定义格式见 [示例说明](examples/README.md)。
- `tests/` 使用临时目录、模拟设备和模拟 API。不会读取真实凭据，也不需要付费账户。

## 许可与贡献

原创部分按 [MIT](LICENSE) 发布。图标、依赖库与模型分别保留各自许可，参见 [第三方说明](THIRD_PARTY_NOTICES.md)。提交问题或补丁前，请阅读 [贡献及发布检查](CONTRIBUTING.md)。
