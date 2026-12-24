#!/usr/bin/env python3
"""毎朝の情報収集：号のMarkdownから、ホーム画面ウィジェット用の data.json を作る。

使い方: python3 widget_data.py issues/YYYY-MM-DD.md > data.json
号の形（# 題 / ## 欄 / ### 番号. 【札】見出し / - **何が**： / > 話すなら：「…」）に依存する。
形が崩れて見出しが1件も取れないときは終了コード1で止まる。
"""
import json, os, re, sys
from datetime import date as Date, datetime, timezone

LIMIT = 16000          # data.json の上限（バイト）
KEEP = 120             # 要点などの1項目の目安の字数
NAMED = ("今日の3本", "科学の1本", "素養枠", "そのほか")


def plain(s):
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)   # リンクは文字だけ
    s = re.sub(r"https?://\S+", "", s)
    s = s.replace("**", "").replace("*", "")
    return re.sub(r"\s+", " ", s).strip()


def first_sentences(s, limit=KEEP):
    parts = re.findall(r"[^。]+。?", s)
    out = ""
    for p in parts:
        if out and len(out + p) > limit:
            break
        out += p
    return out.strip()


def make(path):
    lines = open(path, encoding="utf-8").read().splitlines()
    date = label = no = ""
    m = re.match(r"#\s+.*?(\d{4})年(\d{1,2})月(\d{1,2})日（(.)）\s*(第\d+号)", lines[0] if lines else "")
    if m:
        y, mo, d, wd, no = m.groups()
        date = f"{y}-{int(mo):02d}-{int(d):02d}"
        label = f"{int(mo)}/{int(d)}（{wd}）"
    else:
        # 題の書き方が崩れた日は、日付をファイル名から取る（ここで止まるとウィジェットが前の日のまま残る）
        f = re.match(r"(\d{4})-(\d{2})-(\d{2})\.md$", os.path.basename(path))
        if f:
            day = Date(*map(int, f.groups()))
            date, label = day.isoformat(), f"{day.month}/{day.day}（{'月火水木金土日'[day.weekday()]}）"
        num = re.search(r"第\d+号", lines[0] if lines else "")
        no = num.group(0) if num else ""
    items, sec, cur, sub = [], "", None, ""
    for raw in lines:
        line = raw.rstrip()
        if line.startswith("## "):
            sec, cur = line[3:].strip(), None
            continue
        h = re.match(r"###\s+([\d-]+)\.\s*(.*)", line)
        if h:
            n, rest = h.groups()
            tags = re.findall(r"【([^】]+)】", rest)
            title = re.sub(r"【[^】]+】", "", rest).strip()
            inner = re.match(r"そのほか（(.+)）$", title)
            title = inner.group(1) if inner else re.sub(r"（[^（）]*）$", "", title).strip()
            head = [sec] if sec in NAMED else []
            tags = [t for t in tags if not (head and t in sec)]
            cur = {"n": n, "title": title, "tags": "・".join(head + tags), "top": sec == "今日の3本",
                   "what": "", "why": "", "next": "", "talk": "", "_subs": {}, "_plan": []}
            items.append(cur)
            sub = ""
            continue
        if cur is None:
            continue
        if line.startswith("#### "):
            sub = line[5:].strip()
            continue
        b = re.match(r"-\s*\*\*(何が|なぜ重要|次は)(?:\*\*[：:＝=]|[：:＝=]\*\*)\s*(.*)", line)
        if b:
            key = {"何が": "what", "なぜ重要": "why", "次は": "next"}[b.group(1)]
            cur[key] = first_sentences(plain(b.group(2)))
            continue
        t = re.match(r">\s*話すなら[：:＝=]\s*「?(.*?)」?\s*$", line)
        if t and not cur["talk"]:
            cur["talk"] = first_sentences(plain(t.group(1)))
            continue
        if sub.startswith("今後の予定"):
            if line.startswith("-"):
                p = re.match(r"(\d{1,2}/\d{1,2}|\d{1,2}日)(（.）)?\s*(\d{1,2}:\d{2})?\s*(.*)", plain(line[1:]))
                if p:
                    subject = re.split(r"[。（(]", p.group(4))[0].strip()
                    cur["_plan"].append(f"{p.group(1)} {subject}")
        elif sub:
            # 地域・サッカーなどの小見出しの下：行頭の【場所】と太字の名前だけを拾う
            name = re.match(r"(【[^】]+】)?\s*\*\*(.+?)\*\*", line)
            if name:
                cur["_subs"].setdefault(re.sub(r"（.*", "", sub), []).append(plain((name.group(1) or "") + name.group(2)))
    for it in items:
        if it["_subs"] and not it["what"]:
            it["what"] = first_sentences("".join(f"{k}：{'／'.join(v)}。" for k, v in it["_subs"].items()), 200)
        if it["_plan"] and not it["next"]:
            out = ""
            for p in it["_plan"]:
                if out and len(out) + len(p) + 1 > KEEP:
                    break
                out = f"{out}、{p}" if out else p
            it["next"] = out
        del it["_subs"], it["_plan"]
    if not items:
        sys.exit("見出しが取れない：号の形が変わった可能性")
    return {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "date": date, "label": label, "no": no, "items": items}


def dump(data):
    """16KBに収まるまで末尾の項目を落としてJSONにする"""
    while len((body := json.dumps(data, ensure_ascii=False)).encode()) > LIMIT and data["items"]:
        data["items"].pop()
    return body


if __name__ == "__main__":
    print(dump(make(sys.argv[1])))
