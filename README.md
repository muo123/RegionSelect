# 区域自选（Region Select）

![封面](region_select/thumbnail.png)

给《十字军之王 3》（Crusader Kings III）做的区域精简 mod，适配 `1.21.*`，当前版本 `1.7.0`。创意工坊 ID 是 `3846826579`。

想法很简单：开一局大图玩中原或者西欧时，世界另一边那些你几百年都不碰的地方，其实没必要跑那么多领主、封臣、廷臣和池子角色。这个 mod 让你在开局规则里勾出想玩的地方，没勾的大区每个只留 **1 个背景领主**把所有郡统一拿着；勾了的地方完全按原版来。哪天你想打过去了，照样可以宣战把地拿下来自己玩。

1.7.0 我把核心代码整个重写了一遍，不再沿用旧版 `slim_keep_*` 的规则键，改成了 `rs_keep_*`。所以如果你以前存过规则预设，这次得在规则页重新勾一下。

## 装上怎么用

仓库根目录的 `region_select/` 就是完整的成品 mod，不用自己编译。

1. 把整个仓库下载下来（GitHub 页面 **Code → Download ZIP**，解压就行），把里面的 `region_select` 文件夹复制到：
   ```text
   你的文档\Paradox Interactive\Crusader Kings III\mod\
   ```
2. 把根目录的 `region_select.mod` 也复制到同一个 `mod` 文件夹里，用记事本打开它，把最后一行 `path` 改成你电脑上的实际路径（斜杠用 `/`）：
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
3. 重启 Paradox 启动器，在播放集里勾上「区域自选」（版本号要是 `1.7.0`）。

## 开局前一定要注意的几件事

- **规则默认全是“非游玩区域”，一条不勾 = 纯原版。** 这是我有意这么定的：怕有人忘了改规则直接开局，结果全世界都被清了。所以想精简的话，进新游戏后在规则设置里把你要玩的大区改成「游玩区域」，它才会生效。全部保持默认的话，这个 mod 什么都不会动。
- **请开新档玩。** 旧存档里已经有别的政体和角色状态了，开局那套整理不会重跑，硬读旧档容易出奇怪的结果。
- **别和旧版或上游同时开。** 包括：工坊 `3846826579` 上还没更新到 1.7.0 的旧版「区域自选」、以及上游「自由选择游玩区域 (slimregions)」（`3822903624`）。虽然新版的规则键改成 `rs_keep_*` 了，但它们开局都会去改地盘和政体，两个一起跑地图会被撕碎。等工坊版更新到 1.7.0 以后，本地这份和工坊版二选一启用就行。

## 规则是怎么跑的

- **勾选的区**：原封不动，原版领主、封臣、地产、文化信仰都不碰。
- **没勾的区**：每个大区造 1 个叫 `rs_herder_government` 的自定义政体领主，给他统一持有该大区的所有郡（带男爵领一起转），其他有地产的省份都改成城堡。这个政体走的是封建机制外壳，但不吃牧群那套运算，上限拉到一万格领地，不招兵买马、不修建筑、不娶妻生子、永生、不做决议也不入派系，AI 也不会主动宣战。
- **以后想扩张**：没有白和拦截，也没有“打下来又给你收回去”的脚本。你正常宣战打赢就是你的。区外流浪者和池子角色靠改过的池子上限判定压着，不会一直刷出来。
- **性能开销**：开局只整理一次（按批次走原版 `title_and_vassal_change` 一次结算一大片，不是一郡一结算）。之后游戏里只挂了三个很轻的检查：开局入口（跑一次就不跑了）、继承时过滤（只有前任是背景领主才处理）、每年对不超过 17 个 `global_var` 直达领主的一次小清理。脚本加本地化加起来 80 KB 出头，没有旧版那种几 MB 的静态郡表。

## 18 个区域规则

规则在游戏规则页的 `game_modes` 分类下，按下面顺序排，每条都有 `_off`（非游玩区域，默认）和 `_on`（游玩区域）两档：

| 序号 | 区域 | 规则键（后面接 `_on` 或 `_off`） | 包含的法理帝国 |
|---|---|---|---|
| 01 | 西欧 | `rs_keep_west_europe` | 不列颠尼亚、法兰克、神圣罗马（也兼容日耳曼）、以西巴尼亚 |
| 02 | 北欧 | `rs_keep_north_europe` | 斯堪的纳维亚 |
| 03 | 东欧 | `rs_keep_east_europe` | 喀尔巴阡、俄罗斯、波罗的、西斯拉维亚、可萨利亚、伏尔加-乌拉尔 |
| 04 | 南欧 | `rs_keep_south_europe` | 拜占庭、意大利亚 |
| 05 | 西非 | `rs_keep_west_africa` | 几内亚、加奈姆-博尔努、马里 |
| 06 | 北非 | `rs_keep_north_africa` | 马格里布 |
| 07 | 东非 | `rs_keep_east_africa` | 阿比西尼亚、阿扎尼亚 |
| 08 | 中亚 | `rs_keep_central_asia` | 图兰、鞑靼、喀喇契丹 |
| 09 | 西亚 | `rs_keep_west_asia` | 阿拉伯、波斯 |
| 10 | 北亚 | `rs_keep_north_asia` | 西伯利亚、蒙古（也兼容吉尔吉斯汗国） |
| 11 | 南亚 | `rs_keep_south_asia` | 孟加拉、德干、拉贾斯坦 |
| 12 | 东北亚 | `rs_keep_northeast_asia` | 高丽、安东、阿穆尔 |
| 13 | 天朝 | `rs_keep_tianchao` | 中原、荆扬、梁益、岭南、雍凉 |
| 14 | 西域 | `rs_keep_e_hf_xiyu` | 汉番的西域帝国（随年份变化；没装汉番时为空） |
| 15 | 吐蕃 | `rs_keep_tibet` | 吐蕃 |
| 16 | 日本 | `rs_keep_japan` | 日本 |
| 17 | 中南半岛 | `rs_keep_indochina` | 真腊、素万那普 |
| 18 | 马来群岛 | `rs_keep_malay_archipelago` | 努山达拉、室利佛逝 |

第 14 项「西域」单独说明一下：它的判定借用了原版王国 `k_khotan` 和 `k_dzungaria` 在不同年份归属哪个法理帝国来反推，代码里不直接写 `e_hf_xiyu` 这个头衔名。所以装了汉番（`2590649416`）就能精确对上西域疆域，不装汉番也不会刷 `unknown title` 报错，只是这一块自动算 0 个郡。另外西域在 1137 年、1170 年会陆续被喀喇契丹转走，越晚开局它剩下的郡越少，这是按历史法理正常变化来的。

## 我自己怎么维护这个仓库

仓库里直接放的就是唯一一份 mod，不搞“源码目录 + 构建输出目录”两套：

```text
CrusaderKingMod/
├── region_select.mod       # 给启动器看的索引文件
├── region_select/          # 完整 mod 本体（直接改这里也行）
├── tools/                  # 想批量重新生成脚本时用的 Python 工具
├── README.md
└── .gitignore
```

平时改文字、改参数，直接改 `region_select/` 里的文件就可以。如果你想用生成器把整套脚本重新刷一遍，跑：

```powershell
python tools/build_mod.py
python tools/verify.py
```

要注意两件事：
1. `build_mod.py` 只会动仓库里的 `region_select/`，不会碰 Paradox 目录，也不会去改旁边的 `region_select.mod`。封面 `thumbnail.png` 它会保留。万一你改过 `build_mod.py` 里的 `VERSION`，记得手动把 `region_select.mod` 里的 `version=` 也改一致。
2. 它是按模板重新生成 `region_select/` 里的 txt/yml 的——如果你直接手改了里面的脚本，重跑生成器前先把你的改动同步进 `build_mod.py`，不然会被覆盖回去。

我本机测试的做法很简单：在 `文档\Paradox Interactive\Crusader Kings III\mod\` 里放一份同样的 `region_select.mod`，再建一个指向仓库 `region_select` 的目录联接（Junction）。这样从 Paradox 的 `mod` 文件夹点进去也能看到并编辑 mod 文件，但磁盘上始终只有仓库里这一份实体文件。两边都不写 `remote_file_id`，启动器就不会把它当成工坊订阅项合并掉。

### 传 GitHub 和传工坊

- **传 GitHub**：`region_select/` 和 `region_select.mod` 本来就在仓库里，跑完上面的生成和校验后直接 `git add .` / `commit` / `push` 就行。仓库里 `region_select.mod` 的 `path` 留的是我本机路径，GitHub 玩家按前面“装上怎么用”自己改一下即可。
- **传创意工坊**（更新 `3846826579`）：先跑 `python tools/build_mod.py --workshop`，它会临时给 `descriptor.mod` 加上 `remote_file_id="3846826579"`，然后去启动器上传。传完一定记得再跑一次不带参数的 `python tools/build_mod.py`，把 `remote_file_id` 去掉。

### `tools/` 里都是干嘛的

- `build_mod.py` / `gen_overrides.py`：生成全部脚本和本地化。其中 4 处覆盖原版的小块（派系免疫、禁止分封、禁止劫掠、注册政体名）是每次构建从本机原版文件里现读出来再插入守卫的，避免游戏更新后整块覆盖旧代码出问题。
- `verify.py` / `lint.py`：检查规则、本地化键、括号配平，以及有没有残留 `slim` 命名、不存在的头衔引用等。
- `make_map_cover.py`：封面生成器，用游戏本体的地图数据画色块图。只有它会用到第三方库（`numpy`、`Pillow`），其他生成和校验脚本只用 Python 3.10+ 标准库。
- `parse_dejure.py` / `dejure.json`：`dejure.json` 只用来给每个大区挑一个出生样本郡；仓库里已经带了现成的，不用重跑 `parse_dejure.py`。

默认读的原版游戏路径是 `D:/Steam/steamapps/common/Crusader Kings III/game`。换电脑的话设一下环境变量 `CK3_GAME_DIR` 指向你的 `game` 文件夹就行。如果 Windows 上敲 `python` 弹出商店占位提示，换成 `py -3` 或者 Python 的完整路径。

## 一些已知说明与致谢

- 这个版本做了完整的脚本静态校验（规则、本地化、作用域、原版覆盖块同步、花括号配平），实机跑档建议自己开新档先试两种场景：① 全不勾确认完全原版；② 只勾一个区（比如天朝）确认外面合并成不超过 17 个领主、能打下来并保留。
- 玩法最早来自工坊的 [slimregions（自由选择游玩区域）](https://steamcommunity.com/sharedfiles/filedetails/?id=3822903624)，我之前在工坊发过一版按大区拆规则的适配版。1.7.0 这版保留了它的思路，但执行代码是自己重写的，命名也全部独立成了 `rs_`。
