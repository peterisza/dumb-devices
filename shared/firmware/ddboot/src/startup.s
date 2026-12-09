/*
 * ddboot start-up for the PY32F002B (Cortex-M0+): system vectors only (the
 * bootloader runs without interrupts), copy .data (including the RAM
 * functions in .ramfunc), zero .bss, call main. A fault restarts the chip.
 */
    .syntax unified
    .cpu cortex-m0plus
    .thumb

    .section .isr_vector,"a",%progbits
    .global g_pfnVectors
g_pfnVectors:
    .word _estack
    .word Reset_Handler
    .word Fault_Handler          /* NMI */
    .word Fault_Handler          /* HardFault */
    .rept 7
    .word 0
    .endr
    .word Fault_Handler          /* SVCall */
    .word 0
    .word 0
    .word Fault_Handler          /* PendSV */
    .word Fault_Handler          /* SysTick: its interrupt is never enabled */
    .size g_pfnVectors, .-g_pfnVectors

    .section .text.Reset_Handler
    .global Reset_Handler
    .type Reset_Handler, %function
Reset_Handler:
    ldr   r0, =_estack
    mov   sp, r0
    ldr   r0, =_sdata
    ldr   r1, =_edata
    ldr   r2, =_sidata
1:  cmp   r0, r1
    bcs   2f
    ldr   r3, [r2]
    str   r3, [r0]
    adds  r0, r0, #4
    adds  r2, r2, #4
    b     1b
2:  ldr   r0, =_sbss
    ldr   r1, =_ebss
    movs  r2, #0
3:  cmp   r0, r1
    bcs   4f
    str   r2, [r0]
    adds  r0, r0, #4
    b     3b
4:  bl    main
    b     Fault_Handler
    .size Reset_Handler, .-Reset_Handler

    .section .text.Fault_Handler
    .global Fault_Handler
    .type Fault_Handler, %function
Fault_Handler:
    ldr   r0, =0xE000ED0C        /* SCB AIRCR */
    ldr   r1, =0x05FA0004        /* VECTKEY + SYSRESETREQ */
    str   r1, [r0]
5:  b     5b
    .size Fault_Handler, .-Fault_Handler
