/* Local two-core Game Link Cable check for mGBA 0.10.5, run in build/qa8.
 * Only temporary save files are loaded. The two cores run on a single thread.
 */
#include <mgba/core/core.h>
#include <mgba/gba/core.h>
#include <mgba/internal/gba/gba.h>
#include <mgba/internal/gba/sio/lockstep.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static struct GBASIOLockstep cable;
static struct GBASIOLockstepNode nodes[2];
static struct mCore *gba[2];
static color_t pixels[2][240*160];
static int waiting,credit,paused;
static bool wake(struct mLockstep *p,unsigned mask){
    waiting&=~mask;
    return !waiting;
}
static bool suspendMaster(struct mLockstep *p,unsigned mask){
    waiting|=mask;
    return true;
}
static void post(struct mLockstep *p,int id,int32_t count){
    if (!id && nodes[1].d.p->mode>SIO_MULTI) return;
    credit+=count;
    if (paused) nodes[1].nextEvent+=credit;
    paused=0;
}
static int32_t take(struct mLockstep *p,int id,int32_t count){
    credit-=count;
    paused=credit<=0;
    return credit;
}
static int32_t available(struct mLockstep *p,int id){return credit;}
static void drop(struct mLockstep *p,int id){
    waiting=paused=credit=0;
}
static int key(char k){
    const char *table="abxsrlud";
    const char *p=strchr(table,k);
    return p?1<<(p-table):0;
}
int main(int argc,char **argv){
    mLockstepInit(&cable.d);
    GBASIOLockstepInit(&cable);
    cable.d.signal=wake;
    cable.d.wait=suspendMaster;
    cable.d.addCycles=post;
    cable.d.useCycles=take;
    cable.d.unusedCycles=available;
    cable.d.unload=drop;
    for(int i=0;i<2;++i){
        struct mCore *c=gba[i]=GBACoreCreate();
        if(!c->init(c))return 2;
        mCoreInitConfig(c,NULL);
        c->setVideoBuffer(c,pixels[i],240);
        if(!mCoreLoadFile(c,"../de/pokeemerald.gba"))return 3;
        if(!mCoreLoadSaveFile(c,i?"front-link2/link.sav":"front-link1/link.sav",true))return 4;
        c->reset(c);
        GBASIOLockstepNodeCreate(&nodes[i]);
        GBASIOLockstepAttachNode(&cable,&nodes[i]);
        struct GBA *g=c->board;
        GBASIOSetDriver(&g->sio,&nodes[i].d,SIO_MULTI);
        GBASIOSetDriver(&g->sio,&nodes[i].d,SIO_NORMAL_32);
    }
    int frame=0;
    for(int arg=1;arg<argc;++arg){
        char *op=strtok(argv[arg]," ");
        while(op){
            int frames=0,repeat=1;
            char a,b;
            if(sscanf(op,"%c%c%d*%d",&a,&b,&frames,&repeat)<3)return 5;
            for(int t=0;t<repeat;++t){
                for(int f=0;f<frames;++f){
                    for(int i=0;i<2;++i){
                        int mask=key(i?b:a);
                        gba[i]->setKeys(gba[i],f<2||mask>=16?mask:0);
                    }
                    ++frame;
                    unsigned loops=0;
                    while(gba[0]->frameCounter(gba[0])<frame||gba[1]->frameCounter(gba[1])<frame){
                        if(++loops>1000000|| (waiting&&paused)){fprintf(stderr,"sync %d %d %d\n",frame,waiting,paused);return 6;}
                        if(!waiting && (gba[0]->frameCounter(gba[0])<frame||paused))gba[0]->runLoop(gba[0]);
                        if(!paused && (gba[1]->frameCounter(gba[1])<frame||waiting))gba[1]->runLoop(gba[1]);
                    }
                }
            }
            op=strtok(NULL," ");
        }
        for(int i=0;i<2;++i){
            char file[128];
            sprintf(file,"pair/s%d-%d.rgb",arg,i);
            FILE *fp=fopen(file,"wb");
            if(!fp)return 7;
            fwrite(pixels[i],sizeof(pixels[i]),1,fp);
            fclose(fp);
        }
        fprintf(stderr,"%d %d %d %d\n",arg,frame,cable.attachedMulti,cable.d.transferActive);
    }
    return 0;
}
