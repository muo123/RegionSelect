import os, re, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "region_select",
)


def balance(path):
    depth = 0
    line_no = 0
    stack = []
    with open(path, encoding='utf-8-sig', errors='replace') as f:
        for line_no, line in enumerate(f, 1):
            # strip comments
            i = line.find('#')
            if i >= 0:
                line = line[:i]
            for ch in line:
                if ch == '{':
                    depth += 1
                    stack.append(line_no)
                elif ch == '}':
                    depth -= 1
                    if depth < 0:
                        return depth, line_no, 'negative'
                    if stack:
                        stack.pop()
    return depth, line_no, stack[:3]


ok = True
for dirpath, _, files in os.walk(ROOT):
    for fn in files:
        if not fn.endswith('.txt'):
            continue
        p = os.path.join(dirpath, fn)
        d, ln, extra = balance(p)
        if d != 0:
            ok = False
            print('UNBALANCED', os.path.relpath(p, ROOT), 'depth=', d, 'last line', ln, 'open at', extra)
print('all balanced' if ok else 'FIX NEEDED')
