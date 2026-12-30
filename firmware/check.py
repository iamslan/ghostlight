"""Checks on build/ghost.bin before it goes anywhere near the Ghost."""
import re, struct, subprocess, sys
T = sys.argv[1]; E = "build/ghost.elf"
run = lambda *a: subprocess.run([T + a[0], *a[1:]], capture_output=True, text=True).stdout
bad = 0
def ok(c, t):
    global bad; bad += not c; print(("PASS " if c else "FAIL ") + t)
sym = {l.split()[2]: int(l.split()[0], 16) for l in run("nm", E).splitlines() if len(l.split()) == 3}
dis = run("objdump", "-d", "--no-show-raw-insn", E)
b = open("build/ghost.bin", "rb").read()
ok(sym["Reset_Handler"] & ~1 == 0x1007D200, "entry point is the first byte the loader jumps to")
ok(re.search(r"1007d200:\s+ldr(\.w)?\s+sp", dis), "it starts by setting its own stack")
ok(0x1007D200 + len(b) <= 0x10266000, "fits: %d of %d bytes" % (len(b), 0x10266000 - 0x1007D200))
load = [(int(m[1], 16), int(m[2], 16), int(m[3], 16), m[0]) for m in re.findall(r"^\s*\d+\s+(\S+)\s+(\w+)\s+(\w+)\s+(\w+).*\n\s+.*LOAD", run("objdump", "-h", E), re.M)]
ok(load and all(0x1007D200 <= l and l + n <= 0x10266000 for n, v, l, s in load), "every loaded section stays in the app area: " + ", ".join(x[3] for x in load))
ok(b[sym["__etext"] - 0x1007D200:][:4] == struct.pack("<I", sym["__StackTop"]), "interrupt table is where start-up copies it from")
ok(sym["__StackTop"] == 0x2003FC00 and sym["__data_start__"] == 0x20000000, "RAM layout")
def callers(name):
    out, cur = set(), None
    for l in dis.splitlines():
        m = re.match(r"\w+ <(.+)>:", l)
        if m: cur = m[1]
        elif re.search(r"\b(bl|b|b\.w|b\.n)\s+\w+ <%s>" % re.escape(name), l): out.add(cur)
    return out - {name}
writers = {f for f in sym if re.match(r"(hal_flash|flash_sfc|flash)_(write|erase|program)", f) and not f.startswith("flash_write_sr") and f != "flash_write_sector"}
alive = {f for f in writers if callers(f) - writers}
ptr = {f for f in writers if struct.pack("<I", sym[f] | 1) in b}
ok(writers and not alive and not ptr, "flash writing code is never reached (%s)" % ", ".join(sorted(writers)))
ram = [int(l.split()[0], 16) for l in run("nm", E).splitlines() if l.endswith(" write_sector_ram")]
ok(ram and ram[0] < 0x10000000 and callers("write_sector_ram") | callers("__write_sector_ram_veneer") == {"flash_write_sector"}, "our flash writer runs from RAM, behind its range check")
body = re.search(r"<write_sector_ram>:\n(.*?)\n\n", dis, re.S)[1]
ok(not re.search(r"\bblx?\s", body), "the flash writer calls nothing outside itself")
ok("nvdm_init" not in sym, "original settings module is not in the image")
ok("cpsie\ti" in dis or "cpsie  i" in dis or re.search(r"cpsie\s+i", dis), "interrupts are switched on by the scheduler")
ok(not {"halWDTConfig", "WDT_LISR", "halWDTSoftwareReset"} & set(sym), "the SDK watchdog code that never resets is not in the image")
for d in ("hal_uart_init", "exception_reboot"): ok(callers(d), "%s used by: %s" % (d, ", ".join(sorted(callers(d)))))
print("hal_pinmux_set_function used by:", sorted(callers("hal_pinmux_set_function")))
print("hal_gpio_set_direction used by:", sorted(callers("hal_gpio_set_direction")))
sys.exit(bad and 1)
