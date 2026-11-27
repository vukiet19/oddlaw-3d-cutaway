# Installation

## Windows

Install Python 3.12 with the `py` launcher, uv, Node.js with npm, FFmpeg with FFprobe, Chrome or Chromium, and Blender. The release was verified on Windows with Blender 5.2.3. The installer uses the checked-in Python and npm locks.

```powershell
.\setup.ps1
.\oddlaw.cmd --version
.\oddlaw.cmd doctor
```

If your shell blocks scripts, use `powershell.exe -NoProfile -ExecutionPolicy Bypass -File setup.ps1`. The override applies to that PowerShell process. For installation with populated uv and npm caches, use `.\setup.ps1 -Offline`.

If a tool is in a custom location, set its environment variable before running `doctor`. For example, set `$env:ODDLAW_BLENDER = 'C:\Tools\Blender\blender.exe'` in PowerShell.

| Variable | Value |
|---|---|
| `ODDLAW_BLENDER`, `ODDLAW_CHROME` | Path to the executable |
| `ODDLAW_FFMPEG`, `ODDLAW_FFPROBE` | FFmpeg or FFprobe executable |
| `ODDLAW_PYTHON`, `ODDLAW_TTS_PYTHON` | Python executable for the CLI or speech generation |
| `ODDLAW_NODE_MODULES` | Explicit renderer dependency directory |

## Speech models

The [recorded-audio recipe](../examples/butterfly_valve/episode-recorded.yaml) includes a WAV and word timings. For the [v1.2 recipe](../examples/butterfly_valve/episode-v1.2.yaml), fetch approximately 502 MB of model data.

```powershell
py -3.12 scripts/fetch_models.py
```

The downloader verifies SHA-256 hashes and puts Kokoro, its voicebank, and English Faster-Whisper under `models/`. Pass `kokoro` or `whisper` to download one model family. For files installed elsewhere, set `ODDLAW_MODEL_DIR` to the Kokoro directory and `ODDLAW_WHISPER_MODEL` to the Faster-Whisper directory. Other languages need a multilingual model for automatic word timing.

[Kokoro model files](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0) · [Pinned Faster-Whisper snapshot](https://huggingface.co/Systran/faster-whisper-base.en/tree/3d3d5dee26484f91867d81cb899cfcf72b96be6c)
