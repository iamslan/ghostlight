"""Build the Ghost base firmware with MediaTek's LinkIt SDK v4.6.2 and GCC 4.8.3.

  python build.py --sdk DIR --gcc DIR      (or set GHOST_SDK and GHOST_GCC)
"""
import argparse, hashlib, os, re, struct, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sdkmake import Make

HERE = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
CODE, END = 0x1007D200, 0x10266000
APP = "project/linkit7697_hdk/apps/lwip_socket"
# Replaced by our own code, or left out on purpose (nvdm would write to the original settings).
SKIP = re.compile(r"/src/(main|sys_init|ept_gpio_var|ept_eint_var)\.c$|bsp_gpio_ept_config\.c$|MTK/nvdm")
DROP = ("-DMTK_NVDM_ENABLE", "-DMTK_EXTERNAL_FLASH_ENABLE", "-gdwarf-2")
EXTRA = ["driver/chip/mt7687/src/hal_pwm.c"]
WRAP = "malloc calloc realloc free hal_flash_write hal_flash_erase hal_uart_init".split()

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sdk", default=os.environ.get("GHOST_SDK"))
    p.add_argument("--gcc", default=os.environ.get("GHOST_GCC"))
    p.add_argument("--app", action="append", default=[], metavar="FILE.c", help="your own app; may be given more than once")
    a = p.parse_args()
    if not a.sdk or not a.gcc: p.error("tell me where the SDK and the compiler are: --sdk and --gcc, or GHOST_SDK and GHOST_GCC (see docs/building.md)")
    sdk = a.sdk.replace("\\", "/"); tool = a.gcc.replace("\\", "/") + "/bin/arm-none-eabi-"
    out = HERE + "/build"; os.makedirs(out + "/obj", exist_ok=True)
    if os.path.exists(out + "/ghost.bin"): os.remove(out + "/ghost.bin")     # a failed build must not leave an old image behind

    m = Make(dict(SOURCE_DIR=sdk, SDK_PATH=sdk, PWD=sdk + "/" + APP + "/GCC", APP_PATH=APP, OUTPATH=out, BUILD_DIR=out,
                  FEATURE=sdk + "/" + APP + "/GCC/feature.mk"))
    m.read(sdk + "/" + APP + "/GCC/Makefile")
    if m.missing: sys.exit("missing SDK files: %s" % m.missing)
    machine = m.words("ALLFLAGS") + m.words("FPUFLAGS")
    flags = [f.replace("\\", "") for f in m.words("CFLAGS") if f not in DROP and (not f.startswith("-I") or os.path.isdir(f[2:]))]
    flags = ["-I" + HERE + "/src/lwip"] + flags + ["-I" + HERE + "/src"] + ["-Wno-builtin-macro-redefined"]

    jobs = [(sdk + "/" + f, f) for f in m.words("C_FILES") if not SKIP.search("/" + f)]
    jobs += [(sdk + "/" + f, f) for f in m.words("S_FILES")]
    jobs += [(HERE + "/src/" + f, "ghost/" + f) for f in sorted(os.listdir(HERE + "/src")) if f.endswith(".c")]
    jobs += [(os.path.abspath(f).replace("\\", "/"), "ghost/app_" + os.path.basename(f)) for f in a.app]
    jobs += [(sdk + "/" + f, f) for f in EXTRA if f not in m.words("C_FILES")]
    tag = hashlib.sha1(" ".join(flags).encode()).hexdigest()

    def compile_one(j):                      # __FILE__ without its folder: the firmware must not carry the builder's user name
        src, name = j; ours = name.startswith("ghost/")
        obj = "%s/obj/%s_%s.o" % (out, os.path.basename(name)[:-2][:24], hashlib.sha1(name.encode()).hexdigest()[:6]); stamp = obj + ".tag"   # short: Windows path limit
        if not ours and os.path.exists(stamp) and open(stamp).read() == tag and os.path.getmtime(obj) > os.path.getmtime(src):
            return obj, "", 0
        cmd = [tool + "gcc"] + (machine if src.endswith(".s") else flags) + (["-Wextra"] if ours else ["-w"]) + ['-D__FILE__="%s"' % os.path.basename(src), "-c", src, "-o", obj]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0: open(stamp, "w").write(tag)
        return obj, r.stderr, r.returncode
    with ThreadPoolExecutor(max(2, (os.cpu_count() or 4) - 2)) as ex: res = list(ex.map(compile_one, jobs))
    bad = 0
    for (src, name), (_, err, rc) in zip(jobs, res):
        if rc or (err and name.startswith("ghost/")): print("--- %s\n%s" % (name, err[:2500])); bad += rc != 0
    if bad: sys.exit("%d file(s) failed" % bad)

    ld = open(sdk + "/" + APP + "/GCC/mt7687_flash.ld").read()
    ld, n = re.subn(r"ORIGIN\s*=\s*0x10079000,\s*LENGTH\s*=\s*0x001ED000", "ORIGIN = 0x%08X, LENGTH = 0x%X" % (CODE, END - CODE), ld)
    if n != 1: sys.exit("unexpected linker script")
    open(out + "/ghost.ld", "w").write(ld)
    link = machine + ["--specs=nano.specs", "-nostartfiles", "-fno-use-linker-plugin"] + ["-Wl,-wrap=" + w for w in WRAP] + \
        ["-Wl,-T," + out + "/ghost.ld", "-Wl,--gc-sections", "-Wl,-Map=" + out + "/ghost.map", "-Wl,--start-group"] + \
        [r[0] for r in res] + m.words("LIBS") + ["-lnosys", "-Wl,--end-group", "-lm", "-o", out + "/ghost.elf"]
    open(out + "/link.txt", "w").write("\n".join('"%s"' % x for x in link))
    r = subprocess.run([tool + "gcc", "@" + out + "/link.txt"], capture_output=True, text=True)
    if r.stderr: print(r.stderr[:6000])
    if r.returncode: sys.exit("link failed")
    subprocess.run([tool + "objcopy", "-O", "binary", out + "/ghost.elf", out + "/ghost.bin"], check=True)
    print(subprocess.run([tool + "size", out + "/ghost.elf"], capture_output=True, text=True).stdout)
    print("%d files, %s, %d bytes, SHA-256 %s" % (len(jobs), "build/ghost.bin", os.path.getsize(out + "/ghost.bin"),
          hashlib.sha256(open(out + "/ghost.bin", "rb").read()).hexdigest()))

if __name__ == "__main__": main()
