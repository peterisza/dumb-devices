/*
 * py32f002b.h - Minimal register definitions for the Puya PY32F002B
 *               (ARM Cortex-M0+), covering only what this firmware uses.
 *
 * Every address, offset and bit below was checked against:
 *   - PY32F002B Reference Manual V1.0: memory map (3.2), RCC (8.6),
 *     GPIO (9.4), SYSCFG (10.1), COMP (14.4), TIM1 (15.4), IWDG (18.4)
 *   - PY32F002B datasheet V0.3: pin definitions, AF tables 3-4 / 3-5
 *   - Puya CMSIS header py32f002bx5.h (base addresses)
 * Register offsets the code relies on are pinned with _Static_assert.
 *
 * This is intentionally a small subset, not a full device header.
 */
#ifndef PY32F002B_MINIMAL_H
#define PY32F002B_MINIMAL_H

#include <stddef.h>
#include <stdint.h>

#define __IO volatile

/* The bus app is C++, where the C11 keyword is spelled static_assert. */
#if defined(__cplusplus) && !defined(_Static_assert)
#define _Static_assert static_assert
#endif

/* ---- Reset and clock control (RCC), RM 8.6 --------------------------- */
typedef struct {
    __IO uint32_t CR;            /* 0x00 */
    __IO uint32_t ICSCR;         /* 0x04 */
    __IO uint32_t CFGR;          /* 0x08 */
    uint32_t      RESERVED0[6];  /* 0x0C-0x20, not used here */
    __IO uint32_t IOPRSTR;       /* 0x24 */
    __IO uint32_t AHBRSTR;       /* 0x28 */
    __IO uint32_t APBRSTR1;      /* 0x2C */
    __IO uint32_t APBRSTR2;      /* 0x30 */
    __IO uint32_t IOPENR;        /* 0x34 I/O port clock enable */
    uint32_t      RESERVED1;     /* 0x38, not used here */
    __IO uint32_t APBENR1;       /* 0x3C */
    __IO uint32_t APBENR2;       /* 0x40 APB peripheral clock enable 2 */
    uint32_t      RESERVED2[4];  /* 0x44-0x50 */
    __IO uint32_t CCIPR;         /* 0x54 peripheral independent clock config */
} RCC_TypeDef;

_Static_assert(offsetof(RCC_TypeDef, IOPENR)  == 0x34, "RCC_IOPENR offset");
_Static_assert(offsetof(RCC_TypeDef, APBENR2) == 0x40, "RCC_APBENR2 offset");
_Static_assert(offsetof(RCC_TypeDef, CCIPR)   == 0x54, "RCC_CCIPR offset");

#define RCC                  ((RCC_TypeDef *)0x40021000UL)

#define RCC_IOPENR_GPIOAEN   (1UL << 0)
#define RCC_IOPENR_GPIOBEN   (1UL << 1)

#define RCC_APBENR2_SYSCFGEN (1UL << 0)
#define RCC_APBENR2_TIM1EN   (1UL << 11)
#define RCC_APBENR2_USART1EN (1UL << 14)   /* bus receiver (app "bus"); per Puya's CMSIS header */
#define RCC_APBENR2_COMP1EN  (1UL << 21)
#define RCC_APBENR2_COMP2EN  (1UL << 22)

/* RCC_ICSCR[15:0] = HSI_FS[15:13] (100 = 24 MHz) + HSI_TRIM[12:0]. The reset
 * trim is a generic default; software must copy the chip's factory 24 MHz
 * calibration from information flash into it (RM 8.6.2, table 4-4). */
#define RCC_ICSCR_HSI_MASK       (0x0000FFFFUL)
#define RCC_ICSCR_HSI_FS_Msk     (7UL << 13)
#define RCC_ICSCR_HSI_FS_24MHZ   (4UL << 13)
#define HSI_24MHZ_CAL_ADDR       (0x1FFF0100UL)

/* Comparator clock (output latch + digital filter): 0 = PCLK, 1 = LSC. */
#define RCC_CCIPR_COMP1SEL   (1UL << 10)
#define RCC_CCIPR_COMP2SEL   (1UL << 11)

/* ---- General purpose I/O (GPIO), RM 9.4 ------------------------------ */
typedef struct {
    __IO uint32_t MODER;     /* 0x00 2 bits per pin */
    __IO uint32_t OTYPER;    /* 0x04 1 = open-drain */
    __IO uint32_t OSPEEDR;   /* 0x08 */
    __IO uint32_t PUPDR;     /* 0x0C 2 bits per pin */
    __IO uint32_t IDR;       /* 0x10 */
    __IO uint32_t ODR;       /* 0x14 */
    __IO uint32_t BSRR;      /* 0x18 atomic set (low 16) / reset (high 16) */
    __IO uint32_t LCKR;      /* 0x1C configuration lock */
    __IO uint32_t AFR[2];    /* 0x20, 0x24: AFSEL is 3 bits in each 4-bit nibble */
    __IO uint32_t BRR;       /* 0x28 atomic reset */
} GPIO_TypeDef;

_Static_assert(offsetof(GPIO_TypeDef, LCKR) == 0x1C, "GPIO_LCKR offset");
_Static_assert(offsetof(GPIO_TypeDef, BRR)  == 0x28, "GPIO_BRR offset");

#define GPIOA_BASE           (0x50000000UL)
#define GPIOB_BASE           (0x50000400UL)
#define GPIOA                ((GPIO_TypeDef *)GPIOA_BASE)
#define GPIOB                ((GPIO_TypeDef *)GPIOB_BASE)

#define GPIO_MODE_INPUT      0UL
#define GPIO_MODE_OUTPUT     1UL
#define GPIO_MODE_AF         2UL
#define GPIO_MODE_ANALOG     3UL   /* reset state of every pin */

#define GPIO_PULL_NONE       0UL
#define GPIO_PULL_UP         1UL
#define GPIO_PULL_DOWN       2UL

#define GPIO_LCKR_LCKK       (1UL << 16)

/* ---- System configuration (SYSCFG), RM 10.1 -------------------------- */
typedef struct {
    __IO uint32_t CFGR1;         /* 0x00 */
    uint32_t      RESERVED[5];   /* 0x04-0x14 */
    __IO uint32_t CFGR2;         /* 0x18 */
} SYSCFG_TypeDef;

_Static_assert(offsetof(SYSCFG_TypeDef, CFGR2) == 0x18, "SYSCFG_CFGR2 offset");

#define SYSCFG                      ((SYSCFG_TypeDef *)0x40010000UL)

#define SYSCFG_CFGR2_LOCKUP_LOCK    (1UL << 0)  /* CPU lockup -> TIM1 break; must stay 0 */
#define SYSCFG_CFGR2_COMP1_BRK_TIM1 (1UL << 3)
#define SYSCFG_CFGR2_COMP2_BRK_TIM1 (1UL << 4)

/* ---- Comparators (COMP1, COMP2), RM 14.4 ----------------------------- */
typedef struct {
    __IO uint32_t CSR;       /* 0x00 control and status */
    __IO uint32_t FR;        /* 0x04 digital filter */
} COMP_TypeDef;

#define COMP1                ((COMP_TypeDef *)0x40010200UL)
#define COMP2                ((COMP_TypeDef *)0x40010210UL)

#define COMP_CSR_EN          (1UL << 0)
/* COMP1 INNSEL (bit 5): 0 = PB0, 1 = PB1. COMP1 + input is fixed to PB1.  */
/* COMP2 INMSEL (bit 5): 0 = PA4, 1 = PA3. COMP2 INPSEL (bit 9): 0 = PA3, */
/* 1 = VREFCMP. All-zero therefore gives the board's wiring.               */
#define COMP_CSR_WINMODE     (1UL << 11)
#define COMP_CSR_POLARITY    (1UL << 15)
#define COMP_CSR_OUT         (1UL << 30)   /* read-only, after polarity */
#define COMP_CSR_CFG_MASK    (0x0FFFFFFFUL) /* all documented RW fields */

#define COMP_FR_FLTEN        (1UL << 0)    /* set only while COMPx_EN = 0 */
#define COMP_FR_FLTCNT_Pos   16

/* ---- Advanced-control timer (TIM1), RM 15.4 -------------------------- */
typedef struct {
    __IO uint32_t CR1;       /* 0x00 */
    __IO uint32_t CR2;       /* 0x04 */
    __IO uint32_t SMCR;      /* 0x08 */
    __IO uint32_t DIER;      /* 0x0C */
    __IO uint32_t SR;        /* 0x10 flags are rc_w0 */
    __IO uint32_t EGR;       /* 0x14 */
    __IO uint32_t CCMR1;     /* 0x18 */
    __IO uint32_t CCMR2;     /* 0x1C */
    __IO uint32_t CCER;      /* 0x20 */
    __IO uint32_t CNT;       /* 0x24 */
    __IO uint32_t PSC;       /* 0x28 */
    __IO uint32_t ARR;       /* 0x2C */
    __IO uint32_t RCR;       /* 0x30 */
    __IO uint32_t CCR1;      /* 0x34 */
    __IO uint32_t CCR2;      /* 0x38 */
    __IO uint32_t CCR3;      /* 0x3C */
    __IO uint32_t CCR4;      /* 0x40 */
    __IO uint32_t BDTR;      /* 0x44 break and dead-time */
} TIM_TypeDef;

_Static_assert(offsetof(TIM_TypeDef, SR)    == 0x10, "TIM1_SR offset");
_Static_assert(offsetof(TIM_TypeDef, EGR)   == 0x14, "TIM1_EGR offset");
_Static_assert(offsetof(TIM_TypeDef, CCMR2) == 0x1C, "TIM1_CCMR2 offset");
_Static_assert(offsetof(TIM_TypeDef, PSC)   == 0x28, "TIM1_PSC offset");
_Static_assert(offsetof(TIM_TypeDef, ARR)   == 0x2C, "TIM1_ARR offset");
_Static_assert(offsetof(TIM_TypeDef, CCR1)  == 0x34, "TIM1_CCR1 offset");
_Static_assert(offsetof(TIM_TypeDef, CCR3)  == 0x3C, "TIM1_CCR3 offset");
_Static_assert(offsetof(TIM_TypeDef, BDTR)  == 0x44, "TIM1_BDTR offset");

#define TIM1                 ((TIM_TypeDef *)0x40012C00UL)

#define TIM_CR1_CEN          (1UL << 0)
#define TIM_CR1_ARPE         (1UL << 7)
#define TIM_SR_BIF           (1UL << 7)
#define TIM_EGR_UG           (1UL << 0)

/* CCMR1 low byte = channel 1, CCMR2 low byte = channel 3. CCxS = 00 (output). */
#define TIM_CCMR_OCPE        (1UL << 3)    /* OC1PE / OC3PE: CCR preload */
#define TIM_CCMR_OCM_PWM1    (6UL << 4)    /* OCxM = 110: active while CNT < CCR */
#define TIM_CCMR_OCM_PWM2    (7UL << 4)    /* OCxM = 111: active while CNT >= CCR */

#define TIM_CCER_CC1E        (1UL << 0)
#define TIM_CCER_CC1P        (1UL << 1)
#define TIM_CCER_CC3E        (1UL << 8)
#define TIM_CCER_CC3P        (1UL << 9)

#define TIM_CR2_OIS1         (1UL << 8)    /* idle level of OC1 when MOE = 0 */
#define TIM_CR2_OIS3         (1UL << 12)

#define TIM_BDTR_LOCK_3      (3UL << 8)    /* writable once after reset */
#define TIM_BDTR_OSSI        (1UL << 10)
#define TIM_BDTR_OSSR        (1UL << 11)
#define TIM_BDTR_BKE         (1UL << 12)
#define TIM_BDTR_BKP         (1UL << 13)   /* 0 = break input active low */
#define TIM_BDTR_AOE         (1UL << 14)
#define TIM_BDTR_MOE         (1UL << 15)
#define TIM_BDTR_CFG_MASK    (0x7F00UL)    /* AOE BKP BKE OSSR OSSI LOCK */

/* ---- Independent watchdog (IWDG), RM 18.4 ---------------------------- */
typedef struct {
    __IO uint32_t KR;        /* 0x00 key */
    __IO uint32_t PR;        /* 0x04 prescaler: 3 = LSI / 32 */
    __IO uint32_t RLR;       /* 0x08 reload, 12 bits */
    __IO uint32_t SR;        /* 0x0C update-in-progress flags */
} IWDG_TypeDef;

#define IWDG                 ((IWDG_TypeDef *)0x40003000UL)
#define IWDG_KEY_START       0xCCCCUL
#define IWDG_KEY_ACCESS      0x5555UL
#define IWDG_KEY_REFRESH     0xAAAAUL

/* ---- USART1 (bus receiver, app "bus") ----------------------------------
 * Base address, register layout and the bits below checked against Puya's
 * CMSIS header py32f002bx5.h (in ../../24V-ac-valve-driver/firmware/lib),
 * not yet against the RM. */
typedef struct {
    __IO uint32_t SR;        /* 0x00 status */
    __IO uint32_t DR;        /* 0x04 data */
    __IO uint32_t BRR;       /* 0x08 baud rate: fPCLK / baud with 16x oversampling */
    __IO uint32_t CR1;       /* 0x0C */
    __IO uint32_t CR2;       /* 0x10 */
    __IO uint32_t CR3;       /* 0x14 */
} USART_TypeDef;

#define USART1               ((USART_TypeDef *)0x40013800UL)
#define USART_SR_FE          (1UL << 1)    /* framing error */
#define USART_SR_ORE         (1UL << 3)    /* overrun; cleared by reading SR then DR */
#define USART_SR_RXNE        (1UL << 5)    /* byte in DR; cleared by reading DR */
#define USART_CR1_RE         (1UL << 2)
#define USART_CR1_RXNEIE     (1UL << 5)    /* interrupt on a received byte */
#define USART1_IRQn          27            /* per Puya's CMSIS header */
#define USART_CR1_UE         (1UL << 13)

/* 128-bit unique device ID (factory information area), address from Puya's
 * CMSIS header py32f002bx5.h. Read it once with the debugger on a new board. */
#define UID_BASE             (0x1FFF0000UL)

/* ---- NVIC (ARMv6-M core) ---------------------------------------------- */
#define NVIC_ISER            (*(__IO uint32_t *)0xE000E100UL) /* write 1 = enable IRQ n */
#define NVIC_ICER            (*(__IO uint32_t *)0xE000E180UL) /* write 1 = disable IRQ n */

/* ---- System control block (ARMv6-M core) ----------------------------- */
#define SCB_AIRCR            (*(__IO uint32_t *)0xE000ED0CUL)
#define SCB_AIRCR_SYSRESET   (0x05FA0004UL) /* VECTKEY + SYSRESETREQ */

/* ---- SysTick (ARMv6-M core) ------------------------------------------ */
typedef struct {
    __IO uint32_t CTRL;      /* 0x00 */
    __IO uint32_t LOAD;      /* 0x04 */
    __IO uint32_t VAL;       /* 0x08 */
    __IO uint32_t CALIB;     /* 0x0C */
} SysTick_TypeDef;

#define SYST                 ((SysTick_TypeDef *)0xE000E010UL)
#define SYST_CTRL_ENABLE     (1UL << 0)
#define SYST_CTRL_CLKSOURCE  (1UL << 2)    /* processor clock */
#define SYST_CTRL_COUNTFLAG  (1UL << 16)   /* cleared by reading CTRL */

#endif /* PY32F002B_MINIMAL_H */
