#!/usr/bin/env python3
"""把 ChatGPT 生成的 English_90_Days（A2→B1 九十天课程）整理成书架 App 的一本书，并用 edge-tts 重新生成全部音频。

用法:
  .tmp-e90/venv/bin/python scripts/gen-e90.py

输入（先跑 .tmp-e90/extract.py 从 Day_NNN.md 解析出 days.json）:
  - .tmp-e90/days.json     每天的短语、句型、听力/阅读原文、理解题、中译英、情景任务
  - .tmp-e90/trans.json    原文逐段中文译文（原课程没有译文）

产出（OUT 目录，整体复制到 assets/books/<BOOK_ID>/ 即可挂上书架）:
  - articles.json                       与 ielts / sixty 同一结构
  - audio/<id>/<id>.mp3                 正文：对话两种美式音色轮流，独白逐句朗读；sentences 记录每句起止毫秒
  - audio/<id>/vocab-NN-*.mp3           单词
  - audio/<id>/chunk-NN-*.mp3           词组、中译英参考句
  - 课程.md                              去掉打卡表、外链、复习调度后的纯学习内容
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("gen_ielts", ROOT / "scripts" / "gen-ielts.py")
G = importlib.util.module_from_spec(spec)
sys.modules["gen_ielts"] = G
spec.loader.exec_module(G)

BOOK_ID = "english90"
WORK = ROOT / ".tmp-e90"
OUT = Path.home() / "Downloads" / "English_90_Days_整理"
AUDIO_DIR = OUT / "audio"

VOICE_A = "en-US-AvaNeural"
VOICE_B = "en-US-AndrewNeural"
GAP_TURN = 700
GAP_SENTENCE = 500
GAP_WORD = 900

DAY1_WORDS = [
    ("mind", "n./v.", "头脑、思想；介意", "change your mind; mind doing", "Do you mind if I sit here?", "你介意我坐这儿吗？"),
    ("pardon", "n./v.", "原谅；Pardon? 请再说一遍", "pardon me", "Pardon? Could you say that again?", "抱歉？你能再说一遍吗？"),
    ("waste", "n./v.", "浪费、废弃物", "waste time; a waste of money", "Don't waste your time.", "别浪费你的时间。"),
    ("admit", "v.", "承认、准许进入", "admit a mistake; admit that", "I admit that I was wrong.", "我承认我错了。"),
    ("least", "adj./adv.", "最少的、最少", "at least; the least expensive", "We need at least three days.", "我们至少需要三天。"),
    ("raise", "v.", "提高、举起、筹集", "raise money; raise a question", "We need to raise more money.", "我们需要筹集更多资金。"),
    ("beneath", "prep./adv.", "在下方", "beneath the surface", "The bag is beneath the table.", "包在桌子下面。"),
    ("dig", "v.", "挖掘", "dig a hole; dig deeper", "We need to dig deeper into the problem.", "我们需要更深入地研究这个问题。"),
    ("fellow", "n./adj.", "同伴、家伙；同类的", "fellow engineers; fellow students", "He is a fellow engineer.", "他是一位工程师同行。"),
    ("blow", "v./n.", "吹；打击", "blow out; a serious blow", "The wind is blowing hard.", "风刮得很大。"),
]
DAY1_PAIRS = [
    ("The price rises.", "价格上涨。（rise：自身上升）"),
    ("The company raises the price.", "公司提高了价格。（raise：提高某物）"),
    ("Please lay the book on the table.", "请把书放在桌上。（lay：放置）"),
    ("I lie down after lunch.", "我午饭后躺一会儿。（lie：躺）"),
]
DAY1_ZH2EN = [
    ("我承认我犯了一个错误。", "I admit I made a mistake."),
    ("我们至少需要三天。", "We need at least three days."),
    ("我们需要筹集更多资金。", "We need to raise more money."),
    ("不要浪费时间。", "Don't waste time."),
    ("你介意我坐在这里吗？", "Do you mind if I sit here?"),
    ("我们需要更深入地研究这个问题。", "We need to dig deeper into the problem."),
    ("你能再说一遍吗？", "Could you say that again?"),
    ("公司提高了价格，而价格本身上涨了。", "The company raised the price, and the price rose."),
]


@dataclass
class Line:
    text: str
    voice: str
    gap: int


def clean(s: str) -> str:
    return s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').strip()


def split_sentences(paragraph: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.?!])\s+(?=[A-Z\"])", paragraph) if s]


def body_lines(day: dict) -> tuple[list[Line], bool]:
    """返回正文朗读单位，以及是否按行展示（对话）。"""
    passage = [clean(p) for p in day["passage"]]
    if len(passage) > 1:
        return [Line(p, VOICE_A if i % 2 == 0 else VOICE_B, GAP_TURN) for i, p in enumerate(passage)], True
    voice = VOICE_A if day["number"] % 2 == 0 else VOICE_B
    return [Line(s, voice, GAP_SENTENCE) for s in split_sentences(passage[0])], False


def is_word(en: str) -> bool:
    return " " not in en.strip()


def notes(day: dict) -> list[str]:
    out = []
    if day["pattern"]:
        out.append(f"【本课句型】{day['pattern']}")
    if day["questions"]:
        out.append("【理解题】")
        for i, (q, a) in enumerate(zip(day["questions"], day["answers"]), start=1):
            out.append(f"{i}. {clean(q)} —— {clean(a)}")
    if day["task"]:
        out.append(f"【情景任务】{day['task']}")
    return out


def lesson(day: dict, trans: dict) -> dict:
    if day["id"] == "001":
        lines = [Line(w[4], VOICE_A, GAP_SENTENCE) for w in DAY1_WORDS]
        lines += [Line(p[0], VOICE_A, GAP_SENTENCE) for p in DAY1_PAIRS]
        zh_lines = [w[5] for w in DAY1_WORDS] + [p[1] for p in DAY1_PAIRS]
        vocab = [{"en": w[0], "pos": w[1], "zh": f"{w[2]}（{w[3]}）"} for w in DAY1_WORDS]
        pairs = [p for p in day["phrases"] if p["en"] != "词组"]
        chunks = [{"en": p["en"], "zh": p["zh"]} for p in pairs]
        chunks += [{"en": en, "zh": zh} for zh, en in DAY1_ZH2EN]
        translation = zh_lines + ["【形近词】"] + [f"{p['en']}　{p['zh']}" for p in pairs]
        return {"lines": lines, "list": True, "translation": translation, "vocab": vocab, "chunks": chunks}

    lines, is_list = body_lines(day)
    zh = trans[day["id"]]
    if len(zh) != len(day["passage"]):
        raise ValueError(f"Day {day['id']} 译文段数 {len(zh)} ≠ 原文 {len(day['passage'])}")
    vocab = [{"en": clean(p["en"]), "pos": None, "zh": p["zh"]} for p in day["phrases"] if is_word(p["en"])]
    chunks = [{"en": clean(p["en"]), "zh": p["zh"]} for p in day["phrases"] if not is_word(p["en"])]
    chunks += [{"en": clean(z["en"]), "zh": z["zh"]} for z in day["zh2en"]]
    return {"lines": lines, "list": is_list, "translation": list(zh) + notes(day), "vocab": vocab, "chunks": chunks}


async def build(days: list[dict], trans: dict) -> list[dict]:
    sem = asyncio.Semaphore(G.CONCURRENCY)
    gaps = {ms: G.silence(ms) for ms in (GAP_TURN, GAP_SENTENCE, GAP_WORD)}
    plans = [(day, lesson(day, trans)) for day in days]

    jobs: set[tuple[str, str]] = set()
    for _, plan in plans:
        jobs |= {(G.tts_text_en(l.text), l.voice) for l in plan["lines"]}
        jobs |= {(G.tts_text_en(x["en"]), VOICE_A) for x in plan["vocab"] + plan["chunks"]}
    jobs_sorted = sorted(jobs)
    print(f"TTS: {len(jobs_sorted)} 条")

    audio: dict[tuple[str, str], bytes] = {}
    done = 0

    async def run(text: str, voice: str) -> None:
        nonlocal done
        audio[(text, voice)] = await G.tts(text, voice, sem)
        done += 1
        if done % 200 == 0 or done == len(jobs_sorted):
            print(f"  {done}/{len(jobs_sorted)}")

    await asyncio.gather(*(run(t, v) for t, v in jobs_sorted))

    if AUDIO_DIR.exists():
        shutil.rmtree(AUDIO_DIR)
    articles = []
    for day, plan in plans:
        aid = day["id"]
        folder = AUDIO_DIR / aid
        folder.mkdir(parents=True, exist_ok=True)
        rel = f"assets/books/{BOOK_ID}/audio/{aid}"

        body = bytearray()
        offset = 0.0
        sentences = []
        for i, line in enumerate(plan["lines"]):
            clip = audio[(G.tts_text_en(line.text), line.voice)]
            start = offset
            body += clip
            offset += G.ms_of(clip)
            sentences.append({"text": line.text, "start": int(start), "end": int(offset)})
            if i < len(plan["lines"]) - 1:
                body += gaps[line.gap]
                offset += G.ms_of(gaps[line.gap])
        (folder / f"{aid}.mp3").write_bytes(bytes(body))

        vocab, chunks = [], []
        for n, v in enumerate(plan["vocab"], start=1):
            name = f"vocab-{n:02d}-{G.slugify(v['en'])}.mp3"
            (folder / name).write_bytes(audio[(G.tts_text_en(v["en"]), VOICE_A)])
            vocab.append({"en": v["en"], "pos": v["pos"], "lemma": None, "zh": v["zh"], "audio": f"{rel}/{name}"})
        for n, c in enumerate(plan["chunks"], start=1):
            name = f"chunk-{n:02d}-{G.slugify(c['en'])}.mp3"
            (folder / name).write_bytes(audio[(G.tts_text_en(c["en"]), VOICE_A)])
            chunks.append({"en": c["en"], "zh": c["zh"], "audio": f"{rel}/{name}"})

        texts = [l.text for l in plan["lines"]]
        articles.append(
            {
                "id": aid,
                "number": day["number"],
                "title": day["title"],
                "body": "\n".join(texts) if plan["list"] else " ".join(texts),
                "translation": "\n".join(plan["translation"]),
                "bodyAudio": f"{rel}/{aid}.mp3",
                "sentences": sentences,
                "vocab": vocab,
                "chunks": chunks,
            }
        )
        print(f"ok {aid} {day['title']}: {len(texts)} 句 {offset / 1000:.0f}s, 词 {len(vocab)}, 块 {len(chunks)}")
    return articles


def markdown(days: list[dict], articles: list[dict]) -> str:
    out = ["# English 90 Days（A2→B1）", "", "每天一课：短语 → 听力/阅读原文 → 理解题 → 中译英 → 情景任务。", ""]
    by_id = {d["id"]: d for d in days}
    for a in articles:
        d = by_id[a["id"]]
        out += [f"## Day {a['id']} · {a['title']}", ""]
        if a["vocab"] or a["chunks"]:
            out += ["**短语与单词**", "", "| 英文 | 中文 |", "|---|---|"]
            out += [f"| {x['en']}{' ' + x['pos'] if x.get('pos') else ''} | {x['zh']} |" for x in a["vocab"]]
            phrase_chunks = a["chunks"][: len(a["chunks"]) - (len(DAY1_ZH2EN) if a["id"] == "001" else len(d["zh2en"]))]
            out += [f"| {x['en']} | {x['zh']} |" for x in phrase_chunks]
            out.append("")
        if d["pattern"]:
            out += [f"**本课句型**：{d['pattern']}", ""]
        kind = "阅读" if d["passageKind"] == "reading" else "听力"
        out += [f"**{'例句' if a['id'] == '001' else kind + '原文'}**", ""]
        zh = a["translation"].split("\n")
        is_dialogue = "\n" in a["body"] and a["id"] != "001"
        for i, s in enumerate(a["sentences"]):
            prefix = ("A: " if i % 2 == 0 else "B: ") if is_dialogue else ""
            if "\n" in a["body"]:
                out.append(f"- {prefix}{s['text']}  \n  {zh[i]}")
        if "\n" not in a["body"]:
            out += [a["body"], "", f"> {zh[0]}"]
        out.append("")
        if d["questions"]:
            out += ["**理解题**", ""]
            out += [f"{i}. {q} —— {ans}" for i, (q, ans) in enumerate(zip(d["questions"], d["answers"]), start=1)]
            out.append("")
        z2e = DAY1_ZH2EN if a["id"] == "001" else [(z["zh"], z["en"]) for z in d["zh2en"]]
        if z2e:
            out += ["**中译英**", ""]
            out += [f"{i}. {zh_} —— {clean(en)}" for i, (zh_, en) in enumerate(z2e, start=1)]
            out.append("")
        if d["task"]:
            out += [f"**情景任务**：{d['task']}", ""]
    return "\n".join(out)


def main() -> None:
    days = json.loads((WORK / "days.json").read_text(encoding="utf-8"))
    trans = json.loads((WORK / "trans.json").read_text(encoding="utf-8"))
    G.CACHE.mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    articles = asyncio.run(build(days, trans))
    (OUT / "articles.json").write_text(
        json.dumps({"articles": articles}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    (OUT / "课程.md").write_text(markdown(days, articles), encoding="utf-8")
    print(f"done: {len(articles)} 课 → {OUT}")


if __name__ == "__main__":
    main()
