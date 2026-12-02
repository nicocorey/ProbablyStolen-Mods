// __NAME_ZH__ __NAME_EN__ —— 《深空当铺：可能是偷的》mod
//
// 说明：（写清楚改了什么、原版是怎样的、出错时怎么回退）
//
// 写法保持 C# 5 兼容（Windows 自带 csc.exe）：不能用 $"" 字符串插值、?. 、=> 表达式成员、nameof、out var。
// 日志：Debug.Log 会用到游戏自己的全局 Debug 类（包装 UnityEngine.Debug），没问题。
// 扫描器：不要读写文件/联网/启动进程/动态代码/计算出来的反射名；Mods 文件夹里不要放 .bat 等脚本。
using System;
using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;

namespace __FOLDER__
{
    public class __FOLDER__Mod : IMod
    {
        public const string ModId = "__MODID__";
        public const string Tag = "[__LOGTAG__] ";

        public static ConfigEntry<bool> Enabled;
        public static ConfigEntry<float> ExampleValue;

        // 当前语言是否中文
        public static bool Zh()
        {
            try
            {
                string code = LocHelper.GetCurrentLocaleCode();
                return code != null && code.StartsWith("zh");
            }
            catch { return false; }
        }

        public static string L(string zh, string en) { return Zh() ? zh : en; }

        static Func<string> T(string zh, string en)
        {
            return delegate { return Zh() ? zh : en; };
        }

        public void Init(ModManifest manifest)
        {
            try
            {
                ModConfig cfg = ModConfig.For(ModId);
                string sec = "General";
                Enabled = cfg.Define("enabled", true, sec,
                    T("启用", "Enabled"),
                    T("关闭后恢复原版行为。", "When off, vanilla behaviour is used."),
                    false);
                // min/max 传 null = 输入框（游戏的滑块不显示数字），范围在代码里限制
                ExampleValue = cfg.Define("example_value", 1f, sec,
                    T("示例数值", "Example value"),
                    (float?)null, (float?)null,
                    T("说明这个数值的作用。范围 0–100。", "What this value does. Range 0–100."),
                    false);
            }
            catch (Exception e)
            {
                Debug.LogError(Tag + "Config failed, using defaults / 设置读取失败，使用默认值: " + e);
            }
            Debug.Log(Tag + "Loaded / 已加载");
        }

        public void OnEnable() { }
        public void OnDisable() { }

        public static bool IsOn() { return Enabled == null || Enabled.Value; }
        public static float Example() { return ExampleValue == null ? 1f : Mathf.Clamp(ExampleValue.Value, 0f, 100f); }
    }

    // ---- Harmony 补丁示例（加载器会自动 PatchAll）----
    // 参数可以按名字写（与游戏方法参数同名），也可以用 __0、__1… 按位置写；返回值用 ref __result。
    // Prefix 返回 false = 跳过原方法；出错时 return true 回退原版。
    //
    // [HarmonyPatch(typeof(某个类), "某个方法")]
    // public static class ExamplePatch
    // {
    //     static bool Prefix(GameItem __0, ref int __result)
    //     {
    //         if (!__FOLDER__Mod.IsOn()) return true;
    //         try
    //         {
    //             // ... 自己的逻辑 ...
    //             __result = 0;
    //             return false;
    //         }
    //         catch (Exception e)
    //         {
    //             Debug.LogError(__FOLDER__Mod.Tag + "Error, falling back to vanilla / 出错，改用原版: " + e);
    //             return true;
    //         }
    //     }
    //
    //     static void Postfix(GameItem __result) { }
    // }
    //
    // 常用写法：
    //   读写液体：container.GetTagReadonly(Liquid.GetCurrentPartFromId(id)).GetInt()   单位 µL
    //             container.ModifyTag(Liquid.GetCurrentPartFromId(id), delegate (TagState t) { t.Enable().SetInt(v); }, false);
    //   存档数据：ModHelper.GetModDataInt / SetModDataInt / GetModDataBool …（每个存档一份）
    //   本地化：  ModHelper.GetLocalized(ModId, "key", args)  —— 文本放 Mods\<文件夹>\Localization\zh.csv / en.csv
    //   机器槽位：MachineHelper.GetBodyStorage(machine, 序号)；窗口 (MachineryPanelRow)machine.contentWindow.childElement
}
