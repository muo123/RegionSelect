# -*- coding: utf-8 -*-
"""区域自选 1.7.0 自包含构建器（核心重写版）。

设计目标（与使用者确认）：
1. 区外统治者使用自定义惰性政体 rs_herder_government（封建机制外壳、城堡），
   不用原版 herder_government（避免牧群开销和原版“持有超过伯爵领强制转游牧”）。
2. 每个未勾选大区只有 1 个惰性领主（最多 17 个），直接管整个大区。
3. 玩家可以主动攻打区外领地并保留战果；惰性领主 AI 不主动宣战、不抢回土地。
4. 一条规则都没勾 = 完全等同原版（rs_active 不设置，开局清理不运行）。

架构：
- 运行期按法理帝国/王国+日期判定，不生成任何静态郡名清单。
- 开局一次性批量转移：每个大区最多 1 个独立批次（外加 1 块起点郡用于换政体），
  共用 CK3 原生 title_and_vassal_change 上下文并带 take_baronies = yes。
- 开局期间 rs_initializing 守卫让所有运行期挂钩短路。
- 运行期只保留：继承守卫（极轻量 O(1) 检查）、年度 17 个 global_var 直达维护、
  local_pool_is_full_trigger 阻止区外池子生成流浪者。没有 on_title_gain 守卫。
"""
import json
import os
import re
import shutil
import sys

CK3_GAME_DIR = os.environ.get("CK3_GAME_DIR", r"D:/Steam/steamapps/common/Crusader Kings III/game").replace("\\", "/")
MOD_ID = "region_select"
MOD_NAME = "区域自选"
WORKSHOP_ID = "3846826579"
VERSION = "1.7.0"

TOOLS = os.path.dirname(os.path.abspath(__file__))
# 全机唯一一份实体 mod 目录：直接在仓库根 region_select/ 下完成全部内容生成。
# 本地启动器通过 Paradox mod 根目录的 region_select.mod 索引读取它；上传 GitHub 也直接传这一份。
OUT = os.path.join(os.path.dirname(TOOLS), MOD_ID).replace("\\", "/")

# (slug, 中文名, 英文名, 包含的帝国, 额外兼容的帝国头衔)
# 规则 slug 后缀沿用 18 个大区短名，规则键统一为 rs_keep_<slug>（本模组独立命名）。
MACROS = [
    ("west_europe", "西欧", "Western Europe",
     ["britannia", "france", "hre", "spain"], ["e_germany"]),
    ("north_europe", "北欧", "Northern Europe", ["scandinavia"], []),
    ("east_europe", "东欧", "Eastern Europe",
     ["carpathia", "russia", "wendish_empire", "west_slavia",
      "caspian-pontic_steppe", "volga-ural"], []),
    ("south_europe", "南欧", "Southern Europe", ["byzantium", "italy"], []),
    ("west_africa", "西非", "West Africa", ["guinea", "kanem_bornu", "mali"], []),
    ("north_africa", "北非", "North Africa", ["maghreb"], []),
    ("east_africa", "东非", "East Africa", ["abyssinia", "azania"], []),
    ("central_asia", "中亚", "Central Asia", ["turan", "tartaria", "kara_khitai"], []),
    ("west_asia", "西亚", "West Asia", ["arabia", "persia"], []),
    ("north_asia", "北亚", "North Asia", ["siberia", "mongolia"], ["e_kirghiz_khanate"]),
    ("south_asia", "南亚", "South Asia", ["bengal", "deccan", "rajastan"], []),
    ("northeast_asia", "东北亚", "Northeast Asia", ["goryeo", "andong", "amur"], []),
    ("tianchao", "天朝", "China Proper",
     ["zhongyuan", "jingyang", "liangyi", "lingnan", "yongliang"], []),
    ("e_hf_xiyu", "西域", "Xiyu", ["hf_xiyu"], []),
    ("tibet", "吐蕃", "Tibet", ["tibet"], []),
    ("japan", "日本", "Japan", ["japan"], []),
    ("indochina", "中南半岛", "Indochina", ["kambuja", "suvarnabhumi"], []),
    ("malay_archipelago", "马来群岛", "Malay Archipelago", ["nusantara", "srivijaya"], []),
]

SLUGS = [m[0] for m in MACROS]
CHAR_FLAG = "rs_herder"
GOV_KEY = "rs_herder_government"
LAW_KEY = "rs_herder_succession_law"


def read(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return f.read()


def write(path, text, bom=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8-sig" if bom else "utf-8", newline="\n") as f:
        f.write(text)


def vanilla_title_keys():
    """当前游戏原版 landed_titles 里实际定义的 c_/k_/e_/d_/b_ 头衔 id。"""
    lt_dir = os.path.join(CK3_GAME_DIR, "common/landed_titles")
    keys = set()
    for fn in os.listdir(lt_dir):
        if fn.endswith(".txt"):
            t = read(os.path.join(lt_dir, fn))
            keys |= set(re.findall(r"(?m)^\s*([ckedbh]_[A-Za-z0-9_\-]+)\s*=\s*\{", t))
    return keys


def pick_sample_counties():
    """给每个大区挑一个固定的原版出生样本郡（只用于新角色的出生地/文化/信仰）。"""
    data = json.load(open(os.path.join(TOOLS, "dejure.json"), encoding="utf-8"))
    vkeys = vanilla_title_keys()
    out = {}
    for slug, _, _, emps, _ in MACROS:
        want_e = {"e_" + e for e in emps}
        rows = data["1066.9.15"]
        cands = sorted(r[0] for r in rows if r[2] in want_e and r[0] in vkeys)
        if not cands:
            raise RuntimeError(f"大区 {slug} 找不到原版样本郡")
        out[slug] = cands[0]
    return out


# ---------------------------------------------------------------------------
# 规则、本地化、触发器
# ---------------------------------------------------------------------------
def build_game_rules():
    out = ["# 区域自选 1.7.0：18 条大区规则（rs_keep_* id）\n"]
    for slug, cn, en, _, _ in MACROS:
        out.append(f"""rs_keep_{slug} = {{
\tcategories = {{
\t\tgame_modes
\t}}

\tdefault = rs_keep_{slug}_off

\trs_keep_{slug}_off = {{
\t}}

\trs_keep_{slug}_on = {{
\t}}
}}
""")
    return "\n".join(out)


def build_loc(lang):
    lines = ["l_simp_chinese:" if lang == "cn" else "l_english:", ""]
    for idx, (slug, cn, en, _, _) in enumerate(MACROS, 1):
        if lang == "cn":
            members = "、".join(EMP_CN[e] for e in MACRO_EMPS[slug]) + (
                "、日耳曼" if slug == "west_europe" else "")
            if slug == "e_hf_xiyu":
                members = "西域"
            lines += [
                f' rule_rs_keep_{slug}: "{idx:02d} {cn}"',
                f' setting_rs_keep_{slug}_on: "游玩区域"',
                f' setting_rs_keep_{slug}_on_desc: "保留该大区：{members}。"',
                f' setting_rs_keep_{slug}_off: "非游玩区域"',
                f' setting_rs_keep_{slug}_off_desc: "清空该大区：{members}。"',
            ]
        else:
            members = ", ".join(EMP_EN[e] for e in MACRO_EMPS[slug]) + (
                ", Germany" if slug == "west_europe" else "")
            if slug == "e_hf_xiyu":
                members = "Xiyu"
            lines += [
                f' rule_rs_keep_{slug}: "{idx:02d} {en}"',
                f' setting_rs_keep_{slug}_on: "Playable region"',
                f' setting_rs_keep_{slug}_on_desc: "Keep this region: {members}."',
                f' setting_rs_keep_{slug}_off: "Non-playable region"',
                f' setting_rs_keep_{slug}_off_desc: "Clear this region: {members}."',
            ]
    # CK3 政体/法律在不同界面会分别读取主键、_adjective、_realm、_desc、_with_icon、_subname、_effects 等键；
    # 少配任何一个后缀键，对应界面都会直接显示原始键名。
    lines += (
        [
            f' {GOV_KEY}: "区域领主政体"',
            f' {GOV_KEY}_with_icon: "${GOV_KEY}$"',
            f' {GOV_KEY}_adjective: "区域领主"',
            f' {GOV_KEY}_realm: "领主辖区"',
            f' {GOV_KEY}_desc: "该区域领主统一持有本大区的大片领地，不主动参与扩张、外交或派系斗争。玩家仍可宣战攻打其领地。"',
            f' {GOV_KEY}_vassals_label: "领主直辖"',
            f' {GOV_KEY}_filter_option: "${GOV_KEY}$"',
            f' {GOV_KEY}_filter_option_desc: "仅显示使用区域领主政体的角色"',
            f' {LAW_KEY}: "领主继承制"',
            f' {LAW_KEY}_subname: "区域领主继承"',
            f' {LAW_KEY}_effects: "由区域领主的继承人统一继承全部领地，保持大区归属完整。"',
        ] if lang == "cn" else [
            f' {GOV_KEY}: "Regional Lordship"',
            f' {GOV_KEY}_with_icon: "${GOV_KEY}$"',
            f' {GOV_KEY}_adjective: "Regional Lord"',
            f' {GOV_KEY}_realm: "Lordship"',
            f' {GOV_KEY}_desc: "This regional lord holds all counties of the region as a background domain, without expanding, plotting factions, or waging wars. You may still declare war to conquer its lands."',
            f' {GOV_KEY}_vassals_label: "Directly held"',
            f' {GOV_KEY}_filter_option: "${GOV_KEY}$"',
            f' {GOV_KEY}_filter_option_desc: "Show only characters with Regional Lordship"',
            f' {LAW_KEY}: "Lordly Succession"',
            f' {LAW_KEY}_subname: "Regional Inheritance"',
            f' {LAW_KEY}_effects: "All holdings pass to the regional successor, keeping the macro-region intact."',
        ]
    )
    return "\n".join(lines) + "\n"


MACRO_EMPS = {slug: emps for slug, _, _, emps, _ in MACROS if emps and slug != "e_hf_xiyu"}
# 供文案使用的帝国顺序与中文/英文显示名
MACRO_EMPS["e_hf_xiyu"] = []
EMP_CN = {
    "britannia": "不列颠尼亚", "france": "法兰克", "hre": "神圣罗马", "spain": "以西巴尼亚",
    "scandinavia": "斯堪的纳维亚", "carpathia": "喀尔巴阡", "russia": "俄罗斯",
    "wendish_empire": "波罗的", "west_slavia": "西斯拉维亚",
    "caspian-pontic_steppe": "可萨利亚", "volga-ural": "伏尔加-乌拉尔",
    "byzantium": "拜占庭", "italy": "意大利亚", "guinea": "几内亚",
    "kanem_bornu": "加奈姆-博尔努", "mali": "马里", "maghreb": "马格里布",
    "abyssinia": "阿比西尼亚", "azania": "阿扎尼亚", "turan": "图兰",
    "tartaria": "鞑靼", "kara_khitai": "喀喇契丹", "arabia": "阿拉伯",
    "persia": "波斯", "siberia": "西伯利亚", "mongolia": "蒙古",
    "bengal": "般阇耶", "deccan": "达嚫", "rajastan": "罗阇萨傥那",
    "goryeo": "三韩", "andong": "安东", "amur": "阿穆尔", "zhongyuan": "中原",
    "jingyang": "荆扬", "liangyi": "梁益", "lingnan": "岭南", "yongliang": "雍凉",
    "tibet": "吐蕃", "japan": "日本", "kambuja": "甘孛智",
    "suvarnabhumi": "素万那普", "nusantara": "努山达拉", "srivijaya": "室利佛逝",
}
EMP_EN = {
    "britannia": "Britannia", "france": "Francia", "hre": "Holy Roman Empire", "spain": "Hispania",
    "scandinavia": "Scandinavia", "carpathia": "Carpathia", "russia": "Russia",
    "wendish_empire": "Baltic Empire", "west_slavia": "West Slavia",
    "caspian-pontic_steppe": "Caspian-Pontic Steppe", "volga-ural": "Volga-Ural",
    "byzantium": "Byzantium", "italy": "Italia", "guinea": "Guinea",
    "kanem_bornu": "Kanem-Bornu", "mali": "Mali", "maghreb": "Maghreb",
    "abyssinia": "Abyssinia", "azania": "Azania", "turan": "Turan",
    "tartaria": "Tartaria", "kara_khitai": "Kara Khitai", "arabia": "Arabia",
    "persia": "Persia", "siberia": "Siberia", "mongolia": "Mongolia",
    "bengal": "Bengal", "deccan": "Deccan", "rajastan": "Rajasthan",
    "goryeo": "Goryeo", "andong": "Andong", "amur": "Amur", "zhongyuan": "Zhongyuan",
    "jingyang": "Jingyang", "liangyi": "Liangyi", "lingnan": "Lingnan", "yongliang": "Yongliang",
    "tibet": "Tibet", "japan": "Japan", "kambuja": "Kambuja",
    "suvarnabhumi": "Suvarnabhumi", "nusantara": "Nusantara", "srivijaya": "Srivijaya",
}


def empire_list_for(slug):
    for s, _, _, emps, extra in MACROS:
        if s == slug:
            return ["e_" + e for e in emps] + list(extra)
    raise KeyError(slug)


def macro_geography_block(slug, indent):
    """县（county 头衔）作用域：该郡的法理地理是否属于大区 slug（不查规则）。"""
    if slug == "e_hf_xiyu":
        # 精确替代 title:e_hf_xiyu（避免未装汉番时的解析期标题报错）：
        # k_khotan 在 1137.1.1 转出西域，k_dzungaria 在 1170.6.1 转出；
        # 不装汉番时两者法理帝国分别是 e_turan / e_tartaria（守卫排除）。
        # 已对 867 / 1066 / 1136 / 1137 / 1150 / 1169 / 1170 / 1178 逐郡比对误差为 0。
        return "\n".join([
            f"{indent}OR = {{",
            f"{indent}\tAND = {{",
            f"{indent}\t\tkingdom = title:k_khotan",
            f"{indent}\t\tNOT = {{ title:k_khotan.empire = title:e_turan }}",
            f"{indent}\t\tgame_start_date < 1137.1.1",
            f"{indent}\t}}",
            f"{indent}\tAND = {{",
            f"{indent}\t\tkingdom = title:k_dzungaria",
            f"{indent}\t\tNOT = {{ title:k_dzungaria.empire = title:e_tartaria }}",
            f"{indent}\t\tgame_start_date < 1170.6.1",
            f"{indent}\t}}",
            f"{indent}}}",
        ])
    titles = empire_list_for(slug)
    if len(titles) == 1:
        return f"{indent}empire ?= title:{titles[0]}"
    lines = [f"{indent}OR = {{"]
    for t in titles:
        lines.append(f"{indent}\t empire ?= title:{t}".replace("\t ", "\t"))
    lines.append(f"{indent}}}")
    return "\n".join(lines)


def build_scripted_triggers():
    parts = [
        "# 区域自选 1.7.0：区域判定与池子控制\n"
        "# rs_county_kept 是 county 头衔作用域；rs_province_kept 是省份作用域；rs_char_kept 是角色作用域。\n"
    ]

    for slug in SLUGS:
        parts.append(f"rs_macro_{slug} = {{\n{macro_geography_block(slug, '\t')}\n}}\n")

    branches = [
        f"\t\tAND = {{\n\t\t\thas_game_rule = rs_keep_{slug}_on\n\t\t\trs_macro_{slug} = yes\n\t\t}}"
        for slug in SLUGS
    ]
    parts.append(
        "# county 头衔作用域：该区被勾选保留；未勾选任何大区时全局变量 rs_active 不存在，直接 false。\n"
        "rs_county_kept = {\n\thas_global_variable = rs_active\n\tOR = {\n"
        + "\n".join(branches)
        + "\n\t}\n}\n"
    )

    parts.append("""# 省份作用域：未启用（一条规则都没勾）时全图都算保留 -> 池子逻辑完全保持原版
rs_province_kept = {
\tOR = {
\t\tNOT = { has_global_variable = rs_active }
\t\tcounty ?= { rs_county_kept = yes }
\t}
}

# 角色作用域：玩家本人、握有保留区郡者、位于保留区者、玩家近亲/配偶/廷臣均保留
rs_char_kept = {
	OR = {
		is_ai = no
		any_held_title = {
			tier = tier_county
			NOT = { is_landless_type_title = yes }
			rs_county_kept = yes
		}
		trigger_if = {
			limit = { exists = location }
			location = { rs_province_kept = yes }
		}
		trigger_else = { always = no }
		any_close_family_member = { is_ai = no }
		any_spouse = { is_ai = no }
		liege_or_court_owner ?= { is_ai = no }
		# 保留区世家（家主持有世家头衔且本人在保留区）的家族成员一并保留，
		# 避免在区外求学/为质的旁支被杀导致 c_nf_* 世家断嗣（O(1) 家主直达，不遍历全家族）
		AND = {
			house ?= {
				house_head ?= {
					any_held_title = { is_noble_family_title = yes }
					trigger_if = {
						limit = { exists = location }
						location = { rs_province_kept = yes }
					}
					trigger_else = { always = no }
				}
			}
		}
	}
}

# 覆盖原版一行式触发器（原块仅 number_of_characters_in_pool >= full_pool_size）：
# 启用大区限制时，非保留区省份视作池子已满，不再生成/迁入池子角色。
local_pool_is_full_trigger = {
\tOR = {
\t\tnumber_of_characters_in_pool >= full_pool_size
\t\tAND = {
\t\t\thas_global_variable = rs_active
\t\t\tNOT = { rs_province_kept = yes }
\t\t}
\t}
}
""")
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# 政体、继承法、角色模板
# ---------------------------------------------------------------------------
def build_government():
    return f"""# 惰性大区领主政体：封建机制外壳 + 城堡，避免原版牧民政体的牧群和强制转游牧规则。
{GOV_KEY} = {{
\tgenerated_character_template = rs_herder_character

\tgovernment_rules = {{
\t\tcreate_cadet_branches = no
\t\trulers_should_have_dynasty = no
\t\tdynasty_named_realms = no
\t\tlegitimacy = no
\t\tallow_accolades = no
\t\tcourt_generate_spouses = no
\t\tcouncil = no
\t\tdeny_powerful_vassal = yes
\t\tredirects_wars_to_overlord = yes
\t\tbuildings = no
\t\tdistribution_trade_routes = no
\t}}

\troyal_court = none
\tprimary_holding = castle_holding
\tvalid_holdings = {{ castle_holding city_holding church_holding tribal_holding temple_citadel_holding }}
\trequired_county_holdings = {{ castle_holding }}

\tcharacter_modifier = {{
\t\tknight_limit = -100
\t\taccolades = -100
\t\tmen_at_arms_limit = -100
\t\tlevy_size = -1
\t\tlevy_reinforcement_rate = -1
\t\tdomain_limit = 10000
\t\tpopular_opinion_add = 100
\t\tmonthly_income_mult = -1
\t\tai_war_chance = -1
\t\tfertility = -1
\t}}

\tai = {{
\t\tuse_lifestyle = no
\t\tarrange_marriage = no
\t\tuse_goals = no
\t\tuse_decisions = no
\t\tuse_scripted_guis = no
\t\tuse_legends = no
\t\tperform_religious_reformation = no
\t}}

\tvassal_contract_group = feudal_vassal

\tflags = {{
\t\tgovernment_is_feudal
\t\tgovernment_is_settled
\t\tgovernment_uses_domain_limit
\t\tcannot_be_vassal_or_liege
\t}}

\tmechanic_type = feudal
\tis_mechanic_type_default = no

\tpossible_grant_vassal_governments = {{ theocracy_government ecclesiastical_government }}

\trealm_mask_offset = {{ 0.0 0.01 }}
\trealm_mask_scale = {{ 1 1 }}
}}
"""


def build_law():
    return f"""# 大区领主继承法：兜底防止引擎默认分割继承法换政体时误挂。
{LAW_KEY} = {{
\tlaw_group_type = succession_order_laws
\tindex = 100

\tcan_keep = {{ has_government = {GOV_KEY} }}
\tcan_have = {{ has_government = {GOV_KEY} }}
\tshould_start_with = {{ has_government = {GOV_KEY} }}
\tcan_remove_from_title = {{ always = no }}

\tsuccession = {{
\t\torder_of_succession = generate
\t\tpool_character_config = pool_herder_succession
\t}}

\tpotential = {{ has_government = {GOV_KEY} }}
}}
"""


def build_template():
    # 不掷随机特质/属性，创建极快；自带原版内建派系屏蔽标记 joining_faction_block。
    return f"""rs_herder_character = {{
\tage = {{ 30 50 }}
\tgender_female_chance = 50
\trandom_traits = no

\tafter_creation = {{
\t\tadd_character_flag = {CHAR_FLAG}
\t\tadd_character_flag = joining_faction_block
\t\tadd_trait = immortal
\t}}
}}
"""


# ---------------------------------------------------------------------------
# 核心效果：开局一次性处理 + 年度直达维护
# ---------------------------------------------------------------------------
def build_setup_effects(sample_counties):
    parts = ["# 区域自选 1.7.0：开局一次性背景板化（无静态郡清单、批量换手）\n"]

    # 1) 为每个未勾选大区创建一个领主并写进角色全局变量
    lines = ["rs_create_bucket_holders = {"]
    for slug in SLUGS:
        sc = sample_counties[slug]
        lines += [
            "\tif = {",
            "\t\tlimit = { NOT = { has_game_rule = rs_keep_" + slug + "_on } NOT = { exists = global_var:rs_herder_" + slug + " } }",
            "\t\tcreate_character = {",
            "\t\t\ttemplate = rs_herder_character",
            "\t\t\tgender_female_chance = 50",
            f"\t\t\tlocation = title:{sc}.title_province",
            f"\t\t\tculture = title:{sc}.title_province.culture",
            f"\t\t\tfaith = title:{sc}.title_province.faith",
            f"\t\t\trite = title:{sc}.title_province.rite",
            "\t\t\tdynasty = none",
            "\t\t\tsave_scope_as = rs_new_herder_" + slug,
            "\t\t}",
            "\t\tif = {",
            "\t\t\tlimit = { exists = scope:rs_new_herder_" + slug + " }",
            f"\t\t\tset_global_variable = {{ name = rs_herder_{slug} value = scope:rs_new_herder_{slug} }}",
            "\t\t}",
            "\t}",
        ]
    lines.append("}\n")
    parts.append("\n".join(lines))

    # 安全闸：全部未勾选大区都拿到领主后，rs_holders_ok 才保留
    check_lines = [
        "# 安全闸：只要有一个未勾选大区缺领主，后续破坏性清理一律不执行",
        "rs_check_holders_ready = {",
        "\tset_global_variable = { name = rs_holders_ok value = yes }",
    ]
    for slug in SLUGS:
        check_lines += [
            "\tif = {",
            f"\t\tlimit = {{ NOT = {{ has_game_rule = rs_keep_{slug}_on }} NOT = {{ exists = global_var:rs_herder_{slug} }} }}",
            "\t\tremove_global_variable = rs_holders_ok",
            "\t}",
        ]
    check_lines.append("}\n")
    parts.append("\n".join(check_lines))

    # 2) 一次性把非保留、非玩家郡的非城堡地产改城堡（不动玩家本人持有的男爵领）
    convert_block = '''# 把非保留郡的城堡化只做这一遍（跳过玩家亲自持有的男爵领省份）
rs_convert_nonkept_holdings = {
	every_county = {
		limit = {
			NOT = { rs_county_kept = yes }
			NOT = { holder ?= { is_ai = no } }
		}
		every_county_province = {
			if = {
				limit = {
					has_holding = yes
					NOT = { has_holding_type = castle_holding }
					NOT = { barony ?= { holder ?= { is_ai = no } } }
				}
				set_holding_type = castle_holding
			}
		}
	}
}
'''
    parts.append(convert_block)

    # 3) 每大区：起点郡 -> 换政体/独立 -> 单次上下文批量收郡 -> 政体与独立复核
    blocks = []
    tpl = '''if = {
	limit = { NOT = { has_game_rule = rs_keep___SLUG___on } exists = __GV__ }
	# 3a. 起点郡（不含玩家男爵领的干净郡，让领主有地）
	create_title_and_vassal_change = { type = granted add_claim_on_loss = no save_scope_as = __SEED_CHG__ }
	random_county = {
		limit = {
			rs_macro___SLUG__ = yes
			NOT = { rs_county_kept = yes }
			NOT = { holder ?= { is_ai = no } }
			NOT = { any_county_province = { barony ?= { holder ?= { is_ai = no } } } }
		}
		change_title_holder = {
			holder = __GV__
			change = scope:__SEED_CHG__
			take_baronies = yes
		}
	}
	resolve_title_and_vassal_change = scope:__SEED_CHG__

	# 3b. 换政体、上继承法、独立
	__GV__ = {
		if = {
			limit = { is_landed = yes }
			if = {
				limit = { liege != this }
				create_title_and_vassal_change = { type = independency add_claim_on_loss = no save_scope_as = __IND_CHG__ }
				becomes_independent = { change = scope:__IND_CHG__ }
				resolve_title_and_vassal_change = scope:__IND_CHG__
			}
			if = { limit = { NOT = { has_government = rs_herder_government } } change_government = rs_herder_government }
			if = { limit = { NOT = { has_realm_law = rs_herder_succession_law } } add_realm_law_skip_effects = rs_herder_succession_law }
		}
	}

	# 3c. 本大区其余非保留郡批量转移（含玩家男爵领的郡用 take_baronies = no 保住玩家男爵领）
	create_title_and_vassal_change = { type = granted add_claim_on_loss = no save_scope_as = __BATCH_CHG__ }
	every_county = {
		limit = {
			rs_macro___SLUG__ = yes
			NOT = { rs_county_kept = yes }
			NOT = { holder ?= { is_ai = no } }
			NOT = { holder ?= { has_character_flag = rs_herder } }
		}
		if = {
			limit = { any_county_province = { barony ?= { holder ?= { is_ai = no } } } }
			change_title_holder = { holder = __GV__ change = scope:__BATCH_CHG__ take_baronies = no }
		}
		else = {
			change_title_holder = { holder = __GV__ change = scope:__BATCH_CHG__ take_baronies = yes }
		}
	}
	resolve_title_and_vassal_change = scope:__BATCH_CHG__

	# 3d. 后置复核：保证领主仍独立、政体与继承法已生效
	__GV__ = {
		if = {
			limit = { is_landed = yes }
			if = {
				limit = { liege != this }
				create_title_and_vassal_change = { type = independency add_claim_on_loss = no save_scope_as = __IND2_CHG__ }
				becomes_independent = { change = scope:__IND2_CHG__ }
				resolve_title_and_vassal_change = scope:__IND2_CHG__
			}
			if = { limit = { NOT = { has_government = rs_herder_government } } change_government = rs_herder_government }
			if = { limit = { NOT = { has_realm_law = rs_herder_succession_law } } add_realm_law_skip_effects = rs_herder_succession_law }
		}
	}
}
'''
    for slug in SLUGS:
        block = (tpl.replace("__SLUG__", slug)
                 .replace("__GV__", "global_var:rs_herder_" + slug)
                 .replace("__SEED_CHG__", "rs_seed_change_" + slug)
                 .replace("__IND_CHG__", "rs_ind_change_" + slug)
                 .replace("__BATCH_CHG__", "rs_chg_" + slug)
                 .replace("__IND2_CHG__", "rs_ind2_change_" + slug))
        blocks.append(block)
    parts.append("rs_assign_counties_to_buckets = {\n" + "\n".join(blocks) + "}\n")

    # 4) 只销毁区外 AI 的纯公国/王国/帝国空头衔（不碰无地团/家族/domicile 特殊头衔）
    clean_block = '''# 区外纯空头衔销毁（排除 landless_type 头衔，避免触发 domicile/家族 on_title_destroyed 边缘报错）
rs_destroy_nonkept_shell_titles = {
	every_living_character = {
		limit = {
			NOT = { has_character_flag = rs_herder }
			is_ai = yes
			NOT = { rs_char_kept = yes }
		}
		save_temporary_scope_as = rs_shell_owner
		every_held_title = {
			limit = {
				tier >= tier_duchy
				NOT = { is_landless_type_title = yes }
			}
			save_temporary_scope_as = rs_shell_title
			scope:rs_shell_owner = { destroy_title = scope:rs_shell_title }
		}
	}
}

# 只清一遍区外普通存活角色：明确跳过池子角色（x_pool_character 不直接走 death）
rs_cull_outside_characters = {
	every_living_character = {
		limit = {
			is_alive = yes
			is_pool_character = no
			NOT = { has_character_flag = rs_herder }
			NOT = { rs_char_kept = yes }
		}
		death = { death_reason = death_disappearance }
	}
}
'''
    parts.append(clean_block)

    # 5) 年度直达维护（最多 17 个 global_var 直达领主，无全图角色遍历）
    upkeep = ["# 只维护我们创建的大区领主（global_var 直达）", "rs_herder_housekeeping_effect = {"]
    for slug in SLUGS:
        gv = f"global_var:rs_herder_{slug}"
        upkeep += [
            "\tif = {",
            f"\t\tlimit = {{ exists = {gv} }}",
            f"\t\t{gv} = {{",
            "\t\t\tif = { limit = { is_alive = yes gold > 0 } remove_long_term_gold = gold }",
            "\t\t\tif = {",
            "\t\t\t\tlimit = { is_alive = yes is_landed = yes }",
            "\t\t\t\tif = { limit = { NOT = { has_government = rs_herder_government } } change_government = rs_herder_government }",
            "\t\t\t\tif = { limit = { NOT = { has_realm_law = rs_herder_succession_law } } add_realm_law_skip_effects = rs_herder_succession_law }",
            "\t\t\t\tsave_temporary_scope_as = rs_upkeep_lord",
            "\t\t\t\tevery_courtier_or_guest = {",
            "\t\t\t\t\tlimit = { is_landed = no is_ai = yes NOT = { has_character_flag = rs_herder } }",
            "\t\t\t\t\thidden_effect = { move_to_pool_at = scope:rs_upkeep_lord.capital_province }",
            "\t\t\t\t}",
            "\t\t\t}",
            "\t\t}",
            "\t}",
        ]
    upkeep.append("}\n")
    parts.append("\n".join(upkeep))

    return "\n".join(parts)


def build_on_actions():
    start_or = "\n\t\t\t".join(f"has_game_rule = rs_keep_{slug}_on" for slug in SLUGS)
    return f'''# 区域自选 1.7.0：只挂 3 个 on_actions 列表（跨文件安全合并，不覆盖原版 effect）
on_game_start_after_lobby = {{
\ton_actions = {{
\t\trs_game_start
\t}}
}}

on_title_gain_inheritance = {{
\ton_actions = {{
\t\trs_inheritance_guard
\t}}
}}

yearly_global_pulse = {{
\ton_actions = {{
\t\trs_yearly_upkeep
\t}}
}}

rs_game_start = {{
\ttrigger = {{
\t\tNOT = {{ has_global_variable = rs_done }}
\t\tOR = {{
\t\t\t{start_or}
\t\t}}
\t}}
\teffect = {{
\t\tset_global_variable = {{ name = rs_initializing value = yes }}
\t\trs_create_bucket_holders = yes
\t\trs_check_holders_ready = yes
\t\t# 只有全部背景领主成功创建，才开启清理；否则保持原版世界不破坏
\t\tif = {{
\t\t\tlimit = {{ has_global_variable = rs_holders_ok }}
\t\t\tset_global_variable = {{ name = rs_active value = yes }}
\t\t\trs_convert_nonkept_holdings = yes
\t\t\trs_assign_counties_to_buckets = yes
\t\t\trs_destroy_nonkept_shell_titles = yes
\t\t\trs_cull_outside_characters = yes
\t\t\trs_herder_housekeeping_effect = yes
\t\t\tset_global_variable = {{ name = rs_done value = yes }}
\t\t}}
\t\tremove_global_variable = rs_holders_ok
\t\tremove_global_variable = rs_initializing
\t}}
}}

# 只在“AI 继承原背景领主的头衔”瞬间触发（原版仅死亡继承触发，战争征服不走这里；额外加 is_ai = yes 双保险）
rs_inheritance_guard = {{
\ttrigger = {{
\t\thas_global_variable = rs_active
\t\tNOT = {{ has_global_variable = rs_initializing }}
\t\tis_ai = yes
\t\tscope:title.tier >= tier_barony
\t\tscope:title.previous_holder ?= {{ has_character_flag = {CHAR_FLAG} }}
\t\tNOT = {{ has_character_flag = {CHAR_FLAG} }}
\t}}
\teffect = {{
\t\tadd_character_flag = {CHAR_FLAG}
\t\tadd_character_flag = joining_faction_block
\t\tif = {{ limit = {{ NOT = {{ has_trait = immortal }} }} add_trait = immortal }}
\t\tif = {{
\t\t\tlimit = {{ is_landed = yes }}
\t\t\tif = {{ limit = {{ NOT = {{ has_government = {GOV_KEY} }} }} change_government = {GOV_KEY} }}
\t\t\tif = {{ limit = {{ NOT = {{ has_realm_law = {LAW_KEY} }} }} add_realm_law_skip_effects = {LAW_KEY} }}
\t\t}}
\t}}
}}

rs_yearly_upkeep = {{
\ttrigger = {{
\t\thas_global_variable = rs_active
\t\tNOT = {{ has_global_variable = rs_initializing }}
\t}}
\teffect = {{
\t\trs_herder_housekeeping_effect = yes
\t}}
}}
'''


def build_descriptor(workshop=False):
    # 默认直接生成干净的正式发布 descriptor（正式名称、无 remote_file_id），可直接上传 GitHub。
    base = (
        f'version="{VERSION}"\n'
        'tags={\n\t"Gameplay"\n\t"Alternative History"\n}\n'
        f'name="{MOD_NAME}"\n'
        'supported_version="1.21.*"'
    )
    if workshop:
        return base + f'\nremote_file_id="{WORKSHOP_ID}"'
    return base


def main():
    workshop = "--workshop" in sys.argv[1:]
    # 从零完全自包含生成：不依赖任何外部模板目录（避免遗留旧文件和大体量静态表）。
    # 封面只保留 mod 目录里这一张：重建前读入内存，重建后写回（仓库不存第二份封面）。
    cover_bytes = None
    cover_file = os.path.join(OUT, "thumbnail.png")
    if os.path.isfile(cover_file):
        with open(cover_file, "rb") as cf:
            cover_bytes = cf.read()
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT, exist_ok=True)

    write(os.path.join(OUT, "descriptor.mod"), build_descriptor(workshop=workshop))
    write(os.path.join(OUT, "common/game_rules/region_select_regions.txt"), build_game_rules(), bom=True)
    write(os.path.join(OUT, "common/scripted_triggers/region_select_triggers.txt"), build_scripted_triggers(), bom=True)
    write(os.path.join(OUT, "common/governments/region_select_governments.txt"), build_government(), bom=True)
    write(os.path.join(OUT, "common/laws/region_select_succession_laws.txt"), build_law(), bom=True)
    write(os.path.join(OUT, "common/scripted_character_templates/region_select_templates.txt"), build_template(), bom=True)
    write(os.path.join(OUT, "common/scripted_effects/region_select_setup.txt"), build_setup_effects(pick_sample_counties()), bom=True)
    write(os.path.join(OUT, "common/on_action/region_select_on_actions.txt"), build_on_actions(), bom=True)
    write(os.path.join(OUT, "localization/simp_chinese/region_select_l_simp_chinese.yml"), build_loc("cn"), bom=True)
    write(os.path.join(OUT, "localization/english/region_select_l_english.yml"), build_loc("en"), bom=True)

    import gen_overrides
    gen_overrides.apply(os.path.join(OUT, "common"))

    if cover_bytes is not None:
        with open(os.path.join(OUT, "thumbnail.png"), "wb") as cf:
            cf.write(cover_bytes)

    # 构建期自检：所有 title:xxx 引用必须在原版 landed_titles 里定义（绝不产生标题 fetch 报错）
    vkeys = vanilla_title_keys()
    for dp, _, files in os.walk(OUT):
        for fn in files:
            if not fn.endswith(".txt"):
                continue
            p = os.path.join(dp, fn)
            for lineno, line in enumerate(read(p).splitlines(), 1):
                code = line.split("#", 1)[0]
                for tid in re.findall(r"title:([A-Za-z0-9_\-]+)", code):
                    if tid not in vkeys:
                        raise RuntimeError(f"引用了原版不存在的头衔 title:{tid} ({p}:{lineno})")

    total_bytes = sum(
        os.path.getsize(os.path.join(dp, fn))
        for dp, _, files in os.walk(OUT) for fn in files if fn.endswith((".txt", ".yml"))
    )
    n_files = sum(len(files) for _, _, files in os.walk(OUT))
    if workshop:
        print(f"[WORKSHOP 模式] descriptor.mod 带 remote_file_id={WORKSHOP_ID}，可在启动器上传更新工坊。"
              "上传完成后请重跑一次不带参数的 build_mod.py 恢复干净描述文件。")
    else:
        print("[正常模式] 仅在仓库内生成 region_select 内容，不修改 Paradox 目录或任何 .mod 索引。")
    print(f"built (clean rewrite): {OUT}")
    print(f"files={n_files}, script+loc bytes={total_bytes / 1024:.1f} KB (was ~7,000 KB)")


if __name__ == "__main__":
    main()
