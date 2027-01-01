# -*- coding: utf-8 -*-
"""用 CK3 真实地图数据生成封面，直接写入唯一的 region_select/thumbnail.png。

视觉语言（干净平涂版，无细碎郡界/山影/河流/图例文字）：
- 居中标题：大号中文「区域自选」+ 下方英文 Region Select + 细金线；
- 勾选的大区（默认 西欧 / 西亚 / 天朝）：每块大区一种纯色平涂，只画外轮廓线；
- 未勾选的大区：每个大区合并为一块暗色整块，腹地放古铜皇冠（代表 1 位背景领主）；
- 图片全项目只保留 mod 目录里这一张，build_mod.py 重建时会原样保留它。

运行：python make_map_cover.py
"""
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

TOOLS = os.path.dirname(os.path.abspath(__file__))
GAME = os.environ.get("CK3_GAME_DIR", r"D:/Steam/steamapps/common/Crusader Kings III/game").replace("\\", "/")

KEPT_MACROS = ["west_europe", "west_asia", "tianchao"]
# 每个示例勾选大区的纯色
KEPT_SOLID = {
    "west_europe": (204, 142, 48),    # 暖金琥珀
    "west_asia": (44, 142, 120),      # 翡翠青绿
    "tianchao": (190, 52, 40),        # 朱砂红
}
FALLBACK_SOLID = [
    (190, 52, 40), (204, 142, 48), (44, 142, 120), (84, 102, 178),
    (150, 68, 150), (196, 92, 52), (72, 148, 92), (192, 72, 112),
]

WORK_W, WORK_H = 4608, 2304
CANVAS_W, CANVAS_H = 1920, 1200

F_KAI = r"C:/Windows/Fonts/simkai.ttf"
F_SERIF_EN = r"C:/Windows/Fonts/georgiab.ttf"

CREAM = (243, 232, 208)
GOLD = (192, 150, 78)
GOLD_DIM = (146, 114, 62)

TITLE_CN = "区域自选"
TITLE_EN = "Region Select"


def parse_landed_clean():
    """干净的 (children_dict, props_dict) 嵌套解析。"""
    lt = os.path.join(GAME, "common", "landed_titles")
    tok_re = re.compile(r"[A-Za-z0-9_\-]+|\{|\}")
    top_ch, top_pr = {}, {}
    for fn in sorted(os.listdir(lt)):
        if not fn.endswith(".txt"):
            continue
        t = open(os.path.join(lt, fn), encoding="utf-8-sig", errors="replace").read()
        t = "\n".join(line.split("#", 1)[0] for line in t.splitlines())
        toks = tok_re.findall(t)
        stack = [(None, top_ch, top_pr)]
        i, n = 0, len(toks)
        while i < n:
            tok = toks[i]
            if tok == "{":
                stack.append((None, {}, {}))
                i += 1
                continue
            if tok == "}":
                key, ch, pr = stack.pop()
                if key is not None:
                    stack[-1][1][key] = (ch, pr)
                i += 1
                continue
            if i + 1 < n and toks[i + 1] == "{":
                stack.append((tok, {}, {}))
                i += 2
                continue
            if i + 1 < n and toks[i + 1] not in ("{", "}"):
                stack[-1][2][tok] = toks[i + 1]
                i += 2
                continue
            i += 1
    return top_ch


def build_macro_table(top_ch):
    sys.path.insert(0, TOOLS)
    import build_mod as bm

    slugs = list(bm.SLUGS)
    slug_idx = {s: k for k, s in enumerate(slugs)}
    emp2macro = {}
    for slug, emps in bm.MACRO_EMPS.items():
        for e in emps:
            emp2macro["e_" + e] = slug_idx[slug]
    emp2macro["e_germany"] = slug_idx["west_europe"]
    xiyu_idx = slug_idx.get("e_hf_xiyu", -1)

    max_pid = 20000
    p_macro = np.full(max_pid, -1, dtype=np.int16)
    p_land = np.zeros(max_pid, dtype=bool)

    def walk(ch_dict, anc):
        for k, (ch, pr) in ch_dict.items():
            chain = anc + [k]
            if k.startswith("b_") and "province" in pr and pr["province"].isdigit():
                pid = int(pr["province"])
                ks = [x for x in chain if x.startswith("k_")]
                es = [x for x in chain if x.startswith("e_")]
                if pid < max_pid:
                    p_land[pid] = True
                    m = -1
                    if "e_hf_xiyu" in es and (set(ks) & {"k_khotan", "k_dzungaria"}) and xiyu_idx >= 0:
                        m = xiyu_idx
                    else:
                        for e in reversed(es):
                            if e in emp2macro:
                                m = emp2macro[e]
                                break
                    p_macro[pid] = m
            walk(ch, chain)

    walk(top_ch, [])
    return slugs, p_macro, p_land


def find_interior_anchor(mask_img):
    small = mask_img.resize((max(1, mask_img.width // 8), max(1, mask_img.height // 8)), Image.Resampling.BILINEAR)
    s = small.point(lambda v: 255 if v > 110 else 0)
    cur = s
    for _ in range(18):
        nxt = cur.filter(ImageFilter.MinFilter(5))
        if np.count_nonzero(np.asarray(nxt)) < 4:
            break
        cur = nxt
    arr = np.asarray(cur) > 127
    ys, xs = np.nonzero(arr)
    if len(xs) == 0:
        ys, xs = np.nonzero(np.asarray(s) > 127)
    return float(xs.mean()) * 8, float(ys.mean()) * 8


def draw_crown(base_img, cx, cy, scale=1.0):
    S = 4
    w, h = int(56 * scale), int(44 * scale)
    tile = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    fill = (190, 154, 94, 235)
    outline = (16, 18, 24, 240)

    def P(x, y):
        return (x * S, y * S)

    body = [(9, 34), (6, 15), (19, 24), (28, 8), (37, 24), (50, 15), (47, 34)]
    d.polygon([P(x, y) for x, y in body], fill=fill, outline=outline, width=S)
    d.rounded_rectangle([P(8, 33), P(48, 39)], radius=1.5 * S, fill=fill, outline=outline, width=S)
    for px, py in [(6, 13), (28, 6), (50, 13)]:
        r = 3.0
        d.ellipse([P(px - r, py - r), P(px + r, py + r)], fill=fill, outline=outline, width=S)
    tile = tile.resize((w, h), Image.Resampling.LANCZOS)
    base_img.alpha_composite(tile, (int(cx - w / 2), int(cy - h / 2)))


def spaced_text(draw, x, y, text, font, fill, tracking=0, stroke_width=0, stroke_fill=None):
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill, stroke_width=stroke_width, stroke_fill=stroke_fill)
        x += draw.textlength(ch, font=font) + tracking


def spaced_width(draw, text, font, tracking):
    return sum(draw.textlength(c, font=font) for c in text) + tracking * max(0, len(text) - 1)


def render_one(out_path, land_px, macro_grid, crop_box):
    kept_idx = [list(kept_slugs_global).index(s) for s in KEPT_MACROS]

    # 纯色平涂
    rgb = np.zeros((WORK_H, WORK_W, 3), dtype=np.float32)
    rgb[:] = (22, 34, 48)  # 平滑深海蓝

    bg_palette = np.array([
        [60, 65, 75], [63, 68, 78], [57, 62, 72], [62, 66, 75], [59, 64, 74],
        [64, 68, 77], [56, 61, 70], [62, 65, 74], [60, 64, 72], [63, 67, 75],
        [58, 62, 71], [61, 65, 73], [57, 61, 69], [63, 67, 76], [59, 63, 71],
        [61, 64, 73], [58, 62, 70], [62, 66, 74],
    ], dtype=np.float32)
    bg_mask_px = land_px & (~np.isin(macro_grid, kept_idx))
    m_clamp = np.clip(macro_grid, 0, len(bg_palette) - 1)
    rgb[bg_mask_px] = bg_palette[m_clamp][bg_mask_px]

    kept_mask_px = land_px & (~bg_mask_px)
    for i, slug in enumerate(KEPT_MACROS):
        col = KEPT_SOLID.get(slug, FALLBACK_SOLID[i % len(FALLBACK_SOLID)])
        sel = land_px & (macro_grid == kept_slugs_global.index(slug))
        rgb[sel] = col

    # 干净外轮廓线：只画海岸线和大区界线（不画郡界）
    def diff_lr(arr):
        d = np.zeros_like(arr, dtype=bool)
        d[:, :-1] |= arr[:, :-1] != arr[:, 1:]
        d[:, 1:] |= arr[:, :-1] != arr[:, 1:]
        d[:-1, :] |= arr[:-1, :] != arr[1:, :]
        d[1:, :] |= arr[:-1, :] != arr[1:, :]
        return d

    coastline = land_px & diff_lr(land_px)
    macro_edge = land_px & diff_lr(macro_grid) & (~coastline)
    # 略加粗轮廓：向两侧膨胀 1px，保证缩小到 1920 后依然利落清晰
    rgb[macro_edge] = (24, 27, 34)
    coast_outer = coastline | (diff_lr(land_px) & (~land_px))
    rgb[coast_outer] = (11, 17, 25)

    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
    map_rgb = img.crop(crop_box).resize((CANVAS_W, CANVAS_H), Image.Resampling.LANCZOS)

    cb_w = crop_box[2] - crop_box[0]
    cb_h = crop_box[3] - crop_box[1]

    canvas = map_rgb.convert("RGBA")
    yy, xx = np.mgrid[0:CANVAS_H, 0:CANVAS_W]
    nx = (xx - CANVAS_W / 2) / (CANVAS_W / 2)
    ny = (yy - CANVAS_H / 2) / (CANVAS_H / 2)
    vig = np.clip(nx * nx * 0.50 + ny * ny * 0.60, 0, 1)
    # 居中标题背后的柔和椭圆暗晕衬底
    dx = (xx - CANVAS_W / 2) / (CANVAS_W * 0.34)
    dy = (yy - CANVAS_H * 0.50) / (CANVAS_H * 0.23)
    center_halo = np.exp(-(dx * dx + dy * dy)) * 0.78
    darken = np.clip(vig * 0.36 + center_halo, 0, 0.85)
    rgba = np.asarray(canvas, dtype=np.float32)
    rgba[..., :3] *= (1.0 - darken[..., None])
    canvas = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), "RGBA")

    # 皇冠：在源掩膜里挖掉中央标题区和四周边框安全区，让锚点自动落在安全腹地
    crown_count = 0
    crown_pos = []
    safe_top_canvas, safe_bot_canvas = 70, CANVAS_H - 70
    box_x0, box_y0, box_x1, box_y1 = 340, 355, CANVAS_W - 340, 845

    def rect_src(x0, y0, x1, y1):
        return (int(x0 * cb_w / CANVAS_W), int(y0 * cb_h / CANVAS_H),
                int(x1 * cb_w / CANVAS_W), int(y1 * cb_h / CANVAS_H))

    for k, slug in enumerate(kept_slugs_global):
        if slug in KEPT_MACROS:
            continue
        m_mask = land_px & (macro_grid == k)
        area = int(np.count_nonzero(m_mask))
        if area < 1500:
            continue
        mk_img = Image.fromarray(m_mask.astype(np.uint8) * 255, "L").crop(crop_box)
        md = ImageDraw.Draw(mk_img)
        md.rectangle(rect_src(0, 0, CANVAS_W, safe_top_canvas), fill=0)
        md.rectangle(rect_src(0, safe_bot_canvas, CANVAS_W, CANVAS_H), fill=0)
        md.rectangle(rect_src(0, 0, 60, CANVAS_H), fill=0)
        md.rectangle(rect_src(CANVAS_W - 60, 0, CANVAS_W, CANVAS_H), fill=0)
        md.rectangle(rect_src(box_x0, box_y0, box_x1, box_y1), fill=0)
        if np.count_nonzero(np.asarray(mk_img)) < 50:
            continue
        ax, ay = find_interior_anchor(mk_img)
        cx = ax * CANVAS_W / cb_w
        cy = ay * CANVAS_H / cb_h
        draw_crown(canvas, cx, cy, scale=1.05 if area > 25000 else 0.85)
        crown_pos.append((slug, cx, cy))
        crown_count += 1
    if len(crown_pos) > 1:
        min_d = min(((a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5
                    for i, a in enumerate(crown_pos) for b in crown_pos[i + 1:])
        print(f"    crowns={crown_count}, min pairwise crown dist={min_d:.0f}px")

    # 外框金线与角花
    overlay = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    m = 26
    d.rectangle([m, m, CANVAS_W - m, CANVAS_H - m], outline=(*GOLD_DIM, 170), width=2)
    m2 = 34
    d.rectangle([m2, m2, CANVAS_W - m2, CANVAS_H - m2], outline=(*GOLD_DIM, 90), width=1)
    for cx, cy, sx, sy in [(m, m, 1, 1), (CANVAS_W - m, m, -1, 1), (m, CANVAS_H - m, 1, -1), (CANVAS_W - m, CANVAS_H - m, -1, -1)]:
        d.line([cx, cy + sy * 46, cx, cy, cx + sx * 46, cy], fill=(*GOLD, 230), width=4)
    canvas = Image.alpha_composite(canvas, overlay)

    # 标题：大号中文主标题 + 下方英文翻译小标题 + 金线框（小尺寸缩略图下也清晰）
    f_title = ImageFont.truetype(F_KAI, 250)
    f_sub = ImageFont.truetype(F_SERIF_EN, 56)
    tracking = 30
    shadow_layer = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow_layer)
    tw = spaced_width(sd, TITLE_CN, f_title, tracking)
    tx = (CANVAS_W - tw) / 2
    ty = 404
    spaced_text(sd, tx + 5, ty + 10, TITLE_CN, f_title, (0, 0, 0, 240), tracking,
                stroke_width=6, stroke_fill=(0, 0, 0, 240))
    en_tw = spaced_width(sd, TITLE_EN, f_sub, 6)
    en_x = (CANVAS_W - en_tw) / 2
    en_y = 690
    sd.text((en_x + 3, en_y + 4), TITLE_EN, font=f_sub, fill=(0, 0, 0, 230), stroke_width=3, stroke_fill=(0, 0, 0, 230))
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(10))
    canvas = Image.alpha_composite(canvas, shadow_layer)

    d = ImageDraw.Draw(canvas)
    spaced_text(d, tx, ty, TITLE_CN, f_title, CREAM, tracking, stroke_width=2, stroke_fill=(36, 24, 12))
    # 英文副标题居中（tracking=6 逐字绘制）
    ex = en_x
    for ch in TITLE_EN:
        d.text((ex, en_y), ch, font=f_sub, fill=(228, 198, 134), stroke_width=1, stroke_fill=(24, 18, 8))
        ex += d.textlength(ch, font=f_sub) + 6

    line_y = 788
    rule_half = int(tw * 0.58)
    cx_mid = CANVAS_W // 2
    for dy, alpha, w in [(0, 210, 2), (7, 120, 1)]:
        d.line([(cx_mid - rule_half, line_y + dy), (cx_mid + rule_half, line_y + dy)], fill=(*GOLD, alpha), width=w)
    d.polygon([(cx_mid, line_y - 8), (cx_mid + 10, line_y), (cx_mid, line_y + 8), (cx_mid - 10, line_y)], fill=(*GOLD, 235))
    for sx in (cx_mid - rule_half, cx_mid + rule_half):
        d.ellipse([sx - 4, line_y - 4, sx + 4, line_y + 4], fill=(*GOLD, 230))

    assert tw < CANVAS_W - 200, "标题过宽"
    canvas.convert("RGB").save(out_path, "PNG", optimize=True)
    return crown_count


if __name__ == "__main__":
    print("解析法理与省份映射 ...")
    top_ch = parse_landed_clean()
    kept_slugs_global, p_macro, p_land = build_macro_table(top_ch)

    prov = Image.open(os.path.join(GAME, "map_data", "provinces.png")).convert("RGB").resize(
        (WORK_W, WORK_H), Image.Resampling.NEAREST)
    px = np.asarray(prov, dtype=np.int32)
    lut = np.full(256 * 256 * 256, -1, dtype=np.int32)
    with open(os.path.join(GAME, "map_data", "definition.csv"), encoding="latin-1") as f:
        for line in f:
            parts = line.strip().split(";")
            if len(parts) < 4 or not parts[0].isdigit():
                continue
            r, g, b = int(parts[1]), int(parts[2]), int(parts[3])
            pid = int(parts[0])
            if r < 256 and g < 256 and b < 256 and pid < len(p_macro):
                lut[(r << 16) | (g << 8) | b] = pid
    pid_grid = lut[(px[..., 0] << 16) | (px[..., 1] << 8) | px[..., 2]]
    valid_pid = (pid_grid >= 0) & (pid_grid < len(p_macro))
    pid_clamped = np.clip(pid_grid, 0, len(p_macro) - 1)
    land_px = valid_pid & p_land[pid_clamped]
    macro_grid = p_macro[pid_clamped]

    # 计算世界裁框
    ys, xs = np.nonzero(land_px)
    x0, x1 = np.percentile(xs, [0.5, 99.6])
    y0, y1 = np.percentile(ys, [0.2, 99.0])
    pad_x, pad_y = (x1 - x0) * 0.035, (y1 - y0) * 0.05
    cb = [int(max(0, x0 - pad_x)), int(max(0, y0 - pad_y)), int(min(WORK_W, x1 + pad_x)), int(min(WORK_H, y1 + pad_y))]
    cw, ch = cb[2] - cb[0], cb[3] - cb[1]
    target_ratio = CANVAS_W / CANVAS_H
    if cw / ch > target_ratio:
        nh = int(cw / target_ratio)
        extra = nh - ch
        cb = (cb[0], max(0, cb[1] - extra // 2), cb[2], min(WORK_H, cb[3] + (extra - extra // 2)))
    else:
        nw = int(ch * target_ratio)
        extra = nw - cw
        cb = (max(0, cb[0] - extra // 2), cb[1], min(WORK_W, cb[2] + (extra - extra // 2)), cb[3])

    import build_mod as bm
    out = os.path.join(bm.OUT, "thumbnail.png")
    nc = render_one(out, land_px, macro_grid, cb)
    print(f"wrote single cover -> {out} (crowns={nc})")
