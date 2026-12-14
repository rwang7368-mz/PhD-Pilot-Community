# Third-party notices

The [MIT license](LICENSE) for original project code does not change any third-party license.

## Assets included

- `app/10-rocket.ico` — rocket artwork adapted from [Microsoft Fluent Emoji](https://github.com/microsoft/fluentui-emoji). See the [Microsoft MIT license](licenses/Rocket-LICENSE.txt).
- `app/art.py` — icon paths include [Lucide](https://lucide.dev/license) and Feather-derived artwork. See [ISC and MIT notices](licenses/Lucide-LICENSE.txt).
- The technical cards contain original practice explanations and links for further reading. Linked articles are not bundled. No font files are included. The interface uses fonts available to the operating system.

## Portable Windows bundle 1.2.2

The Windows portable build includes the unmodified embedded CPython 3.13.17 runtime, 34 pinned wheel payloads including dynamically loaded Qt libraries, and the two models below. See LICENSE.txt, packages/*dist-info, notices/ and portable/windows.lock in the extracted directory. The dynamically linked libraries may be replaced for debugging modifications. Qt sources are at https://code.qt.io/cgit/qt/qtbase.git/tag/?h=v6.12.1 and https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.12.1. Qt library source archives by module are available at https://download.qt.io/archive/qt/6.12/6.12.1/submodules/ and Qt for Python at https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/. For the installed native libraries see also https://github.com/PyAV-Org/PyAV/tree/v19.1.0, https://ffmpeg.org/releases/ and https://github.com/dofuuz/python-soxr/tree/1.2.0. The corresponding third-party licenses remain in force, including the right to reverse engineer for debugging modifications to LGPL libraries.

## Legacy online launcher (through 1.1.1)

The older Windows launcher embeds project files only. It downloads Python 3.13.17 from python.org and pip plus hash-pinned wheels from PyPI on first use. See [Python licensing](https://docs.python.org/3/license.html) and [wheel hashes](portable/windows.lock). [Qt for Python](https://doc.qt.io/qtforpython-6/licenses.html) components PySide6 Essentials and Shiboken6 are installed separately. Check [Qt licensing obligations](https://www.qt.io/licensing/open-source-lgpl-obligations) for the modules and distribution method you choose. The MIT grant does not cover Qt. Audio and model dependencies may include native libraries such as FFmpeg and libsoxr with separate licensing terms. No dependency wheels or runtime DLLs are embedded in the launcher. The README logo uses the same Microsoft rocket artwork as the app icon.

See [direct dependencies](requirements.txt) and the [tested Windows versions](constraints-windows-py312.txt). The version list is not a hash-locked supply-chain guarantee. Inspect the installed package notices before redistributing dependencies.

## Models (included in the portable build, optional for source installations)

The model installer fetches [Systran faster-whisper-base.en](https://huggingface.co/Systran/faster-whisper-base.en) and [Xenova all-MiniLM-L6-v2](https://huggingface.co/Xenova/all-MiniLM-L6-v2) separately. See the upstream model cards and applicable licenses. No GPU driver or API subscription is included.
