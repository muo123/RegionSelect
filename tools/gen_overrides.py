# -*- coding: utf-8 -*-
"""少量原版块的实时生成器（防版本腐化）。

重写后只保留 5 个必要的原版块覆盖，其余（派系三大文件、谋杀阴谋、大圣战、
头衔撤销、接待客人、旅行门控、牧地定义等）一律不再整块覆盖原版：

- immune_to_factions_trigger          -> 惰性领主免疫成为派系目标
- ai_aggressive_cb_constraints        -> AI 激进扩张类 CB 不能以惰性领主为目标（玩家不受限）
- allowed_to_be_granted_titles_by      -> 惰性领主不能分封头衔
- can_raid                             -> 惰性领主不能劫掠
- NGovernment.GOVERNMENT_TYPES         -> 注册自定义政体名

所有块每次构建从当前游戏原版读取，只注入守卫行；verify.py 校验原版每一行
都能按顺序在生成块里找到。
"""

import os
import re

VAN_GAME = os.environ.get("CK3_GAME_DIR", r"D:/Steam/steamapps/common/Crusader Kings III/game").replace("\\", "/")
VAN_COMMON = VAN_GAME.rstrip("/") + "/common"
GOV_KEY = "rs_herder_government"
CHAR_FLAG = "rs_herder"


def read(path):
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="\n") as f:
        f.write(text)


def vanilla_block(rel, key):
    text = read(os.path.join(VAN_COMMON, rel))
    m = re.search(rf"(?m)^{re.escape(key)}\s*=\s*\{{", text)
    if not m:
        raise RuntimeError(f"原版 {rel} 里找不到 {key}")
    i = text.index("{", m.start())
    depth, j = 0, i
    while j < len(text):
        ch = text[j]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                break
        j += 1
    return text[m.start():j + 1]


def insert_after_open(block, lines):
    """在开头的 `{` 之后插入行，缩进为块内容的一层 tab。"""
    idx = block.index("\n")
    head, rest = block[:idx + 1], block[idx + 1:]
    ins = "".join("\t" + ln + "\n" for ln in lines)
    return head + ins + rest


def apply(common_dir):
    # 1) 派系目标免疫 + AI 扩张类宣战禁令
    b1 = vanilla_block("scripted_triggers/00_faction_triggers.txt", "immune_to_factions_trigger")
    b1 = insert_after_open(b1, ["# RS: 惰性领主不能成为派系目标", f"NOT = {{ has_character_flag = {CHAR_FLAG} }}"])

    # ai_aggressive_cb_constraints 被 8 个主流扩张 CB（征服/法理/入侵/圣战/行政/天朝/商人等）
    # 共 20 处 valid_to_start 调用，且作用域明确提供 scope:attacker 与 scope:defender。
    # 玩家攻击时首分支直接为真，后续原版 trigger_if（limit attacker.is_ai=yes）跳过，完全放行。
    b2 = vanilla_block("scripted_triggers/00_war_and_peace_triggers.txt", "ai_aggressive_cb_constraints")
    b2 = insert_after_open(b2, [
        "# RS: 禁止 AI 对背景领主发起激进扩张类战争；玩家攻击或非背景目标走原版逻辑",
        "OR = {",
        "\tscope:attacker = { is_ai = no }",
        f"\tscope:defender ?= {{ NOT = {{ has_character_flag = {CHAR_FLAG} }} }}",
        "}",
    ])
    write(
        os.path.join(common_dir, "scripted_triggers", "region_select_vanilla_overrides.txt"),
        "# 由 gen_overrides.py 从当前原版生成；派系守卫另靠原版内建机制：\n"
        "# - 惰性领主只持伯爵领，原生 common_character_validity_trigger 的\n"
        "#   highest_held_title_tier > tier_barony 已阻止其加入/创建角色派系；\n"
        "# - 角色模板另附原版内建标记 joining_faction_block。\n\n" + b1 + "\n\n" + b2 + "\n",
    )

    # 2) 分封禁令 & 劫掠禁令（脚本规则只能整块覆盖，故实时读原版）
    r1 = vanilla_block("scripted_rules/01_grant_title_rules.txt", "allowed_to_be_granted_titles_by")
    r1 = insert_after_open(r1, [
        "NOT = {",
        "\tAND = {",
        "\t\tscope:liege ?= {",
        f"\t\t\thas_character_flag = {CHAR_FLAG}",
        "\t\t}",
        "\t\tscope:landed_title = { tier >= tier_barony }",
        "\t}",
        "}",
    ])

    r2 = vanilla_block("scripted_rules/00_rules.txt", "can_raid")
    r2 = insert_after_open(r2, [
        "trigger_if = {",
        "\tlimit = { exists = this }",
        f"\tNOT = {{ has_character_flag = {CHAR_FLAG} }}",
        "}",
    ])
    write(
        os.path.join(common_dir, "scripted_rules", "region_select_rules.txt"),
        "# 由 gen_overrides.py 从当前原版实时生成，只注入 rs_herder 守卫。\n\n" + r1 + "\n\n" + r2 + "\n",
    )

    # 3) 注册政体到 NGovernment
    ng = vanilla_block("defines/00_defines.txt", "NGovernment")
    govs = list(re.finditer(r'(?m)^(\t\t"[a-z_]+_government")$', ng))
    if not govs:
        raise RuntimeError("NGovernment.GOVERNMENT_TYPES 为空或格式变了")
    last = govs[-1]
    ng = ng[:last.end()] + f'\n\t\t"{GOV_KEY}"' + ng[last.end():]
    write(
        os.path.join(common_dir, "defines", "region_select_defines.txt"),
        "# 由 gen_overrides.py 从当前原版 NGovernment 生成，只追加自定义政体。\n\n" + ng + "\n",
    )
