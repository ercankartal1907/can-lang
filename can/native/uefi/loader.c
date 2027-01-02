/* CAN OS UEFI loader (2.5.0, decision 0084). A 64-bit EFI application (BOOTX64.EFI) with the 32-bit kernel inside.
   It picks a GOP graphics mode (>= 800x600, 32 bit), takes the memory the kernel needs, leaves boot services, copies
   kernel and font to the places the BIOS second stage uses (kernel 0x100000, info block 0x500, font 0x30000) and
   jumps to a trampoline at 0x7000 that switches to 32-bit protected mode and enters the kernel. */
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef unsigned long long u64;
typedef u64 UINTN; typedef u64 EFI_STATUS; typedef void *EFI_HANDLE; typedef u16 CHAR16;
#define EFIAPI __attribute__((ms_abi))
typedef struct { u32 a; u16 b, c; u8 d[8]; } GUID;
typedef struct { void *reset; EFI_STATUS (EFIAPI *out)(void *, const CHAR16 *); } TXTOUT;
typedef struct { u64 sig; u32 rev, size, crc, res; void *vendor; u32 frev, pad; void *cin_h, *cin, *cout_h; TXTOUT *cout; void *err_h, *err, *rt; void **bs; UINTN n; void *cfg; } SYSTAB;
typedef struct { u32 ver, hres, vres, fmt; u32 masks[4]; u32 ppsl; } GOPINFO;
typedef struct { u32 max, mode; GOPINFO *info; UINTN isz; u64 fb; UINTN fbsize; } GOPMODE;
typedef struct { EFI_STATUS (EFIAPI *query)(void *, u32, UINTN *, GOPINFO **); EFI_STATUS (EFIAPI *set)(void *, u32); void *blt; GOPMODE *mode; } GOP;

extern const u8 kernel_blob[], kernel_blob_end[], font_blob[], tramp_blob[], tramp_blob_end[];
__asm__(".section .rdata,\"dr\"\n.balign 512\n.globl kernel_blob\nkernel_blob:\n.incbin \"" KERNEL_FILE "\"\n.globl kernel_blob_end\nkernel_blob_end:\n"
        ".balign 16\n.globl font_blob\nfont_blob:\n.incbin \"" FONT_FILE "\"\n"
        ".balign 16\n.globl tramp_blob\ntramp_blob:\n.incbin \"" TRAMP_FILE "\"\n.globl tramp_blob_end\ntramp_blob_end:\n.text\n");

#define BS(i) (bs[3 + (i)])
static u8 memmap[196608];

static void copy(void *d, const void *s, UINTN n) { __asm__ volatile("rep movsb" : "+D"(d), "+S"(s), "+c"(n) :: "memory"); }
static void zero(void *d, UINTN n) { __asm__ volatile("rep stosb" : "+D"(d), "+c"(n) : "a"(0) : "memory"); }

static void say(SYSTAB *st, const CHAR16 *s) { if (st->cout) st->cout->out(st->cout, s); }

/* EFI_BOOT_SERVICES_{CODE,DATA} and EFI_CONVENTIONAL_MEMORY are
   usable only after ExitBootServices. Reject holes, runtime and ACPI pages.
   Descriptor order is unspecified. */
static int usable_after_exit(UINTN size, UINTN stride) {
    if (stride < 40 || size > sizeof memmap || size % stride) return 0;
    u64 next = 0x900000;
    while (next < 0x1A01000) {
        u64 old = next;
        for (UINTN i = 0; i < size; i += stride) {
            const u64 *d = (const u64 *)(memmap + i);
            u32 type = (u32)d[0];
            if (d[1] > next || d[3] > ((~0ULL - d[1]) >> 12)) continue;
            u64 end = d[1] + (d[3] << 12);
            if (end <= next) continue;
            if ((type != 3 && type != 4 && type != 7) || (d[4] >> 63)) return 0;
            next = end;
            break;
        }
        if (next == old) return 0;
    }
    return 1;
}

EFI_STATUS EFIAPI efi_main(EFI_HANDLE image, SYSTAB *st) {
    void **bs = st->bs;
    GUID gop_guid = {0x9042a9de, 0x23dc, 0x4a38, {0x96, 0xfb, 0x7a, 0xde, 0xd0, 0x80, 0x51, 0x6a}};
    EFI_STATUS (EFIAPI *wd)(UINTN, u64, UINTN, const CHAR16 *) = BS(29);
    EFI_STATUS (EFIAPI *stall)(UINTN) = BS(28);
    EFI_STATUS (EFIAPI *locate)(GUID *, void *, void **) = BS(37);
    EFI_STATUS (EFIAPI *alloc)(u32, u32, UINTN, u64 *) = BS(2);
    EFI_STATUS (EFIAPI *getmap)(UINTN *, void *, UINTN *, UINTN *, u32 *) = BS(4);
    EFI_STATUS (EFIAPI *leave)(EFI_HANDLE, UINTN) = BS(26);
    GOP *gop = 0;
    say(st, u"CAN OS: UEFI onyukleyici\r\n");
    wd(0, 0, 0, 0);
    if (locate(&gop_guid, 0, (void **)&gop) != 0 || !gop) { say(st, u"GOP ekran yok\r\n"); stall(5000000); return 1; }
    /* the smallest 32-bit mode with at least 800x600 (the desktop is 800x600 and is centred in bigger modes) */
    long best = -1; u64 best_area = ~0ULL;
    for (u32 i = 0; i < gop->mode->max; i++) {
        UINTN sz; GOPINFO *info;
        if (gop->query(gop, i, &sz, &info) != 0) continue;
        if (info->fmt > 1 || info->hres < 800 || info->vres < 600) continue;
        u64 area = (u64)info->hres * info->vres;
        if (area < best_area) { best_area = area; best = i; }
    }
    if (best >= 0 && (u32)best != gop->mode->mode) gop->set(gop, (u32)best);
    GOPINFO *gi = gop->mode->info;
    u64 fb = gop->mode->fb;
    if (gi->fmt > 1 || gi->hres < 800 || gi->vres < 600) { say(st, u"uygun ekran kipi yok\r\n"); stall(5000000); return 1; }
    if (fb >= 0x100000000ULL) { say(st, u"cerceve bellegi 4 GB ustunde\r\n"); stall(5000000); return 1; }
    UINTN ksize = (UINTN)(kernel_blob_end - kernel_blob);
    if ((u64)(UINTN)kernel_blob < 0x1A01000ULL && (u64)(UINTN)kernel_blob_end > 0x100000ULL) { say(st, u"onyukleyici cekirdegin yerine yuklenmis\r\n"); stall(5000000); return 1; }
    u64 addr = 0x100000;
    /* OVMF reserves 8..9 MiB for ACPI NVS. Never write there. If the full
       reservation fails, reserve kernel + heap + stack, and validate the
       upper range against the final memory map on each exit attempt. */
    int split = alloc(2, 2, (0x1A01000 - 0x100000) / 4096, &addr) != 0;
    if (split) {
        addr = 0x100000;
        if (alloc(2, 2, (0x800000 - 0x100000) / 4096, &addr) != 0) {
            say(st, u"CAN OS: alt bellek uygun degil.\r\n"); stall(5000000); return 1;
        }
    }
    /* the ACPI root pointer (RSDP) from the configuration table, for the kernel's shutdown code (ACPI 2.0 GUID first, then 1.0) */
    u64 rsdp = 0;
    {
        GUID a2 = {0x8868e871, 0xe4f1, 0x11d3, {0xbc, 0x22, 0x00, 0x80, 0xc7, 0x3c, 0x88, 0x81}};
        GUID a1 = {0xeb9d2d30, 0x2d88, 0x11d3, {0x9a, 0x16, 0x00, 0x90, 0x27, 0x3f, 0xc1, 0x4d}};
        u8 *ct = (u8 *)st->cfg;
        for (int pass = 0; pass < 2 && !rsdp; pass++) {
            GUID *g = pass == 0 ? &a2 : &a1;
            for (UINTN i = 0; ct && i < st->n; i++) {
                GUID *v = (GUID *)(ct + i * 24);
                int same = v->a == g->a && v->b == g->b && v->c == g->c;
                for (int k = 0; k < 8; k++) if (v->d[k] != g->d[k]) same = 0;
                if (same) { rsdp = *(u64 *)(ct + i * 24 + 16); break; }
            }
        }
        if (rsdp >= 0x100000000ULL) rsdp = 0;
    }
    UINTN key = 0, dsz = 0; u32 dver = 0; int ok = 0;
    for (int tries = 0; tries < 8 && !ok; tries++) {
        UINTN size = sizeof memmap;
        if (getmap(&size, memmap, &key, &dsz, &dver) != 0) continue;
        if (split && !usable_after_exit(size, dsz)) {
            if (tries == 0) say(st, u"CAN OS: 9-26 MiB bellek alani uygun degil.\r\n");
            return 1;
        }
        if (leave(image, key) == 0) ok = 1;
    }
    if (!ok) return 1;
    /* ---- no firmware services from here on ---- */
    zero((void *)0x600, 0x2000 - 0x600);
    /* The trampoline clears the upper buffers once paging is off. */
    copy((void *)0x100000, kernel_blob, ksize);
    zero((void *)(0x100000 + ksize), 0x1000);
    copy((void *)0x30000, font_blob, 4096);
    volatile u32 *info = (volatile u32 *)0x500;
    info[1] = (u32)fb; info[2] = gi->ppsl * 4; info[3] = gi->hres; info[4] = gi->vres; info[5] = 32;
    info[6] = 1 | (gi->fmt == 0 ? 2 : 0);          /* bit 0: font at 0x30000; bit 1: pixels are R,G,B,X (not B,G,R,X) */
    info[7] = (u32)rsdp;                            /* physical address of the ACPI RSDP, or 0 */
    info[0] = 0x464E4143;                           /* 'CANF' */
    copy((void *)0x7000, tramp_blob, (UINTN)(tramp_blob_end - tramp_blob));
    ((void (*)(void))0x7000)();
    return 0;
}
