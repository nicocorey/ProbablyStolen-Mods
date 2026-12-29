# 深空当铺：可能是偷的（Probably Stolen）Mod 合集

本仓库收录《深空当铺：可能是偷的》（*Probably Stolen*）的独立 Mod 源码及对应本地化资源。各 Mod 的游戏适配版本见各自的 `manifest.xml`。

> 独立大型 Mod **《深空当铺：可能是500粒》（Probably 500 Pills / `DreamDustPackaging`）** 维护在单独仓库中。

## 包含 Mod 一览

| Mod | 目录名 | 版本 | 说明 |
|---|---|---|---|
| **蒸发器分馏** | `EvaporatorFractionation` | `1.0.1` | 化学模组解锁蒸发器分馏，普通模组影响回收率，输出水/酒精/脂合剂 |
| **伦Sir的升迁之路** | `LunSirPromotion` | `0.6.3` | 伦Sir多分支剧情线（黑化/救赎/革命军）与每周交货机制 |
| **填料草复杂度** | `FillerweedGenome` | `1.0.0` | 调整填料草基因组复杂度相关机制 |
| **自学习算法上限 100** | `LearningAlgoCap100` | `1.0.0` | 将自学习算法上限调整为 100 |
| **净化水质改良** | `PurifyingRework` | `1.0.1` | 改良净化器水质相关机制 |
| **试剂纯化** | `ReagentPurifier` | `1.2.1` | 先去除其他杂质，后处理重金属和化学污染物，直接扣除杂质体积 |
| **料斗夜间报告** | `HopperNightReport` | `1.0.0` | 在夜间报告中列出料斗定时搬运和溢出转运的数量，提示定时搬运受阻 |

## 目录结构

```text
ProbablyStolen-Mods/
├── ModSource/
│   ├── _Tools/                    # 静态检查与本地化查询工具 (pstool.py, loctool.py)
│   ├── EvaporatorFractionation/
│   ├── FillerweedGenome/
│   ├── HopperNightReport/
│   ├── LearningAlgoCap100/
│   ├── LunSirPromotion/
│   ├── PurifyingRework/
│   └── ReagentPurifier/
└── Mods/                          # 各 Mod 的 manifest.xml、本地化与说明（不含编译产物 .dll）
```

## 编译方式

1. 将 `ModSource/` 与 `Mods/` 置于游戏根目录 `Probably Stolen\` 下（或修改对应 `build.bat` 中的游戏目录路径）。
2. 运行对应 Mod 目录下的 `build.bat`，使用系统自带的 `.NET Framework 4.x` `csc.exe` 引用游戏 `Probably Stolen_Data\Managed\` 下的程序集进行编译。
3. 编译生成的 `.dll` 会输出到对应的 `Mods/<ModName>/` 目录。

料斗夜间报告可直接在工作区运行 `ModSource/HopperNightReport/build.bat`。脚本默认引用本机 Steam 游戏程序集，可用第一个参数指定其他游戏根目录。

## 许可

[MIT License](LICENSE)
