// 蒸发器分馏 Evaporator Fractionation —— 《深空当铺：可能是偷的》mod
//
// 给蒸发器加一个“化学模组”栏（4×4，只收化学设备模组，装上后锁定，和加热板一样），
// 以及两个新的馏分槽（酒精、脂合剂）。原来的“馏出液”槽作为水馏分槽。
//
// 化学模组数量：
//   0 个：完全原版（三种挥发物按比例混合进馏出液槽）。
//   1 个：开启分馏——按沸点从低到高蒸（脂合剂 55°C → 酒精 78.37°C → 水 100°C），
//         每种成分进各自的槽；某个槽没放容器，那种成分就损失（与原版不放容器相同）。
//         同时解除溶剂回收模组“只回收酒精”的限制（保留它 +50 质量 / −25 性能）。
//   2–4 个：每多一个，处理量 +50%（可在 Mod 设置里调）。
//   每晚处理量 = 300 mL × (1 + 性能/100 + 每级加成 × (模组数 − 1))，回收率 = 质量%（0–100）。
//   耗电：基础 6，每个化学模组 +2（可调），仍受效率模组影响。
//
// 实现：Postfix 原版 MachineEvaporator.Evaporator()，在窗口末尾追加 3 个面板
// （存档按槽位序号保存物品，追加在末尾不会打乱原有 5 个槽位），并替换每晚结算回调；
// 0 个化学模组或总开关关闭时直接调用原版回调。
// 卸载提示：卸载后蒸发器里的化学模组和两个新槽里的容器在读档时会丢失；
// 耗电基础值保留为卸载前的值（每个模组 +2）。
//
// 写法保持 C# 5 兼容，用 Windows 自带的 csc.exe 编译。
using System;
using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;

namespace EvaporatorFractionation
{
    public class EvaporatorFractionationMod : IMod
    {
        public const string ModId = "evaporator-fractionation";

        public static ConfigEntry<bool> Enabled;
        public static ConfigEntry<float> BonusPerModule;
        public static ConfigEntry<int> PowerPerModule;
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
            else Debug.Log("[EvapFrac] " + msg);
        }

        public static void LogWarning(string msg)
        {
            if (log != null) log.Warning(msg);
            else Debug.LogWarning("[EvapFrac] " + msg);
        }

        public static void LogError(string msg)
        {
            if (log != null) log.Error(msg);
            else Debug.LogError("[EvapFrac] " + msg);
        }

        public void Init(ModManifest manifest)
        {
            log = manifest == null ? null : new ModLog(manifest);
            string modId = manifest == null ? ModId : manifest.ID;
            try
            {
                ModConfig cfg = ModHelper.GetConfig(modId);
                string sec = "Evaporator";
                Enabled = cfg.Define("enabled", true, sec,
                    T("cfg_enabled_name"),
                    T("cfg_enabled_desc"),
                    false);
                BonusPerModule = cfg.Define("bonus_percent_per_module", 50f, sec,
                    T("cfg_bonus_name"),
                    (float?)null, (float?)null,
                    T("cfg_bonus_desc"),
                    false);
                PowerPerModule = cfg.Define("power_per_module", 2, sec,
                    T("cfg_power_name"),
                    (int?)null, (int?)null,
                    T("cfg_power_desc"),
                    false);
            }
            catch (Exception e)
            {
                LogError("Config failed, using defaults: " + e);
            }
            LogInfo("Loaded: evaporator chem module bay + fractional distillation.");
        }

        public void OnEnable()
        {
            if (Enabled != null) Enabled.OnChanged += OnEnabledChanged;
            if (PowerPerModule != null) PowerPerModule.OnChanged += OnPowerPerModuleChanged;
            ModHook.OnGameLoadedLate += EvaporatorPatch.SyncExistingPower;
        }

        public void OnDisable()
        {
            if (Enabled != null) Enabled.OnChanged -= OnEnabledChanged;
            if (PowerPerModule != null) PowerPerModule.OnChanged -= OnPowerPerModuleChanged;
            ModHook.OnGameLoadedLate -= EvaporatorPatch.SyncExistingPower;
        }

        private static void OnEnabledChanged(bool enabled) { EvaporatorPatch.SyncExistingPower(); }
        private static void OnPowerPerModuleChanged(int power) { EvaporatorPatch.SyncExistingPower(); }

        public static bool IsOn() { return Enabled == null || Enabled.Value; }
        public static float Bonus() { return BonusPerModule == null ? 50f : Mathf.Clamp(BonusPerModule.Value, 0f, 1000f); }
        public static int PowerPer() { return PowerPerModule == null ? 2 : Mathf.Clamp(PowerPerModule.Value, 0, 50); }
    }

    // 一台蒸发器的各个槽位
    public class EvapSlots
    {
        public GameItem machine;
        public GameSlotInventory battery;     // 0
        public GameGridInventory modules;     // 1 原版模组栏
        public GameSlotInventory container;   // 2 待蒸发容器
        public GameSlotInventory water;       // 3 原版馏出液槽 = 水馏分
        public GameSlotInventory alcohol;     // 5 新增
        public GameSlotInventory lipobond;    // 6 新增
        public GameGridInventory chem;        // 7 新增 化学模组栏
        public Action<GameItem, GameInventory, SlotMarker> vanillaCycle;
    }

    [HarmonyPatch(typeof(MachineEvaporator), "Evaporator")]
    public static class EvaporatorPatch
    {
        public const int BasePower = 6;          // 原版 InitMachinery(machine, 6, false)
        public const int BaseCapacityUl = 300000; // 原版每晚 300 mL
        private static readonly List<WeakReference<EvapSlots>> Machines = new List<WeakReference<EvapSlots>>();

        static void Postfix(GameItem __result)
        {
            try
            {
                Setup(__result);
            }
            catch (Exception e)
            {
                EvaporatorFractionationMod.LogError("Setup failed, evaporator stays vanilla / 初始化失败，此蒸发器保持原版: " + e);
            }
        }

        static GameSlotInventory MakeLiquidSlot()
        {
            GameSlotInventory slot = new GameSlotInventory();
            // 与原版 SetupWaterSlot 相同：只收自己的液体容器
            slot.mayInventoryAddItemFunc = delegate (GameItem item, GameInventory inv)
            {
                return GeneralHelper.IsItemOwned(item) && item.IsTag("LIQUID_CONTAINER_TAG");
            };
            slot.SetBackgroundFadeSprite("Items/water_container4", "xl", 0.5f, 0.5f);
            // 与原版馏出液槽相同的放入优先级（待蒸发容器槽是 3）
            slot.slotPriorityFunc = delegate (GameItem a, GameInventory b, SlotMarker c) { return 2; };
            return slot;
        }

        static void Setup(GameItem machine)
        {
            if (machine == null || machine.contentWindow == null) return;
            MachineryPanelRow row = machine.contentWindow.childElement as MachineryPanelRow;
            if (row == null) { EvaporatorFractionationMod.LogWarning("Unexpected window layout / 窗口结构不符，跳过"); return; }

            EvapSlots s = new EvapSlots();
            s.machine = machine;
            s.battery = row.GetStorage(0) as GameSlotInventory;
            s.modules = row.GetStorage(1) as GameGridInventory;
            s.container = row.GetStorage(2) as GameSlotInventory;
            s.water = row.GetStorage(3) as GameSlotInventory;
            if (s.battery == null || s.modules == null || s.container == null || s.water == null || row.GetStorage(5) != null)
            {
                EvaporatorFractionationMod.LogWarning("Unexpected storage layout / 槽位结构不符，跳过");
                return;
            }

            s.alcohol = MakeLiquidSlot();
            s.lipobond = MakeLiquidSlot();
            s.chem = new GameGridInventory(4, 4);

            // 顺序很重要：存档按这个序号放回物品。5 酒精、6 脂合剂、7 化学模组栏
            row.Add(MachineHelper.Panel(EvaporatorFractionationMod.L("slot_alcohol"), s.alcohol, "distillate_alcohol", true));
            row.Add(MachineHelper.Panel(EvaporatorFractionationMod.L("slot_lipobond"), s.lipobond, "distillate_lipobond", true));
            row.Add(MachineHelper.Panel(EvaporatorFractionationMod.L("slot_chem"), s.chem, "chem_module", true));

            MachineryPanel waterPanel = row.GetPanel(3);
            if (waterPanel != null) waterPanel.SetLabel(EvaporatorFractionationMod.L("slot_water"));

            // 显示顺序：电源 模组 化学模组 容器 / 水 酒精 脂合剂 便签
            row.SetDisplayOrder(new int[] { 0, 1, 7, 2, 3, 5, 6, 4 });
            row.SetColumns(4);

            // 化学模组栏：与加热板相同（只收化学设备模组，装上后锁定）
            MachineBlender.SetupChemModuleGrid(s.chem, machine);
            Action<GameItem, GameInventory, SlotMarker> chemAdd = s.chem.onSlotAddItemEndFunc;
            Action<GameItem, GameInventory, SlotMarker> chemRemove = s.chem.onSlotRemoveItemEndFunc;
            EvapSlots captured = s;
            s.chem.onSlotAddItemEndFunc = delegate (GameItem i, GameInventory inv, SlotMarker m)
            {
                if (chemAdd != null) chemAdd(i, inv, m);
                SyncPower(captured);
            };
            s.chem.onSlotRemoveItemEndFunc = delegate (GameItem i, GameInventory inv, SlotMarker m)
            {
                if (chemRemove != null) chemRemove(i, inv, m);
                SyncPower(captured);
            };

            s.vanillaCycle = machine.onCycleEndSlotItemFunc;
            machine.onCycleEndSlotItemFunc = delegate (GameItem item, GameInventory parent, SlotMarker slot)
            {
                OnCycle(captured, item, parent, slot);
            };
            Machines.RemoveAll(delegate (WeakReference<EvapSlots> reference)
            {
                EvapSlots existing;
                return !reference.TryGetTarget(out existing);
            });
            Machines.Add(new WeakReference<EvapSlots>(s));
        }

        public static int ChemCount(EvapSlots s)
        {
            int n = 0;
            if (s.chem == null) return 0;
            foreach (GameItem g in s.chem.childItems)
                if (g != null && g.IsTag("MODULE_TAG")) n++;
            return n;
        }

        public static void SyncExistingPower()
        {
            for (int i = Machines.Count - 1; i >= 0; i--)
            {
                EvapSlots slots;
                if (!Machines[i].TryGetTarget(out slots) || slots.machine.contentWindow == null)
                {
                    Machines.RemoveAt(i);
                    continue;
                }
                GameItemElement element = slots.machine as GameItemElement;
                if (element != null && element.IsDestroyed())
                {
                    Machines.RemoveAt(i);
                    continue;
                }
                SyncPower(slots);
            }
        }

        // 耗电基础值 = 6 + 每个化学模组 × N，然后按原版公式（含效率模组）重算实际耗电
        public static void SyncPower(EvapSlots s)
        {
            try
            {
                int n = EvaporatorFractionationMod.IsOn() ? ChemCount(s) : 0;
                int want = BasePower + n * EvaporatorFractionationMod.PowerPer();
                int cur = s.machine.GetTagReadonly("MACHINERY_DRAWN_POWER_BASE").GetInt();
                if (cur == want) return;
                s.machine.ModifyTag("MACHINERY_DRAWN_POWER_BASE", delegate (TagState t) { t.Enable().SetInt(want); }, false);
                ModuleHelper.ApplyBasicModuleEffect(s.modules, null, s.machine);
                MachineryHelper.UpdatePowerUsageProcessTypeMachine(s.machine);
            }
            catch (Exception e)
            {
                EvaporatorFractionationMod.LogError("Power update failed / 耗电更新失败: " + e);
            }
        }

        static void SetPart(GameItem container, string id, int value)
        {
            int v = value;
            container.ModifyTag(Liquid.GetCurrentPartFromId(id), delegate (TagState t) { t.Enable().SetInt(v); }, false);
        }

        static int GetPart(GameItem container, string id)
        {
            return container.GetTagReadonly(Liquid.GetCurrentPartFromId(id)).GetInt();
        }

        static GameSlotInventory TargetSlot(EvapSlots s, string id)
        {
            if (id == "alcohol") return s.alcohol;
            if (id == "lipobond_agent") return s.lipobond;
            return s.water; // 水以及其他 mod 加的挥发物
        }

        static void OnCycle(EvapSlots s, GameItem item, GameInventory parent, SlotMarker slot)
        {
            SyncPower(s);
            int n = EvaporatorFractionationMod.IsOn() ? ChemCount(s) : 0;
            if (n <= 0)
            {
                if (s.vanillaCycle != null) s.vanillaCycle(item, parent, slot);
                return;
            }
            try
            {
                Fractionate(s, n);
            }
            catch (Exception e)
            {
                EvaporatorFractionationMod.LogError("Fractionation failed / 分馏出错: " + e);
            }
        }

        static void Fractionate(EvapSlots s, int chemModules)
        {
            GameItem machine = s.machine;
            GameItem src = s.container.childItem;
            // 开机条件与原版相同
            if (s.battery.childItems.Count == 0) return;
            if (!MachineEvaporator.CanEvaporateContainer(src)) return;
            if (!PowerHelper.DrawPowerSource(s.battery.childItem, MachineryHelper.GetMachinePowerUsage(machine))) return;

            int perf = MachineryHelper.GetCurrentPerformanceBonus(machine);
            int quality = Mathf.Clamp(MachineryHelper.GetCurrentQualityBonus(machine), 0, 100);
            float factor = 1f + perf / 100f + EvaporatorFractionationMod.Bonus() / 100f * (chemModules - 1);
            if (factor < 0f) factor = 0f;
            long capacity = (long)Math.Round(BaseCapacityUl * (double)factor);

            // 按沸点从低到高
            List<Liquid> vol = new List<Liquid>();
            foreach (Liquid l in Liquid.Liquids)
                if (l != null && l.isEvaporative) vol.Add(l);
            vol.Sort(delegate (Liquid a, Liquid b) { return a.boilingPoint.CompareTo(b.boilingPoint); });

            HashSet<GameItem> changed = new HashSet<GameItem>();
            foreach (Liquid l in vol)
            {
                if (capacity <= 0) break;
                int have = GetPart(src, l.identifier);
                if (have <= 0) continue;
                int take = (int)Math.Min((long)have, capacity);
                capacity -= take;
                SetPart(src, l.identifier, have - take);

                // 溶剂回收模组的“只回收酒精”限制在分馏模式下不生效
                int recovered = (int)Math.Round(take * (quality / 100.0));
                if (recovered <= 0) continue;
                GameSlotInventory target = TargetSlot(s, l.identifier);
                GameItem dst = target == null ? null : target.childItem;
                if (dst == null) continue; // 没放容器：损失（与原版相同）
                WaterHelper.AddLiquid(dst, l.identifier, recovered);
                changed.Add(dst);
            }

            foreach (GameItem dst in changed) WaterFeatureHelper.OnLiquidChanged(dst, true);
            WaterFeatureHelper.OnLiquidContainerPourOutOf(src);
            SpriteHelper.UpdateWaterContainerSprite(src);
            MachineHelper.OnMachineActioned(machine, s.modules);
        }
    }
}
