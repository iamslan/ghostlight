Third-party notices — Ghostlight for Windows
============================================

Ghostlight's own code is under the licence in LICENSE.txt (PolyForm Noncommercial 1.0.0).
This Windows download also carries the third-party software listed below, each kept under
its own licence. Ghostlight is not the author of these and claims no rights over them.
The full licence texts are in this "Licenses" folder.

1. FFmpeg  —  https://ffmpeg.org
   GhostlightCompanion runs a copy of ffmpeg (version 9.1, a GPLv3 build) as a separate
   program, to turn text into the Ghost's voice. ffmpeg is licensed under the GNU General
   Public License, version 3; its full text is in ffmpeg/GPLv3.txt. The matching source is
   at https://ffmpeg.org/releases/ (ffmpeg-9.1), and the Windows build's source at
   https://www.gyan.dev/ffmpeg/builds/ . Ghostlight calls ffmpeg only as an external
   command-line program; Ghostlight's own code is not derived from it.

2. WinDivert  —  https://github.com/basil00/WinDivert
   Ghostlight.exe carries WinDivert64.dll and WinDivert64.sys. They run for a few seconds
   during Wi-Fi setup, so the Ghost's one update request can be answered on this PC. WinDivert
   is dual-licensed under the LGPLv3 or the GPLv2; Ghostlight uses it under the LGPLv3. Its
   licence, with the full LGPLv3/GPLv3/GPLv2 texts, is in windivert/WinDivert-LICENSE.txt.
   Source is at the GitHub link above. Ghostlight loads WinDivert as a shared library,
   unchanged.

3. Microsoft Edge WebView2  —  https://aka.ms/webview2
   The companion's window draws with the WebView2 runtime. Its licence is in
   GhostlightCompanion/window/WebView2 licence.txt (Microsoft Software License Terms).

4. ONNX Runtime  —  https://onnxruntime.ai  (MIT; onnxruntime-LICENSE.txt)
   NumPy  —  https://numpy.org  (BSD 3-Clause; numpy-LICENSE.txt)
   Both are bundled inside GhostlightCompanion to run the on-device neural voices. NumPy
   also ships its own licence inside GhostlightCompanion/_internal.

5. Supertonic 3 voice model  —  https://huggingface.co/Supertone/supertonic-3
   NOT included in this download. GhostlightCompanion fetches it from Hugging Face the first
   time you use the natural voices, and keeps it under your own user folder. The model is by
   Supertone Inc. under the OpenRAIL-M licence; using the natural voices accepts that licence.

6. Whisper small speech model  —  https://huggingface.co/onnx-community/whisper-small
   NOT included in this download. GhostlightCompanion fetches it from Hugging Face when you
   first add the microphone, and keeps it under your own user folder. The model is by OpenAI
   (openai/whisper-small), converted to ONNX by onnx-community, under the Apache License 2.0.

7. The Ghost firmware (ghost.bin, embedded in Ghostlight.exe)
   Ghostlight's own firmware for the MediaTek MT7697. It is built with MediaTek's LinkIt SDK
   (which is not redistributed here) and therefore contains compiled parts of that SDK and of
   the open-source components it includes (lwIP, BSD; FreeRTOS, MIT). The factory Wi-Fi
   firmware already on the chip is never shipped in this download, nor re-flashed by Ghostlight.
