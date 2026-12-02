"""Build an ESP from read-only macOS artifacts and a candidate VM's FDT."""
import argparse
import importlib.util
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('fdt', type=Path)
parser.add_argument('output', type=Path)
parser.add_argument('--memory', type=int, default=5120)
parser.add_argument('--network', action='store_true')
args = parser.parse_args()
root = Path(__file__).resolve().parents[3] / 'macos'
os.environ.update(MACOS_KERNEL=str(root / 'out/k27/kc-k27.bin'),
                  MACOS_LP_SIP0='0x2', MACOS_DISPLAY='1', MACOS_GPU='0',
                  MACOS_VIRTIO_GPU='0', MACOS_DATA_PCI='0', MACOS_PCIE='0')
sys.path.insert(0, str(root / 'scripts'))
spec = importlib.util.spec_from_file_location('droidvm_mac_probe', root / 'scripts/droidvm-app.py')
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)
app.run.ROOT = args.output
app.run.INPUTS = root / 'out/boot-inputs'
app.run.BOARD = root / 'toolchains/k27-board/board.toml'
app.run.ADT_TOOL = root / 'toolchains/k27-board/scripts/make-droidvm-adt.py'
args.output.mkdir()
adt = args.output / 'kernel.macho.adt'
tool = app.load(app.run.ADT_TOOL, 'graphics_probe_adt')
nodes = tool.parse_fdt(args.fdt.read_bytes())
ram_base = 0x80600000
ram_top = 0x80000000 + (args.memory << 20)
for node in nodes.values():
    compatible = node.get('compatible', b'').split(b'\0')
    if any(kind in compatible for kind in (b'restricted-dma-pool', b'simple-framebuffer', b'droidvm,pool')):
        for base, size in tool.reg_pairs(node['reg']):
            if size and ram_base < base < ram_top:
                ram_top = base
app.run.make_adt(args.fdt, hex(ram_top - ram_base), '47554e5941480001', adt,
                 cpu_regs=None, net=args.network)
line = app.run.kernel_args(app.REQUIRED_ARGS + ['vm_compression_limit=1572864', 'rootauth=0', '-v'])
disk = root / 'artifacts/27.2/disk'
print(app.run.build_boot_disk(args.output, root / 'artifacts/27.2/boot/kernel.macho.trustcache',
                              disk / 'scratch-data.img', adt, line))
