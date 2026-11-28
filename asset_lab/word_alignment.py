# OddLaw Studio alignment and chunking from the EXP01 production pipeline.
from difflib import SequenceMatcher
import math
import re

_NUMBER_WORDS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
_HOMOPHONES = {"oiler": "euler", "oilers": "eulers", "pie": "pi", "sign": "sine"}


def _skeleton(word: str, lang: str = "en") -> str:
    if lang == "en":
        return re.sub(r"[^a-z0-9']", "", word.lower())
    return re.sub(r"[^\w']", "", word.lower(), flags=re.UNICODE).replace("_", "")


def _int_to_words(n: int) -> list[str]:
    if n < 20:
        return [_NUMBER_WORDS[n]]
    if n < 100:
        rest = [_NUMBER_WORDS[n % 10]] if n % 10 else []
        return [_TENS[n // 10], *rest]
    if n < 1000:
        rest = _int_to_words(n % 100) if n % 100 else []
        return [_NUMBER_WORDS[n // 100], "hundred", *rest]
    if n <= 9999:
        rest = _int_to_words(n % 1000) if n % 1000 else []
        return [*_int_to_words(n // 1000), "thousand", *rest]
    return [str(n)]


def token_words(word: str, lang: str = "en") -> list[str]:
    """Expand a single display token into normalized spoken word keys."""
    if lang != "en":
        parts = [p for p in re.split(r"[-_/]+", word) if p]
        out = [_skeleton(p, lang=lang) for p in parts]
        return [x for x in out if x]

    clean = word.strip(".,!?;:\"'()[]{}—-")
    suffix: list[str] = []
    if clean.endswith("°"):
        suffix = ["degrees"]
        clean = clean[:-1]
    elif clean.endswith("%"):
        suffix = ["percent"]
        clean = clean[:-1]

    if clean.isdigit():
        val = int(clean)
        if 0 <= val <= 9999 and clean == str(val):
            return _int_to_words(val) + suffix

    expanded: list[str] = []
    for piece in re.split(r"[-/]+", clean):
        sk = _skeleton(piece, lang="en")
        if not sk:
            continue
        if sk.isdigit():
            val = int(sk)
            if 0 <= val <= 9999 and sk == str(val):
                expanded.extend(_int_to_words(val))
                continue
        expanded.append(_HOMOPHONES.get(sk, sk))
    return expanded + suffix


def token_key(word: str, lang: str = "en") -> str:
    return "".join(token_words(word, lang=lang))


def _expand_gt(gt_tokens: list[str], lang: str) -> tuple[list[str], list[int]]:
    subwords: list[str] = []
    parents: list[int] = []
    for idx, tok in enumerate(gt_tokens):
        parts = token_words(tok, lang=lang) or [tok.lower()]
        for p in parts:
            subwords.append(p)
            parents.append(idx)
    return subwords, parents


def _expand_asr(asr_words: list[dict], lang: str) -> list[dict]:
    out: list[dict] = []
    for w in asr_words:
        parts = token_words(w["word"], lang=lang)
        if not parts:
            continue
        s, e = float(w["start"]), max(float(w["start"]) + 0.02, float(w["end"]))
        if len(parts) == 1:
            out.append({"key": parts[0], "start": s, "end": e})
        else:
            weights = [max(1, len(p)) for p in parts]
            total = float(sum(weights))
            cur = s
            for p, wl in zip(parts, weights):
                dur = (e - s) * (wl / total)
                out.append({"key": p, "start": cur, "end": cur + dur})
                cur += dur
    return out


def count_matched_tokens(gt_tokens: list[str], asr_words: list[dict], lang: str = "en") -> int:
    if not gt_tokens or not asr_words:
        return 0
    gt_sub, gt_parents = _expand_gt(gt_tokens, lang)
    asr_sub = _expand_asr(asr_words, lang)
    if not gt_sub or not asr_sub:
        return 0
    matcher = SequenceMatcher(None, gt_sub, [a["key"] for a in asr_sub], autojunk=False)
    matched_parents = set()
    for block in matcher.get_matching_blocks():
        for k in range(block.a, block.a + block.size):
            matched_parents.add(gt_parents[k])
    return len(matched_parents)


def _align_beat_words(
    gt_tokens: list[str],
    asr_words: list[dict],
    beat_start: float,
    speech_end: float,
    lang: str = "en",
) -> list[dict]:
    """Map acoustic Whisper word timestamps onto exact ground-truth spoken tokens."""
    if not gt_tokens:
        return []
    asr_sub = _expand_asr(asr_words, lang)
    if not asr_sub:
        dur = max(0.2, speech_end - beat_start)
        step = dur / len(gt_tokens)
        return [
            {
                "word": tok,
                "start": round(beat_start + i * step, 4),
                "end": round(beat_start + (i + 1) * step, 4),
            }
            for i, tok in enumerate(gt_tokens)
        ]

    gt_sub, gt_parents = _expand_gt(gt_tokens, lang)
    matcher = SequenceMatcher(None, gt_sub, [a["key"] for a in asr_sub], autojunk=False)
    sub_aligned: list[tuple[float, float] | None] = [None] * len(gt_sub)

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for offset in range(i2 - i1):
                w = asr_sub[j1 + offset]
                sub_aligned[i1 + offset] = (float(w["start"]), float(w["end"]))
        elif tag == "replace" and (i2 - i1) > 0 and (j2 - j1) > 0:
            span_start = float(asr_sub[j1]["start"])
            span_end = max(span_start + 0.05, float(asr_sub[j2 - 1]["end"]))
            weights = [max(1, len(p)) for p in gt_sub[i1:i2]]
            total_w = float(sum(weights))
            cur = span_start
            for idx, w_len in enumerate(weights):
                seg_dur = (span_end - span_start) * (w_len / total_w)
                sub_aligned[i1 + idx] = (cur, cur + max(0.04, seg_dur))
                cur += seg_dur

    aligned: list[dict | None] = [None] * len(gt_tokens)
    for g_idx, tok in enumerate(gt_tokens):
        spans = [sub_aligned[k] for k, p in enumerate(gt_parents) if p == g_idx and sub_aligned[k] is not None]
        if spans:
            aligned[g_idx] = {
                "word": tok,
                "start": min(s for s, _ in spans),
                "end": max(e for _, e in spans),
            }

    # Interpolate any unmatched ground-truth tokens cleanly between neighbors
    n = len(aligned)
    idx = 0
    while idx < n:
        if aligned[idx] is not None:
            idx += 1
            continue
        gap_start = idx
        while idx < n and aligned[idx] is None:
            idx += 1
        gap_end = idx

        t0 = aligned[gap_start - 1]["end"] if gap_start > 0 else beat_start
        t1 = aligned[gap_end]["start"] if gap_end < n else speech_end
        if t1 <= t0:
            t1 = t0 + 0.12 * (gap_end - gap_start)
        sub_tokens = gt_tokens[gap_start:gap_end]
        weights = [max(1, len(_skeleton(t, lang=lang) or t)) for t in sub_tokens]
        total_w = float(sum(weights))
        cur = t0
        for k, (tok, w_len) in enumerate(zip(sub_tokens, weights)):
            seg_dur = (t1 - t0) * (w_len / total_w)
            aligned[gap_start + k] = {
                "word": tok,
                "start": cur,
                "end": cur + max(0.04, seg_dur),
            }
            cur += seg_dur

    result: list[dict] = []
    for item in aligned:
        assert item is not None
        s = round(max(beat_start, item["start"]), 4)
        e = round(min(speech_end, max(s + 0.05, item["end"])), 4)
        result.append({"word": item["word"], "start": s, "end": e})
    return result


def fit_word_intervals(words: list[dict], left: float, right: float) -> None:
    """Fit timestamp proposals into the speech window in transcript order."""
    if not words:
        return
    # Integer ticks match the reported precision so adjacent chunks share the
    # same boundary, even when a shot starts between two decimal timestamps.
    ticks = 10_000
    first = math.ceil(left * ticks)
    last = math.floor(right * ticks)
    step = min(ticks // 50, (last - first) // len(words))
    if step < 1:
        raise ValueError("The speech window is too short for its caption tokens")

    starts = []
    earliest = first
    for i, word in enumerate(words):
        latest = last - (len(words) - i) * step
        start = max(earliest, min(latest, round(word["start"] * ticks)))
        starts.append(start)
        earliest = start + step

    for word, start, limit in zip(words, starts, [*starts[1:], last]):
        end = min(limit, max(start + step, round(word["end"] * ticks)))
        word.update(start=start / ticks, end=end / ticks)


def _group_words_into_chunks(
    words: list[dict], max_words: int = 3, max_chars: int = 22
) -> list[dict]:
    """Group timed words into punchy 2-4 word Safe-Zone caption chunks."""
    chunks: list[dict] = []
    buf: list[dict] = []

    def flush() -> None:
        nonlocal buf
        if not buf:
            return
        chunks.append(
            {
                "text": " ".join(w["word"] for w in buf),
                "start": round(buf[0]["start"], 4),
                "end": round(buf[-1]["end"], 4),
                "words": buf,
            }
        )
        buf = []

    for w in words:
        projected_len = sum(len(x["word"]) + 1 for x in buf) + len(w["word"])
        gap = (w["start"] - buf[-1]["end"]) if buf else 0.0
        ends_sentence = buf and buf[-1]["word"].endswith((".", "!", "?", "—", ","))
        if buf and (
            len(buf) >= max_words
            or projected_len > max_chars
            or gap > 0.35
            or ends_sentence
        ):
            flush()
        buf.append(w)
    flush()
    return chunks
