#!/usr/bin/env python3
"""
Raspberry Pi OS QEMU Setup Script

This script automates the process of setting up Raspberry Pi OS in QEMU:
1. Downloads Raspberry Pi OS image
2. Installs required packages (cross compilers, QEMU)
3. Downloads and builds Linux kernel for QEMU arm64
4. Mounts the image and configures SSH + user credentials
5. Runs QEMU emulator

Usage:
    python3 setup_raspi_qemu.py --help
    python3 setup_raspi_qemu.py setup --all
    python3 setup_raspi_qemu.py run
"""

import argparse
import os
import subprocess
import sys
import shutil
import getpass
import secrets
from pathlib import Path
from typing import Optional


# Default configuration values
class Config:
    # Raspberry Pi OS settings
    RASPI_OS_VERSION = "bullseye"
    RASPI_OS_DATE = "2023-05-03"
    RASPI_OS_TYPE = "arm64"  # arm64 or armhf
    RASPI_OS_VARIANT = "raspios"  # raspios, raspios-lite
    RASPI_OS_URL = "https://downloads.raspberrypi.org/raspios_arm64/images/raspios_arm64-2023-05-03/2023-05-03-raspios-bullseye-arm64.img.xz"
    
    # Linux kernel settings
    KERNEL_VERSION = "6.1.34"
    KERNEL_URL = "https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-{version}.tar.xz"
    
    # QEMU settings
    QEMU_MACHINE = "virt"
    QEMU_CPU = "cortex-a72"
    QEMU_SMP = 6
    QEMU_MEMORY = "4G"
    QEMU_SSH_PORT = 2222
    QEMU_MONITOR_PORT = 5555
    
    # Default credentials
    DEFAULT_USERNAME = "pi"
    DEFAULT_PASSWORD = "raspberry"
    
    # Paths
    WORK_DIR = Path(__file__).resolve().parent / "raspi-qemu"
    MOUNT_POINT = Path("/mnt/rpi")


def run_command(cmd: list[str], check: bool = True, sudo: bool = False, 
                capture_output: bool = False, cwd: Optional[Path] = None) -> subprocess.CompletedProcess:
    """Run a shell command with optional sudo."""
    if sudo:
        cmd = ["sudo"] + cmd
    
    print(f"  → Running: {' '.join(cmd)}")
    
    result = subprocess.run(
        cmd,
        check=check,
        capture_output=capture_output,
        text=True,
        cwd=cwd
    )
    return result


def check_root() -> bool:
    """Check if running as root."""
    return os.geteuid() == 0


class RaspiQemuSetup:
    def __init__(self, config: Config, work_dir: Optional[Path] = None):
        self.config = config
        self.work_dir = work_dir or config.WORK_DIR
        self.work_dir = Path(self.work_dir).resolve()
        
        # Derived paths
        self.image_name = f"{config.RASPI_OS_DATE}-{config.RASPI_OS_VARIANT}-{config.RASPI_OS_VERSION}-{config.RASPI_OS_TYPE}.img"
        self.image_path = self.work_dir / self.image_name
        self.kernel_dir = self.work_dir / f"linux-{config.KERNEL_VERSION}"
        self.kernel_image = self.work_dir / "Image"
    
    def _generate_password_hash(self, password: str) -> str:
        """Generate SHA-512 hashed password using openssl."""
        # Generate a random salt (16 characters)
        salt_chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789./"
        salt = ''.join(secrets.choice(salt_chars) for _ in range(16))
        
        try:
            result = subprocess.run(
                ["openssl", "passwd", "-6", "-salt", salt, password],
                capture_output=True,
                text=True,
                check=True
            )
            return result.stdout.strip()
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            raise RuntimeError(f"Failed to generate password hash with openssl: {e}")
        
    def setup_work_directory(self):
        """Create the working directory if it doesn't exist."""
        print(f"\n📁 Setting up work directory: {self.work_dir}")
        self.work_dir.mkdir(parents=True, exist_ok=True)
        print(f"   ✅ Work directory ready")
        
    def install_packages(self):
        """Install required packages."""
        print("\n📦 Installing required packages...")
        
        packages = [
            # Cross compilers for arm64
            "gcc-aarch64-linux-gnu",
            "g++-aarch64-linux-gnu",
            # QEMU packages
            "qemu-system-arm",
            "qemu-utils",
            "qemu-system-data",
            # Build tools
            "build-essential",
            "libncurses-dev",
            "bison",
            "flex",
            "libssl-dev",
            "libelf-dev",
            "bc",
            # Utilities
            "wget",
            "xz-utils",
            "fdisk",
        ]
        
        run_command(["apt", "update"], sudo=True)
        run_command(["apt", "install", "-y"] + packages, sudo=True)
        print("   ✅ Packages installed")
        
    def download_raspi_os(self):
        """Download Raspberry Pi OS image."""
        print(f"\n💿 Downloading Raspberry Pi OS...")
        
        compressed_name = f"{self.image_name}.xz"
        compressed_path = self.work_dir / compressed_name
        
        if self.image_path.exists():
            print(f"   ✅ Image already exists: {self.image_path}")
            return
        
        # Download compressed image
        if not compressed_path.exists():
            print(f"  Downloading from: {self.config.RASPI_OS_URL}")
            run_command(["wget", "-O", str(compressed_path), self.config.RASPI_OS_URL], 
                       cwd=self.work_dir)
        
        # Decompress
        print(f"  Decompressing image...")
        run_command(["xz", "-d", "-k", str(compressed_path)], cwd=self.work_dir)
        
        print(f"   ✅ Image ready: {self.image_path}")
        
    def download_kernel_source(self):
        """Download Linux kernel source."""
        print(f"\n🐧 Downloading Linux kernel {self.config.KERNEL_VERSION}...")
        
        kernel_url = self.config.KERNEL_URL.format(version=self.config.KERNEL_VERSION)
        kernel_archive = self.work_dir / f"linux-{self.config.KERNEL_VERSION}.tar.xz"
        
        if self.kernel_dir.exists():
            print(f"   ✅ Kernel source already exists: {self.kernel_dir}")
            return
        
        # Download kernel source
        if not kernel_archive.exists():
            print(f"  Downloading from: {kernel_url}")
            run_command(["wget", "-O", str(kernel_archive), kernel_url], cwd=self.work_dir)
        
        # Extract
        print(f"  Extracting kernel source...")
        run_command(["tar", "xvJf", str(kernel_archive)], cwd=self.work_dir)
        
        print(f"   ✅ Kernel source ready: {self.kernel_dir}")
        
    def build_kernel(self, jobs: int = 8):
        """Build the Linux kernel for QEMU arm64."""
        print(f"\n🔨 Building Linux kernel for QEMU arm64...")
        
        if self.kernel_image.exists():
            print(f"   ✅ Kernel image already exists: {self.kernel_image}")
            return
        
        env = os.environ.copy()
        env["ARCH"] = "arm64"
        env["CROSS_COMPILE"] = "aarch64-linux-gnu-"
        
        # Create .config with defconfig
        print("  Creating default config...")
        subprocess.run(
            ["make", "defconfig"],
            cwd=self.kernel_dir,
            env=env,
            check=True
        )
        
        # Apply kvm_guest.config for QEMU compatibility
        print("  Applying KVM guest config...")
        subprocess.run(
            ["make", "kvm_guest.config"],
            cwd=self.kernel_dir,
            env=env,
            check=True
        )
        
        # Build the kernel
        print(f"  Building kernel with {jobs} jobs (this may take a while)...")
        subprocess.run(
            ["make", f"-j{jobs}"],
            cwd=self.kernel_dir,
            env=env,
            check=True
        )
        
        # Copy the kernel image
        src_image = self.kernel_dir / "arch" / "arm64" / "boot" / "Image"
        shutil.copy(src_image, self.kernel_image)
        
        print(f"   ✅ Kernel built: {self.kernel_image}")
        
    def get_image_partition_info(self) -> dict:
        """Get partition information from the image using fdisk."""
        print("\n🔍 Analyzing image partitions...")
        
        result = run_command(
            ["fdisk", "-l", str(self.image_path)],
            capture_output=True,
            sudo=True
        )
        
        lines = result.stdout.strip().split('\n')
        partitions = {}
        sector_size = 512  # Default sector size
        
        for line in lines:
            if "Sector size" in line:
                # Extract sector size
                parts = line.split()
                for i, part in enumerate(parts):
                    if part == "bytes" and i > 0:
                        try:
                            sector_size = int(parts[i-1])
                        except ValueError:
                            pass
                        break
            elif self.image_name in line and "Boot" not in line.split()[0]:
                # Parse partition line
                parts = line.split()
                if len(parts) >= 4:
                    try:
                        # Handle both with and without Boot flag
                        if parts[1] == '*':  # Boot flag present
                            start = int(parts[2])
                            partition_num = 1
                        else:
                            start = int(parts[1])
                            partition_num = int(parts[0][-1]) if parts[0][-1].isdigit() else 1
                        
                        offset = start * sector_size
                        partitions[partition_num] = {
                            'start': start,
                            'offset': offset,
                            'sector_size': sector_size
                        }
                    except (ValueError, IndexError):
                        continue
        
        # Fallback to known values for this specific image
        if not partitions:
            print("  ⚠ Could not parse partitions, using default values")
            partitions = {
                1: {'start': 8192, 'offset': 8192 * 512, 'sector_size': 512},  # Boot partition
                2: {'start': 532480, 'offset': 532480 * 512, 'sector_size': 512}  # Root partition
            }
        
        print(f"  Boot partition offset: {partitions.get(1, {}).get('offset', 'N/A')}")
        print(f"  Root partition offset: {partitions.get(2, {}).get('offset', 'N/A')}")
        
        return partitions
        
    def configure_ssh_and_user(self, username: str = None, password: str = None):
        """Mount image and configure SSH and user credentials."""
        print("\n🔐 Configuring SSH and user credentials...")
        
        username = username or self.config.DEFAULT_USERNAME
        password = password or self.config.DEFAULT_PASSWORD
        
        partitions = self.get_image_partition_info()
        boot_offset = partitions.get(1, {}).get('offset', 4194304)  # Default: 8192 * 512
        
        mount_point = self.config.MOUNT_POINT
        
        # Create mount point
        run_command(["mkdir", "-p", str(mount_point)], sudo=True)
        
        # Check if already mounted
        result = run_command(["mountpoint", "-q", str(mount_point)], check=False, sudo=True)
        if result.returncode == 0:
            print("  ⚠️ Already mounted, unmounting first...")
            run_command(["umount", str(mount_point)], sudo=True)
        
        # Mount the boot partition
        print(f"  Mounting boot partition at offset {boot_offset}...")
        run_command([
            "mount", "-o", f"loop,offset={boot_offset}",
            str(self.image_path), str(mount_point)
        ], sudo=True)
        
        try:
            # Enable SSH by creating an empty 'ssh' file
            ssh_file = mount_point / "ssh"
            print(f"  Creating SSH enable file: {ssh_file}")
            run_command(["touch", str(ssh_file)], sudo=True)
            
            # Create userconf.txt with username:hashed_password
            userconf_file = mount_point / "userconf.txt"
            print(f"  Creating user configuration file: {userconf_file}")
            
            # Generate hashed password using SHA-512 via openssl
            hashed_password = self._generate_password_hash(password)
            userconf_content = f"{username}:{hashed_password}"
            
            # Write to file
            run_command(["bash", "-c", f"echo '{userconf_content}' > {userconf_file}"], sudo=True)
            
            print(f"   ✅ Configured user: {username}")
            
        finally:
            # Always unmount
            print("  Unmounting boot partition...")
            run_command(["umount", str(mount_point)], sudo=True)
        
        # Mount root partition to configure DNS
        root_offset = partitions.get(2, {}).get('offset', 532480 * 512)  # Default: 532480 * 512
        print(f"\n🌐 Configuring DNS...")
        print(f"  Mounting root partition at offset {root_offset}...")
        run_command([
            "mount", "-o", f"loop,offset={root_offset}",
            str(self.image_path), str(mount_point)
        ], sudo=True)
        
        try:
            # Add Google DNS to resolv.conf for reliable internet connectivity
            resolv_conf = mount_point / "etc" / "resolv.conf"
            print(f"  Adding nameserver 8.8.8.8 to {resolv_conf}")
            
            # Read existing content if file exists
            existing_content = ""
            result = run_command(["cat", str(resolv_conf)], sudo=True, capture_output=True, check=False)
            if result.returncode == 0:
                existing_content = result.stdout
            
            # Add Google DNS at the top
            new_content = f"nameserver 8.8.8.8\n{existing_content}"
            run_command(["bash", "-c", f"echo '{new_content}' > {resolv_conf}"], sudo=True)
            
            print("   ✅ DNS configured with nameserver 8.8.8.8")
            
        finally:
            # Always unmount
            print("  Unmounting root partition...")
            run_command(["umount", str(mount_point)], sudo=True)
        
        print("   ✅ SSH and user configuration complete")
    
    def copy_modules(self, module_paths: list[Path], dest_dir: str = "/home/pi"):
        """Copy kernel modules (.ko files) to the Raspberry Pi image."""
        print("\n📦 Copying kernel modules to image...")
        
        if not self.image_path.exists():
            print(f"  ❌ Error: Image not found: {self.image_path}")
            sys.exit(1)
        
        partitions = self.get_image_partition_info()
        root_offset = partitions.get(2, {}).get('offset', 532480 * 512)
        
        mount_point = self.config.MOUNT_POINT
        
        # Create mount point
        run_command(["mkdir", "-p", str(mount_point)], sudo=True)
        
        # Check if already mounted
        result = run_command(["mountpoint", "-q", str(mount_point)], check=False, sudo=True)
        if result.returncode == 0:
            print("  ⚠️ Already mounted, unmounting first...")
            run_command(["umount", str(mount_point)], sudo=True)
        
        # Mount the root partition
        print(f"  Mounting root partition at offset {root_offset}...")
        run_command([
            "mount", "-o", f"loop,offset={root_offset}",
            str(self.image_path), str(mount_point)
        ], sudo=True)
        
        try:
            # Ensure destination directory exists
            dest_path = mount_point / dest_dir.lstrip('/')
            run_command(["mkdir", "-p", str(dest_path)], sudo=True)
            
            copied_count = 0
            for module_path in module_paths:
                module_path = Path(module_path).resolve()
                
                if module_path.is_dir():
                    # Copy all .ko files from directory
                    ko_files = list(module_path.glob("*.ko"))
                    for ko_file in ko_files:
                        print(f"  Copying {ko_file.name} to {dest_dir}/")
                        run_command(["cp", str(ko_file), str(dest_path)], sudo=True)
                        copied_count += 1
                elif module_path.exists() and module_path.suffix == '.ko':
                    # Copy single .ko file
                    print(f"  Copying {module_path.name} to {dest_dir}/")
                    run_command(["cp", str(module_path), str(dest_path)], sudo=True)
                    copied_count += 1
                else:
                    print(f"  ⚠️ Skipping {module_path}: not found or not a .ko file")
            
            if copied_count > 0:
                print(f"   ✅ Copied {copied_count} module(s) to {dest_dir}/")
            else:
                print("  ⚠️ No modules were copied")
                
        finally:
            # Always unmount
            print("  Unmounting image...")
            run_command(["umount", str(mount_point)], sudo=True)
        
    def run_qemu(self, nographic: bool = True):
        """Run QEMU emulator with the configured image."""
        print("\n🚀 Starting QEMU emulator...")
        
        if not self.image_path.exists():
            print(f"  ❌ Error: Image not found: {self.image_path}")
            sys.exit(1)
            
        if not self.kernel_image.exists():
            print(f"  ❌ Error: Kernel not found: {self.kernel_image}")
            sys.exit(1)
        
        # Build QEMU command
        cmd = [
            "qemu-system-aarch64",
            "-machine", self.config.QEMU_MACHINE,
            "-cpu", self.config.QEMU_CPU,
            "-smp", str(self.config.QEMU_SMP),
            "-m", self.config.QEMU_MEMORY,
            "-kernel", str(self.kernel_image),
            "-append", "root=/dev/vda2 rootfstype=ext4 rw panic=0 console=ttyAMA0",
            "-drive", f"format=raw,file={self.image_path},if=none,id=hd0,cache=writeback",
            "-device", "virtio-blk,drive=hd0,bootindex=0",
            "-netdev", f"user,id=mynet,hostfwd=tcp::{self.config.QEMU_SSH_PORT}-:22",
            "-device", "virtio-net-pci,netdev=mynet",
            "-monitor", f"telnet:127.0.0.1:{self.config.QEMU_MONITOR_PORT},server,nowait",
        ]
        
        if nographic:
            cmd.append("-nographic")
        
        print(f"  SSH will be available at: ssh -l {self.config.DEFAULT_USERNAME} localhost -p {self.config.QEMU_SSH_PORT}")
        print(f"  QEMU monitor available at: telnet 127.0.0.1 {self.config.QEMU_MONITOR_PORT}")
        print(f"  To exit: Ctrl+A then X")
        print()
        
        # Unset LD_LIBRARY_PATH to avoid snap conflicts
        env = os.environ.copy()
        if 'LD_LIBRARY_PATH' in env:
            del env['LD_LIBRARY_PATH']
        
        # Run QEMU
        os.chdir(self.work_dir)
        subprocess.run(cmd, env=env)
        
    def setup_all(self, username: str = None, password: str = None, jobs: int = 8):
        """Run complete setup process."""
        print("=" * 60)
        print("🍓 Raspberry Pi OS QEMU Setup")
        print("=" * 60)
        
        self.setup_work_directory()
        self.install_packages()
        self.download_raspi_os()
        self.download_kernel_source()
        self.build_kernel(jobs=jobs)
        self.configure_ssh_and_user(username=username, password=password)
        
        print("\n" + "=" * 60)
        print("✅ Setup complete!")
        print("=" * 60)
        print(f"\nTo run the emulator:")
        print(f"  python3 {sys.argv[0]} run --work-dir {self.work_dir}")
        print(f"\nOr manually:")
        print(f"  cd {self.work_dir}")
        print(f"  unset LD_LIBRARY_PATH && qemu-system-aarch64 ...")


def main():
    parser = argparse.ArgumentParser(
        description="Raspberry Pi OS QEMU Setup Script",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run complete setup with all steps
  python3 setup_raspi_qemu.py setup --all

  # Run only specific setup steps
  python3 setup_raspi_qemu.py setup --packages
  python3 setup_raspi_qemu.py setup --download-os
  python3 setup_raspi_qemu.py setup --build-kernel
  python3 setup_raspi_qemu.py setup --configure

  # Run the QEMU emulator
  python3 setup_raspi_qemu.py run

  # Copy kernel modules to the image
  python3 setup_raspi_qemu.py copy-modules /path/to/hello-world.ko
  python3 setup_raspi_qemu.py copy-modules /path/to/drivers/ --dest /lib/modules

  # Custom configuration
  python3 setup_raspi_qemu.py setup --all --work-dir /custom/path --username myuser
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # Setup command
    setup_parser = subparsers.add_parser("setup", help="Setup Raspberry Pi QEMU environment")
    setup_parser.add_argument("--all", action="store_true", help="Run all setup steps")
    setup_parser.add_argument("--packages", action="store_true", help="Install required packages")
    setup_parser.add_argument("--download-os", action="store_true", help="Download Raspberry Pi OS")
    setup_parser.add_argument("--download-kernel", action="store_true", help="Download kernel source")
    setup_parser.add_argument("--build-kernel", action="store_true", help="Build the kernel")
    setup_parser.add_argument("--configure", action="store_true", help="Configure SSH and user")
    setup_parser.add_argument("--work-dir", type=Path, default=Config.WORK_DIR,
                             help=f"Working directory (default: {Config.WORK_DIR})")
    setup_parser.add_argument("--username", type=str, default=Config.DEFAULT_USERNAME,
                             help=f"Username for Raspberry Pi (default: {Config.DEFAULT_USERNAME})")
    setup_parser.add_argument("--password", type=str, default=None,
                             help="Password for Raspberry Pi (will prompt if not provided)")
    setup_parser.add_argument("--kernel-version", type=str, default=Config.KERNEL_VERSION,
                             help=f"Linux kernel version (default: {Config.KERNEL_VERSION})")
    setup_parser.add_argument("--jobs", "-j", type=int, default=8,
                             help="Number of parallel jobs for kernel build (default: 8)")
    
    # Run command
    run_parser = subparsers.add_parser("run", help="Run QEMU emulator")
    run_parser.add_argument("--work-dir", type=Path, default=Config.WORK_DIR,
                           help=f"Working directory (default: {Config.WORK_DIR})")
    run_parser.add_argument("--graphic", action="store_true", 
                           help="Run with graphical output (default: nographic)")
    run_parser.add_argument("--ssh-port", type=int, default=Config.QEMU_SSH_PORT,
                           help=f"SSH port forwarding (default: {Config.QEMU_SSH_PORT})")
    run_parser.add_argument("--memory", type=str, default=Config.QEMU_MEMORY,
                           help=f"Memory allocation (default: {Config.QEMU_MEMORY})")
    run_parser.add_argument("--smp", type=int, default=Config.QEMU_SMP,
                           help=f"Number of CPUs (default: {Config.QEMU_SMP})")
    
    # Copy modules command
    copy_parser = subparsers.add_parser("copy-modules", help="Copy kernel modules (.ko) to the image")
    copy_parser.add_argument("modules", nargs='+', type=Path,
                            help="Path(s) to .ko files or directories containing .ko files")
    copy_parser.add_argument("--work-dir", type=Path, default=Config.WORK_DIR,
                            help=f"Working directory (default: {Config.WORK_DIR})")
    copy_parser.add_argument("--dest", type=str, default="/home/pi",
                            help="Destination directory in the image (default: /home/pi)")
    
    # Info command
    info_parser = subparsers.add_parser("info", help="Show configuration info")
    info_parser.add_argument("--work-dir", type=Path, default=Config.WORK_DIR,
                            help=f"Working directory (default: {Config.WORK_DIR})")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    # Create config and setup instance
    config = Config()
    
    if args.command == "setup":
        if hasattr(args, 'kernel_version'):
            config.KERNEL_VERSION = args.kernel_version
        
        setup = RaspiQemuSetup(config, work_dir=args.work_dir)
        
        # Get password if needed and not provided
        password = args.password
        if args.all or args.configure:
            if password is None:
                password = getpass.getpass(f"Enter password for user '{args.username}' (default: raspberry): ")
                if not password:
                    password = Config.DEFAULT_PASSWORD
        
        if args.all:
            setup.setup_all(username=args.username, password=password, jobs=args.jobs)
        else:
            setup.setup_work_directory()
            
            if args.packages:
                setup.install_packages()
            if args.download_os:
                setup.download_raspi_os()
            if args.download_kernel:
                setup.download_kernel_source()
            if args.build_kernel:
                setup.download_kernel_source()  # Ensure source is present
                setup.build_kernel(jobs=args.jobs)
            if args.configure:
                setup.configure_ssh_and_user(username=args.username, password=password)
                
    elif args.command == "run":
        config.QEMU_SSH_PORT = args.ssh_port
        config.QEMU_MEMORY = args.memory
        config.QEMU_SMP = args.smp
        
        setup = RaspiQemuSetup(config, work_dir=args.work_dir)
        setup.run_qemu(nographic=not args.graphic)
    
    elif args.command == "copy-modules":
        setup = RaspiQemuSetup(config, work_dir=args.work_dir)
        setup.copy_modules(module_paths=args.modules, dest_dir=args.dest)
        
    elif args.command == "info":
        setup = RaspiQemuSetup(config, work_dir=args.work_dir)
        
        print("📋 Raspberry Pi QEMU Configuration")
        print("=" * 40)
        print(f"Work directory:     {setup.work_dir}")
        print(f"Image path:         {setup.image_path}")
        print(f"  Exists:           {' ✅' if setup.image_path.exists() else '❌'}")
        print(f"Kernel path:        {setup.kernel_image}")
        print(f"  Exists:           {' ✅' if setup.kernel_image.exists() else '❌'}")
        print(f"Kernel source:      {setup.kernel_dir}")
        print(f"  Exists:           {' ✅' if setup.kernel_dir.exists() else '❌'}")
        print()
        print("Default settings:")
        print(f"  OS Version:       {config.RASPI_OS_VERSION}")
        print(f"  Kernel Version:   {config.KERNEL_VERSION}")
        print(f"  QEMU Machine:     {config.QEMU_MACHINE}")
        print(f"  QEMU CPU:         {config.QEMU_CPU}")
        print(f"  Memory:           {config.QEMU_MEMORY}")
        print(f"  CPUs:             {config.QEMU_SMP}")
        print(f"  SSH Port:         {config.QEMU_SSH_PORT}")
        print(f"  Monitor Port:     {config.QEMU_MONITOR_PORT}")


if __name__ == "__main__":
    main()
