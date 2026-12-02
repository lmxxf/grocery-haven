"""Boot a temporary, headless firmware VM through DroidVM and inspect its FDT."""
import argparse
import json
import os
from pathlib import Path
import runpy
import time
import uuid
from urllib.parse import unquote

path = Path(__file__).resolve()
bridge = runpy.run_path(path.parents[2] / 'ios/tools/droidvm-app.py')
ipc = bridge['Ipc']()
sh = bridge['sh']
require = bridge['require_success']

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--shim', action='store_true')
parser.add_argument('--protected', action='store_true')
parser.add_argument('--hold', type=int, default=0)
parser.add_argument('--profile', choices=('simplefb', 'drm', 'drm-no-udmabuf', 'snd', 'media', 'vidc', 'pcie', 'pcie-default'))
parser.add_argument('--firmware', default='/data/media/0/DroidVM/MacOS/edk2-macos.fd')
parser.add_argument('--swiotlb', type=int, default=0)
parser.add_argument('--boot-image', type=Path)
parser.add_argument('--esp-mmio', action='store_true')
parser.add_argument('--cpu-display', action='store_true')
parser.add_argument('--data-disk', help='existing remote disk for the probe')
parser.add_argument('--capture-app', type=Path)
parser.add_argument('--network', action='store_true')
parser.add_argument('--memory', type=int, default=256)
args = parser.parse_args()
if args.shim:
    os.environ['DROIDVM_A15_COMPAT'] = '1'
id_ = str(uuid.uuid4())
folder = '/data/local/tmp/droidvm-probe-' + id_
sh(f'mkdir {folder} && truncate -s 64M {folder}/boot.img')
if args.boot_image:
    staging = folder + '.upload'
    try:
        bridge['adb']('push', args.boot_image, staging, timeout=120)
        sh(f'cp {staging} {folder}/boot.img')
    except BaseException:
        sh(f'rm -f {folder}/boot.img && rmdir {folder}')
        raise
    finally:
        sh(f'rm -f {staging}')
vm = bridge['vm_config'](True)
vm.update(id=id_, name='Host probe ' + id_[:8], memory_mb=args.memory)
vm['boot']['uefi']['firmware'] = args.firmware
vm['screens']['simplefb']['exporter'] = 'none'
vm['extra_options'] = ['--block', f'{folder}/boot.img,lock=false',
                       '--dump-device-tree-blob', f'{folder}/generated.dtb']
if args.swiotlb:
    vm['swiotlb_mb'] = args.swiotlb
if args.data_disk:
    vm['extra_options'] += ['--virtio-mmio-block', args.data_disk + ',lock=false']
if args.esp_mmio:
    del vm['extra_options'][:2]
    vm['extra_options'] += ['--virtio-mmio-block', f'{folder}/boot.img,lock=false']
if args.cpu_display:
    vm['screens']['simplefb'].update(transport_cap='cpu', input_enabled=False)
if args.protected:
    vm['protected_vm'] = 'protected_without_firmware'
if args.network:
    rows = require('network_list', ipc.call('network_list'))['data']
    network = next(row for row in rows if row['bridge_name'] == 'br-wifi')
    vm['networks'] = [{'network_id': network['id'], 'mac_address': '02:44:56:4d:00:02'}]
    vm['extra_options'].append('--virtio-mmio-net')
if args.profile:
    vm['screens']['simplefb']['exporter'] = 'native'
    uid = int(sh(f"stat -c %u {bridge['APP']}").strip())
    if args.profile == 'drm':
        vm.update(gpu_backend='gpu_virglrenderer', gpu_mode='native', gpu_api='drm2kgsl',
                  gpu_udmabuf=False)
        vm['screens']['gpu-0'].update(enabled=True, exporter='native', transport_cap='gpu',
                                      width=1920, height=1080)
        vm['screens']['simplefb']['exporter'] = 'none'
        vm['extra_options'].append('--virtio-mmio-gpu')
    elif args.profile == 'drm-no-udmabuf':
        vm['extra_options'] += [
            '--gpu', 'virglrenderer,context-types=drm,vulkan=false,egl=true,gles=true,udmabuf=false,pci-bar-size=4294967296',
            '--virtio-mmio-gpu',
        ]
    elif args.profile == 'snd':
        vm['extra_options'] += ['--virtio-snd', f'backend=aaudio,capture=true,num_output_devices=1,num_input_devices=1,uid={uid}',
                                '--virtio-mmio-snd']
    elif args.profile in ('media', 'vidc'):
        vm['extra_options'] += ['--pre-alloc', 'media-host-mb=8', '--virtio-media',
                                f'kind=decoder,uid={uid}' + (',vidc=true' if args.profile == 'vidc' else ''),
                                '--virtio-media', f'kind=encoder,uid={uid}', '--virtio-mmio-media']
    elif args.profile in ('pcie', 'pcie-default'):
        if args.profile == 'pcie':
            vm['extra_options'] += ['--mbi-spis', '64']
        if '--virtio-mmio-net' in vm['extra_options']:
            vm['extra_options'].remove('--virtio-mmio-net')



def call(command, **fields):
    return require(command, ipc.call(command, **fields))


def apply(operation):
    return call('vm_config_apply', revision=call('vm_config_status')['revision'],
                operations=[operation])


def state():
    return call('vm_status', vm_id=id_)['state']


apply({'op': 'create', 'config': vm})
try:
    print('probe ID:', id_, flush=True)
    print(json.dumps(call('vm_start', vm_id=id_)), flush=True)
    for _ in range(30):
        status = state()
        fdt = sh(f'test -s {folder}/generated.dtb && wc -c < {folder}/generated.dtb',
                 check=False).strip()
        if fdt or status == 'stopped':
            break
        time.sleep(1)
    print('state:', status, 'FDT bytes:', fdt or 'absent', flush=True)
    if args.capture_app and status == 'running':
        print(sh('am start -n cn.classfun.droidvm/.ui.vm.display.nativedisplay.display.VMNativeDisplayActivity '
                 f'--es vm_id {id_} --es vm_name "Host probe" --es screen simplefb '
                 '--ei width 1920 --ei height 1080'), flush=True)
    if args.hold and status == 'running':
        time.sleep(args.hold)
        status = state()
        print(f'state after {args.hold}s:', status, flush=True)
        print(sh("grep -E 'MemAvailable|SwapFree|ShmemHugePages' /proc/meminfo"), flush=True)
    if args.capture_app and status == 'running':
        import subprocess
        capture = subprocess.check_output(['adb', '-s', bridge['SERIAL'], 'exec-out', 'screencap', '-p'])
        args.capture_app.write_bytes(capture)
    for stream in call('vm_console_list', vm_id=id_)['data']:
        reply = call('vm_console_history', vm_id=id_, stream=stream)
        print(stream, unquote(reply.get(stream, '')), flush=True)
    if fdt:
        bridge['adb']('pull', f'{folder}/generated.dtb',
                      path.with_name(f'probe-{args.memory}m-{args.profile}.dtb' if args.profile else
                                     f'probe-{args.memory}m{'-protected' if args.protected else ''}.dtb'))
    else:
        raise SystemExit('nonempty FDT was not produced')
    if args.hold and status != 'running':
        raise SystemExit('VM did not stay running through the hold interval')
finally:
    if state() != 'stopped':
        call('vm_stop', vm_id=id_)
        for _ in range(20):
            if state() == 'stopped':
                break
            time.sleep(1)
    apply({'op': 'delete', 'id': id_})
    sh(f'rm -f {folder}/boot.img {folder}/generated.dtb && rmdir {folder}')
