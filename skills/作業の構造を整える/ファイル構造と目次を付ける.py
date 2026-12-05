# -*- coding: utf-8 -*-
"""HTML の文書に、先頭のパンくずリスト、目次のリンク、各節の末尾の「↑ 目次へ」を付ける。
決まりは、ルール【見た目】_18。

    python -X utf8 ファイル構造と目次を付ける.py "<HTMLの絶対パス>" ["<HTMLの絶対パス>" ...]
    python -X utf8 ファイル構造と目次を付ける.py --folder "<フォルダー>"     … フォルダーの中の、作業リスト以外の HTML すべて

付けるもの
1. パンくずリスト … トピック（「■第1階層_」の作業リストがある、いちばん上のフォルダー。前の名前は「■全体_」）から
   文書までの道筋を、1行で並べる。フォルダーはすべてリンクにする。作業リスト（名前が「■」で始まる HTML）が
   あるフォルダーはその作業リストへ、無いフォルダーはフォルダー自身へつなぐ。
   h1 の直後に置く。前の形の「ファイル構造」の木は、回すと消える。
2. 目次と「↑ 目次へ」 … 文書の末尾に貼る小さなスクリプトが、h2 と h3 から作る。h2 が3つ未満の文書には付かない。
   文書にすでに目次（nav）や id="top" が有るときも付かない。

何度回しても同じ形になる（印の間だけを置き換える）。
作業リスト（「■」「チェックリスト_」で始まる HTML）と、h1 の無い HTML には付けない。
"""
import html as H
import io
import os
import re
import sys

WORK = os.environ.get("CLAUDE_PROJECT_DIR", "")  # ここより上へは、たどらない。空なら、ドライブのいちばん上までたどる
S1, E1 = "<!-- パンくず:ここから -->", "<!-- パンくず:ここまで -->"
OLD1, OLDE1 = "<!-- ファイル構造:ここから -->", "<!-- ファイル構造:ここまで -->"  # 前の形の木。回すと消える
S2, E2 = "<!-- 目次と上に戻る:ここから -->", "<!-- 目次と上に戻る:ここまで -->"
NOISE = ("plantuml", "__pycache__", "node_modules", "99_AI用の記録")  # 99_AI用の記録 は、作業リストの行に無い資料の置き場（5節）
BS = chr(92)
NL = chr(10)
H1 = re.compile(r"<h1[^>]*>.*?</h1>", re.S)

CSS1 = ("<style>"
        ".bcrumb{font-size:15px;margin:0 0 24px;padding:0 0 6px;border-bottom:1px solid #cccccc}"
        ".bcrumb a{color:#0645ad}"
        ".bcrumb .here{font-weight:bold}"
        "</style>")

SCRIPT2 = """<script>
(function () {
  var d = document;
  if (d.getElementById("top") || d.querySelector("nav:not(.bcrumb):not(.ftree)")) return;
  var h2s = d.querySelectorAll("h2");
  if (h2s.length < 3) return;
  var css = d.createElement("style");
  css.textContent = ".toc{border:1px solid #999999;background:#f3fafd;padding:10px 18px;margin:0 0 24px}"
    + ".toc-title{font-weight:bold;margin:0 0 6px}"
    + ".toc ul{list-style:none;margin:0;padding-left:0}.toc ul ul{padding-left:1.6em}.toc li{margin:3px 0}"
    + ".totop{text-align:right;margin:0 0 18px}";
  d.head.appendChild(css);
  var nav = d.createElement("nav");
  nav.id = "top";
  nav.className = "toc";
  var title = d.createElement("p");
  title.className = "toc-title";
  title.textContent = "目次";
  nav.appendChild(title);
  var ul = d.createElement("ul");
  var sub = null;
  var hs = d.querySelectorAll("h2, h3");
  for (var i = 0; i < hs.length; i++) {
    var h = hs[i];
    if (!h.id) h.id = "sec" + (i + 1);
    var li = d.createElement("li");
    var a = d.createElement("a");
    a.href = "#" + h.id;
    a.textContent = h.textContent;
    li.appendChild(a);
    if (h.tagName === "H2" || !ul.lastChild) {
      ul.appendChild(li);
      sub = null;
    } else {
      if (!sub) {
        sub = d.createElement("ul");
        ul.lastChild.appendChild(sub);
      }
      sub.appendChild(li);
    }
  }
  nav.appendChild(ul);
  var anchor = d.querySelector(".ftree") || d.querySelector("h1");
  if (anchor) anchor.parentNode.insertBefore(nav, anchor.nextSibling);
  else d.body.insertBefore(nav, d.body.firstChild);
  var zoom = d.getElementById("zoom");
  for (var j = 0; j < h2s.length; j++) {
    var p = d.createElement("p");
    p.className = "totop";
    var b = d.createElement("a");
    b.href = "#top";
    b.textContent = "↑ 目次へ";
    p.appendChild(b);
    var next = h2s[j + 1];
    if (next) next.parentNode.insertBefore(p, next);
    else if (zoom) zoom.parentNode.insertBefore(p, zoom);
    else d.body.appendChild(p);
  }
})();
</script>"""


def rd(p):
    with io.open(p, encoding="utf-8", newline="") as f:
        return f.read()


def wr(p, s):
    with io.open(p, "w", encoding="utf-8", newline="") as f:
        f.write(s)


def norm(p):
    return os.path.normcase(os.path.abspath(p))


def is_checklist(n):
    return n.endswith(".html") and (n.startswith("■") or n.startswith("チェックリスト_"))


def is_top(n):
    return n.endswith(".html") and (n.startswith("■全体_") or n.startswith("■第1階層_") or n.startswith("チェックリスト_全体_"))  # ■第1階層_ は 2026-11-28 からの1階層目の名前。上へたどって、いちばん上のものを使う


def checklist_of(folder):
    """そのフォルダーの作業リストのファイル名。無ければ None。"""
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return None
    for n in names:
        if is_checklist(n) and os.path.isfile(os.path.join(folder, n)):
            return n
    return None


def topic_root(doc_dir):
    """文書から上へたどり、1階層目の作業リスト（「■第1階層_」。前の名前は「■全体_」）がある、いちばん上のフォルダー。無ければ None。"""
    stop = norm(WORK) if WORK else None
    cur = os.path.abspath(doc_dir)
    top = None
    while True:
        try:
            if any(is_top(n) for n in os.listdir(cur)):
                top = cur
        except OSError:
            pass
        parent = os.path.dirname(cur)
        if parent == cur or norm(cur) == stop:
            break
        cur = parent
    return top


def crumb_block(doc_path):
    """トピックから文書までの道筋を、1行のパンくずリストにする。作業リストのあるフォルダーはリンクにする。"""
    doc_dir = os.path.dirname(os.path.abspath(doc_path))
    root = topic_root(doc_dir)
    if not root:
        return None
    chain = []
    cur = doc_dir
    while True:
        chain.append(cur)
        if norm(cur) == norm(root):
            break
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    chain.reverse()
    parts = []
    for folder in chain:
        name = H.escape(os.path.basename(folder), quote=False)
        cl = checklist_of(folder)
        if cl:
            href = os.path.relpath(os.path.join(folder, cl), doc_dir).replace(os.sep, "/")
            tip = cl
        else:
            href = os.path.relpath(folder, doc_dir).replace(os.sep, "/")   # 作業リストが無いフォルダーは、フォルダー自身へ。ビューワーで、そのフォルダーが選ばれる
            tip = os.path.basename(folder) + BS
        parts.append('<a href="' + H.escape(href) + '" title="' + H.escape(tip) + '">' + name + "</a>")
    parts.append('<span class="here">' + H.escape(os.path.basename(doc_path), quote=False) + "</span>")
    return NL.join([S1, CSS1, '<nav class="bcrumb">' + " &rsaquo; ".join(parts) + "</nav>", E1])


def remove_before(s, start, end, nl):
    """印の間を、直前の改行ごと消す。"""
    i, j = s.find(start), s.find(end)
    if i < 0 or j < 0 or j < i:
        return s
    j += len(end)
    if i >= len(nl) and s[i - len(nl):i] == nl:
        i -= len(nl)
    return s[:i] + s[j:]


def remove_after(s, start, end, nl):
    """印の間を、直後の改行ごと消す。"""
    i, j = s.find(start), s.find(end)
    if i < 0 or j < 0 or j < i:
        return s
    j += len(end)
    if s[j:j + len(nl)] == nl:
        j += len(nl)
    return s[:i] + s[j:]


def apply(path):
    name = os.path.basename(path)
    if is_checklist(name):
        return "対象外（作業リスト）"
    s = rd(path)
    if not H1.search(s):
        return "対象外（h1 が無い）"
    nl = "\r\n" if "\r\n" in s else "\n"
    old = s
    had = S1 in s or S2 in s
    had = had or OLD1 in s
    s = remove_before(s, OLD1, OLDE1, nl)
    s = remove_before(s, S1, E1, nl)
    b = crumb_block(path)
    if b:
        m = H1.search(s)
        s = s[:m.end()] + nl + b.replace("\n", nl) + s[m.end():]
    s = remove_after(s, S2, E2, nl)
    i = s.rfind("</body>")
    if i >= 0:
        s = s[:i] + "\n".join([S2, SCRIPT2, E2]).replace("\n", nl) + nl + s[i:]
    if s == old:
        return "変更なし"
    wr(path, s)
    return "付け直した" if had else "付けた"


def collect(folder):
    out = []
    for d, ds, fs in os.walk(folder):
        ds[:] = [x for x in ds if not x.startswith((".", "_")) and x not in NOISE]
        for f in sorted(fs):
            if f.lower().endswith(".html") and not is_checklist(f):
                out.append(os.path.join(d, f))
    return out


def main(argv):
    args = argv[1:]
    if not args:
        print(__doc__)
        return 2
    bulk = args[0] == "--folder"
    files = []
    if bulk:
        for f in args[1:]:
            files += collect(f)
    else:
        files = args
    for p in files:
        if bulk and not topic_root(os.path.dirname(os.path.abspath(p))):
            continue
        print(apply(p) + ": " + p)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
