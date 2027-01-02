# -*- coding: utf-8 -*-
"""区域自选 1.7.0 构建后一致性检查（针对自包含重写架构）。"""
import os
import re
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)

from build_mod import SLUGS, GOV_KEY, CHAR_FLAG, VERSION, OUT as BUILD_OUT  # noqa: E402

ROOT = sys.argv[1] if len(sys.argv) > 1 else BUILD_OUT
VAN_COMMON = os.environ.get("CK3_GAME_DIR", r"D:/Steam/steamapps/common/Crusader Kings III/game").replace("\\", "/").rstrip("/") + "/common"

FAIL = []


def read(p):
    with open(p, encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def check(cond, msg):
    if not cond:
        FAIL.append(msg)


texts = {}
for dp, _, fs in os.walk(ROOT):
    for fn in fs:
        if fn.endswith((".txt", ".yml")):
            texts[os.path.join(dp, fn)] = read(os.path.join(dp, fn))
joined = "\n".join(texts.values())


def _block_of(text, key):
    m = re.search(rf"(?m)^{re.escape(key)}\s*=\s*\{{", text)
    if not m:
        return ""
    i = text.index("{", m.start())
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[m.start():j + 1]
    return ""


# 1) 18 条规则与本地化
rules_t = read(os.path.join(ROOT, "common/game_rules/region_select_regions.txt"))
defined_rules = re.findall(r"(?m)^rs_keep_([A-Za-z0-9_]+)\s*=\s*\{", rules_t)
check(sorted(defined_rules) == sorted(SLUGS), f"规则 id 不是预期的 18 个: {defined_rules}")
check(rules_t.count("default = rs_keep_") == 18, "默认规则值数量不对")

loc_cn = read(os.path.join(ROOT, "localization/simp_chinese/region_select_l_simp_chinese.yml"))
loc_en = read(os.path.join(ROOT, "localization/english/region_select_l_english.yml"))
for lang, txt, head in (("cn", loc_cn, "l_simp_chinese:"), ("en", loc_en, "l_english:")):
    check(txt.startswith(head), f"{lang} 本地化首行语言头不对")
    for slug in SLUGS:
        for key in (f"rule_rs_keep_{slug}", f"setting_rs_keep_{slug}_on",
                    f"setting_rs_keep_{slug}_off", f"setting_rs_keep_{slug}_on_desc",
                    f"setting_rs_keep_{slug}_off_desc"):
            check(txt.count(key + ":") == 1, f"{lang} 本地化 {key} 数量不是 1")
check(GOV_KEY + ":" in loc_cn and GOV_KEY + ":" in loc_en, "缺少政体名本地化")

# 2) 文件洁净与体积预算（重写后应远小于旧版）
for dp, dn, fs in os.walk(ROOT):
    for name in dn + fs:
        low = name.lower()
        check("zz_slim" not in low and "slim_faction" not in low, f"残留旧文件: {name}")
        check(name != "region_select_docs" and name != "__pycache__", f"多余目录: {name}")
check(not os.path.isdir(os.path.join(ROOT, "common/factions")), "不应再有 common/factions 整块覆盖")
check(not os.path.isdir(os.path.join(ROOT, "events")), "不应再带停用的事件文件")
total_kb = sum(os.path.getsize(p) for p in texts) / 1024
check(total_kb < 400, f"文本总体积 {total_kb:.1f} KB 超过 400 KB 预算")

# 3) 不再有逐郡静态清单与战争白和/回收守卫
check(joined.count("change_title_holder") == 3 * len(SLUGS),
      f"change_title_holder 模板数量异常: {joined.count('change_title_holder')}")
check("slim_give_to_right_herder" not in joined, "仍在调用旧的逐郡分配函数")
check("rs_cull_pool_last" not in joined, "不应再保留会报错且有风险的池子角色批量 death 清理")
check("rs_check_holders_ready" in joined and "rs_holders_ok" in joined, "缺少领主创建成功后才执行清理的安全闸")
tr_t = read(os.path.join(ROOT, "common", "scripted_triggers", "region_select_triggers.txt"))
check("house_head" in tr_t and "is_noble_family_title = yes" in tr_t, "rs_char_kept 缺少保留区世家旁支保护")
laws_t = read(os.path.join(ROOT, "common", "laws", "region_select_succession_laws.txt"))
setup_t = read(os.path.join(ROOT, "common", "scripted_effects", "region_select_setup.txt"))
check("index = 100" in laws_t, "自定义继承法 index 应为不与原版冲突的 100")
gov_t = read(os.path.join(ROOT, "common", "governments", "region_select_governments.txt"))
check("levy_size = -1" in gov_t and "levy_reinforcement_rate = -1" in gov_t, "背景领主政体应禁用征召兵（levy_size = -1）")
war_ov_t = read(os.path.join(ROOT, "common", "scripted_triggers", "region_select_vanilla_overrides.txt"))
aicc_b = _block_of(war_ov_t, "ai_aggressive_cb_constraints")
check("scope:attacker = { is_ai = no }" in aicc_b and "has_character_flag = rs_herder" in aicc_b,
      "缺少 ai_aggressive_cb_constraints 防 AI 宣战守卫（仅拦 AI，不拦玩家）")
for m in re.finditer(r"create_character\s*=\s*\{", setup_t):
    seg = setup_t[m.start():m.start() + 500]
    check("gender_female_chance" in seg, "create_character 缺少 gender_female_chance 参数")

# 政体与继承法的完整界面本地化键（缺后缀键时游戏会显示原始键名）
for loc_rel in ("localization/simp_chinese/region_select_l_simp_chinese.yml",
                "localization/english/region_select_l_english.yml"):
    lt_text = read(os.path.join(ROOT, loc_rel))
    for need_key in (GOV_KEY, f"{GOV_KEY}_with_icon", f"{GOV_KEY}_adjective", f"{GOV_KEY}_realm",
                     f"{GOV_KEY}_desc", f"{GOV_KEY}_vassals_label", f"{GOV_KEY}_filter_option",
                     f"{GOV_KEY}_filter_option_desc", "rs_herder_succession_law",
                     "rs_herder_succession_law_subname", "rs_herder_succession_law_effects"):
        check(re.search(rf"(?m)^\s*{re.escape(need_key)}:", lt_text) is not None,
              f"{loc_rel} 缺少本地化键: {need_key}")
check("由一个" not in joined and "held by one regional holder" not in joined, "规则描述仍含冗余括号说明")
check("slim_keep" not in joined and "slim_government" not in joined, "mod 中仍残留上游 slim 命名")
check("on_war_started" not in joined and "end_war" not in joined, "不应再有开战强制白和（玩家需能攻打）")
check(not re.search(r"(?m)^on_title_gain\s*=", joined), "不应再挂全图 on_title_gain 回收守卫")

# 4) 头衔引用：全部存在，且绝不硬引用 e_hf_xiyu
lt_dir = os.path.join(VAN_COMMON, "landed_titles")
vkeys = set()
for fn in os.listdir(lt_dir):
    if fn.endswith(".txt"):
        vkeys |= set(re.findall(r"(?m)^\s*([ckedbh]_[A-Za-z0-9_\-]+)\s*=\s*\{", read(os.path.join(lt_dir, fn))))
check("title:e_hf_xiyu" not in joined, "不应硬引用汉番 title:e_hf_xiyu（会产生 unknown title 日志）")
for p, txt in texts.items():
    if not p.endswith(".txt"):
        continue
    for lineno, line in enumerate(txt.splitlines(), 1):
        code = line.split("#", 1)[0]
        for tid in re.findall(r"title:([A-Za-z0-9_\-]+)", code):
            check(tid in vkeys, f"{os.path.basename(p)}:{lineno} 引用不存在的头衔 title:{tid}")

# 5) rs_ 脚本效果/触发器调用与定义配套、on_action 已定义
defined_eff = set()
for fn in os.listdir(os.path.join(ROOT, "common/scripted_effects")):
    if fn.endswith(".txt"):
        t = read(os.path.join(ROOT, "common/scripted_effects", fn))
        defined_eff |= set(re.findall(r"(?m)^([A-Za-z0-9_]+)\s*=\s*\{", t))
defined_tri = set()
for fn in os.listdir(os.path.join(ROOT, "common/scripted_triggers")):
    if fn.endswith(".txt"):
        t = read(os.path.join(ROOT, "common/scripted_triggers", fn))
        defined_tri |= set(re.findall(r"(?m)^([A-Za-z0-9_]+)\s*=\s*\{", t))
known_calls = defined_eff | defined_tri
for m in re.finditer(r"\b(rs_[a-z0-9_]+)\s*=\s*yes\b", joined):
    name = m.group(1)
    check(name in known_calls, f"调用了未定义的 rs_ 效果/触发器: {name}")

on_actions_t = read(os.path.join(ROOT, "common/on_action/region_select_on_actions.txt"))
for name in ("rs_game_start", "rs_inheritance_guard", "rs_yearly_upkeep"):
    check(re.search(rf"(?m)^{name}\s*=\s*\{{", on_actions_t) is not None, f"on_action 未定义: {name}")

# 6) scope: 与 global_var: 引用都有定义来源
saved = set(re.findall(r"save_(?:temporary_)?scope_as\s*=\s*([A-Za-z0-9_]+)", joined))
refs = set(re.findall(r"scope:([A-Za-z0-9_]+)", joined))
ENGINE_SCOPES = {"liege", "landed_title", "title", "attacker", "defender", "target"}
check(not (refs - saved - ENGINE_SCOPES), f"有未 save 的 scope 引用: {sorted(refs - saved - ENGINE_SCOPES)}")
gset = set(re.findall(r"set_global_variable\s*=\s*\{\s*name\s*=\s*(rs_herder_[A-Za-z0-9_]+)\s+value\s*=", joined))
gref = set(re.findall(r"global_var:(rs_herder_[A-Za-z0-9_]+)", joined))
check(gref <= gset and len(gref) == len(SLUGS), f"global_var 大区领主引用异常: ref={len(gref)}, set={len(gset)}")

# 7) 0 规则兜底 & 政体关键键
rp = _block_of(read(os.path.join(ROOT, "common", "scripted_triggers", "region_select_triggers.txt")), "rs_province_kept")
check("NOT = { has_global_variable = rs_active }" in rp, "rs_province_kept 缺少 0 规则全保留兜底")
gov = read(os.path.join(ROOT, "common/governments/region_select_governments.txt"))
check("popular_opinion_add = 100" in gov and "county_opinion_add" not in gov, "政体公共舆论修正键不对")
check("government_is_herder" not in _block_of(gov, GOV_KEY), "政体不应带原版 government_is_herder 旗标")

# 8) 原版块防漂移检查（原版每行按顺序出现在生成块中）
def _norm(t):
    out = []
    for ln in re.sub(r"#.*", "", t).splitlines():
        s = re.sub(r"\s+", " ", ln).strip()
        if s:
            out.append(s)
    return out


def _subseq(sub, seq):
    it = iter(seq)
    return all(x in it for x in sub)


OVERRIDES = [
    ("scripted_triggers/region_select_vanilla_overrides.txt", "immune_to_factions_trigger", "scripted_triggers/00_faction_triggers.txt"),
    ("scripted_triggers/region_select_vanilla_overrides.txt", "ai_aggressive_cb_constraints", "scripted_triggers/00_war_and_peace_triggers.txt"),
    ("scripted_rules/region_select_rules.txt", "allowed_to_be_granted_titles_by", "scripted_rules/01_grant_title_rules.txt"),
    ("scripted_rules/region_select_rules.txt", "can_raid", "scripted_rules/00_rules.txt"),
    ("defines/region_select_defines.txt", "NGovernment", "defines/00_defines.txt"),
]
for mf, key, vf in OVERRIDES:
    vb = _norm(_block_of(read(os.path.join(VAN_COMMON, vf)), key))
    mb = _norm(_block_of(read(os.path.join(ROOT, "common", mf)), key))
    check(bool(vb) and bool(mb) and _subseq(vb, mb), f"{mf} 的 {key} 落后于当前原版")

check("number_of_characters_in_pool >= full_pool_size" in _block_of(joined, "local_pool_is_full_trigger"),
      "local_pool_is_full_trigger 丢失原版条件")

# 9) BOM 与括号配平
for p in texts:
    with open(p, "rb") as f:
        check(f.read(3) == b"\xef\xbb\xbf", f"缺少 BOM: {os.path.relpath(p, ROOT)}")
    depth = 0
    for line in read(p).splitlines():
        code = line.split("#", 1)[0]
        depth += code.count("{") - code.count("}")
    check(depth == 0, f"花括号不配平: {os.path.relpath(p, ROOT)}")

print(f"重写版校验：规则 {len(SLUGS)} 条，文本 {total_kb:.1f} KB，"
      f"change_title_holder 模板 {joined.count('change_title_holder')} 处，全局领主引用 {len(gref)} 个")
if FAIL:
    print(f"✗ {len(FAIL)} 个问题：")
    for m in FAIL[:30]:
        print("  -", m)
    sys.exit(1)
print("✓ 全部检查通过")
