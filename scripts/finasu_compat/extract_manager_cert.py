#!/usr/bin/env python3
"""从 APK 签名块（APK Signature Scheme v2/v3）中提取 DER 签名证书。

FinaSU 内核通过第二签名信任槽校验管理器 APK 的签名，需要把所选管理器
的签名证书（DER 尺寸与 SHA256）编译进 kernel/Kbuild。

作为脚本使用:
    python3 extract_manager_cert.py <apk> [<apk> ...]
每个唯一证书输出一行: "<size_hex> <sha256>"

也可被 scripts/ksu_manager.py 导入使用。
"""
import hashlib
import struct
import sys

V2_BLOCK_ID = 0x7109871A
V3_BLOCK_ID = 0xF05368C0
MAGIC = b"APK Sig Block 42"


def _u32(buf, off):
    return struct.unpack_from("<I", buf, off)[0]


def _u64(buf, off):
    return struct.unpack_from("<Q", buf, off)[0]


def extract_certificates(apk):
    """逐个产出 APK 签名块里的 DER 证书（bytes）。"""
    pos = apk.find(MAGIC)
    if pos < 0:
        return
    block_end = pos + len(MAGIC)
    if pos < 8 or block_end > len(apk):
        return
    block_size = _u64(apk, pos - 8)
    if block_size < 24 or block_size > block_end:
        return
    start = block_end - block_size - 8
    if start < 0 or start >= block_end:
        return
    # 签名块内部按 uint64 长度前缀的 id-value 对排列（末尾 24 字节是魔数前的 size 字段）
    pairs = apk[start + 8:block_end - 24]
    off = 0
    while off + 12 <= len(pairs):
        pair_len = _u64(pairs, off)
        if pair_len < 4:
            break
        pair_id = _u32(pairs, off + 8)
        payload = pairs[off + 12:off + 8 + pair_len]
        off += 8 + pair_len
        if pair_id not in (V2_BLOCK_ID, V3_BLOCK_ID) or len(payload) < 4:
            continue
        signers_len = _u32(payload, 0)
        p = 4
        signers_end = min(len(payload), 4 + signers_len)
        while p + 4 <= signers_end:
            signer_len = _u32(payload, p)
            p += 4
            signer = payload[p:p + signer_len]
            p += signer_len
            if len(signer) < 4:
                break
            signed_data_len = _u32(signer, 0)
            signed_data = signer[4:4 + signed_data_len]
            if len(signed_data) < 4:
                continue
            q = 0
            digests_len = _u32(signed_data, q)
            q += 4 + digests_len
            if q + 4 > len(signed_data):
                continue
            certs_len = _u32(signed_data, q)
            q += 4
            certs = signed_data[q:q + certs_len]
            c = 0
            while c + 4 <= len(certs):
                cert_len = _u32(certs, c)
                c += 4
                if cert_len == 0 or c + cert_len > len(certs):
                    break
                yield certs[c:c + cert_len]
                c += cert_len


def main(argv):
    if len(argv) < 2:
        print("usage: extract_manager_cert.py <apk> [<apk> ...]", file=sys.stderr)
        return 2
    seen = set()
    found = False
    for path in argv[1:]:
        with open(path, "rb") as fh:
            data = fh.read()
        for der in extract_certificates(data):
            digest = hashlib.sha256(der).hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
            found = True
            print("0x%04x %s" % (len(der), digest))
    return 0 if found else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
