# 由 text_data.py 生成 Localization/zh.csv、en.csv，以及项目文档 11 的正文
import importlib.util, os, sys
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('t', os.path.join(here, 'text_data.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
game_mod = os.path.normpath(os.path.join(here, '..', '..', 'Mods', 'LunSirPromotion'))
out = os.path.join(game_mod if os.path.isdir(game_mod) else os.path.join(here, 'mod'), 'Localization'); os.makedirs(out, exist_ok=True)
def q(v): return '"' + v.replace('"', '""') + '"'
for lang, idx in (('zh', 1), ('en', 2)):
    with open(os.path.join(out, lang + '.csv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('# LunSir Promotion - ' + lang + '\n')
        for g, es in t.GROUPS:
            f.write('# ' + g + '\n')
            for e in es: f.write(e[0] + ',' + q(e[idx]) + '\n')
md = ["# 「伦Sir的升迁之路」Mod 文本（中英对照）", "",
      "状态：全部台词 2026-11-07 用户确认（⑩⑪ 为后加，规则已定）。英文语气对照原作伦警官英文台词（口头禅“祝你一切安全” = Have a secure shift.；物品名、纯度等级名用游戏官方英文）。`{0}`/`{1}` 由程序填入；`\\n` 为换行。",
      "源数据：Mod 源码目录 `text_data.py`（生成 `Localization/zh.csv`、`en.csv`，格式：每行 `键,\"文本\"`，`#` 开头为注释）。机制与时间线见 `10_伦警官剧情与Mod规划.md`。", ""]
for g, es in t.GROUPS:
    md += ["## " + g, "", "| 键 | 中文 | English |", "|---|---|---|"]
    for k, z, e in es:
        md.append("| %s | %s | %s |" % (k, z.replace('|', '\\|'), e.replace('|', '\\|')))
    md.append("")
open(os.path.join(here, 'doc11.md'), 'w', encoding='utf-8').write('\n'.join(md))
print('ok')
