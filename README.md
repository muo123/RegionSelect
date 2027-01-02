# 区域自选（Region Select）

![封面](region_select/thumbnail.png)

**版本**：1.7.0 ｜ **支持游戏**：《十字军之王 3》（Crusader Kings III）`1.21.*` ｜ **创意工坊 ID**：[`3846826579`](https://steamcommunity.com/sharedfiles/filedetails/?id=3846826579)

「区域自选」是一个用来精简非游玩区域开销的 CK3 mod。你在开局规则里勾选想玩的区域，没勾选的大区会在开局时合并交给少数几个**惰性背景领主**统一持有，大幅减少地图其他部分的封臣、廷臣、池子角色和 AI 计算量；已经勾选的区域则完全保持原版体验。

> **English Summary**: *Region Select* lets you pick which parts of the map stay fully playable at game start. Every macro-region left unselected is merged into a single large realm held by an inert background ruler (custom castle-based `Regional Lordship` government: immortal, non-expanding, no factions, no raids, no decisions). You can conquer background land by war and keep it — there is no forced white peace and no territory reclamation. If none of the 18 region rules is set to `Playable region`, the mod does nothing and the world stays completely vanilla. Built for CK3 `1.21.*` (about 110 KB of script and localization, no static runtime county lists).

## 特点

- **一个大区 1 个领主**：每个未勾选大区最多只生成 1 位背景领主（最多 17 位），政体为自定义的 `rs_herder_government`（封建机制外壳、城堡地产、无牧群计算、永生、不扩张、不入派系、不做决议，政体自带兵员上限削减但仍可能有少量残余兵力，征服时请正常派兵）。
- **勾选区零干预**：保留区域的领主、封臣、地产、文化与信仰均维持原版逻辑，不触发清理或政体转换。
- **全不勾 = 原版**：18 条区域规则默认全部为「非游玩区域」（`_off`）。一条都不勾时模组完全不执行清理，世界与原版一致。
- **自由征服**：玩家可以主动对区外宣战并保留打下的土地。没有强制白和或领土回收脚本，背景领主 AI 不会主动进攻或抢回土地；主流扩张类战争 CB 禁止 AI 以背景领主为目标（防 AI 蚕食背景区，不拦玩家）。背景领主兵力不做“绝对归零”保证（政体上的比例削减无法稳定清零地产残余征召，相关零征召兵尝试已撤回）。
- **安全闸与玩家保护**：全部应创建的背景领主成功生成后才开始整理领地（否则保持原样不动）。玩家本人、玩家直接持有的土地与男爵领、玩家的近亲与配偶、玩家直辖宫廷成员均受保护，不会被区外清理误伤。
- **贵族世家友好**：保留区域内的世家头衔（如日本 `c_nf_*` 贵族家族头衔）及其继承结构不被触碰；家主位于保留区的世家旁支成员即便在区外求学或做客，也会被豁免清人以免世家断嗣。
- **轻量运行**：运行期按法理帝国动态判定，不含静态郡名清单；所有脚本与本地化合计约 110 KB（早期版本约 7 MB）。开局按批次统一换手结算，后续仅保留极轻量的继承过滤和每年针对背景领主的少量维护。
- **汉番友好**：支持汉番的西域法理疆域，且未安装汉番时也不会产生 `unknown title` 报错。

## 安装方法

仓库根目录的 `region_select/` 是完整的成品模组，不需要自行编译。

1. 下载本仓库（GitHub 页面 **Code → Download ZIP**，解压；或 `git clone`）。
2. 将 `region_select` 文件夹复制到本机的 Paradox `mod` 目录：
   ```text
   你的文档\Paradox Interactive\Crusader Kings III\mod\region_select
   ```
3. 将仓库根目录的 `region_select.mod` 也复制到该 `mod` 目录，用记事本打开它，把最后一行的 `path` 修改为你本机的实际路径（使用正斜杠 `/`）：
   ```text
   version="1.7.0"
   tags={
       "Gameplay"
       "Alternative History"
   }
   name="区域自选"
   supported_version="1.21.*"
   path="C:/Users/你的用户名/Documents/Paradox Interactive/Crusader Kings III/mod/region_select"
   ```
4. 重启 Paradox 启动器，在播放集中启用「区域自选」（确认版本号为 `1.7.0`）。

## 使用须知

1. **记得勾选要玩的区域**：18 条规则默认全是「非游玩区域」。进入新游戏准备界面后，在「游戏规则」（Game Rules，`game_modes` 分组）里把想玩的大区设为「游玩区域」才会精简；**必须至少设一条「游玩区域」**，18 条全部保持默认（全是「非游玩区域」）时本局为纯原版世界。
2. **请开新存档**：本 mod 只在开局执行一次区域整理，不适用于直接加载旧存档。
3. **请勿同时启用以下冲突模组**：
   - 创意工坊 `3846826579` 的旧版「区域自选」（尚未更新到 1.7.0 的 1.6.x 版本）。本地版与更新后的工坊版请二选一启用。
   - 上游「自由选择游玩区域 (slimregions)」（工坊 ID `3822903624`）。
   虽然 1.7.0 的规则键（`rs_keep_*`）已与旧版区分，但这些模组都会改写开局领地和政体，同时启用会导致地图归属错乱。

## 区域规则列表

规则键均为 `rs_keep_<区域>`，在规则界面显示的中文名称如下，选项为「游玩区域」（`_on`）或「非游玩区域」（`_off`）：

| 序号 | 规则名称 | 规则键 | 涵盖的法理帝国 |
|---|---|---|---|
| 01 | 西欧 | `rs_keep_west_europe` | 不列颠尼亚、法兰克、神圣罗马（兼容日耳曼）、以西巴尼亚 |
| 02 | 北欧 | `rs_keep_north_europe` | 斯堪的纳维亚 |
| 03 | 东欧 | `rs_keep_east_europe` | 喀尔巴阡、俄罗斯、波罗的、西斯拉维亚、可萨利亚、伏尔加-乌拉尔 |
| 04 | 南欧 | `rs_keep_south_europe` | 拜占庭、意大利亚 |
| 05 | 西非 | `rs_keep_west_africa` | 几内亚、加奈姆-博尔努、马里 |
| 06 | 北非 | `rs_keep_north_africa` | 马格里布 |
| 07 | 东非 | `rs_keep_east_africa` | 阿比西尼亚、阿扎尼亚 |
| 08 | 中亚 | `rs_keep_central_asia` | 图兰、鞑靼、喀喇契丹 |
| 09 | 西亚 | `rs_keep_west_asia` | 阿拉伯、波斯 |
| 10 | 北亚 | `rs_keep_north_asia` | 西伯利亚、蒙古（兼容吉尔吉斯汗国） |
| 11 | 南亚 | `rs_keep_south_asia` | 孟加拉、德干、拉贾斯坦 |
| 12 | 东北亚 | `rs_keep_northeast_asia` | 高丽、安东、阿穆尔 |
| 13 | 天朝 | `rs_keep_tianchao` | 中原、荆扬、梁益、岭南、雍凉 |
| 14 | 西域 | `rs_keep_e_hf_xiyu` | 汉番西域法理帝国（按开局年份锁定，未装汉番时为空） |
| 15 | 吐蕃 | `rs_keep_tibet` | 吐蕃 |
| 16 | 日本 | `rs_keep_japan` | 日本 |
| 17 | 中南半岛 | `rs_keep_indochina` | 真腊、素万那普 |
| 18 | 马来群岛 | `rs_keep_malay_archipelago` | 努山达拉、室利佛逝 |

### 关于「西域」的判定

第 14 项西域不直接引用汉番新增的头衔 `e_hf_xiyu`，而是通过原版王国 `k_khotan`、`k_dzungaria` 在不同年份对应的法理帝国关系加日期条件来判定：

- **未安装汉番**：这两个王国在原版中始终归属于图兰 / 鞑靼，因此西域判定恒为 0 郡，也不会报未知头衔错误。
- **安装了汉番**（工坊 ID `2590649416`）：判定与西域法理疆域精确一致。西域范围按**开局年份**（`game_start_date`）锁定：1137 年、1170 年两个历史节点用于确定开局时各王国的归属，开局后即便游戏时间跨过这些年份，已判定为保留或清空的大区归属也不会中途漂移。

## 技术结构简述

模组文件位于 `region_select/`：

- `common/game_rules/region_select_regions.txt`：18 条开局规则定义。
- `common/governments/region_select_governments.txt`：自定义背景领主政体 `rs_herder_government` 及配套继承法。
- `common/scripted_triggers/`：区域归属判定（`rs_macro_*`、`rs_county_kept`）、角色保留判定与原版池子上限触发器的轻量覆盖。
- `common/scripted_effects/` 与 `common/on_action/`：领主创建安全闸、开局一次性背景板化流程、继承守卫和年度维护，仅挂载 `on_game_start_after_lobby`、`on_title_gain_inheritance`、`yearly_global_pulse` 三个 on_actions 列表（跨文件合并，不覆盖原版 effect）。
- 原版小块覆盖（由 `gen_overrides.py` 从当前原版实时提取并注入守卫，共 5 块）：派系目标免疫与禁止 AI 扩张类宣战（`common/scripted_triggers/region_select_vanilla_overrides.txt`）、禁止分封与禁止劫掠（`common/scripted_rules/`）、政体注册（`common/defines/`），避免大块覆盖原版文件造成版本兼容问题。

## 开发与重新构建

仓库中的 `tools/` 提供 Python 构建与校验工具，构建结果**直接生成在仓库内的 `region_select/` 目录**，不会修改 Paradox 目录或 `region_select.mod`。

```powershell
python tools/build_mod.py     # 一键自包含构建全部脚本/本地化与守卫覆盖（自动调用 gen_overrides、保留现有封面、自检头衔引用）
python tools/verify.py        # 校验规则、本地化、作用域与关键安全回归项
python tools/lint.py          # 花括号配对静态检查（默认直接检查 build_mod 输出目录）
```

- **版本号同步**：`build_mod.py` 顶部的 `VERSION` 与根目录 `region_select.mod` 中的 `version` 需保持一致；默认生成的 `descriptor.mod` 不带 `remote_file_id`。
- **上传创意工坊**：运行 `python tools/build_mod.py --workshop` 会在 `region_select/descriptor.mod` 中写入 `remote_file_id="3846826579"`，供启动器上传使用；上传完成后若需恢复干净发布形态，运行一次不带参数的 `python tools/build_mod.py` 即可去掉 `remote_file_id`。请勿把带 `remote_file_id` 的 `descriptor.mod` 提交进公开仓库。
- **路径配置**：构建器默认从 `D:/Steam/steamapps/common/Crusader Kings III/game` 读取原版数据，可通过环境变量 `CK3_GAME_DIR` 指定其他安装位置的 `game` 目录。
- **工具与依赖说明**：`build_mod.py`（主构建入口）、`gen_overrides.py`（由主构建自动调用的原版守卫提取模块，无需单独运行）、`verify.py`、`lint.py` 仅依赖 Python 3.10+ 标准库；`make_map_cover.py`（封面生成）额外需要 `numpy` 与 `Pillow`；`parse_dejure.py` 仅用于离线更新 `tools/dejure.json`（仓库已附带，日常无需运行）。若系统 `python` 命令被商店占位符占用，请改用 `py -3` 或 Python 完整路径。

## 致谢

玩法思路源自创意工坊模组 [自由选择游玩区域 (slimregions)](https://steamcommunity.com/sharedfiles/filedetails/?id=3822903624)（ID `3822903624`）。1.7.0 版本在保留其区域精简思路的基础上，对执行架构与脚本进行了完全重写，并使用独立的 `rs_` 命名空间。
