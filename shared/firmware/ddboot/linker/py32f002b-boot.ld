/*
 * ddboot on the PY32F002B (24 KB flash, 3 KB RAM).
 *   FLASH: the first 3 KB (0x08000000-0x08000BFF); the application follows.
 *   RAM:   from 0x20000004; the first word is the handoff (ddboot/handoff.h).
 * The RAM functions (.ramfunc) are copied with .data at start-up.
 */
ENTRY(Reset_Handler)

MEMORY
{
    FLASH (rx)  : ORIGIN = 0x08000000, LENGTH = 3K
    RAM   (xrw) : ORIGIN = 0x20000004, LENGTH = 3K - 4
}

_estack = 0x20000C00;
_Min_Stack_Size = 0x200;

SECTIONS
{
    .isr_vector : { KEEP(*(.isr_vector)) } >FLASH

    .text :
    {
        . = ALIGN(4);
        *(.text) *(.text*) *(.rodata) *(.rodata*)
        . = ALIGN(4);
    } >FLASH

    _sidata = LOADADDR(.data);
    .data :
    {
        . = ALIGN(4);
        _sdata = .;
        *(.ramfunc) *(.ramfunc*)
        *(.data) *(.data*)
        . = ALIGN(4);
        _edata = .;
    } >RAM AT >FLASH

    .bss (NOLOAD) :
    {
        . = ALIGN(4);
        _sbss = .;
        *(.bss) *(.bss*) *(COMMON)
        . = ALIGN(4);
        _ebss = .;
    } >RAM

    ._stack (NOLOAD) :
    {
        . = ALIGN(8);
        . = . + _Min_Stack_Size;
    } >RAM

    .ARM.attributes 0 : { *(.ARM.attributes) }
    /DISCARD/ : { *(.note.GNU-stack) *(.gnu_debuglink) *(.ARM.exidx*) *(.init_array*) *(.ctors*) }
}

ASSERT(SIZEOF(.isr_vector) + SIZEOF(.text) + SIZEOF(.data) <= 3K, "bootloader larger than 3 KB")
