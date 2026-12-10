#!/usr/bin/env python3
"""把从「核心 3000 词族」导出的复习收藏 JSON 整理成第 5 本书（核心3000强化）。

用法:
  .tmp-e90/venv/bin/python scripts/gen-core3k-review.py <favorites.json>

特点:
  - 词汇与词块去重合并，统一放在 vocab 中，chunks 与 translation 均为空；
    App 内只显示「听读」与「词汇」两个标签页（宽屏左听读、右词汇刮刮乐）。
  - 按 第一千词 → 第二千词 → 第三千词 顺序，每课 30 词。
  - 纯英文音频（单词 → 0.4s → 例句），全部命中 .tts-cache 缓存，几秒完成。
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import math
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("gen_ielts", ROOT / "scripts" / "gen-ielts.py")
G = importlib.util.module_from_spec(spec)
sys.modules["gen_ielts"] = G
spec.loader.exec_module(G)

BOOK_ID = "core3k_review"
CORE_JSON = ROOT / "assets" / "books" / "core3k" / "articles.json"
CORE_JSON_FALLBACK = Path.home() / "Downloads" / "核心3000词族" / "articles.json"
OUT = ROOT / "assets" / "books" / BOOK_ID
AUDIO_DIR = OUT / "audio"

VOICE_EN = "en-US-AvaNeural"
LESSON_SIZE = 30
GAP_WORD_EXAMPLE = 400
GAP_ENTRY = 1000
PAD_EDGE = 500
LEVELS = ("第一千词", "第二千词", "第三千词")


def load_entries(fav_path: Path) -> list[dict]:
    """合并：favorites JSON 中选出的生词 + core3k 全部词块（派生词），按英文拼写去重，保持 1k→3k 顺序。"""
    fav = json.loads(fav_path.read_text(encoding="utf-8"))
    fav_vocab_keys = {
        (item["articleId"], item["en"].strip().lower())
        for item in fav["items"]
        if item["kind"] == "vocab"
    }
    core_path = CORE_JSON if CORE_JSON.exists() else CORE_JSON_FALLBACK
    core = json.loads(core_path.read_text(encoding="utf-8"))["articles"]

    seen: set[str] = set()
    entries: list[dict] = []
    for article in core:
        level = article["title"].split(" · ")[0]
        # 1) 本课被收藏为复习的词汇
        for v in article["vocab"]:
            en = v["en"].strip()
            key = en.lower()
            if (article["id"], key) not in fav_vocab_keys or key in seen:
                continue
            seen.add(key)
            s = next(x for x in article["sentences"] if x["text"].startswith(en + " — "))
            entries.append(
                {
                    "level": level,
                    "en": en,
                    "pos": v["pos"],
                    "lemma": v["lemma"],
                    "zh": v["zh"],
                    "example": s["text"].split(" — ", 1)[1],
                    "sentence_zh": s["zh"],
                }
            )
        # 2) 本课全部词块（派生词）
        for c in article["chunks"]:
            en = c["en"].strip()
            key = en.lower()
            if key in seen:
                continue
            seen.add(key)
            s = next(x for x in article["chunksSentences"] if x["text"].startswith(en + " — "))
            entries.append(
                {
                    "level": level,
                    "en": en,
                    "pos": None,
                    "lemma": None,
                    "zh": c["zh"],
                    "example": s["text"].split(" — ", 1)[1],
                    "sentence_zh": s["zh"],
                }
            )
    return entries


def split_lessons(entries: list[dict]) -> list[tuple[str, list[dict]]]:
    plan: list[tuple[str, list[dict]]] = []
    for level in LEVELS:
        group = [x for x in entries if x["level"] == level]
        if not group:
            continue
        parts = math.ceil(len(group) / LESSON_SIZE)
        for i in range(parts):
            chunk = group[i * LESSON_SIZE : (i + 1) * LESSON_SIZE]
            plan.append((f"{level}强化 · {i + 1:02d}", chunk))
    return plan


async def build(plan: list[tuple[str, list[dict]]]) -> list[dict]:
    sem = asyncio.Semaphore(32)
    gaps = {ms: G.silence(ms) for ms in (GAP_WORD_EXAMPLE, GAP_ENTRY, PAD_EDGE)}
    pad = gaps[PAD_EDGE]

    jobs: set[tuple[str, str]] = set()
    for _, group in plan:
        for x in group:
            jobs.add((G.tts_text_en(x["en"]), VOICE_EN))
            jobs.add((G.tts_text_en(x["example"]), VOICE_EN))
    jobs_sorted = sorted(jobs)
    print(f"TTS: {len(jobs_sorted)} 条")

    audio: dict[tuple[str, str], bytes] = {}
    done = 0

    async def run(text: str, voice: str) -> None:
        nonlocal done
        audio[(text, voice)] = await G.tts(text, voice, sem)
        done += 1
        if done % 500 == 0 or done == len(jobs_sorted):
            print(f"  {done}/{len(jobs_sorted)}")

    await asyncio.gather(*(run(t, v) for t, v in jobs_sorted))

    if AUDIO_DIR.exists():
        shutil.rmtree(AUDIO_DIR)
    articles = []
    for number, (title, group) in enumerate(plan, start=1):
        aid = f"{number:03d}"
        folder = AUDIO_DIR / aid
        folder.mkdir(parents=True, exist_ok=True)
        rel = f"assets/books/{BOOK_ID}/audio/{aid}"

        body = bytearray(pad)
        offset = G.ms_of(pad)
        sentences, vocab = [], []
        lines = []
        for i, x in enumerate(group):
            word_clip = audio[(G.tts_text_en(x["en"]), VOICE_EN)]
            ex_clip = audio[(G.tts_text_en(x["example"]), VOICE_EN)]
            start = offset
            for p in (word_clip, gaps[GAP_WORD_EXAMPLE], ex_clip):
                body += p
                offset += G.ms_of(p)
            line = f"{x['en']} — {x['example']}"
            lines.append(line)
            sentences.append(
                {
                    "text": line,
                    "zh": x["sentence_zh"],
                    "start": int(start),
                    "end": int(offset),
                }
            )
            if i < len(group) - 1:
                body += gaps[GAP_ENTRY]
                offset += G.ms_of(gaps[GAP_ENTRY])

            name = f"vocab-{len(vocab) + 1:02d}-{G.slugify(x['en'])}.mp3"
            (folder / name).write_bytes(pad + word_clip + pad)
            vocab.append(
                {
                    "en": x["en"],
                    "pos": x["pos"],
                    "lemma": x["lemma"],
                    "zh": x["zh"],
                    "audio": f"{rel}/{name}",
                }
            )
        body += pad
        offset += G.ms_of(pad)
        (folder / f"{aid}.mp3").write_bytes(bytes(body))

        articles.append(
            {
                "id": aid,
                "number": number,
                "title": title,
                "body": "\n".join(lines),
                "translation": "",
                "bodyAudio": f"{rel}/{aid}.mp3",
                "sentences": sentences,
                "vocab": vocab,
                "chunks": [],
            }
        )
        print(f"ok {aid} {title}: {len(group)} 词 {offset / 1000:.0f}s")
    return articles


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("用法: gen-core3k-review.py <favorites.json>")
    fav_path = Path(sys.argv[1])
    entries = load_entries(fav_path)
    plan = split_lessons(entries)
    G.CACHE.mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    articles = asyncio.run(build(plan))
    (OUT / "articles.json").write_text(
        json.dumps({"articles": articles}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"done: {len(entries)} 词 → {len(articles)} 课 → {OUT}")


if __name__ == "__main__":
    main()
