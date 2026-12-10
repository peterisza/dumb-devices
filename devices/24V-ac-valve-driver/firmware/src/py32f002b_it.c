/**
  ******************************************************************************
  * @file    py32f002b_it.c
  * @brief   Interrupt Service Routines.
  ******************************************************************************
  */

#include "py32f002b_hal.h"
#include "py32f002b_it.h"

/* Implemented in C++ translation units with extern "C" linkage. */
void bus_hw_usart_irq(void);
void bus_hw_tim14_irq(void);
void valve_tim1_irq(void);

void NMI_Handler(void) {}

void HardFault_Handler(void)
{
  while (1) {
  }
}

void SVC_Handler(void) {}
void PendSV_Handler(void) {}

void SysTick_Handler(void)
{
  HAL_IncTick();
}

void USART1_IRQHandler(void)
{
  bus_hw_usart_irq();
}

void TIM14_IRQHandler(void)
{
  bus_hw_tim14_irq();
}

void TIM1_BRK_UP_TRG_COM_IRQHandler(void)
{
  valve_tim1_irq();
}
