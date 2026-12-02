# -*- coding: utf-8 -*-
"""
新建 Mod 骨架。

用法（在游戏目录\\ModSource\\_Tools 里运行，或用 --game 指定游戏目录）：
  python new_mod.py <文件夹名> <mod-id> <中文名> <English Name> [--game 游戏目录]
例：
  python new_mod.py BetterFurnace better-furnace 熔炉改良 "Better Furnace"

生成：
  ModSource\\<文件夹名>\\<文件夹名>.cs   代码模板（IMod、Mod 设置、中英文、Harmony 补丁示例）
  ModSource\\<文件夹名>\\build.bat       用 Windows 自带 csc.exe 编译，报错写进 build_log.txt
  Mods\\<文件夹名>\\manifest.xml         GameVersions 0.46
  Mods\\<文件夹名>\\说明.txt
已存在的文件不会覆盖。
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TPL = os.path.join(HERE, 'template')


def render(path, mapping):
    s = open(path, encoding='utf-8').read()
    for k, v in mapping.items(): s = s.replace(k, v)
    return s


def write(path, text, crlf):
    if os.path.exists(path):
        print('  已存在，跳过：' + path); return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if crlf: text = text.replace('\r\n', '\n').replace('\n', '\r\n')
    with open(path, 'w', encoding='utf-8', newline='') as f: f.write(text)
    print('  已生成：' + path)


def main(argv):
    game = None
    if '--game' in argv:
        i = argv.index('--game'); game = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    if len(argv) != 4:
        print(__doc__); return 1
    folder, mod_id, zh, en = argv
    if not folder.isidentifier():
        print('文件夹名要能当 C# 命名空间用（英文字母开头，只含字母数字下划线）'); return 1
    game = game or os.path.dirname(os.path.dirname(HERE))   # _Tools 在 游戏目录\ModSource\_Tools
    if not os.path.isdir(os.path.join(game, 'Probably Stolen_Data')):
        print('找不到游戏目录（应包含 Probably Stolen_Data）：' + game + '\n请用 --game 指定'); return 1
    m = {'__FOLDER__': folder, '__MODID__': mod_id, '__NAME_ZH__': zh, '__NAME_EN__': en, '__LOGTAG__': folder}
    src = os.path.join(game, 'ModSource', folder); out = os.path.join(game, 'Mods', folder)
    write(os.path.join(src, folder + '.cs'), render(os.path.join(TPL, 'Template.cs'), m), crlf=True)
    write(os.path.join(src, 'build.bat'), render(os.path.join(TPL, 'build.bat'), m), crlf=True)
    write(os.path.join(out, 'manifest.xml'), render(os.path.join(TPL, 'manifest.xml'), m), crlf=True)
    write(os.path.join(out, '说明.txt'), render(os.path.join(TPL, '说明.txt'), m), crlf=True)
    print('完成。改好 .cs 后双击 build.bat 编译；进游戏在 Mod 菜单“审阅并启用”，然后完全重启。')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
