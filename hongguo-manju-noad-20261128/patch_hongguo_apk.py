#!/usr/bin/env python3
"""
In-place Dalvik bytecode patcher & aligned APK rebuilder for 红果免费漫剧 (com.kylin.read).
Patches classes26.dex (23 methods) to disable:
  - In-stream episode switch ads (OneStop SeriesSDK & MUnion SeriesSDK)
  - Landscape fullscreen drama/anime ads
  - Motion-comic patch ads, episode play-end patch ads, video pause ads
  - Outer vertical swipe feed-draw ads & activity screen popup ads

Usage:
  python3 patch_hongguo_apk.py <input_orig.apk> [output_noad.apk]
"""
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import zipfile
import zlib


def read_uleb128(buf: bytes, offset: int):
    result = 0
    shift = 0
    pos = offset
    while True:
        b = buf[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if (b & 0x80) == 0:
            break
        shift += 7
    return result, pos


def ensure_apksigner_cmd(work_dir: str):
    if shutil.which("apksigner"):
        return ["apksigner"]
    local_jar = os.path.join(work_dir, ".apksigner_cache/usr/share/java/apksigner.jar")
    if not os.path.exists(local_jar):
        print("[*] Fetching official apksigner.jar via apt-get download (no sudo needed) ...")
        cache_dir = os.path.join(work_dir, ".apksigner_cache")
        os.makedirs(cache_dir, exist_ok=True)
        subprocess.run(["apt-get", "download", "apksigner", "libapksig-java"], cwd=cache_dir, check=True)
        for fn in os.listdir(cache_dir):
            if fn.endswith(".deb"):
                subprocess.run(["dpkg", "-x", fn, "."], cwd=cache_dir, check=True)
                os.remove(os.path.join(cache_dir, fn))
    return ["java", "-jar", local_jar]


def patch_dex_bytes(dex: bytearray) -> int:
    magic = bytes(dex[:8])
    if not magic.startswith(b"dex\n"):
        raise ValueError(f"Invalid DEX magic: {magic!r}")

    str_size, str_off = struct.unpack_from("<II", dex, 56)
    type_size, type_off = struct.unpack_from("<II", dex, 64)
    proto_size, proto_off = struct.unpack_from("<II", dex, 72)
    method_size, method_off = struct.unpack_from("<II", dex, 88)
    cls_size, cls_off = struct.unpack_from("<II", dex, 96)

    strings = []
    str_to_idx = {}
    for i in range(str_size):
        soff = struct.unpack_from("<I", dex, str_off + i * 4)[0]
        _, p = read_uleb128(dex, soff)
        end = dex.find(b"\x00", p)
        s = bytes(dex[p:end]).decode("utf-8", "surrogateescape")
        strings.append(s)
        if s not in str_to_idx:
            str_to_idx[s] = i

    def get_type(tidx: int) -> str:
        return strings[struct.unpack_from("<I", dex, type_off + tidx * 4)[0]]

    def get_proto_sig(pidx: int) -> str:
        _, ret_tidx, params_off = struct.unpack_from("<III", dex, proto_off + pidx * 12)
        ret = get_type(ret_tidx)
        params = []
        if params_off != 0:
            cnt = struct.unpack_from("<I", dex, params_off)[0]
            for j in range(cnt):
                ptidx = struct.unpack_from("<H", dex, params_off + 4 + j * 2)[0]
                params.append(get_type(ptidx))
        return f"({''.join(params)}){ret}"

    def get_method_info(midx: int):
        c_tidx, pidx, name_sidx = struct.unpack_from("<HHI", dex, method_off + midx * 8)
        return get_type(c_tidx), strings[name_sidx], get_proto_sig(pidx)

    reason_str = "短剧中插免广权益生效" if "短剧中插免广权益生效" in str_to_idx else "0"
    reason_sidx = str_to_idx[reason_str]
    print(f"[*] Using intercept reason string {reason_str!r} -> string@{reason_sidx:#x}")

    if reason_sidx <= 0xFFFF:
        ret_reason_insns = struct.pack("<HHH", 0x001A, reason_sidx, 0x0011)
    else:
        ret_reason_insns = struct.pack("<HIH", 0x001B, reason_sidx, 0x0011)

    RET_VOID = struct.pack("<H", 0x000E)              # return-void
    RET_FALSE = struct.pack("<HH", 0x0012, 0x000F)    # const/4 v0, #0 ; return v0
    RET_TRUE = struct.pack("<HH", 0x1012, 0x000F)     # const/4 v0, #1 ; return v0
    RET_NULL = struct.pack("<HH", 0x0012, 0x0011)     # const/4 v0, #0 ; return-object v0

    targets = {
        # 1. Global Ad Config Gatekeeper (NsAdConfigManagerApi impl)
        ("Lq9Q99/gG96G;", "checkAdAvailable", "(Ljava/lang/String;Ljava/lang/String;)Z"): RET_FALSE,
        ("Lq9Q99/gG96G;", "g6Gg9GQ9", "(Ljava/lang/String;)Z"): RET_FALSE,
        ("Lq9Q99/gG96G;", "q9Qgq9Qq", "(Ljava/lang/String;)Z"): RET_FALSE,

        # 2. In-Stream Episode Switch Ad Host Adapter #1 (OneStop SeriesSDK)
        ("Lcom/dragon/read/ad/onestop/seriessdk/adapter/qQgGq;", "Q9q66", "(Lcom/bytedance/tomato/onestop/seriesad/sdk/api/core/model/SeriesAdScene;)Ljava/lang/String;"): ret_reason_insns,
        ("Lcom/dragon/read/ad/onestop/seriessdk/adapter/qQgGq;", "QG", "(Lcom/bytedance/tomato/onestop/seriesad/sdk/api/core/model/SeriesAdScene;)Ljava/lang/String;"): ret_reason_insns,
        ("Lcom/dragon/read/ad/onestop/seriessdk/adapter/qQgGq;", "gG96G", "(ILcom/bytedance/tomato/onestop/base/model/OneStopAdModel;)Z"): RET_FALSE,

        # 3. In-Stream Episode Switch Ad Host Adapter #2 (MUnion SeriesSDK)
        ("Lcom/dragon/read/ad/onestop/munion/adapter/MUnionSeriesAdSdkHostAdapter;", "Q9q66", "(Lcom/bytedance/tomato/onestop/seriesad/sdk/api/core/model/SeriesAdScene;)Ljava/lang/String;"): ret_reason_insns,
        ("Lcom/dragon/read/ad/onestop/munion/adapter/MUnionSeriesAdSdkHostAdapter;", "gG96G", "(ILcom/bytedance/tomato/onestop/base/model/OneStopAdModel;)Z"): RET_FALSE,

        # 4. ShortSeries No-Ad Privilege Local Check
        ("Lcom/dragon/read/ad/shortseries/privilege/g6Gg9GQ9;", "g69Q", "(Ljava/lang/String;)Z"): RET_TRUE,
        ("Lcom/dragon/read/ad/shortseries/privilege/g6Gg9GQ9;", "gQ96GqQQ", "()Z"): RET_TRUE,

        # 5. Landscape Fullscreen Drama/Anime Ad Disable Switch
        ("Lcom/dragon/read/ad/biz/impl/BsSeriesLandscapeAdServiceImpl;", "disableLandscapeMovieOrTvAd", "()Z"): RET_TRUE,

        # 6. Motion-Comic Patch Ad Service
        ("Lcom/dragon/read/ad/onestop/motioncomicpatch/impl/MotionComicPatchAdImpl;", "enableMotionComicPatchAd", "()Z"): RET_FALSE,
        ("Lcom/dragon/read/ad/onestop/motioncomicpatch/impl/MotionComicPatchAdImpl;", "canShowMotionComicPatchAd", "(LqqgGGq/q9;)Z"): RET_FALSE,

        # 7. Episode Play-End Patch Ad Service
        ("Lcom/dragon/read/ad/onestop/playendpatch/PlayEndPatchAdServiceImpl;", "enableBackPatchAd", "()Z"): RET_FALSE,
        ("Lcom/dragon/read/ad/onestop/playendpatch/PlayEndPatchAdServiceImpl;", "tryRequest", "(LqqgGGq/q9;JJ)V"): RET_VOID,
        ("Lcom/dragon/read/ad/onestop/playendpatch/PlayEndPatchAdServiceImpl;", "createAdView", "(Landroid/content/Context;ILQqQG6q/Q9G6;)LQqQG6q/g6Gg9GQ9;"): RET_NULL,

        # 8. Video Pause Ad Service
        ("Lcom/dragon/read/ad/onestop/seriespause/impl/SeriesPauseAdImpl;", "enablePauseAd", "()Z"): RET_FALSE,
        ("Lcom/dragon/read/ad/onestop/seriespause/impl/SeriesPauseAdImpl;", "canShowPauseAd", "(LqqgGGq/q9;)Z"): RET_FALSE,
        ("Lcom/dragon/read/ad/onestop/seriespause/impl/SeriesPauseAdImpl;", "requestAd", "(LqqgGGq/q9;LQ9QqG/Q9G6;)V"): RET_VOID,

        # 9. Outer Feed-Draw Vertical Swipe Ad Manager
        ("Lcom/dragon/read/ad/feeddraw/FeedDrawAdManager;", "getAd", "()Lcom/dragon/read/ad/feeddraw/IFeedDrawAd;"): RET_NULL,
        ("Lcom/dragon/read/ad/feeddraw/FeedDrawAdManager;", "onPageCreate", "()V"): RET_VOID,
        ("Lcom/dragon/read/ad/feeddraw/FeedDrawAdManager;", "onVideoChange", "()V"): RET_VOID,

        # 10. Activity Screen Popup Ad Dialog Manager
        ("LQqQ69/qq;", "q9Qgq9Qq", "(Lcom/dragon/read/base/AbsFragment;)V"): RET_VOID,
    }

    target_classes = {k[0] for k in targets}
    patched = set()

    for i in range(cls_size):
        c_tidx, _, _, _, _, _, class_data_off, _ = struct.unpack_from("<IIIIIIII", dex, cls_off + i * 32)
        cname = get_type(c_tidx)
        if cname not in target_classes or class_data_off == 0:
            continue

        pos = class_data_off
        sf_size, pos = read_uleb128(dex, pos)
        if_size, pos = read_uleb128(dex, pos)
        dm_size, pos = read_uleb128(dex, pos)
        vm_size, pos = read_uleb128(dex, pos)

        for _ in range(sf_size + if_size):
            _, pos = read_uleb128(dex, pos)
            _, pos = read_uleb128(dex, pos)

        for m_count in (dm_size, vm_size):
            midx = 0
            for _ in range(m_count):
                diff, pos = read_uleb128(dex, pos)
                midx += diff
                _, pos = read_uleb128(dex, pos)
                code_off, pos = read_uleb128(dex, pos)
                mc, mname, msig = get_method_info(midx)
                key = (mc, mname, msig)
                if key in targets:
                    regs, ins_sz, outs_sz, tries_sz, dbg_off, insns_units = struct.unpack_from("<HHHHII", dex, code_off)
                    patch_insns = targets[key]
                    need_units = len(patch_insns) // 2
                    if insns_units < need_units or (patch_insns != RET_VOID and regs < 1):
                        raise RuntimeError(f"Incompatible code_item for {key}: regs={regs}, units={insns_units}")
                    # Keep 16-byte code_item header intact so sequential TYPE_CODE_ITEM verification never shifts
                    insns_byte_off = code_off + 16
                    total_bytes = insns_units * 2
                    dex[insns_byte_off : insns_byte_off + total_bytes] = patch_insns + b"\x00" * (total_bytes - len(patch_insns))
                    patched.add(key)
                    print(f"[+] Patched {mc}.{mname}{msig} @ {code_off:#x} (regs={regs}, tries={tries_sz}, units={insns_units})")

    missing = set(targets.keys()) - patched
    if missing:
        print(f"[!] Warning: {len(missing)} obfuscated methods did not match (version changed?): {missing}")
    if not patched:
        raise RuntimeError("Zero methods matched; aborting.")

    sha1_digest = hashlib.sha1(dex[32:]).digest()
    dex[12:32] = sha1_digest
    adler = zlib.adler32(dex[12:]) & 0xFFFFFFFF
    struct.pack_into("<I", dex, 8, adler)
    print(f"[*] Updated DEX SHA-1={sha1_digest.hex()} Adler32={adler:#010x}")
    return len(patched)


def rebuild_aligned_apk(src_apk: str, dst_unsigned_apk: str, target_dex_name: str, patched_dex: bytes):
    with zipfile.ZipFile(src_apk, "r") as zin, zipfile.ZipFile(dst_unsigned_apk, "w") as zout:
        for info in zin.infolist():
            fn = info.filename
            if fn.startswith("META-INF/") and (
                fn == "META-INF/MANIFEST.MF"
                or fn.endswith((".SF", ".RSA", ".DSA", ".EC"))
                or fn.startswith("META-INF/SIG-")
            ):
                continue

            raw_data = patched_dex if fn == target_dex_name else zin.read(fn)
            new_info = zipfile.ZipInfo(filename=fn, date_time=info.date_time)
            new_info.compress_type = info.compress_type
            new_info.external_attr = info.external_attr
            new_info.create_system = info.create_system

            if info.compress_type == zipfile.ZIP_STORED:
                align = 4096 if fn.endswith(".so") else 4
                cur_offset = zout.fp.tell()
                fn_bytes = fn.encode("utf-8")
                base_data_offset = cur_offset + 30 + len(fn_bytes)
                pad = (align - (base_data_offset % align)) % align
                new_info.extra = b"\x00" * pad
                zout.writestr(new_info, raw_data, compress_type=zipfile.ZIP_STORED)
            else:
                zout.writestr(new_info, raw_data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 patch_hongguo_apk.py <input_orig.apk> [output_noad.apk]")
        sys.exit(1)

    work_dir = os.path.dirname(os.path.abspath(__file__))
    src_apk = sys.argv[1]
    out_apk = sys.argv[2] if len(sys.argv) > 2 else os.path.join(work_dir, "hongguo-manju-noad.apk")
    unsigned_apk = out_apk + ".unsigned.tmp"
    keystore = os.path.join(work_dir, "hongguo_clean.jks")

    # Find which classes*.dex holds MotionComicPatchAdImpl
    target_dex_name = None
    with zipfile.ZipFile(src_apk, "r") as z:
        for name in sorted(z.namelist()):
            if name.endswith(".dex"):
                b = z.read(name)
                if b"Lcom/dragon/read/ad/onestop/motioncomicpatch/impl/MotionComicPatchAdImpl;" in b and b"MotionComicPatchAdImpl.kt" in b or (
                    name == "classes26.dex" and b"MotionComicPatchAdImpl;" in b
                ):
                    target_dex_name = name
                    dex_buf = bytearray(b)
                    break
        if target_dex_name is None:
            target_dex_name = "classes26.dex"
            dex_buf = bytearray(z.read(target_dex_name))

    print(f"[*] Patching {target_dex_name} from {src_apk} ...")
    patch_dex_bytes(dex_buf)

    print("[*] Rebuilding 4KB-aligned unsigned APK ...")
    rebuild_aligned_apk(src_apk, unsigned_apk, target_dex_name, bytes(dex_buf))

    if not os.path.exists(keystore):
        subprocess.run([
            "keytool", "-genkeypair", "-v", "-keystore", keystore,
            "-storepass", "hongguo123", "-keypass", "hongguo123",
            "-alias", "clean", "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
            "-dname", "CN=CleanMod, OU=Dev, O=Zero, L=BJ, ST=BJ, C=CN"
        ], check=True)

    apksigner_cmd = ensure_apksigner_cmd(work_dir)
    print("[*] Signing APK (v1 + v2 + v3) ...")
    subprocess.run(apksigner_cmd + [
        "sign", "--ks", keystore, "--ks-pass", "pass:hongguo123",
        "--key-pass", "pass:hongguo123", "--ks-key-alias", "clean",
        "--v1-signing-enabled", "true", "--v2-signing-enabled", "true", "--v3-signing-enabled", "true",
        "--out", out_apk, unsigned_apk,
    ], check=True)
    subprocess.run(apksigner_cmd + ["verify", "-v", out_apk], check=True)
    os.remove(unsigned_apk)
    print(f"[SUCCESS] Clean APK generated: {out_apk} ({os.path.getsize(out_apk) / 1048576:.2f} MiB)")


if __name__ == "__main__":
    main()
