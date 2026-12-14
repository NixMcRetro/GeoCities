/* Standalone synthetic liblzma diagnostic, not integrated with the decoder. */
#include <lzma.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
static const uint8_t plain[]="synthetic GeoCities header\0duplicate\0entry\0";
static void trial(const uint8_t *in,size_t n,size_t expect,uint32_t flags,const char *label) {
 lzma_options_lzma opts; lzma_lzma_preset(&opts, 0); opts.dict_size=4096; opts.ext_flags=flags; lzma_set_ext_size(opts,expect);
 lzma_filter filters[]={{LZMA_FILTER_LZMA1EXT,&opts},{LZMA_VLI_UNKNOWN,NULL}};
 uint8_t out[256]={0}; size_t ip=0,op=0; lzma_ret ret=lzma_raw_buffer_decode(filters,NULL,in,&ip,n,out,&op,sizeof(out));
 printf("%s ret=%d in=%zu/%zu out=%zu/%zu matches=%d accepted=%d\n",label,ret,ip,n,op,expect,op==sizeof(plain)&&!memcmp(out,plain,sizeof(plain)),ret==LZMA_OK&&ip==n&&op==sizeof(plain)&&op==expect&&!memcmp(out,plain,sizeof(plain)));
}
int main(void){
 lzma_options_lzma opts; lzma_lzma_preset(&opts,0); opts.dict_size=4096;
 uint8_t buf[256]; size_t n=0; printf("liblzma=%s plain=%zu\n",lzma_version_string(),sizeof(plain));
 lzma_filter filters[]={{LZMA_FILTER_LZMA1EXT,&opts},{LZMA_VLI_UNKNOWN,NULL}};
 opts.ext_flags=0; if(lzma_raw_buffer_encode(filters,NULL,plain,sizeof(plain),buf,&n,sizeof(buf))!=LZMA_OK)return 1;
 trial(buf,n,sizeof(plain),0,"no-eos-exact");buf[n]=0x5a;trial(buf,n+1,sizeof(plain),0,"no-eos-appended");trial(buf,n-1,sizeof(plain),0,"no-eos-truncated");trial(buf,n,sizeof(plain)-1,0,"no-eos-wrong-size");
 n=0;opts.ext_flags=LZMA_LZMA1EXT_ALLOW_EOPM;if(lzma_raw_buffer_encode(filters,NULL,plain,sizeof(plain),buf,&n,sizeof(buf))!=LZMA_OK)return 2;
 trial(buf,n,sizeof(plain),LZMA_LZMA1EXT_ALLOW_EOPM,"eos-allowed-exact");buf[n]=0x5a;trial(buf,n+1,sizeof(plain),LZMA_LZMA1EXT_ALLOW_EOPM,"eos-appended");trial(buf,n,sizeof(plain),0,"eos-forbidden");return 0;
}
