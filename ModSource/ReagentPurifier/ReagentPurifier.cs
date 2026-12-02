// 试剂纯化 Reagent Purifier —— 《深空当铺：可能是偷的》mod
// 让净水器在容器主要成分是试剂时，把试剂当作“溶剂”，去除其中的杂质。
// 规则沿用原版净水器：
//   每晚处理量 = (min(总体积, 10 L) × 0.3% + 25 mL) × (脏度加成 + 性能/100) × 1.25
//   纯度上限由质量加成决定（<15: 99%，≥200: 100%）
//   去除顺序：颗粒大的先去；矿物质、化学污染物、重金属最后去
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
        public void Init(ModManifest manifest)
        {
            Debug.Log("[ReagentPurifier] Loaded: water purifiers can now purify chemical reagents.");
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

        // 原版净水器最后才处理的三种
        static readonly HashSet<string> RemovedLast = new HashSet<string>
        {
            "mineral", "chemical_contaminant", "heavy_metal"
        };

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
                List<Liquid> impurities = new List<Liquid>();

                foreach (Liquid l in Liquid.Liquids)
                {
                    if (l == null || string.IsNullOrEmpty(l.identifier)) continue;
                    int amount = Part(container, l.identifier);
                    if (amount <= 0 || Solvents.Contains(l.identifier)) continue;
                    if (amount > dominantAmount) { dominant = l.identifier; dominantAmount = amount; }
                    if (Reagents.Contains(l.identifier)) reagentTotal += amount;
                    else { impurities.Add(l); impurityTotal += amount; }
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

                impurities.Sort(delegate (Liquid a, Liquid b)
                {
                    int la = RemovedLast.Contains(a.identifier) ? 1 : 0;
                    int lb = RemovedLast.Contains(b.identifier) ? 1 : 0;
                    if (la != lb) return la.CompareTo(lb);
                    return b.particleSize.CompareTo(a.particleSize);
                });

                long removed = 0;
                foreach (Liquid l in impurities)
                {
                    if (removed >= toRemove) break;
                    int amount = Part(container, l.identifier);
                    if (amount <= 0) continue;
                    int r = (int)Math.Min((long)amount, toRemove - removed);
                    // +0.1 µL 防止浮点截断少算 1 µL
                    ChemicalHelper.SetChemContentML(container, l.identifier, ((amount - r) + 0.1) / 1000.0);
                    removed += r;
                }

                WaterFeatureHelper.UpdateWaterFeature(container, false);
                __result = (int)removed;
                return false;
            }
            catch (Exception e)
            {
                Debug.LogError("[ReagentPurifier] Error, falling back to vanilla: " + e);
                return true;
            }
        }
    }
}
