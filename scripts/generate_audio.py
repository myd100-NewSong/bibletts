# -*- coding: utf-8 -*-
import argparse
import json
import re
import shutil
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path

import imageio_ffmpeg
from supertonic import TTS

FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()

BOOK_FIX = {"요한1서": "요한일서", "요한2서": "요한이서", "요한3서": "요한삼서"}


def _build_pronunciation_fixes():
    base = [
        ("것임", "거심"),
        ("회막 안 증거궤", "회막 안, 증거궤"),
        ("있을지어다 아멘", "있을지어다, 아멘"),
        ("숫양", "순냥"),
    ]
    for p in (Path("pronunciation_fixes.json"), Path(__file__).resolve().parent.parent / "pronunciation_fixes.json"):
        if p.exists():
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    extra = [(str(k), str(v)) for k, v in data.items() if k and v and k != v]
                    print(f"✅ {p} 로딩 완료 ({len(extra)}개 발음 교정 규칙)")
                    merged = dict(base)
                    merged.update(dict(extra))
                    return sorted(merged.items(), key=lambda x: len(x[0]), reverse=True)
            except Exception as e:
                print(f"⚠️ {p} 로딩 실패: {e}")
    return sorted(base, key=lambda x: len(x[0]), reverse=True)


PRONUNCIATION_FIXES = _build_pronunciation_fixes()

# 직접 들어 보고 고른 음원으로 대체할 절: (책, 장, 문장에 포함된 문구, 파일 이름)
AUDIO_OVERRIDES = [
    ("마가복음", 2, "그의 집에", "mark_2_15"),
]
OVERRIDE_DIR = Path(__file__).resolve().parent.parent / "audio_overrides"
VOICE_NAME = "M2"  # main()에서 선택한 목소리로 바뀜


def find_override(ch_item: dict, text: str):
    for book, ch, phrase, stem in AUDIO_OVERRIDES:
        if ch_item["book"] == book and int(ch_item["ch"]) == ch and phrase in text and "세 리" in text:
            path = OVERRIDE_DIR / f"{stem}_{VOICE_NAME}.wav"
            if path.exists():
                print(f"🔁 고정 음원 사용: {path.name}")
                return path
            print(f"⚠️ 고정 음원 없음, 새로 생성: {path.name}")
    return None

BASE_BIBLE_BOOKS = [
    ("창세기", [31,25,24,26,32,22,24,22,29,32,32,20,18,24,21,16,27,33,38,18,34,24,20,67,34,35,46,22,35,43,55,32,20,31,29,43,36,30,23,23,57,38,34,34,28,34,31,22,33,26]),
    ("출애굽기", [22,25,22,31,23,30,25,32,35,29,10,51,22,31,27,36,16,27,25,26,36,31,33,18,40,37,21,43,46,38,18,35,23,35,35,38,29,31,43,38]),
    ("레위기", [17,16,17,35,19,30,38,36,24,20,47,8,59,57,33,34,16,30,37,27,24,33,44,23,55,46,34]),
    ("민수기", [54,34,51,49,31,27,89,26,23,36,35,16,33,45,41,50,13,32,22,29,35,41,30,25,18,65,23,31,40,16,54,42,56,29,34,13]),
    ("신명기", [46,37,29,49,33,25,26,20,29,22,32,32,18,29,23,22,20,22,21,20,23,30,25,22,19,19,26,68,29,20,30,52,29,12]),
    ("여호수아", [18,24,17,24,15,27,26,35,27,43,23,24,33,15,63,10,18,28,51,9,45,34,16,33]),
    ("사사기", [36,23,31,24,31,40,25,35,57,18,40,15,25,20,20,31,13,31,30,48,25]),
    ("룻기", [22,23,18,22]),
    ("사무엘상", [28,36,21,22,12,21,17,22,27,27,15,25,23,52,35,23,58,30,24,42,15,23,29,22,44,25,12,25,11,31,13]),
    ("사무엘하", [27,32,39,12,25,23,29,18,13,19,27,31,39,33,37,23,29,33,43,26,22,51,39,25]),
    ("열왕기상", [53,46,28,34,18,38,51,66,28,29,43,33,34,31,34,34,24,46,21,43,29,53]),
    ("열왕기하", [18,25,27,44,27,33,20,29,37,36,21,21,25,29,38,20,41,37,37,21,26,20,37,20,30]),
    ("역대상", [54,55,24,43,26,81,40,40,44,14,47,40,14,17,29,43,27,17,19,8,30,20,32,31,31,32,34,21,30]),
    ("역대하", [17,18,17,22,14,42,22,18,31,19,23,16,22,15,19,14,19,34,11,37,20,12,21,27,28,23,9,27,36,27,21,33,25,33,27,23]),
    ("에스라", [11,70,13,24,17,22,28,36,15,44]),
    ("느헤미야", [11,20,32,23,19,19,73,18,38,39,36,47,31]),
    ("에스더", [22,23,15,17,14,14,10,17,32,3]),
    ("욥기", [22,13,26,21,27,30,21,22,35,22,20,25,28,22,35,22,16,21,29,29,34,30,17,25,6,14,23,28,25,31,40,22,33,37,16,33,24,41,30,24,34,17]),
    ("시편", [6,12,8,8,12,10,17,9,20,18,7,8,6,7,5,11,15,50,14,9,13,31,6,10,22,12,14,9,11,12,24,11,22,22,28,12,40,22,13,17,13,11,5,26,17,11,9,14,20,23,19,9,6,7,23,13,11,11,17,12,8,12,11,10,13,20,7,35,36,5,24,20,28,23,10,12,20,72,13,19,16,8,18,12,13,17,7,18,52,17,16,15,5,23,11,13,12,9,9,5,8,28,22,35,45,48,43,13,31,7,10,10,9,8,18,19,2,29,176,7,8,9,4,8,5,6,5,6,8,8,3,18,3,3,21,26,9,8,24,13,10,7,12,15,21,10,20,14,9,6]),
    ("잠언", [33,22,35,27,23,35,27,36,18,32,31,28,25,35,33,33,28,24,29,30,31,29,35,34,28,28,27,28,27,33,31]),
    ("전도서", [18,26,22,16,20,12,29,17,18,20,10,14]),
    ("아가", [17,17,11,16,16,14,13,14]),
    ("이사야", [31,22,26,6,30,13,25,22,21,34,16,6,22,32,9,14,14,7,25,6,17,25,18,23,12,21,13,29,24,33,9,20,24,17,10,22,38,22,8,31,29,25,28,28,25,13,15,22,26,11,23,15,12,17,13,12,21,14,21,22,11,12,19,12,25,24]),
    ("예레미야", [19,37,25,31,31,30,34,22,26,25,23,17,27,22,21,21,27,23,15,18,14,30,40,10,38,24,22,17,32,24,40,44,26,22,19,32,21,28,18,16,18,22,13,30,5,28,7,47,39,46,64,34]),
    ("예레미야애가", [22,22,66,22,22]),
    ("에스겔", [28,10,27,17,17,15,27,18,11,22,25,28,23,23,8,63,24,32,14,49,32,31,49,27,17,21,36,26,21,26,18,32,33,31,15,38,28,23,29,49,26,20,27,31,25,24,23,35]),
    ("다니엘", [21,49,30,37,31,28,28,27,27,21,45,13]),
    ("호세아", [11,23,5,19,15,11,16,14,17,15,12,14,16,9]),
    ("요엘", [20,32,21]),
    ("아모스", [15,16,15,13,27,14,17,14,15]),
    ("오바댜", [21]),
    ("요나", [17,10,10,11]),
    ("미가", [16,13,12,13,15,16,20]),
    ("나훔", [15,13,19]),
    ("하박국", [17,20,19]),
    ("스바냐", [18,15,20]),
    ("학개", [15,23]),
    ("스가랴", [21,13,10,14,11,15,14,23,17,12,17,14,9,21]),
    ("말라기", [14,17,18,6]),
    ("마태복음", [25,23,17,25,48,34,29,34,38,42,30,50,58,36,39,28,27,35,30,34,46,46,39,51,46,75,66,20]),
    ("마가복음", [45,28,35,41,43,56,37,38,50,52,33,44,37,72,47,20]),
    ("누가복음", [80,52,38,44,39,49,50,56,62,42,54,59,35,35,32,31,37,43,48,47,38,71,56,53]),
    ("요한복음", [51,25,36,54,47,71,53,59,41,42,57,50,38,31,27,34,26,40,42,31,25]),
    ("사도행전", [26,47,26,37,42,15,60,40,43,48,30,25,52,28,41,40,34,28,41,38,40,30,35,27,27,32,44,31]),
    ("로마서", [32,29,31,25,21,23,25,39,33,21,36,21,14,23,33,27]),
    ("고린도전서", [31,16,23,21,13,20,40,13,27,33,34,31,13,40,58,24]),
    ("고린도후서", [24,17,18,18,21,18,16,24,15,18,33,21,13]),
    ("갈라디아서", [24,21,29,31,26,18]),
    ("에베소서", [23,22,21,32,33,24]),
    ("빌립보서", [30,30,21,23]),
    ("골로새서", [29,23,25,18]),
    ("데살로니가전서", [10,20,13,18,28]),
    ("데살로니가후서", [12,17,18]),
    ("디모데전서", [20,15,16,16,25,21]),
    ("디모데후서", [18,26,17,22]),
    ("디도서", [16,15,15]),
    ("빌레몬서", [25]),
    ("히브리서", [14,18,19,16,14,20,28,13,28,39,40,29,25]),
    ("야고보서", [27,26,18,17,20]),
    ("베드로전서", [25,25,22,19,14]),
    ("베드로후서", [21,22,18]),
    ("요한일서", [10,29,24,21,21]),
    ("요한이서", [13]),
    ("요한삼서", [15]),
    ("유다서", [25]),
    ("요한계시록", [20,29,22,11,14,17,17,13,21,11,19,18,18,20,8,21,18,24,21,15,27,21]),
]

_ABBR = ["창", "출", "레", "민", "신", "수", "삿", "룻", "삼상", "삼하", "왕상", "왕하", "대상", "대하",
         "스", "느", "에", "욥", "시", "잠", "전", "아", "사", "렘", "애", "겔", "단", "호", "욜", "암",
         "옵", "욘", "미", "나", "합", "습", "학", "슥", "말", "마", "막", "눅", "요", "행", "롬", "고전",
         "고후", "갈", "엡", "빌", "골", "살전", "살후", "딤전", "딤후", "딛", "몬", "히", "약", "벧전",
         "벧후", "요일", "요이", "요삼", "유", "계"]

_BOOK_LOOKUP = {}
for _i, (_name, _cc) in enumerate(BASE_BIBLE_BOOKS):
    for _k in (_name, _ABBR[_i], str(_i + 1)):
        _BOOK_LOOKUP[_k] = _i
_BOOK_LOOKUP.update({"요한1서": 61, "요한2서": 62, "요한3서": 63, "아가서": 21, "계시록": 65})
_PIECE = re.compile(r"(.+?)\s+(\d+)(?:\s*-\s*(\d+))?\s*[장편]?$")


def _resolve_book(name):
    return _BOOK_LOOKUP.get(str(name).replace(" ", ""))


def load_bible_map(bible_json_path: Path) -> dict:
    with open(bible_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    found = {}
    if isinstance(data, dict):
        for b, chs in data.items():
            bi = _resolve_book(b)
            if bi is None or not isinstance(chs, dict):
                continue
            for c, vs in chs.items():
                if isinstance(vs, dict):
                    found[(bi, int(c))] = {int(v): str(t) for v, t in vs.items()}
                elif isinstance(vs, list):
                    found[(bi, int(c))] = {idx + 1: str(t) for idx, t in enumerate(vs)}

    chapter_map = {}
    for bi, (b_name, cc) in enumerate(BASE_BIBLE_BOOKS):
        for ch_idx in range(1, len(cc) + 1):
            vs = found.get((bi, ch_idx), {})
            clean = [
                vs[v].strip() for v in sorted(vs)
                if str(vs[v]).strip() and str(vs[v]).strip().strip("()[] .") != "없음"
            ]
            chapter_map[(b_name, ch_idx)] = {"book": b_name, "ch": ch_idx, "verses": clean}
    return chapter_map


def parse_range(text: str) -> list[tuple[str, int]]:
    out = []
    for piece in (p.strip() for p in text.split(",")):
        if not piece:
            continue
        m = _PIECE.match(re.sub(r"\s+", " ", piece))
        if not m:
            raise ValueError(f"범위 해석 실패: {piece!r}")
        book = BOOK_FIX.get(m.group(1), m.group(1))
        a, z = int(m.group(2)), int(m.group(3) or m.group(2))
        out.extend((book, c) for c in range(a, z + 1))
    return out


def normalize_for_tts(text: str, strip_headings: bool = True) -> str:
    if strip_headings:
        text = re.sub(r'\[제\d+권\]\s*', '', text)
        text = re.sub(r'<[^>]+>\s*', '', text)
        text = re.sub(r'\((남자|여자|합창|친구들|여인들|솔로몬|왕|신부|신랑)\)\s*', '', text)
    text = re.sub(r'(^|[\s"\'‘“(\[,])네가(?=[\s.,?!"\'’”)\]]|$)', r'\1녜가', text)

    # 말풍선/인용구 및 종결 어미 띄어읽기 보정
    text = re.sub(r'(하사|하시되|이르시되|가라사대)\s+', r'\1, ', text)
    text = re.sub(r'(두라|하라|되리라|지니라|하거라|삼으라|지으라|드리라|베푸라|알라)\s+', r'\1, ', text)

    for wrong, right in PRONUNCIATION_FIXES:
        text = text.replace(wrong, right)
    return text.strip()


def num_to_sino_korean(n: int) -> str:
    digits = ["", "일", "이", "삼", "사", "오", "육", "칠", "팔", "구"]
    if n <= 0:
        return str(n)
    parts = []
    hundreds, rem = divmod(n, 100)
    tens, ones = divmod(rem, 10)
    if hundreds:
        parts.append(("" if hundreds == 1 else digits[hundreds]) + "백")
    if tens:
        parts.append(("" if tens == 1 else digits[tens]) + "십")
    if ones:
        parts.append(digits[ones])
    return "".join(parts)


def build_chunks(ch_item: dict, add_intro: bool = True, strip_headings: bool = True) -> list[str]:
    chunks = []
    if add_intro:
        unit = "편" if ch_item["book"] == "시편" else "장"
        ch_kor = num_to_sino_korean(int(ch_item["ch"]))
        chunks.append(f"{ch_item['book']} {ch_kor}{unit}입니다.")
    for v in ch_item["verses"]:
        v = normalize_for_tts(v, strip_headings=strip_headings)
        if not v:
            continue
        if not re.search(r'[.?!。]["”\'’\)]*$', v):
            v += "."
        v_marked = re.sub(r'([.?!]["”\'’\)]*)\s+', r'\1\n', v)
        for s in v_marked.split("\n"):
            s = s.strip()
            if s:
                chunks.append(s)
    return chunks


def chapters_to_mp3(tts, style, ch_list, out_mp3_path: Path, speed: float, total_steps: int):
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        all_tasks = []
        for idx_c, ch_item in enumerate(ch_list):
            for t in build_chunks(ch_item):
                all_tasks.append((idx_c, t))

        wav_files, silence_wav, prev_ch_idx = [], None, None
        for i, (ch_idx, text) in enumerate(all_tasks):
            c_wav = tmp_dir / f"c_{i:04d}.wav"
            override = find_override(ch_list[ch_idx], text)
            if override:
                shutil.copyfile(override, c_wav)
            else:
                wav_arr, _ = tts.synthesize(
                    text, voice_style=style, total_steps=total_steps,
                    speed=speed, silence_duration=0.35, lang="ko",
                )
                tts.save_audio(wav_arr, str(c_wav))

            if silence_wav is None:
                silence_wav = tmp_dir / "silence.wav"
                subprocess.run(
                    [FFMPEG_EXE, "-y", "-i", str(c_wav), "-af", "volume=0,apad=pad_dur=0.6", "-t", "0.6", str(silence_wav)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
                )
            if prev_ch_idx is not None and ch_idx != prev_ch_idx:
                wav_files.append(silence_wav)
            wav_files.append(c_wav)
            prev_ch_idx = ch_idx

        concat_txt = tmp_dir / "list.txt"
        with open(concat_txt, "w", encoding="utf-8") as f:
            for wf in wav_files:
                f.write(f"file '{str(wf)}'\n")

        part = Path(str(out_mp3_path) + ".part")
        subprocess.run(
            [FFMPEG_EXE, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
             "-c:a", "libmp3lame", "-ac", "1", "-b:a", "64k", "-f", "mp3", str(part)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
        )
        part.replace(out_mp3_path)


def _normalize_book_name(name: str) -> str:
    cleaned = BOOK_FIX.get(name.strip(), name.strip())
    bi = _resolve_book(cleaned)
    if bi is not None:
        return BASE_BIBLE_BOOKS[bi][0]
    return cleaned


def parse_custom_ref(custom_ref: str, chapter_map: dict) -> list[dict]:
    s = re.sub(r"\s+", " ", custom_ref.strip())

    # 1) "출애굽기 30장", "시편68편" 형태
    m_ch = re.match(r"^(.+?)\s*(\d+)\s*[장편]?$", s)
    if m_ch and ":" not in s:
        book = _normalize_book_name(m_ch.group(1))
        ch = int(m_ch.group(2))
        return [chapter_map[(book, ch)]]

    # 2) "출애굽기 30:1-38", "시편68:28" 형태 (공백 선택적)
    m_v = re.match(r"^(.+?)\s*(\d+):(\d+)(?:\s*-\s*(\d+))?$", s)
    if m_v:
        book = _normalize_book_name(m_v.group(1))
        ch = int(m_v.group(2))
        v1 = int(m_v.group(3))
        v2 = int(m_v.group(4) or v1)
        ch_item = chapter_map[(book, ch)]
        picked_verses = ch_item["verses"][max(0, v1 - 1):v2]
        return [{"book": book, "ch": ch, "verses": picked_verses}]

    chs = parse_range(s)
    return [chapter_map[(b, c)] for b, c in chs]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bible", default="nkrv.json")
    parser.add_argument("--schedule", default="schedule_2027.json")
    parser.add_argument("--start-day", type=int, default=1)
    parser.add_argument("--end-day", type=int, default=4)
    parser.add_argument("--custom-ref", default="")
    parser.add_argument("--voice", default="M2")
    parser.add_argument("--speed", type=float, default=1.00)
    parser.add_argument("--steps", type=int, default=6)
    parser.add_argument("--out-dir", default="dist_audio")
    args = parser.parse_args()

    global VOICE_NAME
    VOICE_NAME = args.voice

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    chapter_map = load_bible_map(Path(args.bible))

    print(f"Supertonic TTS 초기화 중... (목소리: {args.voice})")
    tts = TTS(auto_download=True)
    style = tts.get_voice_style(voice_name=args.voice)

    if args.custom_ref.strip():
        ref = args.custom_ref.strip()
        safe_ref = re.sub(r'[\\/:*?"<>|]+', "-", ref)
        mp3_path = out_dir / f"{safe_ref}.mp3"
        ch_list = parse_custom_ref(ref, chapter_map)
        print(f"🎵 단일 구절 생성 시작: {ref}")
        chapters_to_mp3(tts, style, ch_list, mp3_path, args.speed, args.steps)
        zip_path = out_dir / f"bible_audio_{safe_ref}.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(mp3_path, arcname=mp3_path.name)
        print(f"📦 ZIP 패키징 완료: {zip_path}")
        return

    with open(args.schedule, "r", encoding="utf-8") as f:
        schedule = json.load(f)

    targets = [
        r for r in schedule
        if args.start_day <= r["day"] <= args.end_day
    ]
    if not targets:
        raise ValueError(f"대상 일차가 없습니다: {args.start_day} ~ {args.end_day}")

    mp3_paths = []
    for r in targets:
        day_num = r["day"]
        mp3_name = r.get("audio") or f"day{day_num}.mp3"
        mp3_path = out_dir / mp3_name
        if mp3_path.exists() and mp3_path.stat().st_size > 0:
            print(f"⏭️ {mp3_name} 이미 존재함 (건너뜀)")
            mp3_paths.append(mp3_path)
            continue

        chs = parse_range(r["title"])
        ch_list = [chapter_map[(b, c)] for b, c in chs]

        for attempt in range(1, 3):
            try:
                t0 = time.time()
                print(f"🎵 생성 시작: {mp3_name} ({r['round']}회독 - {r['title']})")
                chapters_to_mp3(tts, style, ch_list, mp3_path, args.speed, args.steps)
                print(f"✅ 완료: {mp3_name} ({time.time() - t0:.1f}초)")
                mp3_paths.append(mp3_path)
                break
            except Exception as e:
                print(f"⚠️ 실패 (시도 {attempt}/2): {e}")
                if attempt == 2:
                    raise

    zip_path = out_dir / f"bible_audio_day{args.start_day}-{args.end_day}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in mp3_paths:
            zf.write(p, arcname=p.name)
    print(f"📦 ZIP 패키징 완료: {zip_path}")


if __name__ == "__main__":
    main()
