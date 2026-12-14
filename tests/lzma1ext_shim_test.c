/* Standalone synthetic candidate smoke test. */
#include <lzma.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

uint32_t gc_lzma1ext_abi(void);
uint32_t gc_lzma1ext_runtime(void);
uint32_t gc_lzma1ext_headers(void);
int gc_lzma1ext_decode(const uint8_t *, size_t, uint8_t *, size_t,
    uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t,
    size_t *, size_t *, uint32_t *);
static const uint8_t plain[] = "synthetic fixed header\0duplicate\0entry\0";
static int check(const char *label, const uint8_t *in, size_t n,
                 size_t expect, uint32_t eos, int accept) {
    uint8_t out[sizeof(plain)+1];
    memset(out, 0xa5, sizeof(out));
    size_t ip=0, op=0;
    uint32_t ret=0;
    int status=gc_lzma1ext_decode(in,n,out,expect+1,4096,3,0,2,
        (uint32_t)expect,eos,&ip,&op,&ret);
    int matches=op==sizeof(plain)&&!memcmp(out,plain,sizeof(plain));
    int zero=1;
    for (size_t i=0;i<expect+1;i++) if(out[i]) zero=0;
    printf("%s status=%d native=%u in=%zu/%zu out=%zu/%zu matches=%d cleared=%d\n",
        label,status,ret,ip,n,op,expect,matches,zero);
    return accept ? status!=0||!matches||ip!=n : status==0||!zero;
}
int main(void) {
    printf("abi=%u runtime=%u headers=%u\n",gc_lzma1ext_abi(),
        gc_lzma1ext_runtime(),gc_lzma1ext_headers());
    if(gc_lzma1ext_abi()!=1||gc_lzma1ext_runtime()!=gc_lzma1ext_headers()) return 1;
    lzma_options_lzma opts={0};
    if(lzma_lzma_preset(&opts,0)) return 1;
    opts.dict_size=4096;
    lzma_filter filters[]={{LZMA_FILTER_LZMA1EXT,&opts},{LZMA_VLI_UNKNOWN,NULL}};
    uint8_t packed[256];
    int failed=0;
    for(uint32_t eos=0;eos<=1;eos++) {
        opts.ext_flags=eos?LZMA_LZMA1EXT_ALLOW_EOPM:0;
        size_t n=0;
        if(lzma_raw_buffer_encode(filters,NULL,plain,sizeof(plain),packed,&n,sizeof(packed)-1)!=LZMA_OK) return 1;
        failed|=check(eos?"eos":"no-eos",packed,n,sizeof(plain),1,1);
        packed[n]=0x5a;
        failed|=check(eos?"eos-appended":"no-eos-appended",packed,n+1,sizeof(plain),1,0);
        failed|=check(eos?"eos-truncated":"no-eos-truncated",packed,n-1,sizeof(plain),1,0);
        failed|=check(eos?"eos-wrong-size":"no-eos-wrong-size",packed,n,sizeof(plain)-1,1,0);
        if(eos) failed|=check("eos-forbidden",packed,n,sizeof(plain),0,0);
    }
    return failed?1:0;
}
