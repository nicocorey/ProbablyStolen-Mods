using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using Debug = UnityEngine.Debug;

namespace HopperNightReport
{
    public sealed class HopperNightReportMod : IMod
    {
        public const string Id = "pps-hopper-night-report";
        private static ModLog log;

        internal static void LogInfo(string msg)
        {
            if (log != null) log.Log(msg);
            else Debug.Log("[HopperNightReport] " + msg);
        }

        internal static void LogWarning(string msg)
        {
            if (log != null) log.Warning(msg);
            else Debug.LogWarning("[HopperNightReport] " + msg);
        }

        public void Init(ModManifest manifest)
        {
            log = manifest == null ? null : new ModLog(manifest);
            LogInfo("Ready to record nightly hopper transfers.");
        }

        public void OnEnable() { }
        public void OnDisable() { }
    }

    internal sealed class NightReport
    {
        internal static NightReport Current;

        internal readonly SortedDictionary<string, int> Scheduled = new SortedDictionary<string, int>(StringComparer.Ordinal);
        internal readonly SortedDictionary<string, int> Overflow = new SortedDictionary<string, int>(StringComparer.Ordinal);
        internal bool ScheduledBlocked;

        internal static void WriteError(Exception error)
        {
            HopperNightReportMod.LogWarning("Could not record the night report: " + error);
        }

        internal void WriteTo(PlayerStore store)
        {
            AddTransferLine(store, "scheduled", Scheduled);
            AddTransferLine(store, "overflow", Overflow);
            if (ScheduledBlocked)
            {
                store.AddNightLog(ModHelper.GetLocalized(HopperNightReportMod.Id, "scheduled_blocked"));
            }
        }

        private static void AddTransferLine(PlayerStore store, string key, SortedDictionary<string, int> counts)
        {
            if (counts.Count == 0)
            {
                return;
            }

            int total = 0;
            var details = new List<string>();
            foreach (var entry in counts)
            {
                total += entry.Value;
                details.Add(entry.Key + " ×" + entry.Value);
            }

            string separator = ModHelper.GetLocalized(HopperNightReportMod.Id, "item_separator");
            store.AddNightLog(ModHelper.GetLocalized(HopperNightReportMod.Id, key, total, string.Join(separator, details)));
        }
    }

    [HarmonyPatch(typeof(PlayerStore), "EndNight")]
    internal static class EndNightPatch
    {
        private static void Prefix(out NightReport __state)
        {
            __state = NightReport.Current;
            NightReport.Current = new NightReport();
        }

        private static void Finalizer(PlayerStore __instance, NightReport __state, Exception __exception)
        {
            NightReport report = NightReport.Current;
            NightReport.Current = __state;
            if (__exception != null || report == null)
            {
                return;
            }

            try
            {
                report.WriteTo(__instance);
            }
            catch (Exception error)
            {
                NightReport.WriteError(error);
            }
        }
    }

    internal static class HopperTransfers
    {
        internal static IEnumerable<CodeInstruction> ReplaceTransferCall(IEnumerable<CodeInstruction> instructions, MethodInfo replacement)
        {
            var code = new List<CodeInstruction>(instructions);
            MethodInfo original = AccessTools.Method(typeof(GraphUtils), "TryAcceptAll");
            var matches = code.FindAll(instruction => instruction.Calls(original));
            if (matches.Count != 1)
            {
                HopperNightReportMod.LogWarning("Expected one hopper inventory transfer call. This path will not be recorded.");
                return code;
            }

            // Keep the original instruction's branch labels and exception blocks.
            matches[0].operand = replacement;
            return code;
        }

        internal static int AcceptScheduled(GraphNodeStorage destination, GameItem item, int amount)
        {
            var report = NightReport.Current;
            return AcceptAndRecord(destination, item, amount, report == null ? null : report.Scheduled);
        }

        internal static int AcceptOverflow(GraphNodeStorage destination, GameItem item, int amount)
        {
            var report = NightReport.Current;
            return AcceptAndRecord(destination, item, amount, report == null ? null : report.Overflow);
        }

        private static int AcceptAndRecord(GraphNodeStorage destination, GameItem item, int amount, SortedDictionary<string, int> counts)
        {
            int requested = amount;
            string name = null;
            if (counts != null && item != null)
            {
                try
                {
                    requested = amount < 0 ? item.unitCount : amount;
                    name = item.GetDisplayName(false);
                }
                catch (Exception error)
                {
                    NightReport.WriteError(error);
                }
            }

            int remaining = GraphUtils.TryAcceptAll(destination, item, amount);
            if (!string.IsNullOrEmpty(name) && requested > remaining)
            {
                int previous;
                counts.TryGetValue(name, out previous);
                counts[name] = previous + requested - remaining;
            }

            return remaining;
        }
    }

    [HarmonyPatch(typeof(HopperHelper), "RunUnguarded")]
    internal static class ScheduledTransferPatch
    {
        private static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> instructions)
        {
            return HopperTransfers.ReplaceTransferCall(instructions, AccessTools.Method(typeof(HopperTransfers), "AcceptScheduled"));
        }

        private static void Postfix(ValueTuple<int, int> __result)
        {
            // The game counts failed attempts, which may include several stacks of one item kind.
            // Only the presence of a blocked transfer is needed for the report.
            if (NightReport.Current != null && __result.Item2 > 0)
            {
                NightReport.Current.ScheduledBlocked = true;
            }
        }
    }

    [HarmonyPatch(typeof(HopperHelper), "TryRouteOverflow")]
    internal static class OverflowTransferPatch
    {
        private static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> instructions)
        {
            return HopperTransfers.ReplaceTransferCall(instructions, AccessTools.Method(typeof(HopperTransfers), "AcceptOverflow"));
        }
    }
}
