// 填料草基因复杂度 -100 —— 《深空当铺：可能是偷的》mod
// 原版：填料草天生带“简单基因组”2 级（每级 -4），基础复杂度 -8。
//      DNA 编辑器成功率 = 95 - 5 × max(0, 复杂度 + 热度) + 质量加成。
// 本 mod：在原版复杂度的基础上再减 92，让未编辑的填料草复杂度为 -100。
//        编辑带来的复杂度变化照常累加（例如加一级“生长迅速”后变成 -96）。
//        只改计算结果，不往存档写任何东西，可随时卸载。
using System;
using HarmonyLib;
using UnityEngine;

namespace FillerweedGenome
{
    public class FillerweedGenomeMod : IMod
    {
        private static ModLog log;

        public static void LogInfo(string msg)
        {
            if (log != null) log.Log(msg);
            else Debug.Log("[FillerweedGenome] " + msg);
        }

        public static void LogError(string msg)
        {
            if (log != null) log.Error(msg);
            else Debug.LogError("[FillerweedGenome] " + msg);
        }

        public void Init(ModManifest manifest)
        {
            log = manifest == null ? null : new ModLog(manifest);
            LogInfo("Loaded: fillerweed base genome complexity set to " + GetComplexityPatch.Target + ".");
        }

        public void OnEnable() { }
        public void OnDisable() { }
    }

    [HarmonyPatch(typeof(PlantGeneticsHelper), "GetComplexity")]
    public static class GetComplexityPatch
    {
        // 想改数值就改这里，再运行一次 ModSource 里的 build.bat
        public const int Target = -100;

        // 原版填料草基础复杂度：简单基因组 2 级 × -4
        const int VanillaBase = -8;

        const string FillerweedId = "fillerweed_seed";

        // __0 = 种子
        static void Postfix(GameItem __0, ref int __result)
        {
            try
            {
                if (__0 == null) return;
                if (HydroponicHelper.GetPlantId(__0) != FillerweedId) return;
                __result += Target - VanillaBase;
            }
            catch (Exception e)
            {
                FillerweedGenomeMod.LogError("Error, falling back to vanilla complexity: " + e);
            }
        }
    }
}
