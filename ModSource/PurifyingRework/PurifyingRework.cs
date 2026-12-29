// 净化水质改良 Purifying Rework —— 《深空当铺：可能是偷的》mod
//
// 原版“净化水质”性状（PlantWaterQuality.Purify），每个水培周期：
//   对每种成分（水、矿物质除外）去除 max(1 mL, 含量 × min(95%, 10% × 等级^0.75))，
//   不低于纯度下限（水量 × 基础值/等级 ÷ 10000），去掉的量变成水。
//
// 本 mod 改为“百分比 + 固定总额度”：
//   1. 百分比：每种成分先去除  含量 × min(百分比上限, 每级百分比 × 等级^0.75)
//   2. 固定总额度：再用  每级固定量 × 等级^0.75  的总额度，
//      依次去除剩余部分：先处理伤害作物的（重金属、化学污染物、微生物、有机废物、酸、碱），
//      再按剩余量从多到少处理其它成分。
//   - 除水和矿物质外的所有液体都会被去除；纯度下限沿用原版；去掉的量全部变成水。
//   - 数值可以在游戏的 Mod 设置里修改，改完立即生效。
//   - 只改计算逻辑，不写入新数据，可随时卸载。出错时自动退回原版逻辑。
//
// v1.0.1：设置项改为输入框（游戏的滑块不显示数值），范围在代码里限制。
// 写法保持 C# 5 兼容，用 Windows 自带的 csc.exe 编译。
using System;
using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;

namespace PurifyingRework
{
    public class PurifyingReworkMod : IMod
    {
        public const string ModId = "purifying-rework";

        public static ConfigEntry<bool> Enabled;
        public static ConfigEntry<float> FixedMlPerRank;
        public static ConfigEntry<float> PercentPerRank;
        public static ConfigEntry<float> PercentCap;
        private static ModLog log;

        static Func<string> T(string key)
        {
            return delegate { return ModHelper.GetLocalized(ModId, key); };
        }

        public static void LogInfo(string msg)
        {
            if (log != null) log.Log(msg);
            else Debug.Log("[PurifyingRework] " + msg);
        }

        public static void LogError(string msg)
        {
            if (log != null) log.Error(msg);
            else Debug.LogError("[PurifyingRework] " + msg);
        }

        public void Init(ModManifest manifest)
        {
            log = manifest == null ? null : new ModLog(manifest);
            string modId = manifest == null ? ModId : manifest.ID;
            try
            {
                ModConfig cfg = ModHelper.GetConfig(modId);
                string sec = "Purifying";
                Enabled = cfg.Define("enabled", true, sec,
                    T("cfg_enabled_name"),
                    T("cfg_enabled_desc"),
                    false);
                FixedMlPerRank = cfg.Define("fixed_ml_per_rank", 5f, sec,
                    T("cfg_fixed_ml_name"),
                    (float?)null, (float?)null,
                    T("cfg_fixed_ml_desc"),
                    false);
                PercentPerRank = cfg.Define("percent_per_rank", 5f, sec,
                    T("cfg_pct_rank_name"),
                    (float?)null, (float?)null,
                    T("cfg_pct_rank_desc"),
                    false);
                PercentCap = cfg.Define("percent_cap", 60f, sec,
                    T("cfg_pct_cap_name"),
                    (float?)null, (float?)null,
                    T("cfg_pct_cap_desc"),
                    false);
            }
            catch (Exception e)
            {
                LogError("Config failed, using defaults: " + e);
            }
            LogInfo("Loaded: Purifying trait reworked to percent + shared fixed budget.");
        }

        public void OnEnable() { }
        public void OnDisable() { }

        public static bool IsOn() { return Enabled == null || Enabled.Value; }
        public static float FixedMl() { return FixedMlPerRank == null ? 5f : Mathf.Max(0f, FixedMlPerRank.Value); }
        public static float PctPerRank() { return PercentPerRank == null ? 5f : Mathf.Max(0f, PercentPerRank.Value); }
        public static float PctCap() { return PercentCap == null ? 60f : Mathf.Clamp(PercentCap.Value, 0f, 100f); }

        // 每周期百分比（0–1）
        public static float Share(int rank)
        {
            return Mathf.Min(PctCap() / 100f, PctPerRank() / 100f * PlantGeneticsHelper.RankScale(rank));
        }

        // 每周期固定总额度（µL）
        public static long BudgetUl(int rank)
        {
            return (long)Math.Round(FixedMl() * 1000.0 * PlantGeneticsHelper.RankScale(rank));
        }
    }

    [HarmonyPatch(typeof(PlantWaterQuality), "Purify")]
    public static class PurifyPatch
    {
        // 伤害作物的成分（HydroponicHelper.HandleContaminant），固定额度优先给它们
        static readonly string[] Harmful =
        {
            "heavy_metal", "chemical_contaminant", "microbe", "organic_waste", "acid", "base"
        };

        static int Part(GameItem container, string id)
        {
            TagState t = container.GetTagReadonly(Liquid.GetCurrentPartFromId(id));
            return t == null ? 0 : t.GetInt();
        }

        static void SetPart(GameItem container, string id, int value)
        {
            int v = value;
            container.ModifyTag(Liquid.GetCurrentPartFromId(id), delegate (TagState t) { t.Enable().SetInt(v); }, false);
        }

        class Entry
        {
            public string id;
            public int amount;   // 当前含量 µL
            public long excess;  // 高出纯度下限的部分
            public long remove;  // 本周期要去除的量
            public int priority; // 越小越先用固定额度
        }

        // __0 = 水槽里的容器, __1 = 性状等级
        static bool Prefix(GameItem __0, int __1)
        {
            if (!PurifyingReworkMod.IsOn()) return true;
            try
            {
                GameItem container = __0;
                int rank = __1;
                if (container == null || rank <= 0 || !container.IsTag("LIQUID_CONTAINER_TAG")) return false;

                int water = Part(container, "water");
                if (water <= 0) return false;

                float share = PurifyingReworkMod.Share(rank);
                long budget = PurifyingReworkMod.BudgetUl(rank);

                List<Entry> list = new List<Entry>();
                foreach (Liquid l in Liquid.Liquids)
                {
                    if (l == null || string.IsNullOrEmpty(l.identifier)) continue;
                    if (l.identifier == "water" || l.identifier == "mineral") continue;
                    int amount = Part(container, l.identifier);
                    if (amount <= 0) continue;

                    long floor = (long)water * PlantWaterQuality.PurifyingFloor(l, rank) / 10000L;
                    long excess = amount - floor;
                    if (excess <= 0) continue;

                    Entry e = new Entry();
                    e.id = l.identifier;
                    e.amount = amount;
                    e.excess = excess;
                    e.remove = Math.Min(excess, (long)Math.Round(amount * (double)share));
                    int idx = Array.IndexOf(Harmful, l.identifier);
                    e.priority = idx >= 0 ? idx : Harmful.Length;
                    list.Add(e);
                }
                if (list.Count == 0) return false;

                // 固定总额度：先伤害作物的，再按剩余量从多到少
                list.Sort(delegate (Entry a, Entry b)
                {
                    if (a.priority != b.priority) return a.priority.CompareTo(b.priority);
                    return (b.excess - b.remove).CompareTo(a.excess - a.remove);
                });
                foreach (Entry e in list)
                {
                    if (budget <= 0) break;
                    long room = e.excess - e.remove;
                    if (room <= 0) continue;
                    long take = Math.Min(room, budget);
                    e.remove += take;
                    budget -= take;
                }

                long removed = 0;
                foreach (Entry e in list)
                {
                    if (e.remove <= 0) continue;
                    SetPart(container, e.id, e.amount - (int)e.remove);
                    removed += e.remove;
                }
                if (removed <= 0) return false;

                // 去掉的量变成水
                SetPart(container, "water", (int)Math.Min(int.MaxValue, water + removed));
                WaterFeatureHelper.UpdateWaterFeature(container, false);
                return false;
            }
            catch (Exception e)
            {
                PurifyingReworkMod.LogError("Error, falling back to vanilla / 出错，改用原版逻辑: " + e);
                return true;
            }
        }
    }

    [HarmonyPatch(typeof(PlantWaterQuality), "DescribePurifying")]
    public static class DescribePatch
    {
        // __0 = 性状等级
        static bool Prefix(int __0, ref string __result)
        {
            if (!PurifyingReworkMod.IsOn()) return true;
            try
            {
                int rank = __0;
                string pct = (PurifyingReworkMod.Share(rank) * 100f).ToString("0.#");
                string ml = (PurifyingReworkMod.BudgetUl(rank) / 1000.0).ToString("0.#");
                string cap = PlantWaterQuality.PurifyingCeilingPercent(rank).ToString("0.0#");
                __result = ModHelper.GetLocalized(PurifyingReworkMod.ModId, "trait_desc", pct, ml, cap);
                return false;
            }
            catch (Exception e)
            {
                PurifyingReworkMod.LogError("Describe error: " + e);
                return true;
            }
        }
    }
}
