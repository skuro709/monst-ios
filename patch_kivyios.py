#!/usr/bin/env python3
# 使い方: python patch_kivyios.py kivy-ios   (kivy-ios のフォルダを指定)
import sys, re, pathlib
root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "kivy-ios")
PY, MAJ = "3.14.0", "3.14"

def patch(rel, pairs):
    p = root / rel
    s = p.read_text()
    for pat, rep in pairs:
        s2 = re.sub(pat, rep, s, flags=re.M)
        if s2 == s:
            print("!! 未一致（手で確認）:", rel, pat)
        s = s2
    p.write_text(s)
    print("patched", rel)

patch("kivy_ios/toolchain.py", [
    (r'-miphoneos-version-min=9\.0', '-miphoneos-version-min=13.0'),
    (r'-miphonesimulator-version-min=9\.0', '-miphonesimulator-version-min=13.0'),
    (r'-mmacosx-version-min=10\.9', '-mmacosx-version-min=11.0'),
])
patch("kivy_ios/recipes/python3/__init__.py", [
    (r'version = "3\.11\.\d+"',            f'version = "{PY}"'),
    (r'library = "libpython3\.11\.a"',     f'library = "libpython{MAJ}.a"'),
    (r'set_python\(self, "3\.11"\)',       f'set_python(self, "{MAJ}")'),
    (r'python_ver_dir = "python3\.11"',    f'python_ver_dir = "python{MAJ}"'),
    (r'python3\.11',                       f'python{MAJ}'),
    (r'config-3\.11-darwin',               f'config-{MAJ}-darwin'),
    (r'python311\.zip',                    'python314.zip'),
    (r'.*apply_patch\("configure\.patch"\)\n', ''),
    (r'("CC=\{\}"\.format\(build_env\["CC"\]\),\n)',
     r'\1                "CPP={} -E".format(build_env["CC"]),' + '\n'
     '                "CXX={}".format(build_env["CXX"]),\n'
     '                "AR={}".format(build_env["AR"]),\n'
     '                "RANLIB={}".format(sh.xcrun("-find", "-sdk", plat.sdk, "ranlib").strip()),\n'
     '                "STRIP={}".format(sh.xcrun("-find", "-sdk", plat.sdk, "strip").strip()),\n'
     '                "LDSHARED={} -bundle -undefined dynamic_lookup".format(build_env["CC"]),\n'
     '                "LDCXXSHARED={} -bundle -undefined dynamic_lookup".format(build_env["CXX"]),\n'
     '                "LINKFORSHARED=-framework CoreFoundation",\n'
     '                "PKG_CONFIG=false",\n'),
    (r'"LDFLAGS=\{\} -undefined dynamic_lookup"', '"LDFLAGS={}"'),
    (r'("ac_cv_func_pthread_getcpuclockid=no",\n)',
     r'\1                "ac_cv_func_pthread_getattr_np=no",' + '\n'
     '                "ac_cv_func_pthread_condattr_setclock=no",\n'),
])
patch("kivy_ios/recipes/python3/ModulesSetup", [
    (r'^_blake2 .*\n', '_blake2 blake2module.c\n'),
    (r'^_contextvars .*\n', ''),
    (r'^_crypt .*\n', ''),
    (r'^_sha3 .*\n', '_sha3 sha3module.c\n'),
    (r'^_sha256 .*\n', '_sha2 sha2module.c\n'),
    (r'^_sha512 .*\n', ''),
    (r'^audioop .*\n', ''),
    (r'^_hashlib .*', '_hashlib _hashopenssl.c -lssl -lcrypto -DUSE_SSL'),
    (r'^_ssl .*', '_ssl _ssl.c -lssl -lcrypto -DUSE_SSL'),
    (r'_sqlite/util\.c -DSQLITE_OMIT_LOAD_EXTENSION',
     '_sqlite/util.c -DSQLITE_OMIT_LOAD_EXTENSION -lsqlite3'),
    (r'^_ctypes_test .*\n', ''),
    (r'^_testbuffer .*\n', ''),
    (r'^_testinternalcapi .*\n', ''),
    (r'^_testimportmultiple .*\n', ''),
])
patch("kivy_ios/recipes/python3/ModulesSetup.mobile", [
    (r"(_ctypes .*ffi)$", r"\1 -lffi"),
])
patch("kivy_ios/recipes/hostpython3/__init__.py", [
    (r'version = "3\.11\.\d+"',            f'version = "{PY}"'),
    (r'set_hostpython\(self, "3\.11"\)',   f'set_hostpython(self, "{MAJ}")'),
    (r'\.cpython-311m?-darwin\.so',        f'.cpython-{MAJ.replace(".", "")}-darwin.so'),
    (r'.*apply_patch\("disable_sysconfig_cflags\.patch"\)\n', ''),
    (r'-mmacosx-version-min=10\.12',       '-mmacosx-version-min=11.0'),
])

# Python 3.12以降はsetuptoolsが同梱されないため、最新版を入れてパッチ適用をやめる
p = root / "kivy_ios/recipes/hostpython3/__init__.py"
s = p.read_text()
i = s.index("        # hostpython3 installs bundled")
s = s[:i] + '''        pip = sh.Command(
            join(self.ctx.dist_dir, "hostpython3", "bin", "pip3"))
        shprint(pip, "install", "setuptools")
'''
s += "\n\nrecipe = Hostpython3Recipe()\n"
p.write_text(s)
print("patched hostpython3 setuptools")

# Python 3.14のconfigureはiOSで--enable-frameworkを必須にするが、
# kivy-iosは静的ライブラリ前提のため、frameworkなしの設定に置き換える
p = root / "kivy_ios/recipes/python3/__init__.py"
s = p.read_text()
old = '        self.apply_patch("dynload_shlib.patch")\n'
new = old + '''        with open(join(self.build_dir, "configure")) as fd:
            configure = fd.read()
        configure = configure.replace(
            'iOS) as_fn_error $? "iOS builds must use --enable-framework" "$LINENO" 5 ;;',
            'iOS) PYTHONFRAMEWORK=; PYTHONFRAMEWORKDIR=no-framework; '
            'PYTHONFRAMEWORKPREFIX=; PYTHONFRAMEWORKINSTALLDIR=; '
            'PYTHONFRAMEWORKINSTALLNAMEPREFIX=; RESSRCDIR=; '
            'FRAMEWORKINSTALLFIRST=; FRAMEWORKINSTALLLAST=; '
            'FRAMEWORKALTINSTALLFIRST=; FRAMEWORKALTINSTALLLAST=; '
            'FRAMEWORKPYTHONW=; INSTALLTARGETS="commoninstall bininstall maninstall"; '
            'FRAMEWORKUNIXTOOLSPREFIX="${prefix}"; enable_framework= ;;')
        configure = configure.replace(
            'MODULE_DEPS_SHARED="$MODULE_DEPS_SHARED '
            '\\\\$(PYTHONFRAMEWORKDIR)/\\\\$(PYTHONFRAMEWORK)"',
            'MODULE_DEPS_SHARED="$MODULE_DEPS_SHARED"')
        with open(join(self.build_dir, "configure"), "w") as fd:
            fd.write(configure)
'''
assert old in s
p.write_text(s.replace(old, new))
print("patched python3 configure framework check")