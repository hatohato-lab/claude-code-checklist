# -*- coding: utf-8 -*-
r"""作業リストを点検する（スキル「作業の構造を整える」の7節の7つの点検）。

    python -X utf8 "<このスキルのフォルダー>/作業リストを点検する.py" "<トピックのフォルダー>"

点検すること
1. 切れているリンク（作業リストの中の、相対パスのリンクの先が無い）
2. 親から指されていない子の作業リスト
3. 親へ戻るリンクが無い子の作業リスト
4. 詳しい中身の HTML が無い子のフォルダー（作業リストのほかに、そのフォルダーと種類のフォルダーの中に .html が1つも無い）
5. 子の表と合わない親の行の状態（全部が完了なら完了、全部が未着手なら未着手、作業中があれば作業中、それ以外は判断待ち）
6. 名前か状態の言葉が決まりと違う作業リスト（名前は「■」と階層とフォルダー名。前の形の「チェックリスト_」も移すまで認める。状態は完了・作業中・判断待ち・未着手、1フォルダーに1枚）
7. 子の表と合わない進み具合（1階層目の作業リストの3列目。子の作業リストがある行は、子の表の完了した行の数/全部の行の数。無い行は、完了なら 1/1、それ以外は 0/1）
1つでもあれば、終わりのコードを1にする。読むだけで、何も書き換えない。

表の先頭に No の列（01 など、番号だけのセル）がある作業リストは、その列を飛ばして読む。
"""
import html
import os
import re
import sys
from urllib.parse import unquote

PREFIX = "■"
OLD_PREFIX = "チェックリスト_"  # 前の形の名前。その作業を次に触るときに「■」へ移す（スキルの9節。前の版 1.0.0 の名前）
KIND_DIRS = ("調査", "計画書", "設計書", "手順書")  # 行ごとの文書を入れる種類のフォルダー（スキルの4節）
NUMBER = re.compile(r"^\d+_")
NO_CELL = re.compile(r"^\d+$")  # 表の先頭の No の列のセル（番号だけ）
STATES = ("完了", "作業中", "判断待ち", "未着手")
SKIP_PREFIX = (".", "旧_")
SKIP_DIRS = ("plantuml", "__pycache__", "99_AI用の記録")  # 99_AI用の記録 は、作業リストの行に無い資料の置き場（5節）
ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
CELL = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
HREF = re.compile(r'<a\s[^>]*href="([^"]+)"')
REFBTN = re.compile(r'<a\s[^>]*class="ref"[^>]*>.*?</a>', re.S)
TAG = re.compile(r"<[^>]+>")
NAME = re.compile(r'<div class="name">(.*?)</div>', re.S)  # 作業内容のセルの中の、太字の名前
FRAC = re.compile(r"^\d+/\d+$")
EXTERNAL = re.compile(r"^(https?:|mailto:|#)")
KINDS = (
    ("link", "切れているリンク"),
    ("orphan", "親から指されていない子の作業リスト"),
    ("back", "親へ戻るリンクが無い子の作業リスト"),
    ("detail", "詳しい中身の HTML が無い子のフォルダー"),
    ("state", "子の表と合わない親の行の状態"),
    ("name", "名前か状態の言葉が決まりと違う作業リスト"),
    ("frac", "子の表と合わない進み具合"),
)


def key(path):
    return os.path.normcase(os.path.normpath(path))


def is_list(name):
    return name.endswith(".html") and name.startswith((PREFIX, OLD_PREFIX))


def expected_name(d, root, prefix=PREFIX, shift=0):
    """shift が 1 のときは、トピックのフォルダーを1階層目として数える（2026-11-28 からの名前）。0 のときは、前の名前（■全体_ と、その下の ■第1階層_）。"""
    base = os.path.basename(d)
    label = NUMBER.sub("", base) or base
    rel = os.path.relpath(d, root)
    if rel == ".":
        return prefix + ("第1階層_" if shift else "全体_") + label + ".html"
    return prefix + "第{}階層_".format(len(rel.split(os.sep)) + shift) + label + ".html"


def plain(cell):
    return html.unescape(TAG.sub("", cell)).strip()


def read(path):
    """表の行（作業内容、リンク先、状態）と、ページの中の全部のリンク先を返す。"""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    rows = []
    for m in ROW.finditer(text):
        cells = CELL.findall(m.group(1))
        if len(cells) >= 3 and NO_CELL.match(plain(cells[0])):
            cells = cells[1:]  # 先頭の No の列は飛ばす
        if not 2 <= len(cells) <= 5:
            continue  # 列をまたいで結合したパスの行（セル1つ）も、ここで飛ばす
        hrefs = HREF.findall(cells[0])
        name = NAME.search(cells[0])
        label = plain(REFBTN.sub("", name.group(1) if name else cells[0]))
        frac = plain(cells[2]) if len(cells) >= 3 and FRAC.match(plain(cells[2])) else None  # 済んだこと、残っていることの列は読まない
        rows.append({"text": label, "href": unquote(hrefs[0]) if hrefs else None, "state": plain(cells[1]), "frac": frac})
    return rows, [unquote(h) for h in HREF.findall(text)]


def combine(states):
    if not states or all(s == "未着手" for s in states):
        return "未着手"
    if all(s == "完了" for s in states):
        return "完了"
    if any(s == "作業中" for s in states):
        return "作業中"
    if any(s == "判断待ち" for s in states):
        return "判断待ち"
    return "作業中"


def main(argv):
    if len(argv) < 2:
        print("使い方: python -X utf8 作業リストを点検する.py <トピックのフォルダー>")
        return 2
    root = os.path.normpath(os.path.abspath(argv[1]))
    found, problems = {}, {k: [] for k, _ in KINDS}
    shift = 1 if any(f.startswith(PREFIX + "第1階層_") and f.endswith(".html") for f in os.listdir(root)) else 0
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if not x.startswith(SKIP_PREFIX) and x not in SKIP_DIRS)
        lists = sorted(f for f in files if is_list(f))
        if not lists:
            continue
        rel = os.path.relpath(d, root)
        if len(lists) > 1:
            problems["name"].append("{}: 作業リストが{}枚ある".format(rel, len(lists)))
        prefix = OLD_PREFIX if lists[0].startswith(OLD_PREFIX) else PREFIX
        if lists[0] != expected_name(d, root, prefix, shift):
            problems["name"].append("{}: 名前は {} にする（いまは {}）".format(rel, expected_name(d, root, prefix, shift), lists[0]))
        found[key(d)] = (d, os.path.join(d, lists[0]))
    if key(root) not in found:
        print("トピックのフォルダーに作業リストが無い: " + root)
        return 2

    pages = {k: read(p) for k, (d, p) in found.items()}
    by_page = {key(p): k for k, (d, p) in found.items()}

    for k, (d, p) in found.items():
        rows, links = pages[k]
        rel = os.path.relpath(d, root)
        for target in links:
            if EXTERNAL.match(target):
                continue
            if not os.path.exists(os.path.join(d, target.split("#")[0])):
                problems["link"].append("{} から {}".format(rel, target))
        for r in rows:
            if r["state"] not in STATES:
                problems["name"].append("{}: 「{}」の状態が「{}」".format(rel, r["text"], r["state"]))
            child = by_page.get(key(os.path.join(d, r["href"]))) if r["href"] else None
            if child is not None and child != k:
                want = combine([c["state"] for c in pages[child][0]])
                if r["state"] != want:
                    problems["state"].append("{}: 「{}」は「{}」にする（いまは「{}」）".format(rel, r["text"], want, r["state"]))
            if r["frac"] is not None or (k == key(root) and os.path.basename(p).startswith(PREFIX)):
                if child is not None and child != k:
                    sub = pages[child][0]
                    want_frac = "{}/{}".format(sum(1 for c in sub if c["state"] == "完了"), len(sub))
                else:
                    want_frac = "1/1" if r["state"] == "完了" else "0/1"
                if r["frac"] != want_frac:
                    problems["frac"].append("{}: 「{}」の進み具合は {} にする（いまは {}）".format(rel, r["text"], want_frac, r["frac"] or "無し"))

    for k, (d, p) in found.items():
        if k == key(root):
            continue
        rel = os.path.relpath(d, root)
        up = os.path.dirname(d)
        while key(up) not in found:
            up = os.path.dirname(up)
        parent = key(up)
        pointed = any(r["href"] and key(os.path.join(up, r["href"])) == key(p) for r in pages[parent][0])
        if not pointed:
            problems["orphan"].append(rel)
        back = any(key(os.path.join(d, h)) == key(found[parent][1]) for h in pages[k][1])
        if not back:
            problems["back"].append(rel)
        others = [f for f in os.listdir(d) if f.endswith(".html") and not is_list(f)]
        others += [f for k in KIND_DIRS if os.path.isdir(os.path.join(d, k)) for f in os.listdir(os.path.join(d, k)) if f.endswith(".html")]
        others += [r["href"] for r in pages[k][0] if r["href"] and r["href"].split("#")[0].endswith(".html") and not is_list(os.path.basename(r["href"])) and os.path.exists(os.path.join(d, r["href"].split("#")[0]))]
        if not others:
            problems["detail"].append(rel)

    print("点検: " + "、".join("{} {}件".format(label, len(problems[k])) for k, label in KINDS))
    for k, label in KINDS:
        for line in problems[k]:
            print("  {}: {}".format(label, line))
    return 1 if any(problems[k] for k, _ in KINDS) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
