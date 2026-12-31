# -*- coding: utf-8 -*-
"""발음 후보 비교용: 각 표기를 M2, M4 목소리로 따로 생성"""
from pathlib import Path
from supertonic import TTS

CASES = {
    "1_sebedae": [
        "조금 더 가시다가 세베대의 아들 야고보와",
        "조금 더 가시다가, 세베대의 아들 야고보와",
        "조금 더 가시다가. 세베대의 아들 야고보와",
        "조금 더 가시다가, 세 베대의 아들 야고보와",
    ],
    "2_seri": [
        "많은 세리와",
        "많은, 세리와",
        "많은. 세리와",
        "많은, 세 리와",
    ],
    "3_malhadoe": [
        "예수께 말하되 보시오",
        "예수께 말하되, 보시오",
    ],
}

out = Path("pron_test")
out.mkdir(exist_ok=True)
tts = TTS(auto_download=True)
for voice in ("M2", "M4"):
    style = tts.get_voice_style(voice_name=voice)
    for name, texts in CASES.items():
        for i, text in enumerate(texts, 1):
            wav, _ = tts.synthesize(text, voice_style=style, total_steps=6,
                                    speed=1.0, lang="ko")
            tts.save_audio(wav, str(out / f"{name}_{i}_{voice}.wav"))
            print(voice, name, i, text)
