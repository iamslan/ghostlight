MEMORY { RAM (rwx) : ORIGIN = 0x20000000, LENGTH = 4K }
SECTIONS { .all : { KEEP(*(.vectors)) *(.text*) *(.rodata*) *(.data*) *(.bss*) } > RAM /DISCARD/ : { *(.ARM.*) *(.comment) *(.note*) } }
