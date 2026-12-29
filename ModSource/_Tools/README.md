# 深空当铺 Mod 开发工具箱

放在 `游戏目录\ModSource\_Tools\`（**不要**放进 `Mods`，扫描器会拒绝里面的脚本）。
全部是纯 Python 3（3.7 以上），不需要 pip 安装任何包；电脑上用 miniconda 的 python 即可，Claude 的云端环境也能直接跑。

| 文件 | 用途 |
|---|---|
| `pstool.py` | 查游戏代码：找类型、看签名、反汇编、查谁调用、Mod 兼容性检查 |
| `il.py` | 底层 .NET 程序集读取库（pstool 用它；也可以 `import il` 自己写脚本） |
| `loctool.py` | 读游戏本地化表：按键名/文字查中英文、导出整张对照表 |
| `new_mod.py` + `template\` | 一条命令生成新 Mod 的骨架（.cs、build.bat、manifest.xml、说明.txt） |
| `check_mods.bat` | 双击：检查 Mods 文件夹里所有 Mod 在当前游戏版本下是否还能用 |

## 1. pstool.py —— 查游戏代码

默认读 `D:\Steam\steamapps\common\Probably Stolen\Probably Stolen_Data\Managed\Assembly-CSharp.dll`，别的位置用 `--dll 路径`（或设环境变量 `PS_DLL`）。

```
python pstool.py find Evapor                      # 名字里带 Evapor 的类型
python pstool.py type MachineEvaporator           # 基类、字段（含常量值）、所有方法签名
python pstool.py type MachineEvaporator --dis     # 连方法体一起反汇编
python pstool.py dis "MachineEvaporator/<>c__DisplayClass0_0::<Evaporator>b__7"   # 嵌套类用 /
python pstool.py uses evaporator_module_solvent_recovery   # 哪些方法用到这个字符串/成员
python pstool.py uses lipobond_agent --exact      # 整词匹配
python pstool.py callers MachineEvaporator::CanEvaporateContainer   # 谁调用/读写它
python pstool.py strings ModuleDirectory::ChemModule                # 方法里的全部字符串常量
python pstool.py consts SomeType                  # const 字段的值
python pstool.py check-mod                        # 检查 Mods 文件夹全部 Mod（也可给 DLL 路径或文件夹）
python pstool.py patches                          # 列出每个 Mod 的 Harmony 补丁目标
```

**读反汇编的提示**
- 匿名函数/回调在编译器生成的嵌套类里：`类/<>c`（不捕获变量的）、`类/<>c__DisplayClassN_M`（捕获变量的），方法名形如 `<外层方法>b__N`。
- 数值常量在 `ldc.i4 / ldc.r4 / ldc.r8` 指令里；液体量单位 µL（300000 = 300 mL）；标签名在 `ldstr`。
- `type` 输出里的 `[注意：非 public]`：C# 里不能直接调用，只能 Harmony 按名字打补丁。

**游戏更新后的检查流程**
1. 双击 `check_mods.bat`（或 `python pstool.py check-mod`）。
   - 逐项核对每个 Mod 引用的类型/方法/字段在新版里是否还在、签名是否一致，沿继承链查找；
   - 核对 Harmony 补丁目标方法是否存在；
   - 全部 ✔ 只表示静态引用、签名与列出的补丁目标存在；继续核对内部逻辑与运行日志后，再决定是否要改代码或重新编译。
2. 对补丁目标方法 `dis` 一下，看内部逻辑有没有变（check-mod 只查“在不在”）。
3. 启动游戏后看 `Player.log` 里的 `Harmony: N method(s) patched`。

## 2. loctool.py —— 本地化表

默认读游戏的 `StreamingAssets\aa\StandaloneWindows64`，别的位置用 `--dir`（或环境变量 `PS_LOC`）。

```
python loctool.py tables                  # 所有表和条目数（Item、Mechanic、Dialogue、UI…）
python loctool.py key evaporator          # 按键名查中英文
python loctool.py text 化学设备模组        # 按文字反查键名
python loctool.py dump 对照表.tsv          # 导出 表/键/中文/英文，Excel 可直接打开
python loctool.py dump 对照表.tsv zh en ja # 多导几种语言
```
原理：`localization-assets-shared_assets_all.bundle` 是键名表（m_Id → 键名），`localization-string-tables-<语言>(<代码>)_assets_all.bundle` 是文字（m_Id → 文字），按 m_Id 对应。bundle 是 UnityFS + LZ4HC，工具里自带解压。
游戏代码里拿文字用 `LocHelper.GetLocalizedItem("键")`、`GetLocalizedMechanic("键")` 等（对应 Item、Mechanic 表）。

## 3. new_mod.py —— 新建 Mod

```
python new_mod.py BetterFurnace better-furnace 熔炉改良 "Better Furnace"
```
生成 `ModSource\BetterFurnace\BetterFurnace.cs`、`build.bat` 和 `Mods\BetterFurnace\manifest.xml`、`说明.txt`。已存在的文件不会被覆盖。
模板里已经写好：IMod 入口、Mod 设置（开关 + 输入框数值）、中英文切换、Harmony 补丁示例（出错回退原版）、常用 API 写法。
编译：双击 `ModSource\<Mod>\build.bat`（Windows 自带 csc.exe，C# 5 语法），报错写进同目录 `build_log.txt`，空文件 = 成功。

## 4. 注意事项（踩过的坑）
- C# 5：不能用 `$""`、`?.`、`=>` 表达式成员、`nameof`、`out var`。
- `Mods\` 里不能放 .bat/.exe/.ps1 等脚本；manifest 没列出的 DLL 也会被标记。
- 不要用计算出来的字符串做反射（会被标 reflection-external）；常量字符串的 `AccessTools` 可以。
- 写日志优先用官方 `new ModLog(manifest)`（自动带 `<Name>` 前缀），未拿到 `manifest` 的离线回退场景再用 `Debug.Log`（游戏全局 `Debug` 类包装了 `UnityEngine.Debug`）。
- 改了 DLL 或 manifest 后要在 Mod 菜单重新“审阅并启用”，再完全重启游戏。
- 机器窗口的槽位按序号存档：给机器加槽位只能**追加在末尾**（`MachineryPanelRow.Add`），显示顺序用 `SetDisplayOrder` 调。
- 发布到工坊的 upload.bat 必须纯 ASCII。
