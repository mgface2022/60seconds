#!/usr/bin/env python3
"""把 Nation BNC/COCA 前 3000 词族做成书架 App 的一本书，并用 edge-tts 生成全部音频。

用法:
  .tmp-e90/venv/bin/python scripts/gen-core3k.py

输入（.tmp-core3k/）:
  - bnccoca-2.0.0.xlsx    EAP Foundation 提供的 BNC/COCA 2.0.0 词族表
  - items.json            1k–3k 词族，按等级、组内频次降序排好；附 ECDICT 释义作参考
  - out/batch_NN.json     每个词族的词性、简明中文、派生词、例句及译文

产出（OUT 目录，整体复制到 assets/books/<BOOK_ID>/ 即可挂上书架）:
  - articles.json                  每个等级均分成若干课，每课约 LESSON_SIZE 个词族
  - audio/<id>/<id>.mp3            正文：词头 → 中文 → 例句，sentences 记录每条起止毫秒
  - audio/<id>/vocab-NN-*.mp3      词头发音
  - audio/<id>/chunk-NN-*.mp3      派生词发音
  - 词表.md                         全部词族的可读版
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import math
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("gen_ielts", ROOT / "scripts" / "gen-ielts.py")
G = importlib.util.module_from_spec(spec)
sys.modules["gen_ielts"] = G
spec.loader.exec_module(G)

BOOK_ID = "core3k"
WORK = ROOT / ".tmp-core3k"
OUT = Path.home() / "Downloads" / "核心3000词族"
AUDIO_DIR = OUT / "audio"

VOICE_EN = "en-US-AvaNeural"
LESSON_SIZE = 30
GAP_WORD_EXAMPLE = 400
GAP_CHUNK = 900
GAP_ENTRY = 1000
LEVEL_NAME = {"1k": "第一千词", "2k": "第二千词", "3k": "第三千词"}


def load() -> list[dict]:
    items = json.loads((WORK / "items.json").read_text(encoding="utf-8"))
    written: dict[int, dict] = {}
    for path in sorted((WORK / "out").glob("batch_*.json")):
        for row in json.loads(path.read_text(encoding="utf-8")):
            written[row["n"]] = row
    form_examples: dict[tuple[int, str], dict] = {}
    for path in sorted((WORK / "forms_out").glob("batch_*.json")):
        for row in json.loads(path.read_text(encoding="utf-8")):
            form_examples[(row["n"], row["en"])] = row
    problems = []
    for it in items:
        row = written.get(it["n"])
        if row is None:
            problems.append(f"{it['n']} {it['head']}: 缺失")
            continue
        if row["head"] != it["head"]:
            problems.append(f"{it['n']} {it['head']}: head 不一致 {row['head']}")
        hit = any(re.search(rf"\b{re.escape(m)}\b", row["example"], re.I) for m in it["members"])
        if not hit:
            problems.append(f"{it['n']} {it['head']}: 例句未出现该词族 {row['example']!r}")
        for key in ("pos", "zh", "example", "example_zh"):
            if not str(row.get(key, "")).strip():
                problems.append(f"{it['n']} {it['head']}: 缺 {key}")
        for f in row.get("forms", []):
            fe = form_examples.get((it["n"], f["en"]))
            if not fe or not str(fe.get("example", "")).strip() or not str(fe.get("example_zh", "")).strip():
                problems.append(f"{it['n']} {it['head']} -> {f['en']}: 缺派生词例句")
            else:
                f["example"] = fe["example"]
                f["example_zh"] = fe["example_zh"]
        it.update(row)
    if problems:
        raise SystemExit("数据有问题:\n" + "\n".join(problems[:50]))
    return items


def lessons(items: list[dict]) -> list[tuple[str, list[dict]]]:
    out = []
    for level in ("1k", "2k", "3k"):
        group = [x for x in items if x["level"] == level]
        parts = math.ceil(len(group) / LESSON_SIZE)
        size = math.ceil(len(group) / parts)
        for i in range(parts):
            out.append((f"{level} · {i + 1:02d}", group[i * size:(i + 1) * size]))
    return out


def line_of(x: dict) -> str:
    return f"{x['head']} — {x['example']}"


async def build(plan: list[tuple[str, list[dict]]]) -> list[dict]:
    sem = asyncio.Semaphore(32)
    gaps = {ms: G.silence(ms) for ms in (GAP_WORD_EXAMPLE, GAP_CHUNK, GAP_ENTRY)}

    jobs: set[tuple[str, str]] = set()
    for _, group in plan:
        for x in group:
            jobs.add((G.tts_text_en(x["head"]), VOICE_EN))
            jobs.add((G.tts_text_en(x["example"]), VOICE_EN))
            for f in x["forms"]:
                jobs.add((G.tts_text_en(f["en"]), VOICE_EN))
                jobs.add((G.tts_text_en(f["example"]), VOICE_EN))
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

        body = bytearray()
        offset = 0.0
        sentences, vocab, chunks = [], [], []
        chunk_body = bytearray()
        chunk_offset = 0.0
        chunk_sentences = []
        chunk_lines = []
        for i, x in enumerate(group):
            head = audio[(G.tts_text_en(x["head"]), VOICE_EN)]
            parts = [
                head,
                gaps[GAP_WORD_EXAMPLE],
                audio[(G.tts_text_en(x["example"]), VOICE_EN)],
            ]
            start = offset
            for p in parts:
                body += p
                offset += G.ms_of(p)
            sentences.append(
                {
                    "text": line_of(x),
                    "zh": f"{x['pos']} {x['zh']}　{x['example_zh']}",
                    "start": int(start),
                    "end": int(offset),
                }
            )
            if i < len(group) - 1:
                body += gaps[GAP_ENTRY]
                offset += G.ms_of(gaps[GAP_ENTRY])

            name = f"vocab-{len(vocab) + 1:02d}-{G.slugify(x['head'])}.mp3"
            (folder / name).write_bytes(head)
            vocab.append({"en": x["head"], "pos": x["pos"], "lemma": None, "zh": x["zh"], "audio": f"{rel}/{name}"})
            for f in x["forms"]:
                clip = audio[(G.tts_text_en(f["en"]), VOICE_EN)]
                ex_clip = audio[(G.tts_text_en(f["example"]), VOICE_EN)]
                name = f"chunk-{len(chunks) + 1:02d}-{G.slugify(f['en'])}.mp3"
                (folder / name).write_bytes(clip)
                zh_label = f"{f['zh']}（← {x['head']}）"
                chunks.append({"en": f["en"], "zh": zh_label, "audio": f"{rel}/{name}"})
                if chunk_sentences:
                    chunk_body += gaps[GAP_ENTRY]
                    chunk_offset += G.ms_of(gaps[GAP_ENTRY])
                c_start = chunk_offset
                for p in (clip, gaps[GAP_WORD_EXAMPLE], ex_clip):
                    chunk_body += p
                    chunk_offset += G.ms_of(p)
                c_line = f"{f['en']} — {f['example']}"
                chunk_sentences.append(
                    {
                        "text": c_line,
                        "zh": f"{zh_label}　{f['example_zh']}",
                        "start": int(c_start),
                        "end": int(chunk_offset),
                    }
                )
                chunk_lines.append(c_line)
        (folder / f"{aid}.mp3").write_bytes(bytes(body))

        level = group[0]["level"]
        article = {
            "id": aid,
            "number": number,
            "title": f"{LEVEL_NAME[level]} · {title.split(' · ')[1]}",
            "body": "\n".join(line_of(x) for x in group),
            "translation": "",
            "bodyAudio": f"{rel}/{aid}.mp3",
            "sentences": sentences,
            "vocab": vocab,
            "chunks": chunks,
        }
        if chunk_sentences:
            (folder / f"{aid}-chunks.mp3").write_bytes(bytes(chunk_body))
            article["chunksBody"] = "\n".join(chunk_lines)
            article["chunksAudio"] = f"{rel}/{aid}-chunks.mp3"
            article["chunksSentences"] = chunk_sentences
        articles.append(article)
        print(f"ok {aid} {title}: {len(group)} 词 {offset / 1000:.0f}s, 派生 {len(chunks)} ({chunk_offset / 1000:.0f}s)")
    return articles


def markdown(plan: list[tuple[str, list[dict]]]) -> str:
    out = ["# 核心 3000 词族（BNC/COCA 1k–3k）", ""]
    for number, (title, group) in enumerate(plan, start=1):
        out += [f"## {number:03d} · {title}", "", "| 词 | 释义 | 派生 | 例句 |", "|---|---|---|---|"]
        for x in group:
            forms = "；".join(f"{f['en']} {f['zh']}" for f in x["forms"])
            out.append(f"| {x['head']} | {x['pos']} {x['zh']} | {forms} | {x['example']}<br>{x['example_zh']} |")
        out.append("")
    return "\n".join(out)


def main() -> None:
    items = load()
    plan = lessons(items)
    if "--check" in sys.argv:
        print(f"OK: {len(items)} 词族, {len(plan)} 课")
        return
    G.CACHE.mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    articles = asyncio.run(build(plan))
    (OUT / "articles.json").write_text(
        json.dumps({"articles": articles}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    (OUT / "词表.md").write_text(markdown(plan), encoding="utf-8")
    print(f"done: {len(articles)} 课 → {OUT}")


if __name__ == "__main__":
    main()
