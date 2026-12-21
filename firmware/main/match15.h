#ifndef MATCH15_H
#define MATCH15_H
#include <stdint.h>
#include <stdlib.h>
// Same objective and tie order as ascending -64..64 search.
static inline int match15(const int16_t *base,const int16_t *prev){
 int score=0,best=0;
 for(int k=0;k<64;k+=2)score+=abs((int)base[k]-prev[k]);
 if(!score)return 0;
 for(int off=-64;off<=64;off++){
  if(!off)continue;
  int cost=abs(off);
  const int16_t *x=base+off;
  for(int k=0;k<64;k+=8){
   cost+=abs((int)x[k]-prev[k])+abs((int)x[k+2]-prev[k+2])
        +abs((int)x[k+4]-prev[k+4])+abs((int)x[k+6]-prev[k+6]);
   if(cost>score)break;
  }
  if(cost<score||(cost==score&&off<best)){score=cost;best=off;}
 }
 return best;
}
#endif
