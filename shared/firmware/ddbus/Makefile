# ddbus: bus communication library, tests and simulator.
#
#   make test     unit tests and simulator scenarios (host)
#   make sim      build the simulator (build/ddbus-sim)
#   make check    MCU builds: size of the device stack on the PY32F002B,
#                 no static data, no runtime library calls; controller on RISC-V
#   make clean
#
# Host builds use the system C++ compiler with sanitizers. MCU builds use
# arm-none-eabi-g++ and riscv64-elf-g++.

BUILD   = build
CXX    ?= c++
LIB_SRC = src/link.cpp src/phy.cpp src/mac.cpp src/device.cpp src/controller.cpp src/host.cpp
HDRS    = $(wildcard include/ddbus/*.h)

HOST_FLAGS = -std=c++17 -Wall -Wextra -Werror -Wshadow -O1 -g -Iinclude -DDDBUS_LEGACY=1 \
             -fsanitize=address,undefined -fno-omit-frame-pointer

TEST_SRC = test/test_main.cpp test/test_link.cpp test/test_phy.cpp test/test_mac.cpp \
           test/test_device.cpp test/test_controller.cpp test/test_grouping.cpp test/test_host.cpp
SIM_SRC  = sim/sim.cpp

all: test

$(BUILD):
	mkdir -p $@

$(BUILD)/ddbus-test: $(LIB_SRC) $(TEST_SRC) $(SIM_SRC) sim/sim_tests.cpp $(HDRS) sim/sim.h test/check.h | $(BUILD)
	$(CXX) $(HOST_FLAGS) -Isim -Itest -DDDBUS_SIM_TESTS $(LIB_SRC) $(TEST_SRC) $(SIM_SRC) sim/sim_tests.cpp -o $@

$(BUILD)/ddbus-test-1tpb: $(LIB_SRC) $(TEST_SRC) $(HDRS) test/check.h | $(BUILD)
	$(CXX) $(HOST_FLAGS) -Itest -DDDBUS_TICKS_PER_BIT=1 $(LIB_SRC) $(TEST_SRC) -o $@

$(BUILD)/ddbus-sim: $(LIB_SRC) $(SIM_SRC) sim/main.cpp $(HDRS) sim/sim.h | $(BUILD)
	$(CXX) -std=c++17 -Wall -Wextra -O2 -g -Iinclude -Isim -DDDBUS_LEGACY=1 $(LIB_SRC) $(SIM_SRC) sim/main.cpp -o $@

$(BUILD)/ddbus-sim-nofast: $(LIB_SRC) $(SIM_SRC) sim/main.cpp $(HDRS) sim/sim.h | $(BUILD)
	$(CXX) -std=c++17 -O2 -Iinclude -Isim -DDDBUS_LEGACY=1 -DDDBUS_NO_FAST_PATH $(LIB_SRC) $(SIM_SRC) sim/main.cpp -o $@

test: $(BUILD)/ddbus-test $(BUILD)/ddbus-test-1tpb $(BUILD)/ddbus-sim $(BUILD)/ddbus-sim-nofast
	./$(BUILD)/ddbus-test-1tpb
	./$(BUILD)/ddbus-test
	@echo "== Port fast path must not change anything: same runs with and without it"
	@for a in "devices=8 presses=30 messages=30 ber=1e-4 seed=3" "devices=6 presses=10 messages=10 short_s=3,5 stuck_s=6,7 seed=2"; do \
	    ./$(BUILD)/ddbus-sim $$a json=1 > $(BUILD)/fast.json ; ./$(BUILD)/ddbus-sim-nofast $$a json=1 > $(BUILD)/nofast.json ; \
	    cmp -s $(BUILD)/fast.json $(BUILD)/nofast.json || { echo "DIFFERENT: $$a" ; exit 1 ; } ; done ; echo ok

$(BUILD)/ddbus-sim-1tpb: $(LIB_SRC) $(SIM_SRC) sim/main.cpp $(HDRS) sim/sim.h | $(BUILD)
	$(CXX) -std=c++17 -Wall -Wextra -O2 -g -Iinclude -Isim -DDDBUS_LEGACY=1 -DDDBUS_TICKS_PER_BIT=1 $(LIB_SRC) $(SIM_SRC) sim/main.cpp -o $@

sim: $(BUILD)/ddbus-sim $(BUILD)/ddbus-sim-1tpb

# Simulation sweeps for the report (about a minute): build/report/results.json and report.html
report: sim
	python3 -I sim/report.py build/report
	python3 -I sim/make_report.py build/report/results.json build/report/report.html

# ---------------------------------------------------------------- MCU checks
ARM_CXX   = arm-none-eabi-g++
ARM_SIZE  = arm-none-eabi-size
ARM_NM    = arm-none-eabi-nm
RV_CXX    = riscv64-elf-g++
RV_SIZE   = riscv64-elf-size
MCU_FLAGS = -std=c++17 -Os -Wall -Wextra -Werror -Iinclude -ffunction-sections -fdata-sections \
            -fno-exceptions -fno-rtti -fno-threadsafe-statics -ffreestanding -fno-builtin \
            -fno-tree-loop-distribute-patterns -fno-jump-tables
ARM_FLAGS = -mcpu=cortex-m0plus -mthumb $(MCU_FLAGS)
RV_FLAGS  = -march=rv32imac_zicsr -mabi=ilp32 -DDDBUS_LEGACY=1 $(MCU_FLAGS)
PY32_LD   = ../../../devices/18W-led-driver/firmware/linker/py32f002bx5.ld
DEV_SRC   = src/link.cpp src/phy.cpp src/mac.cpp src/device.cpp

$(BUILD)/arm/%.o: src/%.cpp $(HDRS) | $(BUILD)
	mkdir -p $(BUILD)/arm
	$(ARM_CXX) $(ARM_FLAGS) -c $< -o $@

$(BUILD)/rv/%.o: src/%.cpp $(HDRS) | $(BUILD)
	mkdir -p $(BUILD)/rv
	$(RV_CXX) $(RV_FLAGS) -c $< -o $@

# Device stack linked into a minimal PY32 program with no libraries at all:
# any division, memcpy/memset or other runtime call fails the link.
$(BUILD)/arm/size_device.elf: size/size_device.cpp $(DEV_SRC:src/%.cpp=$(BUILD)/arm/%.o) $(PY32_LD)
	$(ARM_CXX) $(ARM_FLAGS) -c size/size_device.cpp -o $(BUILD)/arm/size_device.o
	$(ARM_CXX) $(ARM_FLAGS) -nostdlib -nostartfiles -Wl,--gc-sections -T$(PY32_LD) \
	    -Wl,-Map=$(BUILD)/arm/size_device.map -Wl,--entry=Reset_Handler \
	    $(BUILD)/arm/size_device.o $(DEV_SRC:src/%.cpp=$(BUILD)/arm/%.o) -o $@

check: $(BUILD)/arm/size_device.elf $(LIB_SRC:src/%.cpp=$(BUILD)/rv/%.o)
	@echo "== Library objects must have no .data / .bss (no static state)"
	@for o in $(LIB_SRC:src/%.cpp=$(BUILD)/arm/%.o) ; do \
	    [ -f $$o ] || $(ARM_CXX) $(ARM_FLAGS) -c src/$$(basename $$o .o).cpp -o $$o ; \
	    $(ARM_SIZE) $$o | awk 'NR==2 { if ($$2 != 0 || $$3 != 0) { print "static data in '$$o'"; exit 1 } }' || exit 1 ; \
	done ; echo "ok"
	@echo "== Device stack on the PY32F002B (24 KB flash, 3 KB RAM), budget 4096 B flash / 400 B RAM"
	@$(ARM_SIZE) $(BUILD)/arm/size_device.elf
	@sh size/report.sh $(BUILD)/arm/size_device.elf
	@echo "== RISC-V (CH32X033) objects"
	@$(RV_SIZE) -t $(LIB_SRC:src/%.cpp=$(BUILD)/rv/%.o) | tail -1

clean:
	rm -rf $(BUILD)

.PHONY: all test sim check clean report
