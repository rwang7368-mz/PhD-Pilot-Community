<p align="center"><img src="docs/rocket.png" width="88" alt="PhD Pilot 启航火箭"></p>

# PhD Pilot Community

**英文面试实时翻译 · 双语字幕 · 个性化参考回答**

| 设备 | 下载应用 | 文件大小 | 校验与说明 |
| --- | --- | ---: | --- |
| Windows 10 / 11 x64 | [**下载 Windows 1.3.1 · EXE**](https://github.com/rwang7368-mz/PhD-Pilot-Community/releases/download/v1.3.1/PhD-Pilot-Community-1.3.1-Portable.exe) | 365 MB | [SHA-256](https://github.com/rwang7368-mz/PhD-Pilot-Community/releases/download/v1.3.1/PhD-Pilot-Community-1.3.1-Portable.exe.sha256) · [发布页](https://github.com/rwang7368-mz/PhD-Pilot-Community/releases/tag/v1.3.1) |
| Mac · Apple Silicon 或 Intel | [**下载 macOS 1.3.0 · Universal 2 ZIP**](https://github.com/rwang7368-mz/PhD-Pilot-Community/releases/download/v1.3.0/PhD-Pilot-Community-1.3.0-macOS-universal2.zip) | 364 MB | [SHA-256](https://github.com/rwang7368-mz/PhD-Pilot-Community/releases/download/v1.3.0/PhD-Pilot-Community-1.3.0-macOS-universal2.zip.sha256) · [发布页](https://github.com/rwang7368-mz/PhD-Pilot-Community/releases/tag/v1.3.0) |

**Mac 用户请下载 1.3.0。** 两种芯片使用同一个安装包。GitHub 的 Latest 指向 Windows 1.3.1，Mac 应用即使提示发现此版本也无需升级。

两款应用都内置英文语音识别和 MiniLM 语义检索模型，无需安装 Python。英文转写、题库和语义检索可在本机使用。中文翻译、资料提取和 AI 参考回答需要联网并配置自己的 DeepSeek API 密钥。

[Windows 快速开始](#快速开始) · [Mac 安装与音频](#macos) · [使用引导](#使用引导) · [自定义专业](#自定义专业) · [让 AI 下载整个项目](#让-ai-下载整个项目) · [隐私说明](PRIVACY.md) · [MIT](LICENSE)

![实时面试主界面，展示中英字幕、会话记录及分段参考回答](docs/interview.png)

PhD Pilot provides real-time English transcription and optional Chinese translation for interviews on Windows and experimental macOS builds. Speech recognition runs locally. Translation and AI answer drafts require your own DeepSeek API key.

<details>
<summary>查看 9 秒动态演示与字幕浮窗</summary>

下图使用内置示例逐题切换，展示问题、译文、回答和历史记录。播放节奏不代表实际识别或 API 响应速度。

![三个内置问题依次切换](docs/demo.gif)

按 **Alt+B** 切换「字幕 + 回答」浮窗。拖动透明度滑块可调整背景，保留上文便于回看。

![字幕与回答合并浮窗](docs/overlay.png)

</details>

| 想做什么 | 需要准备什么 |
| --- | --- |
| 整理问答、合并相似题、检索关键词、练习示例 | 打开应用即可使用 |
| 转写耳机里的英文、按语义查找相似问题 | 使用内置模型，Mac 需配置会议音频回环 |
| 查看中文翻译、提取材料信息、生成参考回答 | 自备 DeepSeek API 密钥，按需开启相应功能 |

两个平台的应用均不含个人资料或 API 密钥。首次启动为本地模式。请只在获得参与方许可、且符合面试或会议规则时使用录音、转写和 AI 辅助功能。

## 更新与数据保留

打开侧栏「检查更新」，可立即检查，也可以勾选启动时每天检查一次（默认关闭）。仅查询本仓库 GitHub 最新正式版。新版本会显示在侧栏。选择「下载新版」并指定新文件名，程序按 GitHub 返回的大小及 SHA256 校验后才保存，不会自动运行或覆盖现有文件。缺少对应架构的安装包或校验值时，可打开发布页查看。校验不能替代发布者签名。若 Windows 智能应用控制拦截未签名文件，请保留安全设置，查看源码运行说明。

退出旧版后用同一系统账户运行新社区版，原题库、个人资料、导师设置、专业库和设备偏好会继续使用。升级前建议关闭程序并备份整个数据目录。如果修改过内置 CFD 库，请先在旧版导出 JSON，升级 Windows 版后再导入。仅本次使用的密钥与共享授权不会跨会话保存。个人版、其他账户及不同电脑之间不自动同步。首次使用新功能需先运行含更新入口的版本。

## 自定义专业

Windows 1.3.1 仅预置「通用研究方法」。Mac 1.3.0 另保留「计算流体力学（CFD）」示例。两个版本都可以建立自己的专业库。

在「专业技术库」选择「新建专业」，例如材料科学。点击「添加技术卡」，方向可输入新名称或选择已有项。填写问题或标题与回答或知识内容，按需补充中英文术语、备注和文献链接。保存后立即用于当前专业检索。编辑内置专业会保存本机副本。切换专业不会清空其他卡片，导出 JSON 可备份当前库。按 F1 查看第 5 页操作示例。

## macOS

1. 下载 [Universal 2 压缩包](https://github.com/rwang7368-mz/PhD-Pilot-Community/releases/download/v1.3.0/PhD-Pilot-Community-1.3.0-macOS-universal2.zip)，解压后将 `PhD Pilot.app` 拖入「应用程序」。本包未经 Apple Developer ID 签名和公证。如系统阻止启动，请保留安全设置。
2. 首次启动可先用文字输入或内置示例练习。需要采集声音时，请允许应用访问麦克风。
3. 英文识别使用 CPU。转写会议声音需另装 [BlackHole 2ch](https://github.com/ExistentialAudio/BlackHole)。在「音频 MIDI 设置」创建多输出设备，勾选耳机和 BlackHole 2ch，将其设为系统和会议输出。请勿把会议麦克风设成 BlackHole。在应用中选择 BlackHole 2ch 并检测回环，个人麦克风可关闭。测试音和麦克风回放走系统默认输出。请先确认输出为耳机。未安装虚拟设备时可用文字功能。

资料保存在 `~/Library/Application Support/PhDPilotCommunity`，持久密钥使用系统钥匙串。

<details>
<summary>开发者选读 · 从源码运行或构建 Mac 应用</summary>

请使用 [Mac 1.3.0 源码](https://github.com/rwang7368-mz/PhD-Pilot-Community/tree/v1.3.0)、原生架构的 Python 3.12、Homebrew 及命令行开发工具。源码不含模型，首次运行校验脚本时需要联网下载。进入该版本源码根目录后执行

```bash
brew install portaudio
python3.12 -m venv .venv
source .venv/bin/activate
export CFLAGS="-I$(brew --prefix portaudio)/include"
export LDFLAGS="-L$(brew --prefix portaudio)/lib"
python -m pip install -r requirements.txt
python portable/mac_models.py
python app/desktop.py
```

构建当前芯片的应用需在上述环境安装 `python -m pip install 'pyinstaller>=6.12,<7' pillow` 后执行 `bash portable/build-mac.sh`。发布的 Universal 2 包已在两种架构的构建机上完成自检，实际音频效果取决于本机权限、设备和回环配置。

</details>

## 让 AI 下载整个项目

将下面的提示词复制给能联网并操作本机文件的 AI 助手。只想使用软件时，点页首对应平台的下载链接即可。

```text
请帮我下载 PhD Pilot Community 的完整 Git 仓库和适合本机的应用。

1. 在下载目录新建 PhD-Pilot 文件夹，重名时加序号，保留已有文件。
2. 从 https://github.com/rwang7368-mz/PhD-Pilot-Community.git 执行完整的 git clone --recurse-submodules，保存到 source 子目录。保留历史和标签。若没有 Git，先征求我的同意再安装。
3. 根据系统选择发布附件。Windows x64 使用 v1.3.1 的 PhD-Pilot-Community-1.3.1-Portable.exe。Apple Silicon 和 Intel Mac 都使用 v1.3.0 的 PhD-Pilot-Community-1.3.0-macOS-universal2.zip。其他平台先告知我。
4. 从 https://github.com/rwang7368-mz/PhD-Pilot-Community/releases 对应标签的发布页下载该文件和同名 .sha256 文件到 release 子目录。核对 SHA-256，确认源码仓库有对应标签。缺少附件或校验失败请停止并告知我。
5. 用中文报告源码和应用的完整路径、版本号、校验结果与启动方法。只下载并核验，不自动执行程序，不读取个人资料，不配置密钥。
```

## 使用引导

启动时会打开六页使用引导。可以按「下一步」顺序阅读，也可以点击顶部标签，直接查看音频设置、翻译与 AI、准备资料、专业技术库或浮窗操作。

![使用引导首页，底部提供下次启动时显示、跳过本次和翻页按钮](docs/guide.png)

| 想做什么 | 操作 |
| --- | --- |
| 这次直接进入主界面 | 点击「跳过本次」或按 Esc。默认下次启动仍会显示。 |
| 以后不再自动弹出 | 取消勾选「下次启动时显示」。设置立即保存，随时可重新勾选。 |
| 面试中查看帮助 | 点击左侧栏「使用引导」，或在主窗口按 F1。打开、翻页和关闭引导不会停止采集或清空会话。 |

引导只展示说明，不会自动录音、下载模型或向 DeepSeek 发送资料。刚开始使用时，建议先用内置示例熟悉界面，再预热语音模型。

## 快速开始

1. 在 Windows 10/11 x64 上打开 `PhD-Pilot-Community-1.3.1-Portable.exe`（约 365 MB，未签名）。无需安装 Python、下载模型或单独解压。首次启动会校验并展开内置文件，建议系统盘至少预留 1 GB，再次启动复用运行环境。
2. 打开「音频与检测」，选择会议使用的耳机，测试回环，点击「预热并检测语音模型」。没有独立显卡可使用 CPU。
3. 预热完成后，获得许可再点击「开始采集」。英文转写和语义检索可离线运行。中文翻译、资料提取和 AI 回答使用 DeepSeek，需要网络和自己的 API 密钥。

运行文件保存在 `%LOCALAPPDATA%\PhDPilotCommunity\portable\1.3.1-*`。关闭软件后若仅删除此版本运行目录，下次启动会从 EXE 重新解压。请保留上级目录中的题库和配置。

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

自建专业时可以从[示例格式](examples/README.md)开始制作 JSON 卡片。请把个人贡献留在资料库，避免随专业卡片一起导出。

## 音频与字幕排障

系统回环会转写所选输出设备上的声音，包括其他应用的通知声。只需听取对方时，可关闭「本人麦克风」。

| 现象 | 先检查 |
| --- | --- |
| 耳机有声音，回环电平不动 | 播放一段英文材料，确认播放应用和回环使用同一输出设备。切换耳机后刷新设备列表。 |
| 有电平，没有英文转写 | 在「音频与检测」预热语音模型。显卡初始化失败时切换到 CPU。 |
| 有英文，没有中文 | 本地转写只负责英文。检查云端翻译模式和 API 连接。 |

练习时可在独立浮窗中同时查看字幕和参考回答，按背景亮度调节透明度。开始屏幕共享前请检查共享范围。

## 可选云端功能

进入「DeepSeek 设置」填写密钥并检测连接，再回到「实时面试」，在右上角选择「云端翻译」或「云端翻译 + 题库 + AI」。

建议先选「仅本次使用」。检测连接会查询模型列表，具体可用模型以账户返回为准。启用云端模式需要确认，并可能产生费用。个人资料共享、问答共享、自动回答、片段预译和专业库共享默认关闭。详情见 [隐私说明](PRIVACY.md)。

「查看依据」可检查生成回答时附带的参考内容。模型可能生成不准确的陈述，请自行核对数字、术语、个人贡献和引用。

### 数据保存在何处

Windows 默认数据目录为 `%LOCALAPPDATA%\PhDPilotCommunity`。本地数据库和设置没有应用层加密，删除 EXE 不会清除它们。请勿将该目录提交到 Git。选择保存密钥时，程序使用 Windows 凭据管理器。

云端翻译会发送英文文本。资料提取需另行确认，会发送所选材料的正文。上传前请移除不需处理的个人信息和未公开数据。详见[联网行为与清理方法](PRIVACY.md)。

## 开发与测试

<details>
<summary>从当前源码运行、测试或自行构建（仅供开发者）</summary>

推荐 Windows x64、Python 3.12 和 PowerShell。解压后进入包含本文件的项目根目录。以下命令不需要激活虚拟环境。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt -c constraints-windows-py312.txt
.\.venv\Scripts\python.exe app\desktop.py
```

下次启动只需在同一目录运行最后一行。若系统找不到 `py`，请检查 Python 3.12 是否已安装，并用对应的 Python 可执行文件创建虚拟环境。

从源码运行时，如需语音识别和语义检索，可在项目根目录执行以下命令准备模型，然后重新启动应用。使用免安装完整版可跳过此步骤。

```powershell
.\.venv\Scripts\python.exe app\get_model.py
```

要构建免安装完整版，需要另行准备 portable/bundle.py 指定的 Windows 嵌入版 Python、哈希匹配的依赖轮子、模型和许可文件。源码不包含这些构建输入。请在 Windows x64 上克隆仓库，使用带有 .NET Framework 4.8 编译器的 PowerShell 运行 `./portable/build.ps1 -Inputs <输入目录>`。脚本通过 Git 打包 HEAD 中的应用文件，输出到 `dist/`。运行 `./dist/PhD-Pilot-Community-Portable.exe --check` 可执行本地自检。

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

- `app/desktop.py` 为启动入口，`app/pilot.py` 管理会话和 UI。
- `app/core.py`、`app/personal.py` 和 `app/retrieval.py` 负责云端请求与资料检索。
- `app/subjects.py` 和 `app/technical.py` 管理专业技术库。自定义格式见 [示例说明](examples/README.md)。
- `tests/` 使用临时目录、模拟设备和模拟 API。不会读取真实凭据，也不需要付费账户。

</details>

## 许可与贡献

原创部分按 [MIT](LICENSE) 发布。图标、依赖库与模型分别保留各自许可，参见 [第三方说明](THIRD_PARTY_NOTICES.md)。提交问题或补丁前，请阅读 [贡献及发布检查](CONTRIBUTING.md)。
