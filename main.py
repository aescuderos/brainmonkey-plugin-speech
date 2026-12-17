import base64
import ctypes
import json
import os
import sys
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import langdetect


ROOT = Path("/tmp/plugin")
VOICES = {
    "es": ROOT / "voices/es_ES-davefx-medium.onnx",
    "en": ROOT / "voices/en_GB-alba-medium.onnx",
}


def call(name, arguments=None):
    print(json.dumps({"call": name, "arguments": arguments or {}}), flush=True)
    return json.loads(json.loads(sys.stdin.readline())["response"])


def detect_language(text, system_locale):
    langdetect.DetectorFactory.seed = 0
    try:
        candidates = langdetect.detect_langs(text)
        if sum(char.isalpha() for char in text) >= 20 and candidates[0].prob >= 0.8:
            return candidates[0].lang, False
    except langdetect.LangDetectException:
        pass
    if not system_locale:
        raise ValueError("Cannot detect the response language and no system language is configured.")
    return system_locale.split("_", 1)[0].split("-", 1)[0], True


def send_audio(data):
    for offset in range(0, len(data), 60000):
        call("audio_chunk", {"data": base64.b64encode(data[offset:offset + 60000]).decode("ascii")})


def piper(text, model):
    import onnxruntime
    from piper_tts import PiperConfig, PiperVoice, SynthesisConfig

    with open(str(model) + ".json", encoding="utf-8") as file:
        config = PiperConfig.from_dict(json.load(file))
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    session = onnxruntime.InferenceSession(str(model), sess_options=options, providers=["CPUExecutionProvider"])
    voice = PiperVoice(session=session, config=config)
    call("audio_start", {"rate": config.sample_rate})
    for index, chunk in enumerate(voice.synthesize(text, SynthesisConfig(length_scale=1.08))):
        if index:
            send_audio(b"\0\0" * int(config.sample_rate * 0.18))
        send_audio(chunk.audio_int16_bytes)


def espeak(text, language):
    from piper_tts import espeakbridge

    lib = ctypes.CDLL(espeakbridge.__file__)
    lib.espeak_Initialize.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
    lib.espeak_Initialize.restype = ctypes.c_int
    lib.espeak_SetVoiceByName.argtypes = [ctypes.c_char_p]
    lib.espeak_SetVoiceByName.restype = ctypes.c_int
    callback_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_void_p)
    lib.espeak_SetSynthCallback.argtypes = [callback_type]
    lib.espeak_Synth.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint, ctypes.c_int,
                                ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
    lib.espeak_Synth.restype = ctypes.c_int
    data_dir = ROOT / "deps/piper_tts/espeak-ng-data"
    rate = lib.espeak_Initialize(2, 0, os.fsencode(data_dir), 0)
    if rate <= 0 or lib.espeak_SetVoiceByName(language.encode("ascii")) != 0:
        raise ValueError(f"No bundled speech voice for language {language}.")
    call("audio_start", {"rate": rate})
    pending = bytearray()
    errors = []

    def receive(samples, count, _events):
        try:
            if samples and count:
                pending.extend(ctypes.string_at(samples, count * 2))
                while len(pending) >= 60000:
                    send_audio(pending[:60000])
                    del pending[:60000]
            return 0
        except Exception as exc:
            errors.append(exc)
            return 1

    callback = callback_type(receive)
    lib.espeak_SetSynthCallback(callback)
    encoded = text.encode("utf-8") + b"\0"
    status = lib.espeak_Synth(encoded, len(encoded), 0, 1, 0, 1, None, None)
    if errors:
        raise errors[0]
    if status != 0:
        raise RuntimeError(f"eSpeak synthesis failed: {status}")
    if pending:
        send_audio(pending)
    lib.espeak_Terminate()


arguments = json.loads(sys.stdin.readline())["arguments"]
text = arguments["text"]
language, used_locale = detect_language(text, arguments.get("locale"))
if language in VOICES:
    piper(text, VOICES[language])
else:
    espeak(text, language)
call("audio_finish")
warnings = []
if used_locale:
    warnings.append(f"Speech language was not detected; used system language {language}.")
if language not in VOICES:
    warnings.append(f"No Piper voice for {language}; used bundled eSpeak NG.")
print(json.dumps({"result": " ".join(warnings) if warnings else None}, ensure_ascii=False), flush=True)
