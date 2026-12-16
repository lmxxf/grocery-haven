#!/system/bin/sh
# KernelSU boot service for OnePlus 13 DroidVM macOS 27.2
MODDIR=${0%/*}
LOG=/dev/oneplus13_droidvm_macos.log
EXPECTED_REL="6.6.66-android15-8-g29d86c5fc9dd-abogki428889875-4k"

exec >>"$LOG" 2>&1
echo "=== [$(date)] oneplus13_droidvm_macos service.sh starting ==="

CUR_REL="$(uname -r)"
if [ "$CUR_REL" != "$EXPECTED_REL" ]; then
    echo "[ABORT] kernel release mismatch: got $CUR_REL, expected $EXPECTED_REL"
    exit 0
fi

# 1. Load ABI/kCFI-verified udmabuf and gunyah_host_share immediately during early boot
if ! grep -q '^udmabuf ' /proc/modules 2>/dev/null; then
    insmod "$MODDIR/kmods/udmabuf.ko" && echo "[OK] udmabuf.ko loaded"
fi
if [ -f /sys/module/udmabuf/parameters/size_limit_mb ]; then
    echo 1024 > /sys/module/udmabuf/parameters/size_limit_mb
fi

if ! grep -q '^gunyah_host_share ' /proc/modules 2>/dev/null; then
    insmod "$MODDIR/kmods/gunyah_host_share.ko" && echo "[OK] gunyah_host_share.ko loaded"
fi

echo always > /sys/kernel/mm/transparent_hugepage/shmem_enabled 2>/dev/null

# 2. Immediately lock the 5,504 MiB (2,752 x 2 MiB) pristine shmem THP pool before Zygote/ZRAM fragment Normal zone
POOL_MB=5504
if [ -f "$MODDIR/pool_mb.conf" ]; then
    POOL_MB="$(cat "$MODDIR/pool_mb.conf")"
fi

if ! pidof macos_thp_keeper >/dev/null 2>&1; then
    "$MODDIR/bin/macos_thp_keeper" --pool-mb "$POOL_MB" --status-file /dev/macos_thp_keeper.status </dev/null >>"$LOG" 2>&1 &
    echo "[OK] macos_thp_keeper started (target=${POOL_MB} MiB)"
fi

# 3. Load nproc_guard once package data is visible, bind to cn.classfun.droidvm UID
(
    for _ in $(seq 1 60); do
        if [ -d /data/data/cn.classfun.droidvm ]; then
            break
        fi
        if [ -f /data/system/packages.list ]; then
            break
        fi
        sleep 2
    done
    APP_UID=""
    if [ -d /data/data/cn.classfun.droidvm ]; then
        APP_UID="$(stat -c %u /data/data/cn.classfun.droidvm 2>/dev/null)"
    fi
    if [ -z "$APP_UID" ] && [ -f /data/system/packages.list ]; then
        APP_UID="$(awk '$1=="cn.classfun.droidvm"{print $2}' /data/system/packages.list 2>/dev/null)"
    fi
    if [ -z "$APP_UID" ]; then
        APP_UID=10598
    fi
    if ! grep -q '^nproc_guard ' /proc/modules 2>/dev/null; then
        insmod "$MODDIR/kmods/nproc_guard.ko" "uid=$APP_UID" && echo "[OK] nproc_guard.ko loaded for uid=$APP_UID"
    else
        echo "$APP_UID" > /sys/module/nproc_guard/parameters/uid 2>/dev/null
    fi
    echo 1 > /sys/kernel/nproc_guard/reset 2>/dev/null
    cat /sys/kernel/nproc_guard/status 2>/dev/null
) </dev/null >>"$LOG" 2>&1 &
