# -*- coding: utf-8 -*-
"""
纯 Python 的 .NET 程序集读取器（不依赖任何第三方包）。
用于读《深空当铺》Assembly-CSharp.dll（Mono 版 Unity）和 Mod 的 DLL。

主要接口：
    a = Asm(path)
    a.find_types(片段)            -> [(typedef 序号, 全名)]
    a.typedef(全名)               -> typedef 序号（嵌套类用 '/' 分隔，如 'StoreClient/ClientIntent'）
    a.type_methods(ti) / a.type_fields(ti)
    a.methods_named('类::方法')    -> [methoddef 序号]（所有重载）
    a.methfull(mi) / a.fieldfull(fi)   完整签名（含可见性、static、参数名）
    a.consts()                    -> {field 序号: 常量值}
    a.base_of(ti)                 -> 基类全名
    dis(a, mi)                    -> IL 反汇编行列表（token 已解析成名字）
    a.memberref_sig(mr)           -> MemberRef 的规范化签名
    a.custom_attrs()              -> [(所属对象, 特性类型名, 参数列表)]
表结构注意：CustomAttribute 的 Type 列是 3 位编码索引；Assembly / AssemblyRef 列宽见 SCHEMA。
"""
import struct, sys

VIS = {0: 'compilercontrolled', 1: 'private', 2: 'famandassem', 3: 'internal', 4: 'protected', 5: 'famorassem', 6: 'public'}


class Asm:
    def __init__(self, path):
        self.path = path
        d = self.d = open(path, 'rb').read()
        pe = struct.unpack_from('<I', d, 0x3c)[0]
        nsec = struct.unpack_from('<H', d, pe + 6)[0]
        optsz = struct.unpack_from('<H', d, pe + 20)[0]
        opt = pe + 24
        magic = struct.unpack_from('<H', d, opt)[0]
        ddir = opt + (96 if magic == 0x10b else 112)
        cli_rva = struct.unpack_from('<I', d, ddir + 14 * 8)[0]
        self.secs = []
        so = opt + optsz
        for i in range(nsec):
            vs, va, rs, ra = struct.unpack_from('<IIII', d, so + i * 40 + 8)
            self.secs.append((va, max(vs, rs), ra))
        cli = self.off(cli_rva)
        md = self.off(struct.unpack_from('<I', d, cli + 8)[0])
        vlen = struct.unpack_from('<I', d, md + 12)[0]
        p = md + 16 + vlen + 2
        nstr = struct.unpack_from('<H', d, p)[0]; p += 2
        self.streams = {}
        for i in range(nstr):
            o, s = struct.unpack_from('<II', d, p); p += 8
            e = d.index(b'\0', p); name = d[p:e].decode(); p = (e + 4) & ~3
            self.streams[name] = (md + o, s)
        self._parse_tables()
        self._tn_cache = {}
        self._dis_cache = {}

    # ---------- 基础读取 ----------
    def off(self, rva):
        for va, sz, ra in self.secs:
            if va <= rva < va + sz:
                return rva - va + ra
        raise ValueError('rva %x' % rva)

    def str(self, i):
        o = self.streams['#Strings'][0] + i
        return self.d[o:self.d.index(b'\0', o)].decode('utf8', 'replace')

    def _cu(self, o):
        b = self.d[o]
        if b & 0x80 == 0: return b, o + 1
        if b & 0xc0 == 0x80: return ((b & 0x3f) << 8) | self.d[o + 1], o + 2
        return ((b & 0x1f) << 24) | (self.d[o + 1] << 16) | (self.d[o + 2] << 8) | self.d[o + 3], o + 4

    def blob(self, i):
        o = self.streams['#Blob'][0] + i
        n, o = self._cu(o)
        return self.d[o:o + n]

    def us(self, i):
        o = self.streams['#US'][0] + i
        n, o = self._cu(o)
        return self.d[o:o + n - 1].decode('utf-16-le', 'replace')

    CODED = {
        'TDOR': (2, [2, 1, 27]), 'HC': (2, [4, 8, 23]),
        'HCA': (5, [6, 4, 1, 2, 8, 9, 10, 0, 14, 23, 20, 17, 26, 27, 32, 35, 38, 39, 40, 42, 44, 43]),
        'HFM': (1, [4, 8]), 'HDS': (2, [2, 6, 32]), 'MRP': (3, [2, 1, 26, 6, 27]),
        'HS': (1, [20, 23]), 'MDOR': (1, [6, 10]), 'MF': (1, [4, 6]), 'IMPL': (2, [38, 35, 39]),
        'CAT': (3, [None, None, 6, 10, None]), 'RS': (2, [0, 26, 35, 1]), 'TOMD': (1, [2, 6]),
    }
    SCHEMA = {
        0: ['2', 'S', 'G', 'G', 'G'], 1: ['RS', 'S', 'S'], 2: ['4', 'S', 'S', 'TDOR', 't4', 't6'],
        3: ['t4'], 4: ['2', 'S', 'B'], 5: ['t6'], 6: ['4', '2', '2', 'S', 'B', 't8'], 7: ['t8'],
        8: ['2', '2', 'S'], 9: ['t2', 'TDOR'], 10: ['MRP', 'S', 'B'], 11: ['1', '1', 'HC', 'B'],
        12: ['HCA', 'CAT', 'B'], 13: ['HFM', 'B'], 14: ['2', 'HDS', 'B'], 15: ['2', '4', 't2'],
        16: ['4', 't4'], 17: ['B'], 18: ['t2', 't20'], 19: ['t20'], 20: ['2', 'S', 'TDOR'],
        21: ['t2', 't23'], 22: ['t23'], 23: ['2', 'S', 'B'], 24: ['2', 't6', 'HS'],
        25: ['t2', 'MDOR', 'MDOR'], 26: ['S'], 27: ['B'], 28: ['2', 'MF', 'S', 't26'],
        29: ['4', 't4'], 30: ['4', '4'], 31: ['4'], 32: ['4', '2', '2', '2', '2', '4', 'B', 'S', 'S'],
        33: ['4'], 34: ['4', '4', '4'], 35: ['2', '2', '2', '2', '4', 'B', 'S', 'S', 'B'],
        36: ['4', 't35'], 37: ['4', '4', '4', 't35'], 38: ['4', 'S', 'B'],
        39: ['4', '4', 'S', 'S', 'IMPL'], 40: ['4', '4', 'S', 'IMPL'], 41: ['t2', 't2'],
        42: ['2', '2', 'TOMD', 'S'], 43: ['MDOR', 'B'], 44: ['t42', 'TDOR'],
    }

    def _parse_tables(self):
        d = self.d
        o = self.streams['#~'][0] if '#~' in self.streams else self.streams['#-'][0]
        hs = d[o + 6]
        valid = struct.unpack_from('<Q', d, o + 8)[0]
        p = o + 24
        self.rows = [0] * 64
        for i in range(64):
            if valid >> i & 1:
                self.rows[i] = struct.unpack_from('<I', d, p)[0]; p += 4
        ssz = 4 if hs & 1 else 2; gsz = 4 if hs & 2 else 2; bsz = 4 if hs & 4 else 2

        def csz(c):
            if c in ('1', '2', '4'): return int(c)
            if c == 'S': return ssz
            if c == 'G': return gsz
            if c == 'B': return bsz
            if c[0] == 't': return 2 if self.rows[int(c[1:])] < 65536 else 4
            bits, tabs = self.CODED[c]
            m = max(self.rows[t] for t in tabs if t is not None)
            return 2 if m < (1 << (16 - bits)) else 4
        self.t = {}
        for i in range(45):
            if not self.rows[i]:
                self.t[i] = []; continue
            sch = self.SCHEMA[i]; sizes = [csz(c) for c in sch]
            rows = []
            for r in range(self.rows[i]):
                row = []
                for c, s in zip(sch, sizes):
                    v = d[p] if s == 1 else struct.unpack_from('<H' if s == 2 else '<I', d, p)[0]
                    p += s
                    if c in self.CODED:
                        bits, tabs = self.CODED[c]
                        v = (tabs[v & ((1 << bits) - 1)], v >> bits)
                    row.append(v)
                rows.append(row)
            self.t[i] = rows
        self.mowner = {}; self.fowner = {}
        td = self.t[2]
        for i, r in enumerate(td):
            mend = td[i + 1][5] if i + 1 < len(td) else self.rows[6] + 1
            fend = td[i + 1][4] if i + 1 < len(td) else self.rows[4] + 1
            for m in range(r[5], mend): self.mowner[m] = i + 1
            for f in range(r[4], fend): self.fowner[f] = i + 1
        self.nested = {r[0]: r[1] for r in self.t[41]}
        self.asmrefs = [self.str(r[6]) for r in self.t[35]]  # AssemblyRef 第 6 列是 Name

    # ---------- 名字 ----------
    def typename(self, tab, idx):
        if idx == 0: return '?'
        key = (tab, idx)
        if key in self._tn_cache: return self._tn_cache[key]
        if tab == 2:
            r = self.t[2][idx - 1]
            n = self.str(r[1]); ns = self.str(r[2])
            if idx in self.nested: s = self.typename(2, self.nested[idx]) + '/' + n
            else: s = (ns + '.' if ns else '') + n
        elif tab == 1:
            r = self.t[1][idx - 1]
            n = self.str(r[1]); ns = self.str(r[2])
            if r[0][0] == 1 and r[0][1]: s = self.typename(1, r[0][1]) + '/' + n
            else: s = (ns + '.' if ns else '') + n
        elif tab == 27:
            s = self.sigtype(self.blob(self.t[27][idx - 1][0]), 0)[0]
        else:
            s = '?%d' % tab
        self._tn_cache[key] = s
        return s

    def typeref_scope(self, idx):
        """TypeRef 所在程序集名（嵌套类型取外层）。"""
        r = self.t[1][idx - 1]
        tab, i = r[0]
        if tab == 1: return self.typeref_scope(i)
        if tab == 35: return self.asmrefs[i - 1]
        if tab == 0: return '<self>'
        return '?'

    PRIM = {1: 'void', 2: 'bool', 3: 'char', 4: 'sbyte', 5: 'byte', 6: 'short', 7: 'ushort', 8: 'int',
            9: 'uint', 0xa: 'long', 0xb: 'ulong', 0xc: 'float', 0xd: 'double', 0xe: 'string',
            0x18: 'IntPtr', 0x19: 'UIntPtr', 0x1c: 'object', 0x16: 'TypedRef'}

    def _scu(self, b, p):
        x = b[p]
        if x & 0x80 == 0: return x, p + 1
        if x & 0xc0 == 0x80: return ((x & 0x3f) << 8) | b[p + 1], p + 2
        return ((x & 0x1f) << 24) | (b[p + 1] << 16) | (b[p + 2] << 8) | b[p + 3], p + 4

    def sigtype(self, b, p):
        e = b[p]; p += 1
        if e in self.PRIM: return self.PRIM[e], p
        if e in (0x11, 0x12):
            v, p = self._scu(b, p)
            return self.typename([2, 1, 27][v & 3], v >> 2), p
        if e == 0x0f: t, p = self.sigtype(b, p); return t + '*', p
        if e == 0x10: t, p = self.sigtype(b, p); return 'ref ' + t, p
        if e == 0x1d: t, p = self.sigtype(b, p); return t + '[]', p
        if e == 0x45: return self.sigtype(b, p)
        if e in (0x1f, 0x20):
            v, p = self._scu(b, p); return self.sigtype(b, p)
        if e == 0x13: v, p = self._scu(b, p); return '!%d' % v, p
        if e == 0x1e: v, p = self._scu(b, p); return '!!%d' % v, p
        if e == 0x15:
            g, p = self.sigtype(b, p); n, p = self._scu(b, p); a = []
            for i in range(n): t, p = self.sigtype(b, p); a.append(t)
            return g + '<' + ','.join(a) + '>', p
        if e == 0x14:
            t, p = self.sigtype(b, p); r, p = self._scu(b, p)
            n, p = self._scu(b, p)
            for i in range(n): _, p = self._scu(b, p)
            n, p = self._scu(b, p)
            for i in range(n): _, p = self._scu(b, p)
            return t + '[' + ',' * (r - 1) + ']', p
        if e == 0x1b:
            _, p = self.methsig(b, p); return 'fnptr', p
        return '?%x' % e, p

    def methsig(self, b, p=0):
        """返回 ((返回类型, [参数类型], 是否实例, 泛型参数个数), 新位置)"""
        cc = b[p]; p += 1
        gen = 0
        if cc & 0x10: gen, p = self._scu(b, p)
        n, p = self._scu(b, p)
        ret, p = self.sigtype(b, p)
        a = []
        for i in range(n):
            if p < len(b) and b[p] == 0x41: p += 1
            t, p = self.sigtype(b, p); a.append(t)
        return (ret, a, bool(cc & 0x20), gen), p

    def fieldsig(self, b):
        return self.sigtype(b, 1)[0]

    def methname(self, i):
        return self.typename(2, self.mowner[i]) + '::' + self.str(self.t[6][i - 1][3])

    def fieldname(self, i):
        return self.typename(2, self.fowner[i]) + '::' + self.str(self.t[4][i - 1][1])

    def method_params(self, i):
        r = self.t[6][i - 1]
        nxt = self.t[6][i][5] if i < len(self.t[6]) else self.rows[8] + 1
        names = {}
        for pi in range(r[5], nxt):
            pr = self.t[8][pi - 1]; names[pr[1]] = self.str(pr[2])
        return names

    def method_norm_sig(self, i):
        (ret, a, inst, gen), _ = self.methsig(self.blob(self.t[6][i - 1][4]))
        return (ret, tuple(a), gen)

    def methfull(self, i):
        r = self.t[6][i - 1]
        (ret, a, inst, gen), _ = self.methsig(self.blob(r[4]))
        pn = self.method_params(i)
        ps = ', '.join(('%s %s' % (t, pn.get(k + 1, ''))).strip() for k, t in enumerate(a))
        fl = r[2]
        mods = VIS[fl & 7] + (' static' if fl & 0x10 else '') + (' virtual' if fl & 0x40 else '') + (' abstract' if fl & 0x400 else '')
        g = '<%d>' % gen if gen else ''
        return '%s %s %s%s(%s)' % (mods, ret, self.methname(i), g, ps)

    def fieldfull(self, i):
        r = self.t[4][i - 1]
        fl = r[0]
        mods = VIS[fl & 7] + (' static' if fl & 0x10 else '') + (' const' if fl & 0x40 else '') + (' readonly' if fl & 0x20 else '')
        return '%s %s %s' % (mods, self.fieldsig(self.blob(r[2])), self.fieldname(i))

    def token(self, tok):
        tab = tok >> 24; idx = tok & 0xffffff
        if tab == 6: return self.methname(idx)
        if tab == 4: return self.fieldname(idx)
        if tab == 10:
            r = self.t[10][idx - 1]
            ptab, pidx = r[0]
            pn = self.typename(ptab, pidx) if ptab in (1, 2, 27) else (self.methname(pidx) if ptab == 6 else '?')
            return pn + '::' + self.str(r[1])
        if tab in (1, 2, 27): return self.typename(tab, idx)
        if tab == 0x70: return repr(self.us(idx))
        if tab == 0x2b:
            r = self.t[43][idx - 1]
            mt, mi = r[0]
            b = self.blob(r[1]); n, p = self._scu(b, 1); args = []
            for k in range(n): t, p = self.sigtype(b, p); args.append(t)
            return self.token((mt << 24) | mi) + '<' + ','.join(args) + '>'
        if tab == 0x11: return 'sig'
        return '%08x' % tok

    # ---------- 查找 ----------
    def all_typedefs(self):
        if not hasattr(self, '_tds'):
            self._tds = {self.typename(2, i): i for i in range(1, len(self.t[2]) + 1)}
        return self._tds

    def typedef(self, name):
        return self.all_typedefs().get(name.replace('+', '/'))

    def find_types(self, sub):
        s = sub.lower()
        return sorted([(i, n) for n, i in self.all_typedefs().items() if s in n.lower()], key=lambda x: x[1])

    def type_methods(self, ti):
        return sorted(m for m, o in self.mowner.items() if o == ti)

    def type_fields(self, ti):
        return sorted(f for f, o in self.fowner.items() if o == ti)

    def methods_named(self, full):
        """'类型::方法'，类型名可用 '/' 或 '+' 表示嵌套。"""
        tn, mn = full.replace('+', '/').rsplit('::', 1)
        ti = self.typedef(tn)
        if not ti: return []
        return [m for m in self.type_methods(ti) if self.str(self.t[6][m - 1][3]) == mn]

    def base_of(self, ti):
        bt = self.t[2][ti - 1][3]
        return self.typename(*bt) if bt[1] else None

    def consts(self):
        out = {}
        for r in self.t[11]:
            tab, idx = r[2]
            if tab != 4: continue
            b = self.blob(r[3]); t = r[0]
            fmt = {2: '<?', 3: '<H', 4: '<b', 5: '<B', 6: '<h', 7: '<H', 8: '<i', 9: '<I', 0xa: '<q', 0xb: '<Q', 0xc: '<f', 0xd: '<d'}.get(t)
            if fmt: v = struct.unpack(fmt, b)[0]
            elif t == 0xe: v = b.decode('utf-16-le')
            else: v = None
            out[idx] = v
        return out

    def body(self, mi):
        rva = self.t[6][mi - 1][0]
        if not rva: return None
        o = self.off(rva); d = self.d
        if d[o] & 3 == 2: return d[o + 1:o + 1 + (d[o] >> 2)]
        sz = struct.unpack_from('<I', d, o + 4)[0]
        hs = (struct.unpack_from('<H', d, o)[0] >> 12) * 4
        return d[o + hs:o + hs + sz]

    def dis(self, mi):
        if mi not in self._dis_cache:
            try: self._dis_cache[mi] = dis(self, mi)
            except Exception as e: self._dis_cache[mi] = ['  <反汇编失败: %s>' % e]
        return self._dis_cache[mi]

    # ---------- MemberRef / 特性 ----------
    def memberref(self, idx):
        """返回 (父类型名, 父类型所在程序集, 成员名, 'method'|'field', 规范化签名)"""
        r = self.t[10][idx - 1]
        ptab, pidx = r[0]
        name = self.str(r[1]); b = self.blob(r[2])
        if ptab == 1: parent = self.typename(1, pidx); scope = self.typeref_scope(pidx)
        elif ptab == 27:
            parent = self.typename(27, pidx)
            sb = self.blob(self.t[27][pidx - 1][0])
            scope = '?'
            if sb[0] == 0x15:  # 泛型实例：看泛型定义
                v, _ = self._scu(sb, 2)
                if v & 3 == 1: scope = self.typeref_scope(v >> 2)
                elif v & 3 == 0: scope = '<self>'
        elif ptab == 2: parent = self.typename(2, pidx); scope = '<self>'
        else: parent = '?'; scope = '?'
        if b[0] == 0x06:
            return parent, scope, name, 'field', self.fieldsig(b)
        (ret, a, inst, gen), _ = self.methsig(b)
        return parent, scope, name, 'method', (ret, tuple(a), gen)

    def _serstr(self, b, p):
        if b[p] == 0xff: return None, p + 1
        n, p = self._scu(b, p)
        return b[p:p + n].decode('utf8', 'replace'), p + n

    def custom_attrs(self):
        """[(所属对象描述, 特性类型名, [(参数类型, 值)])]；只解析 string / Type / Type[] / int / bool / enum 参数。"""
        out = []
        for r in self.t[12]:
            (ptab, pidx), (ctab, cidx), bi = r
            if ctab == 6:
                ctor_sig = self.blob(self.t[6][cidx - 1][4]); atype = self.typename(2, self.mowner[cidx])
            elif ctab == 10:
                mr = self.t[10][cidx - 1]; ctor_sig = self.blob(mr[2]); atype = self.typename(*mr[0])
            else: continue
            if ptab == 2: owner = 'type ' + self.typename(2, pidx)
            elif ptab == 6: owner = 'method ' + self.methname(pidx)
            elif ptab == 14 or ptab == 32: owner = 'assembly'
            else: owner = 'tab%d#%d' % (ptab, pidx)
            args = []
            try:
                (ret, ptypes, inst, gen), _ = self.methsig(ctor_sig)
                b = self.blob(bi); p = 2
                for t in ptypes:
                    if t in ('string', 'System.Type'):
                        s, p = self._serstr(b, p); args.append((t, s))
                    elif t in ('string[]', 'System.Type[]'):
                        n = struct.unpack_from('<i', b, p)[0]; p += 4; arr = []
                        for k in range(max(n, 0)): s, p = self._serstr(b, p); arr.append(s)
                        args.append((t, arr))
                    elif t == 'bool': args.append((t, bool(b[p]))); p += 1
                    elif t in ('int', 'uint') or '.' in t:  # 枚举按 int32 读
                        args.append((t, struct.unpack_from('<i', b, p)[0])); p += 4
                    else:
                        args.append((t, None)); break
            except Exception as e:
                args.append(('error', str(e)))
            out.append((owner, atype, args))
        return out


# ---------- IL 反汇编 ----------
OPS = {}
_one = """00 nop -;01 break -;02 ldarg.0 -;03 ldarg.1 -;04 ldarg.2 -;05 ldarg.3 -;06 ldloc.0 -;07 ldloc.1 -;08 ldloc.2 -;09 ldloc.3 -;0a stloc.0 -;0b stloc.1 -;0c stloc.2 -;0d stloc.3 -;0e ldarg.s b;0f ldarga.s b;10 starg.s b;11 ldloc.s b;12 ldloca.s b;13 stloc.s b;14 ldnull -;15 ldc.i4.m1 -;16 ldc.i4.0 -;17 ldc.i4.1 -;18 ldc.i4.2 -;19 ldc.i4.3 -;1a ldc.i4.4 -;1b ldc.i4.5 -;1c ldc.i4.6 -;1d ldc.i4.7 -;1e ldc.i4.8 -;1f ldc.i4.s sb;20 ldc.i4 i4;21 ldc.i8 i8;22 ldc.r4 r4;23 ldc.r8 r8;25 dup -;26 pop -;27 jmp T;28 call T;29 calli T;2a ret -;2b br.s s;2c brfalse.s s;2d brtrue.s s;2e beq.s s;2f bge.s s;30 bgt.s s;31 ble.s s;32 blt.s s;33 bne.un.s s;34 bge.un.s s;35 bgt.un.s s;36 ble.un.s s;37 blt.un.s s;38 br l;39 brfalse l;3a brtrue l;3b beq l;3c bge l;3d bgt l;3e ble l;3f blt l;40 bne.un l;41 bge.un l;42 bgt.un l;43 ble.un l;44 blt.un l;45 switch sw;46 ldind.i1 -;47 ldind.u1 -;48 ldind.i2 -;49 ldind.u2 -;4a ldind.i4 -;4b ldind.u4 -;4c ldind.i8 -;4d ldind.i -;4e ldind.r4 -;4f ldind.r8 -;50 ldind.ref -;51 stind.ref -;52 stind.i1 -;53 stind.i2 -;54 stind.i4 -;55 stind.i8 -;56 stind.r4 -;57 stind.r8 -;58 add -;59 sub -;5a mul -;5b div -;5c div.un -;5d rem -;5e rem.un -;5f and -;60 or -;61 xor -;62 shl -;63 shr -;64 shr.un -;65 neg -;66 not -;67 conv.i1 -;68 conv.i2 -;69 conv.i4 -;6a conv.i8 -;6b conv.r4 -;6c conv.r8 -;6d conv.u4 -;6e conv.u8 -;6f callvirt T;70 cpobj T;71 ldobj T;72 ldstr T;73 newobj T;74 castclass T;75 isinst T;76 conv.r.un -;79 unbox T;7a throw -;7b ldfld T;7c ldflda T;7d stfld T;7e ldsfld T;7f ldsflda T;80 stsfld T;81 stobj T;82 conv.ovf.i1.un -;83 conv.ovf.i2.un -;84 conv.ovf.i4.un -;85 conv.ovf.i8.un -;86 conv.ovf.u1.un -;87 conv.ovf.u2.un -;88 conv.ovf.u4.un -;89 conv.ovf.u8.un -;8a conv.ovf.i.un -;8b conv.ovf.u.un -;8c box T;8d newarr T;8e ldlen -;8f ldelema T;90 ldelem.i1 -;91 ldelem.u1 -;92 ldelem.i2 -;93 ldelem.u2 -;94 ldelem.i4 -;95 ldelem.u4 -;96 ldelem.i8 -;97 ldelem.i -;98 ldelem.r4 -;99 ldelem.r8 -;9a ldelem.ref -;9b stelem.i -;9c stelem.i1 -;9d stelem.i2 -;9e stelem.i4 -;9f stelem.i8 -;a0 stelem.r4 -;a1 stelem.r8 -;a2 stelem.ref -;a3 ldelem T;a4 stelem T;a5 unbox.any T;b3 conv.ovf.i1 -;b4 conv.ovf.u1 -;b5 conv.ovf.i2 -;b6 conv.ovf.u2 -;b7 conv.ovf.i4 -;b8 conv.ovf.u4 -;b9 conv.ovf.i8 -;ba conv.ovf.u8 -;c2 refanyval T;c3 ckfinite -;c6 mkrefany T;d0 ldtoken T;d1 conv.u2 -;d2 conv.u1 -;d3 conv.i -;d4 conv.ovf.i -;d5 conv.ovf.u -;d6 add.ovf -;d7 add.ovf.un -;d8 mul.ovf -;d9 mul.ovf.un -;da sub.ovf -;db sub.ovf.un -;dc endfinally -;dd leave l;de leave.s s;df stind.i -;e0 conv.u -"""
for _e in _one.strip().split(';'):
    _c, _n, _k = _e.split(); OPS[int(_c, 16)] = (_n, _k)
OPS2 = {}
for _e in "00 arglist -;01 ceq -;02 cgt -;03 cgt.un -;04 clt -;05 clt.un -;06 ldftn T;07 ldvirtftn T;09 ldarg u2;0a ldarga u2;0b starg u2;0c ldloc u2;0d ldloca u2;0e stloc u2;0f localloc -;11 endfilter -;12 unaligned. b;13 volatile. -;14 tail. -;15 initobj T;16 constrained. T;17 cpblk -;18 initblk -;19 no. b;1a rethrow -;1c sizeof T;1d refanytype -;1e readonly. -".split(';'):
    _c, _n, _k = _e.split(); OPS2[int(_c, 16)] = (_n, _k)


def dis(a, mi):
    b = a.body(mi)
    if b is None: return ['  <无方法体>']
    out = []; p = 0
    while p < len(b):
        st = p; op = b[p]; p += 1
        if op == 0xfe: n, k = OPS2.get(b[p], ('?fe%02x' % b[p], '-')); p += 1
        else: n, k = OPS.get(op, ('?%02x' % op, '-'))
        arg = ''
        if k == 'b': arg = str(b[p]); p += 1
        elif k == 'sb': arg = str(struct.unpack_from('<b', b, p)[0]); p += 1
        elif k == 'u2': arg = str(struct.unpack_from('<H', b, p)[0]); p += 2
        elif k == 'i4': arg = str(struct.unpack_from('<i', b, p)[0]); p += 4
        elif k == 'i8': arg = str(struct.unpack_from('<q', b, p)[0]); p += 8
        elif k == 'r4': arg = repr(struct.unpack_from('<f', b, p)[0]); p += 4
        elif k == 'r8': arg = repr(struct.unpack_from('<d', b, p)[0]); p += 8
        elif k == 's': v = struct.unpack_from('<b', b, p)[0]; p += 1; arg = 'IL_%04x' % (p + v)
        elif k == 'l': v = struct.unpack_from('<i', b, p)[0]; p += 4; arg = 'IL_%04x' % (p + v)
        elif k == 'T':
            tok = struct.unpack_from('<I', b, p)[0]; p += 4
            try: arg = a.token(tok)
            except Exception as ex: arg = '%08x(%s)' % (tok, ex)
        elif k == 'sw':
            n2 = struct.unpack_from('<I', b, p)[0]; p += 4
            ts = [struct.unpack_from('<i', b, p + 4 * i)[0] for i in range(n2)]; p += 4 * n2
            arg = ','.join('IL_%04x' % (p + t) for t in ts)
        out.append('  IL_%04x: %s %s' % (st, n, arg))
    return out
