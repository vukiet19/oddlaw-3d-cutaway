"""Prepare word timings from a voice recording and per-shot transcript."""
import argparse
import json
import os
from pathlib import Path
import sys
import subprocess

import numpy as np
from faster_whisper import WhisperModel
import yaml

if __package__:
    from .word_alignment import _align_beat_words, _group_words_into_chunks, count_matched_tokens, token_key
else:
    from word_alignment import _align_beat_words, _group_words_into_chunks, count_matched_tokens, token_key

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))
from core.media import binary


def resolve_whisper_language(doc):
    cap = str(doc.get("captions", "auto-en"))
    if cap.startswith("auto-"):
        return cap.split("-", 1)[1].lower()
    ep_lang = str(doc.get("episode", {}).get("language", "en"))
    return ep_lang.split("-")[0].lower() or "en"


def resolve_whisper_model(lang="en", explicit=None):
    if explicit is not None and Path(explicit).is_dir():
        return Path(explicit)
    override = os.environ.get("ODDLAW_WHISPER_MODEL")
    if override and Path(override).is_dir():
        return Path(override)
    if lang == "en":
        candidates = (ROOT / "models/whisper-base.en", ROOT / "models/whisper-multilingual", ROOT / "models/whisper-base")
    else:
        candidates = (ROOT / "models/whisper-multilingual", ROOT / "models/whisper-small", ROOT / "models/whisper-base")
    for p in candidates:
        if p.is_dir():
            return p
    if lang == "en":
        raise ValueError("Missing local alignment model models/whisper-base.en (or set ODDLAW_WHISPER_MODEL)")
    raise ValueError(
        f"Language '{lang}' alignment requires a multilingual Faster-Whisper model via ODDLAW_WHISPER_MODEL "
        "(models/whisper-base.en is English-only), or supply captions_asset."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    parser.add_argument("output", type=Path, help="New JSON file (fresh name for each revision)")
    parser.add_argument("--model", type=Path, default=None)
    parser.add_argument("--lang", default=None)
    opts = parser.parse_args()
    episode = opts.episode.resolve()
    doc = yaml.safe_load(episode.read_text(encoding="utf-8-sig"))
    if doc["audio"]["mode"] != "file":
        parser.error("Use a recorded narration with audio.mode=file and the transcript in shots[].spoken")
    audio_path = (episode.parent / doc["audio"]["file"]).resolve(strict=True)
    if not audio_path.is_relative_to(episode.parent):
        parser.error("Provide a narration inside the episode folder")
    lang = opts.lang or resolve_whisper_language(doc)
    model_dir = resolve_whisper_model(lang, opts.model)
    payload = align(doc, audio_path, model_dir, lang=lang)
    opts.output.parent.mkdir(parents=True, exist_ok=True)
    with opts.output.open("x", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(json.dumps(payload["alignment"], indent=2))


def align(doc, audio_path, model_dir=None, lang=None):
    exe = binary("ffmpeg")
    if not exe:
        raise ValueError("Set ODDLAW_FFMPEG or install FFmpeg on PATH")
    lang = lang or resolve_whisper_language(doc)
    model_dir = resolve_whisper_model(lang, model_dir)
    pcm = subprocess.check_output([exe, "-v", "error", "-i",
                                   str(audio_path), "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"])
    samples = np.frombuffer(pcm, dtype="<f4")
    model = WhisperModel(str(model_dir), device="cpu", compute_type="int8", local_files_only=True)
    # One transcription preserves acoustic context across shot boundaries. Assign a word
    # to only one shot using its midpoint, even when its estimated interval crosses a cut.
    transcript = " ".join(s.get("spoken", "") for s in doc["shots"])
    segments, _ = model.transcribe(samples, language=lang, word_timestamps=True,
                                   initial_prompt=transcript[:500], vad_filter=False)
    recognized = [w for seg in segments for w in (seg.words or []) if token_key(w.word, lang=lang)]
    chunks, notes = [], []
    first, fps = 0, doc["video"]["fps"]
    for shot in doc["shots"]:
        start, stop = first / fps, (first + shot["frames"]) / fps
        first += shot["frames"]
        tokens = shot.get("spoken", "").split()
        if not tokens:
            continue
        window = samples[round(start * 16000):round(stop * 16000)]
        voice = np.flatnonzero(np.abs(window) > 0.006)
        if not voice.size:
            raise ValueError(f"Shot {shot['id']} has text but its narration is silent")
        begin = max(0, int(voice[0]) - 320) / 16000
        finish = min(len(window), int(voice[-1]) + 640) / 16000
        words = []
        for word in recognized:
            if start <= (word.start + word.end) / 2 < stop:
                lo, hi = max(start + begin, word.start), min(start + finish, word.end)
                if hi > lo:
                    words.append({"word": word.word.strip(), "start": lo, "end": hi})
        aligned = _align_beat_words(tokens, words, start + begin, start + finish, lang=lang)
        for i, word in enumerate(aligned):
            if i + 1 < len(aligned):
                word["end"] = min(word["end"], aligned[i + 1]["start"])
            if word["end"] <= word["start"]:
                raise ValueError(f"Overlapping word alignment in shot {shot['id']}. Split the recording or supply manual timings.")
        chunks.extend(_group_words_into_chunks(aligned))
        matched = count_matched_tokens(tokens, words, lang=lang)
        notes.append({"shot": shot["id"], "language": lang, "words": len(tokens),
                      "matched_asr_tokens": matched, "unmatched_tokens_review": len(tokens) - matched})
    if not chunks:
        raise ValueError("Provide shots[].spoken for at least one narrated shot")
    return {"episode_id": doc["episode"]["id"], "language": lang, "total_duration": first / fps,
            "word_count": sum(len(c["words"]) for c in chunks), "alignment": notes, "chunks": chunks}


if __name__ == "__main__":
    main()
