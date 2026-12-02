# -*- coding: utf-8 -*-
"""
深空当铺 Mod 开发查询工具（纯 Python，Python 3.7+，无需安装任何包）

用法： python pstool.py [--dll 游戏DLL路径] <命令> [参数]
不写 --dll 时依次尝试：环境变量 PS_DLL、当前目录 Assembly-CSharp.dll、
      D:\\Steam\\steamapps\\common\\Probably Stolen\\Probably Stolen_Data\\Managed\\Assembly-CSharp.dll

命令：
  find  <片段>              按名字片段找类型
  type  <类型> [--dis]      类型的基类、字段（含常量值）、方法签名；--dis 连方法体一起反汇编
  dis   <类型::方法>         反汇编方法（所有重载）；嵌套类型写 '外层/内层'
  uses  <文本> [--exact]     哪些方法的 IL 里出现了这段文本（字符串常量、成员名、类型名都行）
  callers <类型::成员>       谁调用/读写了这个成员（call/callvirt/newobj/ldfld/stfld/ldftn…）
  strings <类型::方法>       方法里用到的全部字符串常量
  consts <类型>             类型里 const 字段的值
  check-mod [Mod.dll|文件夹]... 兼容性检查（不给参数＝检查游戏 Mods 文件夹全部 Mod）：Mod 引用的游戏类型/方法/字段是否都还在（签名一致）、
                           Harmony 补丁目标是否存在；游戏更新后对每个 Mod 跑一遍
  patches [同上]            列出 Mod 的 Harmony 补丁目标
"""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import il  # noqa: E402

DEFAULT_DLL = r'D:\Steam\steamapps\common\Probably Stolen\Probably Stolen_Data\Managed\Assembly-CSharp.dll'
REF_OPS = ('call ', 'callvirt ', 'newobj ', 'ldfld ', 'ldflda ', 'stfld ', 'ldsfld ', 'ldsflda ', 'stsfld ',
           'ldftn ', 'ldvirtftn ', 'ldtoken ', 'jmp ')

if hasattr(sys.stdout, 'reconfigure'):
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass


def load_game(path):
    for p in [path, os.environ.get('PS_DLL'), 'Assembly-CSharp.dll', DEFAULT_DLL]:
        if p and os.path.exists(p):
            return il.Asm(p)
    sys.exit('找不到 Assembly-CSharp.dll，请用 --dll 指定')


def all_methods(a):
    return range(1, len(a.t[6]) + 1)


def cmd_find(a, args):
    for i, n in a.find_types(args[0]):
        print(n, '  :', a.base_of(i) or '')


def cmd_type(a, args):
    name = args[0]; with_dis = '--dis' in args
    ti = a.typedef(name)
    if not ti:
        hits = a.find_types(name)
        if len(hits) == 1: ti = hits[0][0]
        else:
            print('没有精确匹配，候选：'); [print('  ' + n) for _, n in hits[:50]]; return
    consts = a.consts()
    print('=== %s : %s' % (a.typename(2, ti), a.base_of(ti) or ''))
    for f in a.type_fields(ti):
        s = a.fieldfull(f)
        if f in consts: s += ' = ' + repr(consts[f])
        print('  F ' + s)
    for m in a.type_methods(ti):
        print('  M ' + a.methfull(m))
        if with_dis: print('\n'.join(a.dis(m))); print()
    nested = [n for n in a.all_typedefs() if n.startswith(a.typename(2, ti) + '/')]
    if nested:
        print('  嵌套类型：'); [print('    ' + n) for n in sorted(nested)]


def cmd_dis(a, args):
    ms = a.methods_named(args[0])
    if not ms: print('找不到方法：' + args[0]); return
    for m in ms:
        print(a.methfull(m)); print('\n'.join(a.dis(m))); print()


def cmd_uses(a, args):
    text = args[0]; exact = '--exact' in args
    pat = re.compile(r"(?<![\w.<>`/])" + re.escape(text) + r"(?![\w`])") if exact else None
    for m in all_methods(a):
        L = a.dis(m)
        if any((pat.search(l) if exact else text in l) for l in L):
            print(a.methfull(m))


def cmd_callers(a, args):
    target = args[0].replace('+', '/')
    for m in all_methods(a):
        for l in a.dis(m):
            body = l.split(': ', 1)[-1]
            if body.startswith(REF_OPS):
                ref = body.split(' ', 1)[1]
                ref = re.sub(r'<[^<>]*>$', '', ref) if ref.endswith('>') and '::' in ref else ref
                if ref == target or ref.endswith('::' + target) and '::' not in target:
                    print(a.methfull(m)); break


def cmd_strings(a, args):
    for m in a.methods_named(args[0]):
        print(a.methfull(m))
        for l in a.dis(m):
            if ' ldstr ' in l: print('   ' + l.split('ldstr ', 1)[1])


def cmd_consts(a, args):
    ti = a.typedef(args[0]); c = a.consts()
    for f in a.type_fields(ti):
        if f in c: print('  %s = %r' % (a.fieldfull(f), c[f]))


# ---------- Mod 兼容性检查 ----------
def find_member(g, tname, mname, kind, sig):
    """在游戏程序集里沿继承链找成员。返回 (结果, 说明)：结果 'ok' / 'missing' / 'external'"""
    base_t = re.sub(r'<.*>$', '', tname)
    ti = g.typedef(base_t)
    if not ti: return 'missing', '类型不存在：' + base_t
    seen = 0
    while ti and seen < 30:
        seen += 1
        if kind == 'method':
            cands = [m for m in g.type_methods(ti) if g.str(g.t[6][m - 1][3]) == mname]
            for m in cands:
                if g.method_norm_sig(m) == sig:
                    vis = il.VIS[g.t[6][m - 1][2] & 7]
                    return 'ok', g.methfull(m) + ('' if vis == 'public' else '  [注意：非 public]')
            if cands:
                return 'missing', '同名方法签名不同：\n      ' + '\n      '.join(g.methfull(m) for m in cands)
        else:
            for f in g.type_fields(ti):
                if g.str(g.t[4][f - 1][1]) == mname:
                    if g.fieldsig(g.blob(g.t[4][f - 1][2])) == sig: return 'ok', g.fieldfull(f)
                    return 'missing', '字段类型变了：' + g.fieldfull(f)
        b = g.base_of(ti)
        if not b: break
        nb = g.typedef(re.sub(r'<.*>$', '', b))
        if not nb:
            if b in ('System.Object', 'System.ValueType', 'System.Enum') and \
                    mname not in ('ToString', 'GetType', 'Equals', 'GetHashCode', 'MemberwiseClone', '.ctor', 'Finalize'):
                return 'missing', '找不到成员（基类 %s）' % b
            return 'external', '可能继承自外部类型 ' + b
        ti = nb
    return 'missing', '找不到成员'


def harmony_targets(m):
    """从 Mod 的 HarmonyPatch 特性里收集 {补丁类: [目标类型, 目标方法]}（同一个类上的多个特性合并）"""
    out = {}
    for owner, atype, args in m.custom_attrs():
        if not atype.endswith('HarmonyPatch') or not owner.startswith('type '): continue
        cur = out.setdefault(owner[5:], [None, None])
        for t, v in args:
            if t == 'System.Type' and v: cur[0] = v.split(',')[0].strip().replace('+', '/')
            elif t == 'string' and v and cur[1] is None: cur[1] = v
    return out


def expand_mod_args(g, args):
    """支持通配符、文件夹；不给参数时检查游戏 Mods 文件夹下所有 DLL。"""
    import glob
    if not args:
        game = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(g.path))))
        args = [os.path.join(game, 'Mods')]
    out = []
    for a in args:
        if os.path.isdir(a): out += sorted(glob.glob(os.path.join(a, '*', '*.dll')) + glob.glob(os.path.join(a, '*.dll')))
        else: out += sorted(glob.glob(a)) or [a]
    return out


def cmd_check_mod(g, args):
    total_bad = 0
    for path in expand_mod_args(g, args):
        m = il.Asm(path)
        game_asm = 'Assembly-CSharp'
        print('=' * 70); print('Mod：%s' % os.path.basename(path)); print('=' * 70)
        bad = 0; n_ok = 0
        # 类型
        for i in range(1, len(m.t[1]) + 1):
            if m.typeref_scope(i) != game_asm: continue
            tn = m.typename(1, i)
            if not g.typedef(tn):
                print('  [缺失] 类型 ' + tn); bad += 1
            else: n_ok += 1
        # 成员
        for i in range(1, len(m.t[10]) + 1):
            parent, scope, name, kind, sig = m.memberref(i)
            if scope != game_asm: continue
            res, info = find_member(g, parent, name, kind, sig)
            if res == 'ok':
                n_ok += 1
                if '非 public' in info: print('  [注意] ' + info)
            elif res == 'external':
                print('  [跳过] %s::%s（%s）' % (parent, name, info))
            else:
                bad += 1
                sigtxt = sig if kind == 'field' else '%s (%s)' % (sig[0], ', '.join(sig[1]))
                print('  [缺失] %s %s::%s  %s\n      %s' % (kind, parent, name, sigtxt, info))
        # Harmony 补丁目标
        for cls, (tn, mn) in sorted(harmony_targets(m).items()):
            if not tn:
                print('  [补丁] %s：未写明目标类型（可能用 TargetMethod），请人工确认' % cls); continue
            ti = g.typedef(tn)
            if not ti:
                print('  [缺失] 补丁 %s 的目标类型 %s' % (cls, tn)); bad += 1; continue
            if mn is None:
                print('  [补丁] %s → %s（未写方法名）' % (cls, tn)); continue
            ms = [x for x in g.type_methods(ti) if g.str(g.t[6][x - 1][3]) == mn]
            if not ms:
                print('  [缺失] 补丁 %s 的目标方法 %s::%s' % (cls, tn, mn)); bad += 1
            else:
                print('  [补丁] %s → %s' % (cls, '；'.join(g.methfull(x) for x in ms)))
        print('  引用正常 %d 项，问题 %d 项。%s' % (n_ok, bad, '' if bad else '✔ 静态引用与补丁目标检查通过'))
        print('  注意：只核对“还在不在、签名是否一致”，补丁目标方法内部逻辑变化需另看 dis。')
        total_bad += bad
    return total_bad


def cmd_patches(g, args):
    for path in expand_mod_args(g, args):
        m = il.Asm(path)
        print(os.path.basename(path))
        for cls, (tn, mn) in sorted(harmony_targets(m).items()):
            print('  %s → %s::%s' % (cls, tn, mn))


CMDS = {'find': cmd_find, 'type': cmd_type, 'dis': cmd_dis, 'uses': cmd_uses, 'callers': cmd_callers,
        'strings': cmd_strings, 'consts': cmd_consts, 'check-mod': cmd_check_mod, 'patches': cmd_patches}


def main(argv):
    dll = None
    if len(argv) >= 2 and argv[0] == '--dll':
        dll = argv[1]; argv = argv[2:]
    if not argv or argv[0] not in CMDS:
        print(__doc__); return 1
    g = load_game(dll)
    r = CMDS[argv[0]](g, argv[1:])
    return 1 if (argv[0] == 'check-mod' and r) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
