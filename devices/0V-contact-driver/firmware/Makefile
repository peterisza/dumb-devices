# Firmware for the 0 V (dry) contact driver (devices/0V-contact-driver), U8 = PY32F002B.
#
#   make            build build/.../contact.elf / .hex / .bin (the application, behind the
#                   bootloader: contact.bin is the update image for the bus) and
#                   contact-full.hex (bootloader + application + image record)
#   make flash      flash contact-full.hex (pyOCD + WCH-LinkE in DAP mode)
#   make test       host test of the contact logic (src/contacts.h)
#   make ISR_PROBE=1   LED4 high while the tick interrupt runs (for a scope)

ISR_PROBE ?= 0

PREFIX   = arm-none-eabi-
CC       = $(PREFIX)gcc
CXX      = $(PREFIX)g++
OBJCOPY  = $(PREFIX)objcopy
SIZE     = $(PREFIX)size

CPU      = -mcpu=cortex-m0plus -mthumb
ASFLAGS  = $(CPU) -g
DDBOOT   = ../../../shared/firmware/ddboot
LDSCRIPT = $(DDBOOT)/linker/py32f002b-app.ld
LDFLAGS  = $(CPU) -T$(LDSCRIPT) -nostdlib -Wl,--gc-sections

# The ddbus library must be built with these flags when linking without
# libc/libgcc (see shared/firmware/ddbus/DESIGN.md).
DDBUS    = ../../../shared/firmware/ddbus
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
OUT      = $(BUILD)/isrprobe$(ISR_PROBE)
HDRS     = $(DDHEALTH)/include/ddhealth/health.h src/contacts.h src/boot_config.h include/py32f002b.h $(wildcard $(DDBUS)/include/ddbus/*.h) \
           $(wildcard $(DDBOOT)/include/ddboot/*.h)

all: $(OUT)/contact.hex $(OUT)/contact.bin $(OUT)/contact-full.hex
	$(SIZE) $(OUT)/contact.elf

# The bootloader for this product (shared/firmware/ddboot, settings in src/boot_config.h).
$(BUILD)/boot/boot.bin: src/boot_config.h include/py32f002b.h $(wildcard $(DDBOOT)/src/* $(DDBOOT)/include/ddboot/*.h $(DDBOOT)/linker/*)
	$(MAKE) -C $(DDBOOT) CONFIG=$(abspath src/boot_config.h) INC=$(abspath include) OUT=$(abspath $(BUILD)/boot)

boot: $(BUILD)/boot/boot.bin

$(OUT)/contact-full.hex: $(BUILD)/boot/boot.bin $(OUT)/contact.bin $(DDBOOT)/tools/image.py
	python3 -I $(DDBOOT)/tools/image.py full $(BUILD)/boot/boot.bin $(OUT)/contact.bin $@

$(OUT):
	mkdir -p $@

$(OUT)/main.o: src/main.cpp $(HDRS) Makefile | $(OUT)
	$(CXX) $(CXXFLAGS) -c $< -o $@

$(OUT)/ddbus_%.o: $(DDBUS)/src/%.cpp $(HDRS) Makefile | $(OUT)
	$(CXX) $(CXXFLAGS) -c $< -o $@

$(OUT)/ddhealth.o: $(DDHEALTH)/src/health.c $(DDHEALTH)/include/ddhealth/health.h Makefile | $(OUT)
	$(CC) $(DDHEALTH_CFLAGS) -c $< -o $@

$(OUT)/startup.o: startup/startup_py32f002b.s | $(OUT)
	$(CC) $(ASFLAGS) -c $< -o $@

$(OUT)/contact.elf: $(OUT)/main.o $(OUT)/ddhealth.o $(DDBUS_SRC:%=$(OUT)/ddbus_%.o) $(OUT)/startup.o $(LDSCRIPT)
	$(CXX) $(LDFLAGS) -Wl,-Map=$(OUT)/contact.map $(OUT)/main.o $(OUT)/ddhealth.o $(DDBUS_SRC:%=$(OUT)/ddbus_%.o) $(OUT)/startup.o -o $@

$(OUT)/%.hex: $(OUT)/%.elf
	$(OBJCOPY) -O ihex $< $@

$(OUT)/%.bin: $(OUT)/%.elf
	$(OBJCOPY) -O binary $< $@

flash: $(OUT)/contact-full.hex
	pyocd flash -t py32f002bx5 -f 1M $<

$(BUILD)/test_contacts: test/test_contacts.cpp src/contacts.h | $(BUILD)
	c++ -std=c++17 -Wall -Wextra -Werror -fsanitize=address,undefined -g $< -o $@

$(BUILD):
	mkdir -p $@

test: $(BUILD)/test_contacts
	./$(BUILD)/test_contacts

clean:
	rm -rf $(BUILD)

.PHONY: all boot flash test clean
.SECONDARY:
