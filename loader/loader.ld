/* Stored at 0x10079000 (16 KB slot), runs from RAM above the bootloader's own. */
MEMORY {
  FLASH (rx)  : ORIGIN = 0x10079000, LENGTH = 16K
  RAM   (rwx) : ORIGIN = 0x20010000, LENGTH = 64K
}
ENTRY(entry)
SECTIONS {
  .entry : { KEEP(*(.entry)) . = ALIGN(4); } > FLASH
  .ram : { __ram_start = .; *(.text*) *(.rodata*) *(.data*) . = ALIGN(4); __ram_end = .; } > RAM AT > FLASH
  __ram_load = LOADADDR(.ram);
  .bss (NOLOAD) : { *(.bss*) *(COMMON) . = ALIGN(4); __bss_end = .; } > RAM
  /DISCARD/ : { *(.ARM.*) *(.comment) *(.note*) }
}
