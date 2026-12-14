/* Test-only scalar ABI candidate. No files, paths, or decoder integration. */
#include <lzma.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>

#define CAP 65536u
#define DICT_CAP (8u * 1024u * 1024u)

uint32_t gc_lzma1ext_abi(void) { return 1; }
uint32_t gc_lzma1ext_runtime(void) { return lzma_version_number(); }
uint32_t gc_lzma1ext_headers(void) { return LZMA_VERSION; }

/* 0 exact, 1 nonexact, 2 native failure, 3 invalid parameters.
 * Positions are diagnostic only on failure; output cleared on rejection. */
int gc_lzma1ext_decode(const uint8_t *in, size_t n, uint8_t *out, size_t cap,
    uint32_t dict, uint32_t lc, uint32_t lp, uint32_t pb, uint32_t size,
    uint32_t allow_eos, size_t *consumed, size_t *produced, uint32_t *native_ret)
{
    if (!consumed || !produced || !native_ret) return 3;
    *consumed = *produced = 0;
    *native_ret = UINT32_MAX;
    if (!in || !out || !n || n > CAP || !size || size > CAP ||
        cap != (size_t)size + 1 || dict < 4096 || dict > DICT_CAP ||
        lc > 4 || lp > 4 || lc + lp > 4 || pb > 4 || allow_eos > 1 ||
        lzma_version_number() != LZMA_VERSION) return 3;
    memset(out, 0, cap);
    lzma_options_lzma opts = {0};
    if (lzma_lzma_preset(&opts, 0)) return 3;
    opts.dict_size = dict;
    opts.lc = lc; opts.lp = lp; opts.pb = pb;
    opts.ext_flags = allow_eos ? LZMA_LZMA1EXT_ALLOW_EOPM : 0;
    lzma_set_ext_size(opts, size);
    lzma_filter filters[] = {{LZMA_FILTER_LZMA1EXT, &opts}, {LZMA_VLI_UNKNOWN, NULL}};
    size_t ip = 0, op = 0;
    lzma_ret ret = lzma_raw_buffer_decode(filters, NULL, in, &ip, n, out, &op, cap);
    *native_ret = (uint32_t)ret;
    if (ip > n || op > cap) { memset(out, 0, cap); return 2; }
    *consumed = ip; *produced = op;
    if (ret != LZMA_OK || ip != n || op != size) {
        memset(out, 0, cap);
        return ret == LZMA_OK ? 1 : 2;
    }
    return 0;
}
