# SPDX-License-Identifier: MIT
"""Narration with Kokoro-82M (Apache 2.0), run locally. One WAV per line of narration.json, plus durations.json for plan.py.
Needs build/kokoro/model/{model.onnx,tokenizer.json,VOICE.bin} from huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX and a venv with
onnxruntime numpy phonemizer-fork espeakng-loader.   build/kokoro/env/venv/bin/python voice.py [VOICE] [SPEED] [OUTDIR]"""
import json, os, re, subprocess, sys, wave
import numpy as np, onnxruntime as ort, espeakng_loader
from phonemizer.backend import EspeakBackend
from phonemizer.backend.espeak.wrapper import EspeakWrapper
H = os.path.dirname(os.path.abspath(__file__)); M = os.environ.get("KOKORO_MODEL", H + "/build/kokoro/model") + "/"
voice = sys.argv[1] if len(sys.argv) > 1 else "af_heart"; speed = float(sys.argv[2]) if len(sys.argv) > 2 else .95; out = sys.argv[3] if len(sys.argv) > 3 else H + "/build/voice"
EspeakWrapper.set_library(espeakng_loader.get_library_path()); EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
lang = "en-gb" if voice[0] == "b" else "en-us"; ph = EspeakBackend(lang, preserve_punctuation=True, with_stress=True)
vocab = json.load(open(M + "tokenizer.json"))["model"]["vocab"]; style = np.fromfile(M + voice + ".bin", np.float32).reshape(-1, 1, 256)
S = ort.InferenceSession(M + "model.onnx", providers=["CPUExecutionProvider"]); names = [i.name for i in S.get_inputs()]
# espeak writes sounds one way, the model was trained on another (the misaki symbols)
MAP = [("aɪ", "I"), ("aʊ", "W"), ("eɪ", "A"), ("ɔɪ", "Y"), ("dʒ", "ʤ"), ("tʃ", "ʧ"), ("ʔ", "t"), ("ʲ", ""), ("ɚ", "əɹ"), ("r", "ɹ"), ("x", "k"), ("ɐ", "ə"), ("ɬ", "l")]
MAP += [("əʊ", "Q"), ("eə", "ɛː"), ("iə", "ɪə")] if lang == "en-gb" else [("oʊ", "O"), ("ɜːɹ", "ɜɹ"), ("ɜː", "ɜɹ"), ("ɪə", "iə"), ("ː", "")]
def say(text):
    p = ph.phonemize([text], strip=True)[0]
    for a, b in MAP: p = p.replace(a, b)
    ids = [vocab[c] for c in p if c in vocab]; x = {names[0]: np.array([[0, *ids, 0]], np.int64), names[1]: style[min(len(ids), len(style) - 1)], names[2]: np.array([speed], np.float32)}
    return S.run(None, x)[0].reshape(-1)
os.makedirs(out, exist_ok=True); D = {}
for k, text in json.load(open(H + "/narration.json")):
    a = say(text); loud = np.where(np.abs(a) > .01)[0]; a = a[max(0, loud[0] - 600):loud[-1] + 2400]; t = f"{out}/{k}.24.wav"
    with wave.open(t, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes((np.clip(a / np.abs(a).max() * .9, -1, 1) * 32767).astype("<i2").tobytes())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", t, "-ar", "48000", f"{out}/{k}.wav"], check=True); os.remove(t); D[k] = len(a) / 24000
json.dump(D, open(out + "/durations.json", "w"), indent=1); print(voice, speed, "total %.1f" % sum(D.values()), {k: round(v, 1) for k, v in D.items()})
