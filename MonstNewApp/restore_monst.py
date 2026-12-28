#!/usr/bin/env python3
# restore_monst.py  usage: python restore_monst.py MonstNewApp_v1.0.0.apk main.py
import sys, os, io, struct, zlib, base64, hashlib, tarfile, shutil, zipfile

class MR:  # Python 3.14 marshal を読む最小リーダ
    def __init__(s, b, p=0): s.b, s.p, s.refs = b, p, []
    def take(s, n): v = s.b[s.p:s.p+n]; s.p += n; return v
    def i32(s): v = struct.unpack_from('<i', s.b, s.p)[0]; s.p += 4; return v
    def i16(s): v = struct.unpack_from('<h', s.b, s.p)[0]; s.p += 2; return v
    def rstr(s): return s.take(s.i32()).decode('utf-8', 'surrogatepass')
    def obj(s):
        t = s.take(1)[0]; flag = t & 0x80; t = chr(t & 0x7f)
        if t in '0NS': v = None
        elif t == 'F': v = False
        elif t == 'T': v = True
        elif t == '.': v = Ellipsis
        elif t == 'i': v = s.i32()
        elif t == 'I': v = struct.unpack_from('<q', s.b, s.p)[0]; s.p += 8
        elif t == 'l':
            n = s.i32(); neg = n < 0; n = abs(n); v = 0
            for i in range(n): v |= (s.i16() & 0x7fff) << (15 * i)
            v = -v if neg else v
        elif t == 'g': v = struct.unpack_from('<d', s.b, s.p)[0]; s.p += 8
        elif t == 'y': v = complex(*struct.unpack_from('<dd', s.b, s.p)); s.p += 16
        elif t == 's': v = s.take(s.i32())
        elif t in 'utaA': v = s.rstr()
        elif t in 'zZ': v = s.take(s.take(1)[0]).decode('ascii')
        elif t == ')':
            arr = []; flag and s.refs.append(arr)
            for i in range(s.take(1)[0]): arr.append(s.obj())
            return arr
        elif t in '([':
            arr = []; flag and s.refs.append(arr)
            for i in range(s.i32()): arr.append(s.obj())
            v = arr
        elif t in '<>':
            arr = []; flag and s.refs.append(arr)
            for i in range(s.i32()): arr.append(s.obj())
            v = arr
        elif t == 'r': return s.refs[s.i32()]
        elif t == ':': s.obj(); s.obj(); s.obj(); v = None
        elif t == 'c':
            co = {'argcount': s.i32(), 'posonly': s.i32(), 'kwonly': s.i32(), 'stack': s.i32(), 'flags': s.i32()}
            flag and s.refs.append(co)
            for k in ('code_object', 'consts', 'names', 'localsplusnames', 'localspluskinds',
                      'filename', 'name', 'qualname'):
                co[k] = s.obj()
            co['firstlineno'] = s.i32()
            co['linetable'] = s.obj(); co['exceptiontable'] = s.obj()
            return co
        else: raise RuntimeError('marshal type %r @%d' % (t, s.p - 1))
        flag and s.refs.append(v)
        return v

CACHE = {92:4,44:5,119:1,56:1,57:1,70:1,96:1,80:9,110:4,52:3,55:3,38:1,106:1,75:1,39:3,103:1,100:1,101:1,102:1}
EXT, LOAD_CONST, LOAD_SMALL_INT, LIST_APPEND, LIST_EXTEND, STORE_NAME = 69, 82, 94, 78, 79, 116

def decode_loader(pyc):
    co = MR(pyc, 16).obj()
    code = co['code_object']; consts = co['consts']; names = co['names']
    P, O, A, B = [], [], [], []; phase, pend, i, ext = 'P', None, 0, 0
    while i < len(code):
        op, arg = code[i], code[i + 1]; i += 2
        if op == EXT: ext = (ext << 8) | arg; continue
        full = (ext << 8) | arg; ext = 0
        if op == LOAD_CONST: pend = ('c', consts[full])
        elif op == LOAD_SMALL_INT: pend = ('i', full)
        elif op == LIST_APPEND:
            if pend and phase == 'P': P.append(pend[1])
            elif pend and phase == 'O': O.append(pend[1])
            pend = None
        elif op == LIST_EXTEND:
            if pend and phase == 'A': A.append(pend[1])
            elif pend and phase == 'B': B.append(pend[1])
            pend = None
        elif op == STORE_NAME:
            nm = names[full]
            phase = {'_p': 'O', '_o': 'A', '_a': 'B', '_b2': 'END'}.get(nm, phase)
        i += CACHE.get(op, 0) * 2
    c = [None] * len(P)
    for i, j in enumerate(O): c[j] = P[i]
    d = base64.b85decode(''.join(c).encode())
    s = b''.join(bytes(reversed(bytes(x ^ (B[k][n] & 0xFF) for n, x in enumerate(A[k])))) for k in range(4))
    key = hashlib.shake_256(s).digest(len(d))
    payload = zlib.decompress(bytes(a ^ b for a, b in zip(d, key)))
    return pyc[:16], payload          # 16バイトヘッダ + 本物の code object

def main():
    apk = sys.argv[1]; patch = sys.argv[2] if len(sys.argv) > 2 else None
    out = 'monstnewapp'; os.makedirs(out, exist_ok=True)
    tf = tarfile.open(fileobj=io.BytesIO(zipfile.ZipFile(apk).read('assets/private.tar')), mode='r:gz')
    get = lambda n: tf.extractfile(n).read()
    for n in ['masters.zip', 'gate_icon.png', 'NotoSansJP-Regular.ttf', 'cacert.pem',
              'monst_version.json', 'p4a_env_vars.txt', 'sitecustomize.pyc']:
        open(os.path.join(out, os.path.basename(n)), 'wb').write(get(n))
    hdr, payload = decode_loader(get('monst_gui_core.pyc'))
    open(os.path.join(out, 'monst_gui_core.pyc'), 'wb').write(hdr + payload)
    if patch:
        shutil.copy(patch, os.path.join(out, 'main.py'))
    else:
        hdr, payload = decode_loader(get('main.pyc'))
        open(os.path.join(out, 'main_orig.pyc'), 'wb').write(hdr + payload)
        print('main.py 未指定：main_orig.pyc を出力（パッチ版を渡せば main.py になります）')
    print('復元完了:', out, '→ buildozer / Python3.14+Kivy でそのまま実行可')

if __name__ == '__main__':
    main()