"""Write the Death Metals mod's cost patches for BrgGame.upk (.PackagePatch).

The offline release moved things the online game (4.18) sold for Death Metals
onto Kill Coins: the database prices became Kill Coins, and the screens that
sell them were changed to read, check and show Kill Coins. The Death Metals mod
switches each one back on its own setting; for each, the SQL in mod.json sets
the Death Metal price and one of these patches puts the screen back:

- tfc/vip: Uncle Death's "Buy Express Pass" (VIP pass and 1-day pass).
  - GetVIPPassPrice, GetOneDayPassPrice: the Death Metal price (mMedal), as
    the online game read it, not the Kill Coin one (mPrice).
  - Tick_BuyVIPPass: checks your Death Metals, not your Kill Coins; when they
    are short, says "Death Metal Required" (BUY_VIP.TXT_USE_DM) instead of
    "You don't have enough Kill Coins".
  - RenderState_BuyVIPPass_BuyPrice: the price shows the Death Metal sign, not
    the Kill Coin one.
- tfc/coinlocker: Uncle Death's "Expand Coin Locker". The online game sold it
  for Kill Coins too; this is an extra choice.
  - GetExpandCoinLockerPrice: the Death Metal price (mMedal).
  - Tick_ExpandCoinLocker: checks your Death Metals; when they are short, says
    "Death Metal Required". The confirm text's sign is the mod's SQL.
- tfc/stew: the Death Metal stew at the Mushroom Stew shop. The menu still
  has all the online game's Death Metal stew code (the price check against
  your Death Metals, its own pull animation); the offline release only added a
  filter that leaves every Death Metal stew out of the list.
  - MakeGachaPropertyArray: the filter's jump goes to the next statement, so
    every stew in masters.db is listed again.
- tfc/revive: Kiwako's continue after a death in the Tower. The server
  charges the PRD_CONTINUE_<grade> product, which the SQL prices in Death
  Metals; the death screen (BrgUIMenu_GameOverNew) is made to read, check and
  show Death Metals:
  - GetGradeContinuePrice: hands back the Death Metal price in mPrice too, so
    Kiwako's plate, the flip board and the counter show it.
  - GetHaveMoney: your Death Metals, not your Kill Coins (the YES check and
    the counter's start).
  - Tick: after paying, the Death Metal count at the top of the screen is
    refreshed, not the Kill Coin one.
  - DrawMedalNum: the counter shows the Death Metal sign.
  - BrgUIActor_Prop_FlipBoard.ChangePageTexture, BrgPawn_NpcInsurer.
    InitializePlate: her flip board and YES plate show the online game's
    "1 Death Metal" pictures, which the offline release left in the game.

The game's server needs no change for any of them: it charges what masters.db
says, Kill Coins and Death Metals alike.

Reads the game's stock BrgGame.upk and never changes it. Needs a LiD DB Editor
checkout for its package reader:

    py -3 tools/build_cost_patches.py --manager PATH/TO/LiD-DB-Editor --upk PATH/TO/BrgGame.upk
"""
from __future__ import annotations

import argparse
from pathlib import Path

from upkpatch import Kit, cstr, o

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
TFC = REPO / "mods" / "Death Metals" / "tfc"
PATCH_PATH = Path("Game") / "BrgGame" / "CookedPCConsole" / "BrgGame.upk.PackagePatch"
INS = "BrgUIMenu_Insurance"
PRICE = "BrgGameBase.BrgNetworkDeclStruct.BrgDbProductPrice"
ICONS = "BrgGameBase.BrgUIResource_Icon_Info_v00.stx_ui_icon_info_v00__info_item_all"

parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
parser.add_argument("--manager", required=True, type=Path, help="a LiD DB Editor checkout")
parser.add_argument("--upk", required=True, type=Path, help="the game's stock BrgGame.upk")
parser.add_argument("--tfc", type=Path, default=TFC, help="where the tfc/<feature> folders go")
parser.add_argument("--listing", type=Path, help="also write the changed code, disassembled, here")
args = parser.parse_args()

kit = Kit(args.manager, args.upk)


def death_metal_price(fn_name: str, sizes, at: int):
    """return dbPrdPrice.mPrice -> return dbPrdPrice.mMedal"""
    fn = kit.fn(f"{INS}.{fn_name}", sizes)
    struct_ref = o(kit.ref_of(PRICE))
    fn.poke(at, "return (", b"\x35" + o(kit.ref_of(f"{PRICE}.mPrice")) + struct_ref,
            b"\x35" + o(kit.ref_of(f"{PRICE}.mMedal")) + struct_ref)
    return fn


def vip() -> list:
    price = death_metal_price("GetVIPPassPrice", (4, 115, 79), 0x4B)
    oneday = death_metal_price("GetOneDayPassPrice", (4, 118, 82), 0x4E)

    tick = kit.fn(f"{INS}.Tick_BuyVIPPass", (57, 1088, 880))
    tick.poke(0x216, "jumpifnot 0x2b6 (N132(N130(N154(",
              kit.virtual_call("GetKillCoinNumber"), kit.virtual_call("GetDeathMetalNumber"), count=2)
    short = tick.stmt_bytes(0x278, f"StartTransition(I:{INS}.mCurrentMenuState, "
                                   "GetNextMenuState(4, 'MSHR_KAIKAN.TXT_NO_KC'")
    tick.stmt(0x2B3, "jump 0x33d")
    tick.divert(0x278, "StartTransition(", kit.asm()
                .code(short.replace(cstr("MSHR_KAIKAN.TXT_NO_KC"), cstr("BUY_VIP.TXT_USE_DM")))
                .jump(0x2B3))

    shown = kit.fn(f"{INS}.RenderState_BuyVIPPass_BuyPrice", (16, 1223, 803))
    icons = o(kit.ref_of(ICONS))
    shown.poke(0x27B, "DrawRotImage_Guide(",
               b"\x35" + o(kit.ref_of(f"{ICONS}.l_menu_money_flip")) + icons,
               b"\x35" + o(kit.ref_of(f"{ICONS}.l_menu_deathmetal_flip")) + icons, count=2)
    return [price, oneday, tick, shown]


def coinlocker() -> list:
    price = death_metal_price("GetExpandCoinLockerPrice", (4, 124, 88), 0x54)

    tick = kit.fn(f"{INS}.Tick_ExpandCoinLocker", (45, 797, 621))
    tick.poke(0xEC, "jumpifnot 0x14f (N151(GetExpandCoinLockerPrice(), GetKillCoinNumber()))",
              kit.virtual_call("GetKillCoinNumber"), kit.virtual_call("GetDeathMetalNumber"))
    short = tick.stmt_bytes(0x111, f"StartTransition(I:{INS}.mCurrentMenuState, "
                                   "GetNextMenuState(3, 'MSHR_KAIKAN.TXT_NO_KC'")
    tick.stmt(0x14C, "jump 0x231")
    tick.divert(0x111, "StartTransition(", kit.asm()
                .code(short.replace(cstr("MSHR_KAIKAN.TXT_NO_KC"), cstr("BUY_VIP.TXT_USE_DM")))
                .jump(0x14C))
    return [price, tick]


def stew() -> list:
    listed = kit.fn("BrgUIMenu_SkillExchange.MakeGachaPropertyArray", (9, 132, 84))
    listed.stmt(0x57, "L:BrgUIMenu_SkillExchange.MakeGachaPropertyArray.gachaPropertyArray.additem(")
    listed.poke(0x34, "jumpifnot 0x6d (N242(bool((L:BrgUIMenu_SkillExchange.MakeGachaPropertyArray"
                ".gachaProperty).BrgUIMenu_SkillExchange.SkillExchange_GachaProperty.mIsDeathMetalGacha",
                b"\x07\x6d\x00", b"\x07\x57\x00")

    return [listed]


GO = "BrgUIMenu_GameOverNew"


def revive() -> list:
    struct_ref = o(kit.ref_of(PRICE))
    price_ref = o(kit.ref_of(f"{PRICE}.mPrice"))
    medal_ref = o(kit.ref_of(f"{PRICE}.mMedal"))

    # OutProductPrice.mPrice = OutProductPrice.mMedal, after the lookup
    price = kit.fn(f"{GO}.GetGradeContinuePrice", (8, 291, 191))
    out = b"\x48" + o(kit.ref_of(f"{GO}.GetGradeContinuePrice.OutProductPrice"))
    lookup = price.stmt_bytes(0xD0, "I:BrgUIBase.mUIManager")
    copy = (b"\x0f" + b"\x35" + price_ref + struct_ref + b"\x00\x01" + out
            + b"\x35" + medal_ref + struct_ref + b"\x00\x00" + out)
    price.divert(0xD0, "I:BrgUIBase.mUIManager", kit.asm().code(lookup).code(copy).code(b"\x04\x0b"))

    # return mUIManager.mUserData.GetMedal(), the expression the Tick's own
    # Death Metal check uses (state 14: jumpifnot (N150(<GetMedal>, <mMedal>)))
    tick = kit.fn(f"{GO}.Tick", (831, 23084, 17016))
    check = tick.stmt_bytes(0x1D9C, "jumpifnot 0x1e05 (N150(I:BrgUIBase.mUIManager")
    get_medal = check[4:check.index(b"\x35" + medal_ref)]
    have = kit.fn(f"{GO}.GetHaveMoney", (3, 119, 83))
    have.divert(0x0, "return N146(", kit.asm().code(b"\x04" + get_medal))

    # after paying: refresh the HUD's Death Metal slot (0), not the Kill Coin one (1)
    tick.poke(0x23EA, "I:BrgUIBase.mUIManager", b"\x24\x01\x1c", b"\x24\x00\x1c")

    # the counter's sign: l_menu_money -> l_menu_deathmetal
    drawn = kit.fn(f"{GO}.DrawMedalNum", (43, 2924, 1860))
    swaps = [(f"{ICONS}.l_menu_money", f"{ICONS}.l_menu_deathmetal", 2),
             (f"{ICONS}__menu_money", f"{ICONS}__menu_deathmetal", 2),
             (f"{ICONS}__menu_money.l_icon_menu_money", f"{ICONS}__menu_deathmetal.l_icon_menu_deathmetal", 1),
             (f"{ICONS}__menu_money.l__guide", f"{ICONS}__menu_deathmetal.l__guide", 1)]
    for old, new, n in swaps:
        drawn.poke(0xA8, "Draw_Image_UseGuide(", o(kit.ref_of(old)), o(kit.ref_of(new)), count=n)

    # Kiwako's flip board picks its price page by the Kill Coin price (5,000 to
    # 50,000 -> pages 4 to 9, the offline release's TX_UI_Insurance_v03_Off00-05);
    # any other price falls to page 4. Page 3, TX_UI_Insurance_v03, is the
    # online game's own: "Death Insurance ... (skull) 1". A Death Metal price
    # is never one of the Kill Coin cases, so the fallback becomes page 3.
    board = kit.fn("BrgUIActor_Prop_FlipBoard.ChangePageTexture", (48, 2771, 1859))
    board.poke(0x91, "L:BrgUIActor_Prop_FlipBoard.ChangePageTexture.lLastFlipIndex = 4",
               b"\x2c\x04", b"\x2c\x03")

    # Her YES plate likewise: MI_Prop_Plate02-07 are the six Kill Coin prices,
    # MI_Prop_Plate (unnumbered, otherwise unused) the online one.
    plate = kit.fn("BrgPawn_NpcInsurer.InitializePlate", (26, 465, 345))
    plate.poke(0x162, "I:BrgPawn_NpcInsurer.mPlateYesMesh",
               o(kit.ref_of("Prop_Plate.Materials.MI_Prop_Plate02")),
               o(kit.ref_of("Prop_Plate.Materials.MI_Prop_Plate")))
    return [price, have, tick, drawn, board, plate]


FEATURES = {"vip": vip, "coinlocker": coinlocker, "stew": stew, "revive": revive}
listing = []
for name, make in FEATURES.items():
    print(f"--- {name}")
    functions = make()
    kit.write_patch(functions, args.tfc / name / PATCH_PATH)
    listing.append(f"=== {name}\n" + kit.listing(functions))
if args.listing:
    args.listing.write_text("\n".join(listing), encoding="utf-8")
