# PhD Pilot Community

**在 Windows 上练习英文科研面试。** 把个人经历、常见问答和专业知识分开管理，在模拟面试中查看双语字幕、练习口头回答，再核对回答依据。

Windows x64 · Python 3.12 · 中文界面 · [MIT](LICENSE)

[快速开始](#快速开始) · [第一次练习](#第一次练习) · [音频设置](#语音识别和语义检索) · [隐私说明](PRIVACY.md) · [扩展专业库](examples/README.md)

PhD Pilot is a Windows app for practicing academic interviews in English. Start with local Q&A and subject cards, add offline English transcription, or opt in to DeepSeek for translation and answer drafts. The interface is in Chinese.

| 想做什么 | 需要准备什么 |
| --- | --- |
| 整理问答、合并相似题、检索关键词、练习示例 | 安装依赖即可 |
| 转写耳机里的英文、按语义查找相似问题 | 下载本地模型 |
| 查看中文翻译、提取材料信息、生成参考回答 | 自备 DeepSeek API 密钥，按需开启相应功能 |

本仓库发布源代码，不提供预装模型、个人资料、API 密钥或 Windows 安装程序。首次启动为本地模式。请只在获得参与方许可、且符合面试或会议规则时使用录音、转写和 AI 辅助功能。

## 快速开始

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

运行以下命令从 Hugging Face 获取英文语音识别模型和 MiniLM 检索模型。下载脚本按上游模型元数据核对文件大小与摘要。以后运行软件会使用本地文件。

```powershell
.\.venv\Scripts\python.exe app\get_model.py
```

重启后，进入「音频与检测」，选择与会议软件相同的输出设备，先测试回环。本人麦克风可关闭。若显卡环境不兼容请选择 CPU 模式。单击开始采集后需确认授权。系统回环可能包含通知声和其他应用的声音。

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
