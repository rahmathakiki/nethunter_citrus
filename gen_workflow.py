from pathlib import Path

WORKFLOW = """name: Build Kernel

on:
  workflow_dispatch:

jobs:
  build:
    runs-on: ubuntu-22.04
    timeout-minutes: 300

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Install dependencies
        run: |
          sudo apt-get update
          sudo apt-get install -y git make bc bison flex libssl-dev libelf-dev \\
            clang lld llvm gcc-aarch64-linux-gnu binutils-aarch64-linux-gnu \\
            python3 zip toilet lolcat

      - name: Clean out directory
        run: rm -rf out

      - name: Configure kernel
        run: make O=out ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- LLVM=1 vendor/nh_defconfig

      - name: Build kernel
        run: |
          set -o pipefail
          mkdir -p out
          toilet -f future --filter border:metal "BUILD START" | lolcat
          make O=out ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- LLVM=1 -j$(nproc) 2>&1 | tee out/build.log
          toilet -f future --filter border:metal "BUILD END" | lolcat

      - name: Upload artifacts
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: kernel-output
          path: |
            out/arch/arm64/boot/Image*
            out/arch/arm64/boot/dts/**/*.dtb
            out/build.log
          if-no-files-found: warn
"""

path = Path(".github/workflows/build.yml")
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(WORKFLOW, encoding="utf-8")
print(f"wrote {path}")
