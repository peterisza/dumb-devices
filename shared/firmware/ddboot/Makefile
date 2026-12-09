# ddboot: receive-only bootloader for over-the-bus firmware updates
# (bus-protocol.md section 13).
#
#   make test        host tests of the core (src/loader.cpp)
#   make CONFIG=<device>/src/boot_config.h INC=<device>/include OUT=<dir>
#                    the bootloader for one product: OUT/boot.elf, .hex, .bin
#   make clean
#
# The devices' Makefiles call the second form ("make boot" there).

BUILD   = build
CONFIG ?=
INC    ?=
OUT    ?= $(BUILD)/boot

PREFIX  = arm-none-eabi-
ARM_CXX = $(PREFIX)g++
ARM_CC  = $(PREFIX)gcc
OBJCOPY = $(PREFIX)objcopy
SIZE    = $(PREFIX)size
CPU     = -mcpu=cortex-m0plus -mthumb
ARM_FLAGS = $(CPU) -Os -Wall -Wextra -Werror -Iinclude -I$(INC) -include $(CONFIG) -ffunction-sections \
            -fdata-sections -ffreestanding -fno-builtin -std=c++17 -g -fno-exceptions -fno-rtti \
            -fno-threadsafe-statics -fno-tree-loop-distribute-patterns -fno-jump-tables
LDSCRIPT  = linker/py32f002b-boot.ld

HOST_CXX   ?= c++
HOST_FLAGS  = -std=c++17 -Wall -Wextra -Werror -Wshadow -O1 -g -Iinclude -I../ddbus/include \
              -fsanitize=address,undefined -fno-omit-frame-pointer
HDRS = $(wildcard include/ddboot/*.h)

all: $(OUT)/boot.hex $(OUT)/boot.bin
	$(SIZE) $(OUT)/boot.elf

$(OUT) $(BUILD):
	mkdir -p $@

$(OUT)/%.o: src/%.cpp $(HDRS) $(CONFIG) Makefile | $(OUT)
	@test -n "$(CONFIG)" -a -n "$(INC)" || { echo "set CONFIG and INC (see the Makefile)"; exit 1; }
	$(ARM_CXX) $(ARM_FLAGS) -c $< -o $@

$(OUT)/startup.o: src/startup.s | $(OUT)
	$(ARM_CC) $(CPU) -g -c $< -o $@

$(OUT)/boot.elf: $(OUT)/loader.o $(OUT)/py32f002b.o $(OUT)/startup.o $(LDSCRIPT)
	$(ARM_CXX) $(CPU) -T$(LDSCRIPT) -nostdlib -Wl,--gc-sections -Wl,-Map=$(OUT)/boot.map \
	    $(OUT)/loader.o $(OUT)/py32f002b.o $(OUT)/startup.o -o $@

$(OUT)/%.hex: $(OUT)/%.elf
	$(OBJCOPY) -O ihex $< $@

$(OUT)/%.bin: $(OUT)/%.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/test_loader: test/test_loader.cpp src/loader.cpp ../ddbus/src/link.cpp $(HDRS) | $(BUILD)
	$(HOST_CXX) $(HOST_FLAGS) test/test_loader.cpp src/loader.cpp ../ddbus/src/link.cpp -o $@

test: $(BUILD)/test_loader
	./$(BUILD)/test_loader

clean:
	rm -rf $(BUILD)

.PHONY: all test clean
.SECONDARY:
