# Firmware for the 18 W LED driver (devices/18W-led-driver), U8 = PY32F002B.
#
# Apps (one source file each in src/):
#   blink       blinks the status LED (PB5), touches no other GPIO
#   protection  comparator + TIM1-break protection set-up (see README.md)
#   bus         the driver on the bus: ddbus device stack, lamp output with
#               its protections, light and channel commands (src/bus.cpp,
#               src/lamp.c, shared/firmware/ddbus)
#
#   make                         build both apps into build/
#   make flash APP=protection    flash one app (pyOCD + WCH-LinkE in DAP mode)
#   make STAGE=1 ...             protection bring-up stage (default 0: rail off)
#   make STAGE=3 DUTY1=10 DUTY2=10   stage 3: channel 1 / channel 2 PWM percent
#   make STAGE=4                 stage 4: warm / cold fade demo loop
#   make STAGE=5                 stage 5: duty set live over SWD (see README)
#   make STAGE=6 DUTY1=10        stage 6: fade off <-> DUTY1/DUTY2 %, 1 s each way
#   make USE_IWDG=1 ...          start the independent watchdog (default off)
#   make ISR_PROBE=1 APP=bus     bus app: LED4 high while the tick interrupt runs
#
# The bus app runs behind the bootloader (shared/firmware/ddboot, settings in
# src/boot_config.h): bus.bin is its update image for the bus, bus-full.hex
# holds bootloader + app + image record, and `make flash APP=bus` flashes that.
# blink and protection stay standalone bring-up tools at 0x08000000.

APPS     = blink protection bus
APP     ?= protection
STAGE   ?= 0
DUTY1   ?= 10
DUTY2   ?= 0
USE_IWDG ?= 0
ISR_PROBE ?= 0

ifdef DUTY
$(error DUTY was split into DUTY1 (channel 1, PA0) and DUTY2 (channel 2, PB2))
endif

PREFIX   = arm-none-eabi-
CC       = $(PREFIX)gcc
OBJCOPY  = $(PREFIX)objcopy
SIZE     = $(PREFIX)size

CPU      = -mcpu=cortex-m0plus -mthumb
CFLAGS   = $(CPU) -Os -Wall -Wextra -Iinclude -I$(DDHEALTH)/include -ffunction-sections -fdata-sections \
           -ffreestanding -fno-builtin -std=c11 -g \
           -DBRINGUP_STAGE=$(STAGE) -DUSE_IWDG=$(USE_IWDG) \
           -DCH1_DUTY_PCT=$(DUTY1) -DCH2_DUTY_PCT=$(DUTY2)
ASFLAGS  = $(CPU) -g
LDSCRIPT = linker/py32f002bx5.ld
DDBOOT   = ../../../shared/firmware/ddboot
APP_LDSCRIPT = $(DDBOOT)/linker/py32f002b-app.ld
LDFLAGS  = $(CPU) -T$(LDSCRIPT) -nostdlib -Wl,--gc-sections

# C++ for the bus app and the shared ddbus library. The library must be built
# with these flags when linking without libc/libgcc (see ddbus DESIGN.md).
DDBUS    = ../../../shared/firmware/ddbus
CXX      = $(PREFIX)g++
CXXFLAGS = $(CPU) -Os -Wall -Wextra -Iinclude -Isrc -I$(DDBUS)/include -I$(DDBOOT)/include -I$(DDHEALTH)/include -ffunction-sections \
           -fdata-sections -ffreestanding -fno-builtin -std=c++17 -g -fno-exceptions -fno-rtti \
           -fno-threadsafe-statics -fno-tree-loop-distribute-patterns -fno-jump-tables \
           -DISR_PROBE=$(ISR_PROBE)
DDBUS_SRC = link phy mac device

# Board health (shared/firmware/ddhealth): supply voltage, chip temperature and
# the overtemperature latch, analog self-tests. Plain C, no libgcc.
DDHEALTH = ../../../shared/firmware/ddhealth
DDHEALTH_CFLAGS = $(CPU) -Os -Wall -Wextra -I$(DDHEALTH)/include -ffunction-sections -fdata-sections \
           -ffreestanding -fno-builtin -std=c11 -g

BUILD    = build
# Each STAGE / DUTY1 / DUTY2 / USE_IWDG combination builds into its own
# directory, so a binary from another setting can never be reused (no
# timestamp tricks). Duties only matter in stages 3 and 6, so only their
# folders carry them.
ifneq ($(filter 3 6,$(STAGE)),)
OUT      = $(BUILD)/stage$(STAGE)-ch1_$(DUTY1)-ch2_$(DUTY2)-iwdg$(USE_IWDG)
else
OUT      = $(BUILD)/stage$(STAGE)-iwdg$(USE_IWDG)
endif
ifeq ($(ISR_PROBE),1)
OUT     := $(OUT)-isrprobe
endif

all: $(foreach a,$(APPS),$(OUT)/$(a).hex $(OUT)/$(a).bin) $(OUT)/bus-full.hex
	$(SIZE) $(foreach a,$(APPS),$(OUT)/$(a).elf)
	@echo "Built into $(OUT)/"

$(OUT):
	mkdir -p $@

$(OUT)/%.o: src/%.c include/py32f002b.h Makefile | $(OUT)
	$(CC) $(CFLAGS) -c $< -o $@

$(OUT)/ddbus_%.o: $(DDBUS)/src/%.cpp $(wildcard $(DDBUS)/include/ddbus/*.h) Makefile | $(OUT)
	$(CXX) $(CXXFLAGS) -c $< -o $@

$(OUT)/bus.o: src/bus.cpp src/lamp.h $(DDHEALTH)/include/ddhealth/health.h src/boot_config.h include/py32f002b.h $(wildcard $(DDBUS)/include/ddbus/*.h) \
              $(wildcard $(DDBOOT)/include/ddboot/*.h) Makefile | $(OUT)
	$(CXX) $(CXXFLAGS) -c $< -o $@

$(OUT)/ddhealth.o: $(DDHEALTH)/src/health.c $(DDHEALTH)/include/ddhealth/health.h Makefile | $(OUT)
	$(CC) $(DDHEALTH_CFLAGS) -c $< -o $@

$(OUT)/lamp.o: src/lamp.c src/lamp.h include/py32f002b.h include/gamma22.h $(DDHEALTH)/include/ddhealth/health.h Makefile | $(OUT)
	$(CC) $(CFLAGS) -c $< -o $@

$(OUT)/bus.elf: $(OUT)/bus.o $(OUT)/lamp.o $(OUT)/ddhealth.o $(DDBUS_SRC:%=$(OUT)/ddbus_%.o) $(OUT)/startup.o $(APP_LDSCRIPT)
	$(CXX) $(CPU) -T$(APP_LDSCRIPT) -nostdlib -Wl,--gc-sections -Wl,-Map=$(OUT)/bus.map $(OUT)/bus.o $(OUT)/lamp.o $(OUT)/ddhealth.o $(DDBUS_SRC:%=$(OUT)/ddbus_%.o) $(OUT)/startup.o -o $@

# The bootloader for this product.
$(BUILD)/boot/boot.bin: src/boot_config.h include/py32f002b.h $(wildcard $(DDBOOT)/src/* $(DDBOOT)/include/ddboot/*.h $(DDBOOT)/linker/*)
	$(MAKE) -C $(DDBOOT) CONFIG=$(abspath src/boot_config.h) INC=$(abspath include) OUT=$(abspath $(BUILD)/boot)

boot: $(BUILD)/boot/boot.bin

$(OUT)/bus-full.hex: $(BUILD)/boot/boot.bin $(OUT)/bus.bin $(DDBOOT)/tools/image.py
	python3 -I $(DDBOOT)/tools/image.py full $(BUILD)/boot/boot.bin $(OUT)/bus.bin $@

$(OUT)/startup.o: startup/startup_py32f002b.s | $(OUT)
	$(CC) $(ASFLAGS) -c $< -o $@

$(OUT)/%.elf: $(OUT)/%.o $(OUT)/startup.o $(LDSCRIPT)
	$(CC) $(LDFLAGS) -Wl,-Map=$(OUT)/$*.map $(OUT)/$*.o $(OUT)/startup.o -o $@

$(OUT)/%.hex: $(OUT)/%.elf
	$(OBJCOPY) -O ihex $< $@

$(OUT)/%.bin: $(OUT)/%.elf
	$(OBJCOPY) -O binary $< $@

# Verified flow: WCH-LinkE switched to DAP (ARM) mode once with
# `wlink mode-switch --dap`, Puya.PY32F0xx_DFP pack installed in pyOCD.
FLASH_HEX = $(if $(filter bus,$(APP)),$(OUT)/bus-full.hex,$(OUT)/$(APP).hex)
flash: $(FLASH_HEX)
	@echo "Flashing $<"
	pyocd flash -t py32f002bx5 -f 1M $<

clean:
	rm -rf $(BUILD)

.PHONY: all boot flash clean
.SECONDARY:
