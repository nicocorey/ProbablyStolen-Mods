# -*- coding: utf-8 -*-
"""
深空当铺 本地化表读取工具（纯 Python，无需安装任何包）

游戏用 Unity Localization：文字在
  Probably Stolen_Data/StreamingAssets/aa/StandaloneWindows64/
    localization-assets-shared_assets_all.bundle                    键名表（SharedTableData：m_Id → 键名）
    localization-string-tables-<语言>_assets_all.bundle              各语言文字（StringTable：m_Id → 文字）
两者按 m_Id 对应。bundle 是 UnityFS + LZ4/LZ4HC 压缩。

用法： python loctool.py [--dir bundle目录] <命令> [参数]
  key   <键名片段>            按键名查（显示 表名 / 键名 / 中文 / 英文）
  text  <文字片段>            按中文或英文文字反查键名
  dump  <输出.tsv> [语言...]   导出整张对照表（默认 zh en），UTF-8 制表符分隔，Excel 可直接开
  tables                     列出所有表（表名、条目数）
语言代码：zh en fr de ja pl ru es（文件名里括号中的代码）。
不写 --dir 时依次尝试：环境变量 PS_LOC、当前目录、游戏默认安装路径。
"""
import glob, os, re, struct, sys

DEFAULT_DIR = r'D:\Steam\steamapps\common\Probably Stolen\Probably Stolen_Data\StreamingAssets\aa\StandaloneWindows64'

if hasattr(sys.stdout, 'reconfigure'):
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass


# ---------------- LZ4 ----------------
def lz4_block(src, usize):
    dst = bytearray(); p = 0; n = len(src)
    while p < n:
        tok = src[p]; p += 1
        lit = tok >> 4
        if lit == 15:
            while True:
                b = src[p]; p += 1; lit += b
                if b != 255: break
        dst += src[p:p + lit]; p += lit
        if p >= n: break
        off = src[p] | (src[p + 1] << 8); p += 2
        ml = tok & 15
        if ml == 15:
            while True:
                b = src[p]; p += 1; ml += b
                if b != 255: break
        ml += 4
        start = len(dst) - off
        if off >= ml: dst += dst[start:start + ml]
        else:
            for i in range(ml): dst.append(dst[start + i])
    if usize and len(dst) != usize:
        raise ValueError('LZ4 解压长度不符 %d != %d' % (len(dst), usize))
    return bytes(dst)


def decompress(data, comp, usize):
    if comp == 0: return data
    if comp in (2, 3): return lz4_block(data, usize)
    raise ValueError('不支持的压缩方式 %d（LZMA 请另行处理）' % comp)


# ---------------- UnityFS ----------------
def read_unityfs(path):
    """返回 {节点路径: 字节}"""
    d = open(path, 'rb').read()
    if not d.startswith(b'UnityFS\0'): raise ValueError('不是 UnityFS 文件')
    p = 8
    ver = struct.unpack_from('>I', d, p)[0]; p += 4
    for _ in range(2): p = d.index(b'\0', p) + 1
    size, csz, usz, flags = struct.unpack_from('>qIII', d, p); p += 20
    if ver >= 7: p = (p + 15) & ~15
    if flags & 0x80:
        binfo = d[len(d) - csz:]; data_start = p
    else:
        binfo = d[p:p + csz]; data_start = p + csz
    binfo = decompress(binfo, flags & 0x3f, usz)
    q = 16
    nblk = struct.unpack_from('>i', binfo, q)[0]; q += 4
    blocks = []
    for _ in range(nblk):
        bu, bc, bf = struct.unpack_from('>IIH', binfo, q); q += 10
        blocks.append((bu, bc, bf))
    nnode = struct.unpack_from('>i', binfo, q)[0]; q += 4
    nodes = []
    for _ in range(nnode):
        off, sz, nf = struct.unpack_from('>qqI', binfo, q); q += 20
        e = binfo.index(b'\0', q); name = binfo[q:e].decode(); q = e + 1
        nodes.append((off, sz, name))
    if flags & 0x200: data_start = (data_start + 15) & ~15
    raw = bytearray(); r = data_start
    for bu, bc, bf in blocks:
        raw += decompress(d[r:r + bc], bf & 0x3f, bu); r += bc
    return {name: bytes(raw[off:off + sz]) for off, sz, name in nodes}


# ---------------- SerializedFile ----------------
class Reader:
    def __init__(self, b, p=0, le=True):
        self.b = b; self.p = p; self.e = '<' if le else '>'
    def u8(self): v = self.b[self.p]; self.p += 1; return v
    def i16(self): v = struct.unpack_from(self.e + 'h', self.b, self.p)[0]; self.p += 2; return v
    def u16(self): v = struct.unpack_from(self.e + 'H', self.b, self.p)[0]; self.p += 2; return v
    def i32(self): v = struct.unpack_from(self.e + 'i', self.b, self.p)[0]; self.p += 4; return v
    def u32(self): v = struct.unpack_from(self.e + 'I', self.b, self.p)[0]; self.p += 4; return v
    def i64(self): v = struct.unpack_from(self.e + 'q', self.b, self.p)[0]; self.p += 8; return v
    def align(self): self.p = (self.p + 3) & ~3
    def cstr(self):
        e = self.b.index(b'\0', self.p); s = self.b[self.p:e].decode('utf8', 'replace'); self.p = e + 1; return s
    def string(self):
        n = self.i32()
        if n < 0 or n > len(self.b) - self.p: raise ValueError('bad string length %d' % n)
        s = self.b[self.p:self.p + n].decode('utf8', 'replace'); self.p += n; self.align(); return s
    def pptr(self): return (self.i32(), self.i64())


def serialized_objects(sf):
    """返回 [(pathID, classID, 对象字节)]（只实现 Unity 2019+ 的格式，版本 ≥ 17）"""
    r = Reader(sf, 0, le=False)
    msize = r.u32(); fsize = r.u32(); ver = r.u32(); doff = r.u32()
    if ver < 17: raise ValueError('SerializedFile 版本太旧：%d' % ver)
    endian = r.u8(); r.p += 3
    if ver >= 22:
        msize = r.u32(); fsize = r.i64(); doff = r.i64(); r.i64()
    r.e = '>' if endian else '<'
    r.cstr()             # unity 版本
    r.i32()              # 平台
    has_tree = r.u8()
    types = []
    for _ in range(r.i32()):
        cid = r.i32(); r.u8(); sidx = r.i16()
        if cid == 114 or sidx >= 0: r.p += 16
        r.p += 16
        if has_tree:
            nn = r.i32(); sb = r.i32()
            r.p += nn * (32 if ver >= 19 else 24) + sb
            if ver >= 21:
                ndep = r.i32(); r.p += 4 * ndep
        types.append(cid)
    objs = []
    for _ in range(r.i32()):
        r.align()
        pid = r.i64()
        start = r.i64() if ver >= 22 else r.u32()
        size = r.u32(); tidx = r.i32()
        objs.append((pid, types[tidx], sf[doff + start: doff + start + size]))
    return objs


def mono_header(r):
    r.pptr(); r.u8(); r.align(); r.pptr()
    return r.string()   # m_Name


def skip_meta(r):
    n = r.i32()
    if n < 0 or n > 100000: raise ValueError('bad metadata count')
    r.p += 8 * n        # [SerializeReference] 列表：每项一个 rid(int64)


def parse_shared(b):
    r = Reader(b)
    name = mono_header(r)
    coll = r.string(); r.string()            # 表名、GUID
    entries = {}
    n = r.i32()
    if n < 0 or n > 200000: raise ValueError
    for _ in range(n):
        i = r.i64(); key = r.string(); skip_meta(r)
        entries[i] = key
    return coll, entries


def parse_table(b):
    r = Reader(b)
    name = mono_header(r)                     # 例如 'Item_zh'
    loc = r.string()                          # m_LocaleId.m_Code
    coll = name[:-(len(loc) + 1)] if name.endswith('_' + loc) else name
    r.pptr()                                  # m_SharedData
    skip_meta(r)                              # m_Metadata
    rows = {}
    n = r.i32()
    if n < 0 or n > 200000: raise ValueError
    for _ in range(n):
        i = r.i64(); txt = r.string(); skip_meta(r)
        rows[i] = txt
    return coll, loc, rows


def load_bundle_monos(path):
    out = []
    for name, data in read_unityfs(path).items():
        if name.endswith('.resS') or name.endswith('.resource'): continue
        try: objs = serialized_objects(data)
        except Exception: continue
        out += [b for pid, cid, b in objs if cid == 114]
    return out


# ---------------- 汇总 ----------------
class Loc:
    def __init__(self, folder, langs=('zh', 'en')):
        self.folder = folder
        self.keys = {}          # 表名 -> {id: 键名}
        for b in load_bundle_monos(os.path.join(folder, 'localization-assets-shared_assets_all.bundle')):
            try:
                coll, ent = parse_shared(b)
                self.keys[coll] = ent
            except Exception:
                pass
        self.text = {}          # 语言 -> 表名 -> {id: 文字}
        for lang in langs: self.load_lang(lang)

    def load_lang(self, lang):
        if lang in self.text: return
        fs = glob.glob(os.path.join(self.folder, 'localization-string-tables-*(%s)_assets_all.bundle' % lang))
        if not fs: raise SystemExit('找不到语言 %s 的 bundle' % lang)
        tabs = {}
        for b in load_bundle_monos(fs[0]):
            try:
                coll, loc, rows = parse_table(b)
                tabs.setdefault(coll, {}).update(rows)
            except Exception:
                pass
        self.text[lang] = tabs

    def rows(self, langs=('zh', 'en')):
        for coll in sorted(self.keys):
            for i, key in sorted(self.keys[coll].items(), key=lambda x: x[1]):
                yield coll, key, [self.text[l].get(coll, {}).get(i, '') for l in langs]


def find_dir(d):
    for p in [d, os.environ.get('PS_LOC'), '.', DEFAULT_DIR]:
        if p and os.path.exists(os.path.join(p, 'localization-assets-shared_assets_all.bundle')):
            return p
    sys.exit('找不到本地化 bundle 目录，请用 --dir 指定')


def one_line(s): return s.replace('\r', '').replace('\n', '\\n').replace('\t', ' ')


def main(argv):
    d = None
    if len(argv) >= 2 and argv[0] == '--dir': d = argv[1]; argv = argv[2:]
    if not argv: print(__doc__); return 1
    cmd = argv[0]
    langs = ('zh', 'en')
    if cmd == 'dump' and len(argv) > 2: langs = tuple(argv[2:])
    L = Loc(find_dir(d), langs)
    if cmd == 'tables':
        for coll in sorted(L.keys):
            print('%-40s %6d 条' % (coll, len(L.keys[coll])))
    elif cmd == 'key':
        q = argv[1].lower()
        for coll, key, t in L.rows(langs):
            if q in key.lower(): print('[%s] %s\n    中：%s\n    英：%s' % (coll, key, one_line(t[0]), one_line(t[1])))
    elif cmd == 'text':
        q = argv[1].lower()
        for coll, key, t in L.rows(langs):
            if any(q in x.lower() for x in t): print('[%s] %s\n    中：%s\n    英：%s' % (coll, key, one_line(t[0]), one_line(t[1])))
    elif cmd == 'dump':
        with open(argv[1], 'w', encoding='utf-8-sig', newline='') as f:
            f.write('\t'.join(['表', '键'] + list(langs)) + '\n')
            n = 0
            for coll, key, t in L.rows(langs):
                f.write('\t'.join([coll, key] + [one_line(x) for x in t]) + '\n'); n += 1
        print('已导出 %d 条到 %s' % (n, argv[1]))
    else:
        print(__doc__); return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
