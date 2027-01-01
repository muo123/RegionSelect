"""CK3 de jure parser: build county -> duchy/kingdom/empire at given dates.

Reads vanilla landed_titles (nested hierarchy) plus mod overrides:
 - additional landed_titles files (new titles; nesting respected)
 - history/titles/*.txt dated `de_jure_liege = <title>` changes
"""
import os
import re
import sys
import json
from collections import defaultdict

GAME = os.environ.get("CK3_GAME_DIR", r"D:/Steam/steamapps/common/Crusader Kings III/game").replace("\\", "/")
_WS = os.environ.get("CK3_WORKSHOP_CONTENT", "D:/Steam/steamapps/workshop/content/1158310").replace("\\", "/").rstrip("/")
MODS = [
    _WS + "/2590649416",  # 汉番礼秩
    _WS + "/3821933886",  # 宦海浮沉
]

# CK3 1.21 的原版里既有 c_roma 这种小写名，也有 c_onega_BJA、c_BAL_anbyeon、
# c_PHI_* 这类混合大小写名；原正则只允许小写，会静默漏掉 224 个郡。
# 标题 id 匹配必须大小写不敏感（保留原大小写作为字典键）。
TITLE_RE = re.compile(r'^([bcdkeh])_([A-Za-z0-9_\-]+)$')
DATE_RE = re.compile(r'^(\d{1,4})\.(\d{1,2})\.(\d{1,2})$')
TIER_BY_LETTER = {'b': 0, 'c': 1, 'd': 2, 'k': 3, 'e': 4, 'h': 5}


def strip_comments(line):
    idx = line.find('#')
    if idx >= 0:
        line = line[:idx]
    return line.rstrip()


def read_lines(path):
    with open(path, 'r', encoding='utf-8-sig', errors='replace') as f:
        return f.readlines()


def tokenize_blocks(path):
    """Yield (depth, key, is_open) for each line, ignoring comments/values."""
    lines = read_lines(path)
    # stack of indentation widths
    result = []
    for raw in lines:
        line = strip_comments(raw)
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip('\t'))
        text = line.strip()
        m = re.match(r'^([A-Za-z0-9_\-.]+)\s*=\s*(\{)?\s*$', text)
        if m:
            result.append((indent, m.group(1), bool(m.group(2))))
        else:
            # value assignment line, e.g. "de_jure_liege = k_xia"
            m2 = re.match(r'^([A-Za-z0-9_\-]+)\s*=\s*(.+?)\s*$', text)
            if m2:
                result.append((indent, m2.group(1), False, m2.group(2)))
            else:
                result.append((indent, None, None))
    return result


def parse_landed_titles():
    """Return parent map child -> parent (de jure) from nested landed_titles.

    ★ 按**花括号**建栈，不靠缩进。原版 00_landed_titles.txt 里至少有一处
      缩进写错的块（`b_muli = {` 写在缩进 0，本该缩进 4），靠缩进建栈会
      在那里把 e_tibet 踢出栈，导致后面 5 个王国（安多/嘉绒/珞门/古格/玛域）
      全部变成「没有上级帝国」——凭空多出 92 个"无帝国"的郡。
    """
    parent = {}
    files = []
    base = os.path.join(GAME, 'common', 'landed_titles')
    for fn in sorted(os.listdir(base)):
        if fn.endswith('.txt'):
            files.append(os.path.join(base, fn))
    for mod in MODS:
        d = os.path.join(mod, 'common', 'landed_titles')
        if os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                if fn.endswith('.txt'):
                    files.append(os.path.join(d, fn))

    for path in files:
        stack = []
        for raw in read_lines(path):
            t = strip_comments(raw).strip()
            if not t:
                continue
            # 行首的连续右括号：逐层出栈
            while t.startswith('}'):
                if stack:
                    stack.pop()
                t = t[1:].strip()
            if not t:
                continue
            m = re.match(r'^([A-Za-z0-9_\-.]+)\s*=\s*\{(.*)$', t)
            if not m:
                continue                      # 值行（province = 11454 之类）不参与层级
            key, rest = m.group(1), m.group(2).strip()
            if TITLE_RE.match(key) and stack:
                parent[key] = stack[-1]
            if not rest.endswith('}'):        # 同一行内闭合的（color = { 174 4 80 }）不入栈
                stack.append(key)
    return parent


def parse_history_dejure():
    """Return list of (date_tuple, title, new_parent)."""
    changes = []
    dirs = [os.path.join(GAME, 'history', 'titles')]
    for mod in MODS:
        d = os.path.join(mod, 'history', 'titles')
        if os.path.isdir(d):
            dirs.append(d)
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith('.txt'):
                continue
            path = os.path.join(d, fn)
            stack = []
            cur_title = None
            cur_date = None
            for item in tokenize_blocks(path):
                depth, key = item[0], item[1]
                is_open = item[2] if len(item) > 2 else False
                val = item[3] if len(item) > 3 else None
                while stack and stack[-1][0] >= depth:
                    stack.pop()
                if not is_open and key == 'de_jure_liege' and val and cur_title and cur_date:
                    changes.append((cur_date, cur_title, val))
                    continue
                if key is None:
                    continue
                if is_open:
                    m = DATE_RE.match(key)
                    if m:
                        cur_date = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
                        stack.append((depth, '@date'))
                    elif TITLE_RE.match(key):
                        cur_title = key
                        cur_date = None
                        stack.append((depth, key))
                    else:
                        stack.append((depth, key))
    return changes


def resolve(title, parent, dated, date, cache):
    key = (title, date)
    if key in cache:
        return cache[key]
    cache[key] = None  # cycle guard
    par = parent.get(title)
    # dated override: latest date <= target
    best = None
    for (d, newp) in dated.get(title, []):
        if d <= date and (best is None or d > best[0]):
            best = (d, newp)
    if best:
        par = best[1]
    cache[key] = par
    return par


def chain(title, parent, dated, date, cache):
    out = []
    seen = set()
    cur = title
    while cur and cur not in seen:
        seen.add(cur)
        p = resolve(cur, parent, dated, date, cache)
        if not p:
            break
        out.append(p)
        cur = p
    return out


def main():
    parent = parse_landed_titles()
    changes = parse_history_dejure()
    dated = defaultdict(list)
    for d, t, p in changes:
        dated[t].append((d, p))

    counties = [t for t in parent if t.startswith('c_')]
    dates = [(867, 1, 1), (1066, 9, 15), (1178, 1, 1)]
    cache = {}
    report = {}
    for date in dates:
        rows = []
        for c in counties:
            anc = chain(c, parent, dated, date, cache)
            k = next((a for a in anc if a.startswith('k_')), None)
            e = next((a for a in anc if a.startswith('e_')), None)
            h = next((a for a in anc if a.startswith('h_')), None)
            rows.append((c, k, e, h, anc[:4]))
        report['%s' % ('.'.join(map(str, date)))] = rows
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dejure.json'), 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False)

    # summary
    for date, rows in report.items():
        emp = defaultdict(int)
        for c, k, e, h, anc in rows:
            emp[e or '(none)'] += 1
        print(f"== {date}: {len(rows)} counties, {len(emp)} empires")
    print("history de_jure changes:", len(changes))
    for t in ['k_xia', 'k_dali', 'k_viet', 'k_khotan', 'k_dzungaria']:
        print(t, 'parent:', parent.get(t), '| dated:', dated.get(t))


if __name__ == '__main__':
    main()
