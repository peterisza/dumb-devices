#!/bin/sh
# Size report for the device stack (make check). Fails when over budget.
#   flash: all code and constants except the vector table and the test harness
#   RAM:   the bus objects a device firmware owns (port, device, buffers, status)
elf="$1"
FLASH_BUDGET=4096
RAM_BUDGET=400

nm=arm-none-eabi-nm
syms=$($nm -S --size-sort -C "$elf")

# Code and constants of the bus stack: everything except the harness and linker symbols.
lib=$(echo "$syms" | awk '$3 ~ /^[TtRr]$/ && $4 !~ /^_/ && $0 !~ /g_vectors|Default_Handler|Reset_Handler|TIM14_IRQHandler| main$|g_id/')
flash=$(echo "$lib" | while read a s t n; do printf "%d\n" "0x$s"; done | awk '{ s += $1 } END { print s }')
ram=$(echo "$syms" | awk '$3 ~ /^[BbDd]$/ && $4 ~ /^g_(rx|tx|port|dev|status)$/ { print $2 }' |
    while read h; do printf "%d\n" "0x$h"; done | awk '{ s += $1 } END { print s }')

echo "Largest functions:"
echo "$lib" | tail -8 | while read a s t n; do printf "  %5d  %s\n" "0x$s" "$n"; done
echo "RAM objects:"
echo "$syms" | awk '$3 ~ /^[BbDd]$/ && $4 ~ /^g_(rx|tx|port|dev|status)$/' | while read a s t n; do printf "  %5d  %s\n" "0x$s" "$n"; done
echo "Device stack: flash $flash B (budget $FLASH_BUDGET), RAM $ram B (budget $RAM_BUDGET)"
[ "$flash" -le $FLASH_BUDGET ] && [ "$ram" -le $RAM_BUDGET ] || { echo "OVER BUDGET"; exit 1; }
