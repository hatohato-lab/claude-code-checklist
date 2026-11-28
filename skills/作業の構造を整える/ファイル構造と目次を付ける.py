# -*- coding: utf-8 -*-
"""HTML の文書に、先頭の「ファイル構造」、目次のリンク、各節の末尾の「↑ 目次へ」を付ける。

    python -X utf8 ファイル構造と目次を付ける.py "<HTMLの絶対パス>" ["<HTMLの絶対パス>" ...]
    python -X utf8 ファイル構造と目次を付ける.py --folder "<フォルダー>"     … フォルダーの中の、作業リスト以外の HTML すべて

付けるもの
1. ファイル構造 … 文書が入っているトピック（「■第1階層_」の作業リストがある、いちばん上のフォルダー。前の名前は「■全体_」）の、
   フォルダーの構造。作業リスト（名前が「■」で始まる HTML）があるフォルダーには、そこへのリンクを付ける。
   文書が入っているフォルダーに印を付ける。h1 の直後に置く。
2. 目次と「↑ 目次へ」 … 文書の末尾に貼る小さなスクリプトが、h2 と h3 から作る。h2 が3つ未満の文書には付かない。
   文書にすでに目次（nav）や id="top" が有るときも付かない。

何度回しても同じ形になる（印の間だけを置き換える）。
作業リスト（「■」「チェックリスト_」で始まる HTML）と、h1 の無い HTML には付けない。
"""
import datetime
import html as H
import importlib.util
import io
import os
import re
import sys

# 作業リストの状態は、点検スクリプトと同じ読み方と合わせ方で決める（決まりを2か所に書かない）
_spec = importlib.util.spec_from_file_location(
    "tenken", os.path.join(os.path.dirname(os.path.abspath(__file__)), "作業リストを点検する.py"))
_tenken = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_tenken)
MARK = {"完了": ("完", "done"), "作業中": ("作", "doing"), "判断待ち": ("判", "wait"), "未着手": ("未", "todo")}

WORK = os.environ.get("CLAUDE_PROJECT_DIR", "")  # ここより上へは、たどらない。空なら、ドライブのいちばん上までたどる
S1, E1 = "<!-- ファイル構造:ここから -->", "<!-- ファイル構造:ここまで -->"
S2, E2 = "<!-- 目次と上に戻る:ここから -->", "<!-- 目次と上に戻る:ここまで -->"
KIND = ("調査", "計画書", "設計書", "手順書")        # 行ごとの文書を入れる種類のフォルダー（構造には出さない。文書がある所だけ出す）
NOISE = ("plantuml", "__pycache__", "node_modules", "99_AI用の記録")  # 99_AI用の記録 は、作業リストの行に無い資料の置き場（5節）
BS = chr(92)
H1 = re.compile(r"<h1[^>]*>.*?</h1>", re.S)

CSS1 = ("<style>"
        ".ftree{border:1px solid #999999;background:#f3fafd;padding:10px 18px;margin:0 0 24px;line-height:1.6}"
        ".ftree-title{font-weight:bold;margin:0 0 6px}"
        ".ftree ul{list-style:none;margin:0;padding-left:1.5em;border-left:1px solid #7fb3dc}"
        ".ftree>ul{padding-left:0;border-left:0}"
        ".ftree li{margin:1px 0}"
        ".ftree .here{font-weight:bold}"
        ".ftree-note{margin:8px 0 0}"
        ".ftree .st{font-weight:bold;margin-left:4px}"
        ".ftree .st.done{color:#006400}"
        ".ftree .st.wait{color:#c00000}"
        ".ftree .st.todo{font-weight:normal}"
        ".ftree .ts{margin-left:6px}"
        "</style>")

SCRIPT2 = """<script>
(function () {
  var d = document;
  if (d.getElementById("top") || d.querySelector("nav:not(.ftree)")) return;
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


def kid_names(folder, chain):
    out = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return out
    for n in names:
        p = os.path.join(folder, n)
        if not os.path.isdir(p):
            continue
        if n.startswith((".", "_")) or n in NOISE:
            continue
        if n in KIND and norm(p) not in chain:
            continue
        out.append(n)
    return out


def build(folder, depth, chain):
    """残すフォルダー: 最上位の直下すべて、作業リストがあるもの、残す子孫があるもの、文書までの道筋にあるもの。"""
    nodes = []
    for n in kid_names(folder, chain):
        p = os.path.join(folder, n)
        kids = build(p, depth + 1, chain)
        if depth == 0 or checklist_of(p) or kids or norm(p) in chain:
            nodes.append((n, p, kids))
    return nodes


def li(name, path, kids, doc_dir, doc_name):
    cl = checklist_of(path)
    here = norm(path) == norm(doc_dir)
    s = '<li><span class="fn' + (" here" if here else "") + '">' + H.escape(name + BS, quote=False) + "</span>"
    if cl:
        href = os.path.relpath(os.path.join(path, cl), doc_dir).replace(os.sep, "/")
        s += ' <a href="' + H.escape(href) + '" title="' + H.escape(cl) + '">■作業リスト</a>'
        rows, _links = _tenken.read(os.path.join(path, cl))
        st = _tenken.combine([r["state"] for r in rows])
        ch, cls = MARK.get(st, ("？", "todo"))
        s += ' <span class="st ' + cls + '" title="' + H.escape(st) + '">' + ch + "</span>"
        mt = datetime.datetime.fromtimestamp(os.path.getmtime(os.path.join(path, cl)))
        s += ' <span class="ts">' + mt.strftime("%Y-%m-%d %H:%M") + "</span>"
    if here:
        s += ' <span class="here">← この文書（' + H.escape(doc_name, quote=False) + "）はここ</span>"
    if kids:
        s += "<ul>" + "".join(li(n, p, k, doc_dir, doc_name) for n, p, k in kids) + "</ul>"
    return s + "</li>"


def tree_block(doc_path):
    doc_dir = os.path.dirname(os.path.abspath(doc_path))
    root = topic_root(doc_dir)
    if not root:
        return None
    chain = set()
    cur = doc_dir
    while True:
        chain.add(norm(cur))
        if norm(cur) == norm(root):
            break
        cur = os.path.dirname(cur)
    nodes = build(root, 0, chain)
    inner = li(os.path.basename(root), root, nodes, doc_dir, os.path.basename(doc_path))
    return "\n".join([
        S1, CSS1, '<nav class="ftree">',
        '<p class="ftree-title">ファイル構造（フォルダーと、そのフォルダーの作業リスト）</p>',
        "<ul>" + inner + "</ul>",
        '<p class="ftree-note">「■作業リスト」が、そのフォルダーの作業リスト。クリックすると開く。'
        '後ろの1文字は、その作業リストの状態（完＝完了、作＝作業中、判＝判断待ち、未＝未着手）。'
        'その後ろの日時は、その作業リストを最後に直した日時。</p>',
        "</nav>", E1])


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
    s = remove_before(s, S1, E1, nl)
    b = tree_block(path)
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
