# m8krun (plan 72).  EMU = the emulator project that has the Z8000 core (default: $K1520EMU, else ../../../a5120emu).
EMU ?= $(if $(K1520EMU),$(K1520EMU),../../../a5120emu)
BUILD ?= ../../work/m8krun
CXX ?= g++
CXXFLAGS = -std=c++17 -O3 -Wall -Wextra -Wno-unused-parameter -isystem $(EMU) -I.
OBJS = $(addprefix $(BUILD)/,main.o cpu.o mem.o exec.o sys.o fs.o tty.o fp.o z8000.o)

all: $(BUILD)/m8krun $(BUILD)/fptest

$(BUILD)/m8krun: $(OBJS)
	$(CXX) $(CXXFLAGS) -o $@ $(OBJS) -pthread

$(BUILD)/fptest: $(BUILD)/fptest.o $(BUILD)/fp.o $(BUILD)/z8000.o
	$(CXX) $(CXXFLAGS) -o $@ $^

$(BUILD)/%.o: %.cpp m8krun.h fp.h | $(BUILD)
	$(CXX) $(CXXFLAGS) -c -o $@ $<

$(BUILD)/z8000.o: $(EMU)/core/primitives/z8000.cpp | $(BUILD)
	$(CXX) $(CXXFLAGS) -c -o $@ $<

$(BUILD):
	mkdir -p $@
