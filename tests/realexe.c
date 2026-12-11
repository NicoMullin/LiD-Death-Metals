/* The plugin's search, run on the real BrgGame-Steam.exe (mapped as a file,
 * nothing runs). Every piece must be found exactly once. Only run by
 * `build.py --exe PATH`: the game is not part of this repository.
 *
 * The addresses it prints are for comparing with notes; for game build
 * 5.0.4.2 they are checked too. */
#define LID_DM_NO_DLLMAIN
#include "../dll/lid_deathmetals.c"

#include <stdio.h>

static int fails;

/* The game's own charge, copied out of the exe and run: a user with free and
 * paid Death Metals pays `price`. Only the Death Metal part runs (no Kill
 * Coins, no SPLithium), and never short of Death Metals - those paths call
 * other game code, which the copy cannot reach. */
#define CHARGE_START 0x6D       /* the pattern's place in the charge */
#define CHARGE_SIZE  0x103
struct fake_user { void **vt; unsigned char pad[0x11c - 8]; int paid, free_; };
static int g_dirty;
static void fake_dirty(void *self) { (void)self; g_dirty++; }
static void *g_vt[8];
typedef int (*charge_fn)(void *user, int medals, int money, int spirit, void *what);

static void run_charge(unsigned char *code, const char *what, int free_, int paid, int price,
                       int want_free, int want_paid)
{
    struct fake_user u;
    int used;
    memset(&u, 0, sizeof u);
    g_vt[7] = (void *)fake_dirty;
    u.vt = g_vt;
    u.free_ = free_;
    u.paid = paid;
    g_dirty = 0;
    used = ((charge_fn)code)(&u, price, 0, 0, NULL);
    printf("  %-8s %d free + %d paid, pays %d -> %d free + %d paid (saved: %s)  %s\n", what, free_,
           paid, price, u.free_, u.paid, g_dirty ? "yes" : "NO",
           u.free_ == want_free && u.paid == want_paid && g_dirty ? "ok" : "WRONG");
    if (u.free_ != want_free || u.paid != want_paid || !g_dirty)
        fails++;
    (void)used;
}

static void check_charge(unsigned char *found)
{
    static const unsigned char start[] = {0x48, 0x89, 0x5C, 0x24, 0x10, 0x48, 0x89, 0x74, 0x24, 0x18, 0x57};
    unsigned char *stock, *fixed;

    if (!found || memcmp(found - CHARGE_START, start, sizeof start) != 0) {
        puts("the charge: not where expected - not run");
        fails++;
        return;
    }
    stock = VirtualAlloc(NULL, 2 * 4096, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
    fixed = stock + 4096;
    memcpy(stock, found - CHARGE_START, CHARGE_SIZE);
    memcpy(fixed, found - CHARGE_START, CHARGE_SIZE);
    write_code(fixed + CHARGE_START + CHARGE_AT, CHARGE_FIX, sizeof CHARGE_FIX);

    puts("\nthe game's charge, run as shipped (free Death Metals are never taken):");
    run_charge(stock, "stock", 5, 0, 1, 5, 0);
    puts("and with the plugin's change:");
    run_charge(fixed, "fixed", 5, 0, 1, 4, 0);
    run_charge(fixed, "fixed", 3, 0, 3, 0, 0);
    run_charge(fixed, "fixed", 1, 4, 3, 0, 2);
    run_charge(fixed, "fixed", 0, 2, 2, 0, 0);
    run_charge(fixed, "fixed", 7, 7, 0, 7, 7);
}

static void show(const char *what, unsigned char *base, const void *at, unsigned long long want)
{
    unsigned long long rva = at ? (unsigned long long)((const unsigned char *)at - base) : 0;
    const char *verdict = !at ? "MISSING" : !want ? "ok" : rva == want ? "ok (as in 5.0.4.2)" : "moved";
    printf("%-26s %s%-10llX %s\n", what, at ? "game+0x" : "        ", rva, verdict);
    if (!at) fails++;
}

int main(int argc, char **argv)
{
    struct pieces pc;
    unsigned char *base;
    HMODULE m;

    if (argc < 2) { puts("usage: realexe PATH-TO-BrgGame-Steam.exe"); return 2; }
    InitializeCriticalSection(&g_log_lock);
    m = LoadLibraryExA(argv[1], NULL, LOAD_LIBRARY_AS_IMAGE_RESOURCE | LOAD_LIBRARY_AS_DATAFILE);
    if (!m) { printf("could not map %s (error %lu)\n", argv[1], GetLastError()); return 2; }
    base = (unsigned char *)((ULONG_PTR)m & ~(ULONG_PTR)3);

    find_pieces(base, &pc, 1);
    show("currency bar slot loop", base, pc.slot, 0x1499ccf);
    show("currency bar icon place", base, pc.icon, 0x1499b9b);
    show("Death Metal sign in text", base, pc.texticon, 0x1113d56);
    show("Death Metal charge", base, pc.charge, 0);
    show("request lookup error", base, pc.err, 0x10f7ff7);
    show("  L\"ERR-0-100\"", base, is_wstr(pc.err_text, L"ERR-0-100") ? pc.err_text : NULL, 0);
    show("request lookup", base, pc.lookup, 0x10f7f68);
    show("  FName", base, pc.fname_ctor, 0x150090);
    show("handler built", base, pc.built, 0x10f93d7);
    show("Kill Coin payment", base, pc.add_money, 0x1324e90);
    show("  soul", base, pc.soul, 0xf89efd0);
    show("  L\"present_coin\"", base, is_wstr(pc.present_coin, L"present_coin") ? pc.present_coin : NULL, 0);
    show("masters.db number reader", base, pc.get_const, 0x12c4890);
    show("user data", base, pc.user, 0x27d3210);
    show("  copy into a reply", base, pc.user_copy, 0x133e5f0);
    show("Changecash decoder", base, pc.decode, 0xe45530);
    show("  and its clean-up", base, pc.destroy, 0xe1c9e0);
    printf("\nexchange can be switched on: %s\n", pc.exchange_ok ? "yes" : "NO");
    if (!pc.exchange_ok) fails++;
    check_charge(pc.charge);
    printf(fails ? "\n%d FAILED\n" : "\nall found\n", fails);
    return fails != 0;
}
