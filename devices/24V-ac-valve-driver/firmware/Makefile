TARGET = app
CC = arm-none-eabi-gcc
CXX = arm-none-eabi-g++
OBJCOPY = arm-none-eabi-objcopy

CFLAGS = -mcpu=cortex-m0plus -mthumb -O2 -Wall -ffunction-sections -fdata-sections
CFLAGS += -DPY32F002Bx5 -DUSE_HAL_DRIVER -DDUMB_BUS_ENABLE_LIGHTING=0
CXXFLAGS = $(CFLAGS) -fno-exceptions -fno-rtti -fno-threadsafe-statics

INCLUDES = -I src \
           -I lib/dumb_bus \
           -I lib/CMSIS/Include \
           -I lib/CMSIS/Core/Include \
           -I lib/CMSIS/Device/PY32F0xx/Include \
           -I lib/HAL/Inc

C_SRCS = $(wildcard src/*.c) \
         $(wildcard lib/HAL/Src/*.c) \
         lib/CMSIS/Device/PY32F0xx/Source/system_py32f002b.c

CXX_SRCS = $(wildcard src/*.cpp)

ASM_SRCS = startup/startup_py32f002b.s
LDSCRIPT = startup/py32f002b.ld

LDFLAGS = -T $(LDSCRIPT) -specs=nano.specs -specs=nosys.specs -Wl,--gc-sections
LDFLAGS += -lstdc++ -lc -lm -lnosys

OBJS = $(C_SRCS:.c=.o) $(CXX_SRCS:.cpp=.o) $(ASM_SRCS:.s=.o)

all: $(TARGET).hex

%.o: %.c
	$(CC) $(CFLAGS) $(INCLUDES) -c $< -o $@

%.o: %.cpp
	$(CXX) $(CXXFLAGS) $(INCLUDES) -c $< -o $@

%.o: %.s
	$(CC) $(CFLAGS) -c $< -o $@

$(TARGET).elf: $(OBJS)
	$(CXX) $(CFLAGS) $(LDFLAGS) $(OBJS) -o $@

$(TARGET).hex: $(TARGET).elf
	$(OBJCOPY) -O ihex $< $@

clean:
	rm -f $(OBJS) $(TARGET).elf $(TARGET).hex

flash: $(TARGET).hex
	pyocd flash --target py32f002bx5 -M pre-reset -f 1M $<
