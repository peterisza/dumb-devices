/*
 * Minimal startup for PY32F002B (ARM Cortex-M0+).
 * Vector table at 0x08000000, then: set SP, copy .data, zero .bss, call main.
 * All exceptions/IRQs point at a default infinite-loop handler.
 */
    .syntax unified
    .cpu cortex-m0plus
    .thumb

/* ---- Vector table ---------------------------------------------------- */
    .section .isr_vector,"a",%progbits
    .type g_pfnVectors, %object
    .global g_pfnVectors
g_pfnVectors:
    .word _estack                 /* 0x00 Initial stack pointer          */
    .word Reset_Handler           /* 0x04 Reset                          */
    .word Default_Handler         /* 0x08 NMI                            */
    .word Default_Handler         /* 0x0C HardFault                      */
    .word 0                       /* 0x10 Reserved                       */
    .word 0                       /* 0x14 Reserved                       */
    .word 0                       /* 0x18 Reserved                       */
    .word 0                       /* 0x1C Reserved                       */
    .word 0                       /* 0x20 Reserved                       */
    .word 0                       /* 0x24 Reserved                       */
    .word 0                       /* 0x28 Reserved                       */
    .word Default_Handler         /* 0x2C SVCall                         */
    .word 0                       /* 0x30 Reserved                       */
    .word 0                       /* 0x34 Reserved                       */
    .word Default_Handler         /* 0x38 PendSV                         */
    .word SysTick_Handler         /* 0x3C SysTick (weak, see below)      */
    /* Peripheral IRQs (0..31): USART1 (27) wakes the bus app's tick;
       EXTI4_15 (7) sees the eFuse FLT rising (lamp.c); all others unused. */
    .rept 7
    .word Default_Handler
    .endr
    .word EXTI4_15_IRQHandler     /* IRQ 7 EXTI lines 4-15 (weak)        */
    .rept 19
    .word Default_Handler
    .endr
    .word USART1_IRQHandler       /* IRQ 27 USART1 (weak, see below)    */
    .rept 4
    .word Default_Handler
    .endr
    .size g_pfnVectors, .-g_pfnVectors

/* ---- Reset handler --------------------------------------------------- */
    .section .text.Reset_Handler
    .weak Reset_Handler
    .type Reset_Handler, %function
    .global Reset_Handler
Reset_Handler:
    /* Set stack pointer (also loaded from the vector table by the core). */
    ldr   r0, =_estack
    mov   sp, r0

    /* Copy .data from flash (LMA) to RAM (VMA). */
    ldr   r0, =_sdata          /* dest pointer            */
    ldr   r1, =_edata          /* dest end                */
    ldr   r2, =_sidata         /* source (in flash)       */
.L_copy:
    cmp   r0, r1
    bcs   .L_copy_done
    ldr   r3, [r2]
    str   r3, [r0]
    adds  r0, r0, #4
    adds  r2, r2, #4
    b     .L_copy
.L_copy_done:

    /* Zero .bss. */
    ldr   r0, =_sbss
    ldr   r1, =_ebss
    movs  r2, #0
.L_zero:
    cmp   r0, r1
    bcs   .L_zero_done
    str   r2, [r0]
    adds  r0, r0, #4
    b     .L_zero
.L_zero_done:

    bl    main
.L_hang:
    b     .L_hang
    .size Reset_Handler, .-Reset_Handler

/* ---- Default handler ------------------------------------------------- */
    /* SysTick_Handler and USART1_IRQHandler: the app "bus" defines them;
       everything else gets the default. */
    .weak SysTick_Handler
    .thumb_set SysTick_Handler, Default_Handler
    .weak USART1_IRQHandler
    .thumb_set USART1_IRQHandler, Default_Handler
    .weak EXTI4_15_IRQHandler
    .thumb_set EXTI4_15_IRQHandler, Default_Handler

    .section .text.Default_Handler,"ax",%progbits
    .type Default_Handler, %function
    .weak Default_Handler
    .global Default_Handler
Default_Handler:
    b     Default_Handler
    .size Default_Handler, .-Default_Handler
