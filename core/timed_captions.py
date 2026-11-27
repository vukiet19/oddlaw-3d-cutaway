"""Read studio captions in episode seconds and pick a word on a frame boundary."""
from bisect import bisect_right
import json

from .recipe import entries, number, require, string


def interval(item, where, left, right):
    require(isinstance(item, dict), where + ": expected object")
    for k in ("start","end"):
        number(item.get(k), where + "." + k)
    require(left <= item["start"] < item["end"] <= right + 1e-8,
            f"{where}: expected {left:.4f} <= start < end <= {right:.4f}")


class CaptionTrack:
    def __init__(self, chunks):
        self.chunks = chunks
        self.starts = [c["start"] for c in chunks]

    def at(self, seconds):
        i = bisect_right(self.starts, seconds)-1
        if i < 0 or seconds >= self.chunks[i]["end"]:
            return None
        chunk = self.chunks[i]
        word = bisect_right(chunk["word_starts"],seconds)-1
        if word < 0 or seconds >= chunk["words"][word]["end"]:
            word = None
        return i, word


def read_track(doc, assets):
    name = doc.get("captions_asset")
    if name is None:
        return None
    raw = json.loads(assets[name].read_text(encoding="utf-8-sig"))
    require(isinstance(raw, dict), f"captions_asset {name}: expected JSON object")
    end = sum(s["frames"] for s in doc["shots"]) / doc["video"]["fps"]
    chunks = entries(raw.get("chunks"), f"captions_asset {name}.chunks", 1)
    last = 0
    for i, chunk in enumerate(chunks):
        where = f"captions_asset {name}.chunks[{i}]"
        interval(chunk, where, last, end)
        words = entries(chunk.get("words"), where + ".words", 1)
        prev_start = chunk["start"]
        for j,w in enumerate(words):
            loc = f"{where}.words[{j}]"
            interval(w,loc,prev_start,chunk["end"])
            token = string(w.get("word"),loc + ".word").strip()
            require(len(token.split()) == 1, loc + ".word: expected a single token")
            w["word"] = token
            prev_start = w["start"]
        text = " ".join(w["word"] for w in words)
        if "text" in chunk:
            require(" ".join(string(chunk["text"],where+".text").split()) == text,
                    where + ": text differs from timed words")
        chunk.update(text=text,word_starts=[w["start"] for w in words])
        last = chunk["end"]
    return CaptionTrack(chunks)
