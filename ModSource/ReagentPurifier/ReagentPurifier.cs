// 试剂纯化 Reagent Purifier —— 《深空当铺：可能是偷的》mod
// 让净水器在容器主要成分是试剂时，把试剂当作“溶剂”，去除其中的杂质。
// 规则沿用原版净水器：
//   每晚处理量 = (min(总体积, 10 L) × 0.3% + 25 mL) × (脏度加成 + 性能/100) × 1.25
//   纯度上限由质量加成决定（<15: 99.01%，≥200: 100%）
//   按 1.0.1.5 原版顺序先去除其他杂质，再处理重金属和化学污染物。
//   每组按比例去除，直接扣除杂质体积。
// v1.1.0：试剂量不超过水量时交给原版；日志改为中英双语。
// 写法保持 C# 5 兼容，方便用 Windows 自带的 csc.exe 编译。
using System;
using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;

namespace ReagentPurifier
{
    public class ReagentPurifierMod : IMod
    {
        private static ModLog log;

        public static void LogInfo(string msg)
        {
            if (log != null) log.Log(msg);
            else Debug.Log("[ReagentPurifier] " + msg);
        }

        public static void LogError(string msg)
        {
            if (log != null) log.Error(msg);
            else Debug.LogError("[ReagentPurifier] " + msg);
        }

        public void Init(ModManifest manifest)
        {
            log = manifest == null ? null : new ModLog(manifest);
            LogInfo("Loaded: water purifiers can now purify chemical reagents.");
        }

        public void OnEnable() { }
        public void OnDisable() { }
    }

    [HarmonyPatch(typeof(MachinePurifier), "PurifyContainer")]
    public static class PurifyContainerPatch
    {
        // 会被当作“要保留的有效成分”的液体。想增减就改这里。
        public static readonly HashSet<string> Reagents = new HashSet<string>
        {
            "acid", "base", "reducing_agent", "methylol", "stabilizing_agent",
            "lipobond_agent"
        };

        // 不算杂质也不算试剂（会被蒸发器蒸掉）
        static readonly HashSet<string> Solvents = new HashSet<string> { "water", "alcohol" };
        static readonly HashSet<string> RemovedLast = new HashSet<string> { "heavy_metal", "chemical_contaminant" };

        static int Part(GameItem container, string id)
        {
            TagState t = container.GetTagReadonly(Liquid.GetCurrentPartFromId(id));
            return t == null ? 0 : t.GetInt();
        }

        // __0 = 净水器, __1 = 容器, __2 = 原版的“无加成”标记
        static bool Prefix(GameItem __0, GameItem __1, bool __2, ref int __result)
        {
            try
            {
                GameItem machine = __0;
                GameItem container = __1;
                if (container == null || !container.IsTag("LIQUID_CONTAINER_TAG"))
                    return true;

                string dominant = null;
                int dominantAmount = 0;
                long reagentTotal = 0;
                long impurityTotal = 0;
                var otherImpurities = new List<KeyValuePair<string, int>>();
                var lastImpurities = new List<KeyValuePair<string, int>>();

                foreach (Liquid l in Liquid.Liquids)
                {
                    if (l == null || string.IsNullOrEmpty(l.identifier)) continue;
                    int amount = Part(container, l.identifier);
                    if (amount <= 0 || Solvents.Contains(l.identifier)) continue;
                    if (amount > dominantAmount) { dominant = l.identifier; dominantAmount = amount; }
                    if (Reagents.Contains(l.identifier))
                    {
                        reagentTotal += amount;
                        continue;
                    }

                    impurityTotal += amount;
                    if (l.canBeRemovedByPurifier)
                    {
                        var group = RemovedLast.Contains(l.identifier) ? lastImpurities : otherImpurities;
                        group.Add(new KeyValuePair<string, int>(l.currentPart, amount));
                    }
                }

                // 主要成分不是试剂（例如普通的水）→ 交给原版逻辑
                // 试剂总量不超过水量时（例如混了少量酸的水），也按原版净化水，避免把试剂当成要保留的东西
                if (dominant == null || !Reagents.Contains(dominant))
                    return true;
                if (reagentTotal <= Part(container, "water"))
                    return true;

                __result = 0;
                if (impurityTotal <= 0) return false;

                int perf = __2 ? 0 : MachineryHelper.GetCurrentPerformanceBonus(machine);
                int qual = __2 ? 0 : MachineryHelper.GetCurrentQualityBonus(machine);

                long total = reagentTotal + impurityTotal;
                int purityBp = (int)(reagentTotal * 10000L / total);

                double mult = MachinePurifier.GetDirtBonus(purityBp) + perf / 100.0;
                if (mult < 0) mult = 0;
                mult *= 1.25;
                long budget = (long)((Math.Min(total, 10000000L) * 3L / 1000L + 25000L) * mult);

                int cap = MachinePurifier.GetMaxPurityCap(qual);
                long allowed = cap >= 10000 ? 0 : reagentTotal * (10000L - cap) / cap;
                long need = impurityTotal - allowed;
                if (need <= 0 || budget <= 0) return false;
                long toRemove = Math.Min(need, budget);
                long removed = RemoveGroup(container, otherImpurities, toRemove);
                removed += RemoveGroup(container, lastImpurities, toRemove - removed);
                if (removed > 0)
                    WaterFeatureHelper.UpdateWaterFeature(container, false);
                __result = (int)removed;
                return false;
            }
            catch (Exception e)
            {
                ReagentPurifierMod.LogError("Error, falling back to vanilla: " + e);
                return true;
            }
        }

        static long RemoveGroup(GameItem container, List<KeyValuePair<string, int>> impurities, long budget)
        {
            if (budget <= 0 || impurities.Count == 0) return 0;

            long total = 0;
            foreach (var impurity in impurities)
                total += impurity.Value;
            long toRemove = Math.Min(total, budget);

            long[] cut = new long[impurities.Count];
            long assigned = 0;
            for (int i = 0; i < impurities.Count; i++)
            {
                cut[i] = impurities[i].Value * toRemove / total;
                assigned += cut[i];
            }
            while (assigned < toRemove)
            {
                int largest = -1;
                long largestRemaining = 0;
                for (int i = 0; i < impurities.Count; i++)
                {
                    long remaining = impurities[i].Value - cut[i];
                    if (remaining > largestRemaining)
                    {
                        largest = i;
                        largestRemaining = remaining;
                    }
                }
                cut[largest]++;
                assigned++;
            }
            for (int i = 0; i < impurities.Count; i++)
            {
                if (cut[i] <= 0) continue;
                int left = impurities[i].Value - (int)cut[i];
                container.ModifyTag(impurities[i].Key, delegate (TagState t) { t.Enable().SetInt(left); }, false);
            }
            return assigned;
        }
    }
}
