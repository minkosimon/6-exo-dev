
# When you on linux folder <your path>/linux-6.1.34
make ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- menuconfig
# (build Drivers as module) Device Drivers → 
# Hello World example driver → M ou Y
make ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- modules
# Just build your driver
make ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-
