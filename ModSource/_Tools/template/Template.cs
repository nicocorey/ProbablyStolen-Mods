// __NAME_ZH__ __NAME_EN__ —— 《深空当铺：可能是偷的》mod
//
// 说明：（写清楚改了什么、原版是怎样的、出错时怎么回退）
//
// 写法保持 C# 5 兼容（Windows 自带 csc.exe）：不能用 $"" 字符串插值、?. 、=> 表达式成员、nameof、out var。
// 日志：在 Init(manifest) 中初始化 new ModLog(manifest)，自动带上模组名前缀。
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
        private static ModLog log;

        public static string L(string key)
        {
            return ModHelper.GetLocalized(ModId, key);
        }

        static Func<string> T(string key)
        {
            return delegate { return ModHelper.GetLocalized(ModId, key); };
        }

        public static void LogInfo(string msg)
        {
            if (log != null) log.Log(msg);
            else Debug.Log(Tag + msg);
        }

        public static void LogWarning(string msg)
        {
            if (log != null) log.Warning(msg);
            else Debug.LogWarning(Tag + msg);
        }

        public static void LogError(string msg)
        {
            if (log != null) log.Error(msg);
            else Debug.LogError(Tag + msg);
        }

        public void Init(ModManifest manifest)
        {
            log = manifest == null ? null : new ModLog(manifest);
            string modId = manifest == null ? ModId : manifest.ID;
            try
            {
                ModConfig cfg = ModHelper.GetConfig(modId);
                string sec = "General";
                Enabled = cfg.Define("enabled", true, sec,
                    T("cfg_enabled_name"),
                    T("cfg_enabled_desc"),
                    false);
                // min/max 传 null = 输入框（游戏的滑块不显示数字），范围在代码里限制
                ExampleValue = cfg.Define("example_value", 1f, sec,
                    T("cfg_example_name"),
                    (float?)null, (float?)null,
                    T("cfg_example_desc"),
                    false);
            }
            catch (Exception e)
            {
                LogError("Config failed, using defaults / 设置读取失败，使用默认值: " + e);
            }
            LogInfo("Loaded / 已加载");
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
    //             __FOLDER__Mod.LogError("Error, falling back to vanilla / 出错，改用原版: " + e);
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
