#include <acl/decompression/decompress.h>
#include <cstdio>
#include <vector>
#include <cstdlib>
#include <cstring>
struct W : acl::track_writer {
  std::vector<float>* o; 
  void RTM_SIMD_CALL write_rotation(uint32_t t, rtm::quatf_arg0 r){ float q[4]; rtm::quat_store(r,q); memcpy(&(*o)[t*10],q,16);}
  void RTM_SIMD_CALL write_translation(uint32_t t, rtm::vector4f_arg0 v){ rtm::vector_store3(v,&(*o)[t*10+4]);}
  void RTM_SIMD_CALL write_scale(uint32_t t, rtm::vector4f_arg0 v){ rtm::vector_store3(v,&(*o)[t*10+7]);}
};
int main(int c,char**v){ // dec file offset fps out
  FILE*f=fopen(v[1],"rb"); fseek(f,0,2); long n=ftell(f); fseek(f,0,0); long off=atol(v[2]);
  char*b=(char*)_aligned_malloc(n+64,64); fread(b,1,n,f); fclose(f); char*a=(char*)_aligned_malloc(n-off+64,64); memcpy(a,b+off,n-off);
  acl::error_result e; const acl::compressed_tracks* t=acl::make_compressed_tracks(a,&e); if(!t){printf("bad %s\n",e.c_str());return 1;}
  acl::decompression_context<acl::debug_transform_decompression_settings> x; if(!x.initialize(*t)){printf("init\n");return 2;}
  int N=t->get_num_tracks(); float d=t->get_finite_duration(); int S=t->get_num_samples_per_track(); printf("%d tracks %d samples %f s\n",N,S,d);
  FILE*o=fopen(v[3],"wb"); std::vector<float> p(N*10); W w; w.o=&p; int hdr[2]={N,S}; fwrite(hdr,4,2,o); fwrite(&d,4,1,o);
  for(int s=0;s<S;s++){ x.seek(S>1?d*s/(S-1):0,acl::sample_rounding_policy::none); x.decompress_tracks(w); fwrite(p.data(),4,N*10,o);} fclose(o); return 0; }
