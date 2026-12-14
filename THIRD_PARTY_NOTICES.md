# Third-party notices

The [MIT license](LICENSE) for original project code does not change any third-party license.

## Assets included

- `app/10-rocket.ico` — rocket artwork adapted from [Microsoft Fluent Emoji](https://github.com/microsoft/fluentui-emoji). See the [Microsoft MIT license](licenses/Rocket-LICENSE.txt).
- `app/art.py` — icon paths include [Lucide](https://lucide.dev/license) and Feather-derived artwork. See [ISC and MIT notices](licenses/Lucide-LICENSE.txt).
- The technical cards contain original practice explanations and links for further reading. Linked articles are not bundled. No font files are included. The interface uses fonts available to the operating system.

## Separately installed software

The optional Windows launcher embeds project files only. It downloads Python 3.13.17 from python.org and pip plus hash-pinned wheels from PyPI on first use. See [Python licensing](https://docs.python.org/3/license.html) and [wheel hashes](portable/windows.lock). [Qt for Python](https://doc.qt.io/qtforpython-6/licenses.html) components PySide6 Essentials and Shiboken6 are installed separately. Check [Qt licensing obligations](https://www.qt.io/licensing/open-source-lgpl-obligations) for the modules and distribution method you choose. The MIT grant does not cover Qt. Audio and model dependencies may include native libraries such as FFmpeg and libsoxr with separate licensing terms. No dependency wheels or runtime DLLs are embedded in the launcher. The README logo uses the same Microsoft rocket artwork as the app icon.

See [direct dependencies](requirements.txt) and the [tested Windows versions](constraints-windows-py312.txt). The version list is not a hash-locked supply-chain guarantee. Inspect the installed package notices before redistributing dependencies.

## Optional downloads

The model installer fetches [Systran faster-whisper-base.en](https://huggingface.co/Systran/faster-whisper-base.en) and [Xenova all-MiniLM-L6-v2](https://huggingface.co/Xenova/all-MiniLM-L6-v2) separately. See the upstream model cards and applicable licenses. No weights, GPU libraries or API subscription are included.
