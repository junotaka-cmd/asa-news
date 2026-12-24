#!/usr/bin/env python3
"""毎朝の情報収集：その朝の号から、公開ページ用の号とウィジェット用の data.json を作る。

使い方（リポジトリの外の作業フォルダで）:
  python3 asa-news/tools/morning.py issues/YYYY-MM-DD.md asa-news data.json [--no-link]

- asa-news/issues/YYYY-MM-DD.md に公開版の号を書き、asa-news/issues/index.json を最新3号にする。
- 公開版からは、朝の定点情報・関心枠・仕組みの変更と「今回の欠け」以降を外す（地域とカードの項目は載せる。隊長の指示、2026-12-18）。
- data.json は widget_data.py と同じ形。公開版に残った項目にだけ url（公開ページのその記事）を付ける。
- --no-link：push が失敗した日に付けて実行し直す。url を付けないので、見出しを押すとウィジェットの中で要点が開く。
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from widget_data import make, dump

SITE = "https://junotaka-cmd.github.io/asa-news/"
DROP_SECTIONS = ("朝の定点情報", "関心枠", "仕組みの変更", "今回の欠け")   # 「今回の欠け」以降はすべて外す
DROP_TAGS = ()
DROP_SUBS = ()


def public(md):
    out, dropped, mode = [], set(), "keep"   # mode: keep / section / item / sub / end
    for line in md.splitlines():
        if mode == "end" and not line.startswith("<!--"):
            continue
        if line.startswith("<!--"):
            mode = "keep"   # 読みのコメントは残す（ルビに使う）
        elif line.startswith("## "):
            name = line[3:].strip()
            if name.startswith("今回の欠け"):
                mode = "end"
                continue
            mode = "section" if name.startswith(DROP_SECTIONS) else "keep"
        elif line.startswith("### "):
            m = re.match(r"###\s+([\d-]+)\.", line)
            tags = re.findall(r"【([^】]+)】", line)
            if mode == "section" or (DROP_TAGS and any(t.startswith(DROP_TAGS) for t in tags)):
                if m:
                    dropped.add(m.group(1))
                mode = "item" if mode != "section" else "section"
            else:
                mode = "keep"
        elif line.startswith("#### "):
            if mode in ("keep", "sub"):
                mode = "sub" if (DROP_SUBS and line[5:].strip().startswith(DROP_SUBS)) else "keep"
        if mode in ("section", "item", "sub", "end"):
            continue
        out.append(line)
    # 目次から外した項目の行を消す
    text = "\n".join(out) + "\n"
    for n in dropped:
        text = re.sub(rf"^- {re.escape(n)}\. .*\n", "", text, flags=re.M)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text, dropped


def main(src, repo, out, link=True):
    data = make(src)
    if not data["date"]:
        sys.exit("号の題から日付が取れない")
    md, dropped = public(open(src, encoding="utf-8").read())
    os.makedirs(os.path.join(repo, "issues"), exist_ok=True)
    open(os.path.join(repo, "issues", data["date"] + ".md"), "w", encoding="utf-8").write(md)
    # 一覧は最新3号。既存の index.json の分と合わせ、日付の新しい順
    idx_path = os.path.join(repo, "issues", "index.json")
    try:
        issues = json.load(open(idx_path, encoding="utf-8"))["issues"]
    except Exception:
        issues = []
    issues = [i for i in issues if i.get("file") != f"issues/{data['date']}.md"]
    issues.append({"file": f"issues/{data['date']}.md", "label": data["label"], "no": data["no"]})
    issues = sorted(issues, key=lambda i: i["file"], reverse=True)[:3]
    open(idx_path, "w", encoding="utf-8").write(
        '{"issues":[\n' + ",\n".join(json.dumps(i, ensure_ascii=False) for i in issues) + "\n]}\n")
    for it in data["items"]:
        if link and it["n"] not in dropped:
            it["url"] = f"{SITE}#d{data['date']}-n{it['n']}"
    open(out, "w", encoding="utf-8").write(dump(data))
    print(f"{data['label']} {data['no']}：{len(data['items'])}本（公開ページ {len(data['items']) - len(dropped)}本）")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--no-link"]
    main(*args[:3], link="--no-link" not in sys.argv)
