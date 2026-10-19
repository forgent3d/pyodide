"""Exports of the lean main module (FORGENT3D_LEAN=1, Makefile.envs).

With MAIN_MODULE=1 + EXPORT_ALL the main module exports every symbol (~8.5k), so wasm-ld can drop
nothing. The lean build exports only what something outside the module reaches:
  - Pyodide's own JS runtime: the EXPORTS list in Makefile.envs, plus the dlopen entry points its
    package manager calls (src/js/types.ts PackageManagerModule);
  - the side modules forgent3d loads (the vendored numpy wheel; the value-provenance tracer's C
    extension, perf/tracer-native): every symbol a .so imports from
    `env` / `GOT.func` / `GOT.mem` that the reference (upstream, EXPORT_ALL) main module exports.
    Not "minus what the wheel's other .so define": extension modules load RTLD_LOCAL, so a symbol
    two of them share still resolves through the main module when the main module has it.
Usage: python gen-exports.py <Makefile.envs> <upstream pyodide.asm.wasm> <out.txt> <side module>...
A side module is a .whl (every .so in it), a .so, or a .txt with one imported symbol per line.
Imports the reference main module does not export are listed: for a wheel they are symbols its own
modules share (numpy's C++ inlines, random_*); for anything else they will not resolve at load.
"""
import re
import sys
import zipfile


def leb(b, i):
    r = s = 0
    while True:
        c = b[i]
        i += 1
        r |= (c & 0x7F) << s
        s += 7
        if c < 0x80:
            return r, i


def name(b, i):
    n, i = leb(b, i)
    return b[i : i + n].decode(), i + n


def sections(b):
    i = 8
    while i < len(b):
        sid = b[i]
        n, i = leb(b, i + 1)
        yield sid, i
        i += n


def imports_exports(b):
    imp, exp = set(), set()
    for sid, i in sections(b):
        if sid == 2:
            cnt, j = leb(b, i)
            for _ in range(cnt):
                mod, j = name(b, j)
                fn, j = name(b, j)
                kind = b[j]
                j += 1
                if kind == 0:
                    _, j = leb(b, j)
                elif kind in (1, 2):
                    if kind == 1:
                        j += 1
                    flags = b[j]
                    _, j = leb(b, j + 1)
                    if flags & 1:
                        _, j = leb(b, j)
                elif kind == 3:
                    j += 2
                elif kind == 4:
                    _, j = leb(b, j + 1)
                # env's non-function imports (memory, the table, __stack_pointer / __memory_base,
                # the __cpp_exception tag) are the dynamic linker's own, not main-module exports
                if mod in ("GOT.func", "GOT.mem") or (mod == "env" and kind == 0):
                    imp.add(fn)
        elif sid == 7:
            cnt, j = leb(b, i)
            for _ in range(cnt):
                fn, j = name(b, j)
                _, j = leb(b, j + 1)
                exp.add(fn)
    return imp, exp


# called by Pyodide's package manager (src/js/types.ts PackageManagerModule), not in EXPORTS
PACKAGE_MANAGER = ["_emscripten_dlopen_promise", "_dlerror"]


def main():
    envs, reference, out, *modules = sys.argv[1:]
    _, core = imports_exports(open(reference, "rb").read())
    text = open(envs).read()
    block = re.search(r"^EXPORTS=(.*?)\n\n", text, re.S | re.M).group(1)
    pyodide = [s.strip() for s in re.split(r"[,\\\s]+", block) if s.strip()]
    side = set()
    for path in modules:
        if path.endswith(".whl"):
            with zipfile.ZipFile(path) as z:
                imp = set().union(*(imports_exports(z.read(m))[0] for m in z.namelist() if m.endswith(".so")))
        elif path.endswith(".so"):
            imp = imports_exports(open(path, "rb").read())[0]
        else:
            imp = {line.strip() for line in open(path) if line.strip() and not line.startswith("#")}
        missing = sorted(imp - core)
        side |= imp & core
        print(f"{path}: {len(imp & core)} from the main module, {len(missing)} not exported by it")
        if missing and not path.endswith(".whl"):
            print("  " + "\n  ".join(missing))
    syms = list(dict.fromkeys(pyodide + PACKAGE_MANAGER + sorted("_" + s for s in side)))
    with open(out, "w") as f:
        f.write("\n".join(syms) + "\n")
    print(f"{len(syms)} exports ({len(pyodide)} pyodide runtime, {len(side)} side-module)")


main()
