/*
 * Linker script for a PY32F002B application behind the ddboot bootloader
 * (bus-protocol.md section 13; layout in include/ddboot/handoff.h).
 *   FLASH : 0x08000C00-0x08005F7F (21,376 bytes); the vector table at the start
 *           (the bootloader sets VTOR). The bootloader is below, the image
 *           record in the last page.
 *   RAM   : from 0x20000004; the first word is the handoff to the bootloader.
 * Otherwise as the devices' own py32f002bx5.ld.
 */
ENTRY(Reset_Handler)

MEMORY
{
    FLASH (rx)  : ORIGIN = 0x08000C00, LENGTH = 0x5380
    RAM   (xrw) : ORIGIN = 0x20000004, LENGTH = 3K - 4
}

/* Top of stack = end of RAM. */
_estack = 0x20000C00;

_Min_Heap_Size  = 0x0;
_Min_Stack_Size = 0x200;

SECTIONS
{
    .isr_vector :
    {
        . = ALIGN(4);
        KEEP(*(.isr_vector))
        . = ALIGN(4);
    } >FLASH

    .text :
    {
        . = ALIGN(4);
        *(.text)
        *(.text*)
        *(.rodata)
        *(.rodata*)
        *(.glue_7)
        *(.glue_7t)
        KEEP(*(.init))
        KEEP(*(.fini))
        . = ALIGN(4);
        _etext = .;
    } >FLASH

    /* Used by the startup copy loop as the .data load address. */
    _sidata = LOADADDR(.data);

    .data :
    {
        . = ALIGN(4);
        _sdata = .;
        *(.data)
        *(.data*)
        . = ALIGN(4);
        _edata = .;
    } >RAM AT >FLASH

    .bss :
    {
        . = ALIGN(4);
        _sbss = .;
        __bss_start__ = _sbss;
        *(.bss)
        *(.bss*)
        *(COMMON)
        . = ALIGN(4);
        _ebss = .;
        __bss_end__ = _ebss;
    } >RAM

    ._user_heap_stack :
    {
        . = ALIGN(8);
        . = . + _Min_Heap_Size;
        . = . + _Min_Stack_Size;
        . = ALIGN(8);
    } >RAM

    .ARM.attributes 0 : { *(.ARM.attributes) }
    /DISCARD/ : { *(.note.GNU-stack) *(.gnu_debuglink) }
}
