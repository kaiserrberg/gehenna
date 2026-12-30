/* A reference for checking the port: the original play code with no window and no sound,
   playing a recorded game and printing the state of the world after every tic. */
#include <stdio.h>
#include <stdlib.h>
#include <stdarg.h>
#include <string.h>
#include "doomdef.h"
#include "doomstat.h"
#include "d_event.h"
#include "m_random.h"
#include "z_zone.h"
#include "w_wad.h"
#include "p_local.h"
#include "r_state.h"
#include "doomdata.h"

extern int prndindex;
extern void P_MobjThinker(mobj_t*);
void P_InitSwitchList(void);
void P_InitPicAnims(void);

/* What g_game.c, d_main.c and others define. */
gamestate_t gamestate; gameaction_t gameaction; skill_t gameskill;
boolean respawnmonsters, paused, usergame, viewactive, deathmatch, netgame, playeringame[MAXPLAYERS];
boolean demorecording, demoplayback, netdemo, precache, respawnparm, fastparm, nomonsters, devparm, menuactive, automapactive;
int gameepisode, gamemap, consoleplayer, displayplayer, gametic, levelstarttic, totalkills, totalitems, totalsecret, bodyqueslot;
player_t players[MAXPLAYERS];
wbstartstruct_t wminfo;

#ifdef BENCH
#include "r_local.h"
#include "v_video.h"
#include "info.h"

/* What d_main.c, m_menu.c, i_video.c and d_net.c define for the renderer. */
int screenblocks = 10, detailLevel = 0;
extern int skytexture;
void NetUpdate(void) {}
byte* I_AllocLow(int length) { return calloc(length, 1); }

/* The clock of Windows, declared here: windows.h has its own `boolean`. */
__declspec(dllimport) int __stdcall QueryPerformanceCounter(long long*);
__declspec(dllimport) int __stdcall QueryPerformanceFrequency(long long*);
static double now_ms(void)
{
    long long at, rate;
    QueryPerformanceCounter(&at);
    QueryPerformanceFrequency(&rate);
    return at * 1000.0 / rate;
}
#else
/* What the renderer defines and the play code reads. */
int validcount = 1, skyflatnum, numflats, firstflat, numtextures;
fixed_t* textureheight; int* texturetranslation; int* flattranslation;
static char (*texnames)[9];
void R_PrecacheLevel(void) {}
void R_InitSprites(char** names) { (void)names; }
fixed_t* finecosine = &finesine[FINEANGLES / 4];
#endif

int myargc; char** myargv;
int M_CheckParm(char* c) { (void)c; return 0; }
void I_Error(char* error, ...) { va_list a; va_start(a, error); vfprintf(stderr, error, a); fputc('\n', stderr); exit(1); }
byte* I_ZoneBase(int* size) { *size = 128 * 1024 * 1024; return malloc(*size); }
int I_GetTime(void) { return 0; }
void I_Tactile(int a, int b, int c) { (void)a; (void)b; (void)c; }
void S_StartSound(void* origin, int id) { (void)origin; (void)id; }
void S_StopSound(void* origin) { (void)origin; }
void S_Start(void) {}
void ST_Start(void) {}
void HU_Start(void) {}
void AM_Stop(void) {}
void G_DeathMatchSpawnPlayer(int n) { (void)n; }
static int exited;
void G_ExitLevel(void) { exited = 1; }
void G_SecretExitLevel(void) { exited = 2; }

#ifndef BENCH
int R_PointOnSide(fixed_t x, fixed_t y, node_t* node)
{
    fixed_t dx, dy, left, right;
    if (!node->dx) return x <= node->x ? node->dy > 0 : node->dy < 0;
    if (!node->dy) return y <= node->y ? node->dx < 0 : node->dx > 0;
    dx = x - node->x; dy = y - node->y;
    if ((node->dy ^ node->dx ^ dx ^ dy) & 0x80000000) return ((node->dy ^ dx) & 0x80000000) ? 1 : 0;
    left = FixedMul(node->dy >> FRACBITS, dx);
    right = FixedMul(dy, node->dx >> FRACBITS);
    return right < left ? 0 : 1;
}

subsector_t* R_PointInSubsector(fixed_t x, fixed_t y)
{
    int n;
    if (!numnodes) return subsectors;
    n = numnodes - 1;
    while (!(n & NF_SUBSECTOR)) n = nodes[n].children[R_PointOnSide(x, y, &nodes[n])];
    return &subsectors[n & ~NF_SUBSECTOR];
}

static int slope(unsigned num, unsigned den)
{
    unsigned ans;
    if (den < 512) return SLOPERANGE;
    ans = (num << 3) / (den >> 8);
    return ans <= SLOPERANGE ? ans : SLOPERANGE;
}

angle_t R_PointToAngle2(fixed_t x1, fixed_t y1, fixed_t x, fixed_t y)
{
    x -= x1; y -= y1;
    if (!x && !y) return 0;
    if (x >= 0) {
        if (y >= 0) {
            if (x > y) return tantoangle[slope(y, x)];
            return ANG90 - 1 - tantoangle[slope(x, y)];
        }
        y = -y;
        if (x > y) return -tantoangle[slope(y, x)];
        return ANG270 + tantoangle[slope(x, y)];
    }
    x = -x;
    if (y >= 0) {
        if (x > y) return ANG180 - 1 - tantoangle[slope(y, x)];
        return ANG90 + tantoangle[slope(x, y)];
    }
    y = -y;
    if (x > y) return ANG180 + tantoangle[slope(y, x)];
    return ANG270 - 1 - tantoangle[slope(x, y)];
}

static int le32(const byte* p) { return p[0] | p[1] << 8 | p[2] << 16 | (unsigned)p[3] << 24; }

static void textures(void)
{
    const char* lumps[2] = {"TEXTURE1", "TEXTURE2"};
    int k, i, n = 0;
    texnames = malloc(sizeof(*texnames) * 8192);
    textureheight = malloc(sizeof(fixed_t) * 8192);
    texturetranslation = malloc(sizeof(int) * 8192);
    for (k = 0; k < 2; k++) {
        int lump = W_CheckNumForName((char*)lumps[k]);
        const byte* data;
        if (lump < 0) continue;
        data = W_CacheLumpNum(lump, PU_STATIC);
        for (i = 0; i < le32(data); i++) {
            const byte* t = data + le32(data + 4 + 4 * i);
            memcpy(texnames[n], t, 8); texnames[n][8] = 0;
            textureheight[n] = (t[14] | t[15] << 8) << FRACBITS;
            texturetranslation[n] = n;
            n++;
        }
    }
    numtextures = n;
    firstflat = W_GetNumForName("F_START") + 1;
    numflats = W_GetNumForName("F_END") - firstflat;
    flattranslation = malloc(sizeof(int) * (numflats + 1));
    for (i = 0; i < numflats; i++) flattranslation[i] = i;
}

int R_CheckTextureNumForName(char* name)
{
    int i;
    if (name[0] == '-') return 0;
    for (i = 0; i < numtextures; i++) if (!strnicmp(texnames[i], name, 8)) return i;
    return -1;
}

int R_TextureNumForName(char* name)
{
    int i = R_CheckTextureNumForName(name);
    if (i == -1) I_Error("no texture %.8s", name);
    return i;
}

int R_FlatNumForName(char* name)
{
    int i = W_CheckNumForName(name);
    if (i == -1) I_Error("no flat %.8s", name);
    return i - firstflat;
}

#endif

static void reborn(int player)
{
    player_t* p = &players[player];
    int i, kills = p->killcount, items = p->itemcount, secrets = p->secretcount;
    memset(p, 0, sizeof(*p));
    p->killcount = kills; p->itemcount = items; p->secretcount = secrets;
    p->usedown = p->attackdown = true;
    p->playerstate = PST_LIVE;
    p->health = MAXHEALTH;
    p->readyweapon = p->pendingweapon = wp_pistol;
    p->weaponowned[wp_fist] = true;
    p->weaponowned[wp_pistol] = true;
    p->ammo[am_clip] = 50;
    for (i = 0; i < NUMAMMO; i++) p->maxammo[i] = maxammo[i];
}
void G_PlayerReborn(int player) { reborn(player); }

static void load_level(void)
{
    skyflatnum = R_FlatNumForName("F_SKY1");
#ifdef BENCH
    {
        char sky[9] = "SKY1";
        if (gamemode == commercial) sky[3] = gamemap < 12 ? '1' : gamemap < 21 ? '2' : '3';
        else sky[3] = '0' + gameepisode;
        skytexture = R_TextureNumForName(sky);
    }
#endif
    if (players[0].playerstate == PST_DEAD) players[0].playerstate = PST_REBORN;
    P_SetupLevel(gameepisode, gamemap, 0, gameskill);
    gameaction = ga_nothing;
}

static int god;

/* The player cannot die, has everything and is moved about the map. */
static void pamper(int tic)
{
    player_t* p = &players[0];
    int i, lump, count;
    const byte* things;
    p->mo->health = 1000000;
    p->health = 1000000;
    for (i = 0; i < NUMWEAPONS; i++) p->weaponowned[i] = true;
    for (i = 0; i < NUMCARDS; i++) p->cards[i] = true;
    for (i = 0; i < NUMAMMO; i++) p->ammo[i] = p->maxammo[i];
    if (tic % 210) return;
    {
        char name[9];
        if (gamemode == commercial) sprintf(name, "MAP%02d", gamemap);
        else sprintf(name, "E%dM%d", gameepisode, gamemap);
        lump = W_GetNumForName(name) + ML_THINGS;
    }
    count = W_LumpLength(lump) / 10;
    if (!count) return;
    things = W_CacheLumpNum(lump, PU_STATIC);
    things += 10 * ((tic / 210 * 7) % count);
    P_TeleportMove(p->mo, (short)(things[0] | things[1] << 8) << FRACBITS, (short)(things[2] | things[3] << 8) << FRACBITS);
}

static int has(int argc, char** argv, const char* word)
{
    int i;
    for (i = 3; i < argc; i++) if (!strcmp(argv[i], word)) return 1;
    return 0;
}

int main(int argc, char** argv)
{
#ifdef BENCH
    double begun = now_ms(), sim_ms = 0, draw_ms = 0, before;
    int hashed, drawn = 0;
#endif
    char* files[2];
    const byte* demo;
    const byte* p;
    int lump, size, tic = 0;
    if (argc < 3) return 2;
    files[0] = argv[1]; files[1] = NULL;
    Z_Init();
    W_InitMultipleFiles(files);
    gamemode = W_CheckNumForName("MAP01") >= 0 ? commercial : retail;
#ifdef BENCH
    V_Init();
    R_Init();
    R_ExecuteSetViewSize();
    P_InitSwitchList();
    P_InitPicAnims();
    R_InitSprites(sprnames);
#else
    textures();
    P_InitSwitchList();
    P_InitPicAnims();
#endif
    if (strlen(argv[2]) > 4 && !strcmp(argv[2] + strlen(argv[2]) - 4, ".lmp")) {
        FILE* f = fopen(argv[2], "rb");
        byte* buffer = malloc(1 << 22);
        if (!f) I_Error("no file %s", argv[2]);
        size = fread(buffer, 1, 1 << 22, f);
        fclose(f);
        demo = buffer;
    } else {
        lump = W_GetNumForName(argv[2]);
        size = W_LumpLength(lump);
        demo = W_CacheLumpNum(lump, PU_STATIC);
    }
    if (demo[0] != 109) I_Error("demo version %d", demo[0]);
    gameskill = demo[1]; gameepisode = demo[2]; gamemap = demo[3];
    consoleplayer = demo[8]; playeringame[0] = true;
#ifdef BENCH
    god = has(argc, argv, "god");
    hashed = has(argc, argv, "frames");
#else
    god = argc > 4;
#endif
    M_ClearRandom();
    respawnmonsters = gameskill == sk_nightmare;
    if (gameskill == sk_nightmare) {
        /* what G_InitNew changes for this skill */
        int i;
        for (i = S_SARG_RUN1; i <= S_SARG_PAIN2; i++) states[i].tics >>= 1;
        mobjinfo[MT_BRUISERSHOT].speed = 20*FRACUNIT;
        mobjinfo[MT_HEADSHOT].speed = 20*FRACUNIT;
        mobjinfo[MT_TROOPSHOT].speed = 20*FRACUNIT;
    }
    players[0].playerstate = PST_REBORN;
    demoplayback = true;
    precache = false;
    load_level();
#ifdef BENCH
    fprintf(stderr, "loaded in %.3f ms\n", now_ms() - begun);
#endif
    for (p = demo + 13; p + 3 < demo + size && *p != 0x80; p += 4) {
        ticcmd_t cmd;
        unsigned sum = 0, count = 0;
        thinker_t* th;
        mobj_t* mo;
        tic++;
        if (players[0].playerstate == PST_REBORN) load_level();
        if (exited && !god) break;
        exited = 0;
        memset(&cmd, 0, sizeof(cmd));
        cmd.forwardmove = (signed char)p[0];
        cmd.sidemove = (signed char)p[1];
        cmd.angleturn = p[2] << 8;
        cmd.buttons = p[3] & 128 ? 0 : p[3];
        players[0].cmd = cmd;
        if (god && players[0].playerstate == PST_LIVE) pamper(tic);
#ifdef BENCH
        before = now_ms();
        P_Ticker();
        sim_ms += now_ms() - before;
        gametic++;
        before = now_ms();
        R_RenderPlayerView(&players[0]);
        draw_ms += now_ms() - before;
        drawn++;
        if (hashed) {
            unsigned h = 2166136261u;
            int i;
            for (i = 0; i < SCREENWIDTH * viewheight; i++) h = (h ^ screens[0][i]) * 16777619u;
            printf("F %d %u\n", tic, h);
            if (tic == atoi(getenv("SAVE_TIC") ? getenv("SAVE_TIC") : "-1")) {
                FILE* out = fopen("frame.raw", "wb");
                fwrite(screens[0], 1, SCREENWIDTH * SCREENHEIGHT, out);
                fclose(out);
            }
        }
        continue;
#endif
        P_Ticker();
        gametic++;
        for (th = thinkercap.next; th != &thinkercap; th = th->next) {
            if (th->function.acp1 != (actionf_p1)P_MobjThinker) continue;
            mo = (mobj_t*)th;
            sum += (unsigned)mo->x + 3u * (unsigned)mo->y + 7u * (unsigned)mo->z + 11u * (unsigned)mo->health + 13u * (unsigned)(mo->state - states);
            count++;
        }
        if (argc > 3 && tic >= atoi(argv[3]) - 1 && tic <= atoi(argv[3])) {
            int n = 0;
            for (th = thinkercap.next; th != &thinkercap; th = th->next) {
                if (th->function.acp1 != (actionf_p1)P_MobjThinker) continue;
                mo = (mobj_t*)th;
                printf("M %d %d %d %d %d %d %u %d %d %d %d %d %d %d %d %d %d %d\n", tic, n++, mo->type, mo->x, mo->y, mo->z, mo->angle, mo->momx, mo->momy, mo->momz, mo->health, (int)(mo->state - states), mo->tics, mo->flags, mo->movedir, mo->movecount, mo->reactiontime, mo->threshold);
            }
        }
        mo = players[0].mo;
        printf("T %d %d %d %d %u %d %d %d %d %d %u %u\n", tic, mo->x, mo->y, mo->z, mo->angle, mo->momx, mo->momy, players[0].health, players[0].armorpoints, prndindex, count, sum);
    }
#ifdef BENCH
    printf("time: tics %d sim %.3f ms draw %.3f ms\n", drawn, sim_ms, draw_ms);
#endif
    fprintf(stderr, "played %d tics, health %d, kills %d\n", tic, players[0].health, players[0].killcount);
    return 0;
}
