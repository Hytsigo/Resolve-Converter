#define _GNU_SOURCE
#include <dlfcn.h>
#include <string.h>
// Resolve exports an incompatible std::filesystem from libProResRAW.
#define SPLIT _ZNSt10filesystem7__cxx114path14_M_split_cmptsEv
void SPLIT(void *self) {
    Dl_info caller;
    const char *name="_ZNSt10filesystem7__cxx114path14_M_split_cmptsEv";
    int legacy=dladdr(__builtin_return_address(0), &caller) && strstr(caller.dli_fname,"libProResRAW.so");
    void (*split)(void *)=legacy ? dlsym(RTLD_NEXT,name) : dlvsym(RTLD_NEXT,name,"GLIBCXX_3.4.26");
    split(self);
}
void *_ZNSt10filesystem7__cxx114pathdVERKS1_(void *self, const void *rhs) {
    Dl_info caller;
    const char *name="_ZNSt10filesystem7__cxx114pathdVERKS1_";
    int legacy=dladdr(__builtin_return_address(0), &caller) && strstr(caller.dli_fname,"libProResRAW.so");
    void *(*append)(void *,const void *)=legacy ? dlsym(RTLD_NEXT,name) : dlvsym(RTLD_NEXT,name,"GLIBCXX_3.4.26");
    return append(self,rhs);
}
#define CHECK(fn) _Bool fn(const void *self) { \
    Dl_info caller; \
    int legacy=dladdr(__builtin_return_address(0), &caller) && strstr(caller.dli_fname,"libProResRAW.so"); \
    _Bool (*check)(const void *)=legacy ? dlsym(RTLD_NEXT,#fn) : dlvsym(RTLD_NEXT,#fn,"GLIBCXX_3.4.26"); \
    return check(self); \
}
CHECK(_ZNKSt10filesystem7__cxx114path18has_root_directoryEv)
CHECK(_ZNKSt10filesystem7__cxx114path12has_filenameEv)
