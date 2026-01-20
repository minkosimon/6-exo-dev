# Module name
# For in-tree build (menuconfig): use obj-$(CONFIG_HELLO_WORLD)
# For out-of-tree build (make M=): use obj-m
ifneq ($(CONFIG_HELLO_WORLD),)
obj-$(CONFIG_HELLO_WORLD) := hello-world.o
else
obj-m := hello-world.o
endif

# Kernel source for Raspberry Pi 4 (arm64)
# Use the kernel built for QEMU raspi4
KDIR ?= /home/sminko/workspace/6-exo-dev/Qemu-rapi4/linux-6.1.34

# Cross-compilation for Raspberry Pi 4
ARCH ?= arm64
CROSS_COMPILE ?= aarch64-linux-gnu-

# Current directory
PWD := $(shell pwd)

all:
	$(MAKE) -C $(KDIR) \
		ARCH=$(ARCH) \
		CROSS_COMPILE=$(CROSS_COMPILE) \
		M=$(PWD) modules
	modinfo hello-world.ko || true

clean:
	$(MAKE) -C $(KDIR) M=$(PWD) clean

load:
	sudo insmod hello-world.ko

unload:
	sudo rmmod hello-world

install:
	make all
