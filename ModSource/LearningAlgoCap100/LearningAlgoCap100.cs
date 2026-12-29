// 自学习算法上限 100 —— 《深空当铺：可能是偷的》mod
// 原版：模组生成时把“原始加成 × 2”记为各属性上限，之后每次使用，未到上限的属性各 +1。
//      原始加成为 0 或负数的属性上限为 0。
// 本 mod：每次使用前，把性能、效率、质量三项上限都设为 100
//        （若原上限已高于 100 则保留原值，不削弱）。
using System;
using HarmonyLib;
using UnityEngine;

namespace LearningAlgoCap100
{
    public class LearningAlgoCap100Mod : IMod
    {
        private static ModLog log;

        public static void LogInfo(string msg)
        {
            if (log != null) log.Log(msg);
            else Debug.Log("[LearningAlgoCap100] " + msg);
        }

        public static void LogError(string msg)
        {
            if (log != null) log.Error(msg);
            else Debug.LogError("[LearningAlgoCap100] " + msg);
        }

        public void Init(ModManifest manifest)
        {
            log = manifest == null ? null : new ModLog(manifest);
            LogInfo("Loaded: Self-Learning Algorithm caps set to " + OnUsedLearningAlgoPatch.Cap + ".");
        }

        public void OnEnable() { }
        public void OnDisable() { }
    }

    [HarmonyPatch(typeof(ModuleEffectHelper), "OnUsedLearningAlgo")]
    public static class OnUsedLearningAlgoPatch
    {
        public const int Cap = 100;

        static readonly string[] MaxTags =
        {
            "LEARNING_ALGO_MAX_PERFORMANCE_INT",
            "LEARNING_ALGO_MAX_EFFICIENCY_INT",
            "LEARNING_ALGO_MAX_QUALITY_INT"
        };

        // __0 = 自学习算法模组
        static void Prefix(GameItem __0)
        {
            try
            {
                if (__0 == null) return;
                foreach (string tag in MaxTags)
                {
                    TagState t = __0.GetTagReadonly(tag);
                    int current = t == null ? 0 : t.GetInt();
                    if (current >= Cap) continue;
                    __0.ModifyTag(tag, delegate (TagState s) { s.Enable(); s.SetInt(Cap); }, false);
                }
            }
            catch (Exception e)
            {
                LearningAlgoCap100Mod.LogError("Error, falling back to vanilla cap: " + e);
            }
        }
    }
}
