# BrainMonkey Speech

An optional local text-to-speech hook for
[BrainMonkey](https://github.com/aescuderos/brainmonkey). When enabled, it
speaks completed responses without blocking the interface. Audio can be heard
by other people nearby.

## Requirements and installation

Use Linux, Python 3, Bubblewrap, enabled Linux user namespaces, and `paplay`
with a working PulseAudio or PipeWire server. Build dependencies include Piper,
ONNX Runtime, NumPy and language detection. From the BrainMonkey root:

```sh
git submodule update --init plugin_sources/speech
python3 -m pip install --target .deps -r requirements.txt
PYTHONPATH=.deps python3 -m piper_tts.download_voices --download-dir .voices es_ES-davefx-medium en_GB-alba-medium
python3 package_plugins.py speech
python3 brainmonkey.py
```

Restart and enable **Read responses aloud** in **Tools**; the hook is disabled
by default. Use `--replace` only to replace an existing archive, and re-enable
the plugin after its contents change. The source repository does not contain
the voices, Python dependencies or a prebuilt archive.

## Behavior and limitations

Spanish and English use the bundled Piper voices; other detected languages use
the packaged eSpeak NG engine where a suitable voice exists. Language detection
is approximate and can fall back to the system locale. The interface reports
fallbacks and errors. Responses longer than 12,000 characters are not spoken.
Playback requires a functioning audio server and `paplay`.

The reserved `hablar` hook is not a model-callable tool. It sends raw audio
through BrainMonkey's `audio_start`, `audio_chunk` and `audio_finish` broker
capabilities instead of directly accessing the audio server. It runs in a
network-isolated Bubblewrap sandbox.

## Third-party licenses and tests

Piper and its bundled eSpeak NG engine are GPL-3.0-or-later. The Spanish
`es_ES-davefx-medium` voice uses CC0 data. The English `en_GB-alba-medium`
voice uses the Alba speech corpus by Cassia Valentini-Botinhao and Junichi
Yamagishi (University of Edinburgh, 2019), under CC BY 4.0:
https://doi.org/10.7488/ds/2506. See `VOICE-LICENSES.txt` and dependency
licenses, including source-distribution obligations, before redistributing.
The main repository documents its test suite and package identity restrictions.
