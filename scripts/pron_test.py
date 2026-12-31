# -*- coding: utf-8 -*-
"""마가복음 2:15 전체 절로 '세리' 발음 후보 비교 (M2, 후보마다 3번씩 생성)"""
from pathlib import Path

import numpy as np
from supertonic import TTS

from generate_audio import load_bible_map, normalize_for_tts

bible = Path("bible.json") if Path("bible.json").exists() else Path("nkrv.json")
raw = load_bible_map(bible)[("마가복음", 2)]["verses"][14]
base = normalize_for_tts(raw).replace("많은, 세 리", "많은 세리")
if "많은 세리" not in base:
    raise SystemExit(f"'많은 세리'를 찾지 못했습니다: {base}")

head, tail = base.split("많은 세리", 1)
# 값이 여러 개면 따로 생성해서 이어 붙임
CASES = {
    "A": [head + "많은, 세 리" + tail],
    "B": [head + "많은. 세 리" + tail],
    "C": [head + "많은, 새리" + tail],
    "D": [head + "많은", "세리" + tail],
    "E": [head + "많은", "세 리" + tail],
}

out = Path("pron_test")
out.mkdir(exist_ok=True)
tts = TTS(auto_download=True)
style = tts.get_voice_style(voice_name="M2")
for name, parts in CASES.items():
    for take in (1, 2, 3):
        wavs = [tts.synthesize(p, voice_style=style, total_steps=6,
                               speed=1.0, lang="ko")[0] for p in parts]
        tts.save_audio(np.concatenate(wavs, axis=-1), str(out / f"{name}_{take}.wav"))
        print(name, take, " | ".join(parts))
