import os
import json
import subprocess
import sys

try:
    import aiogram
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "aiogram"])

import asyncio
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder

API_TOKEN = os.environ.get("BOT_TOKEN", "8625476850:AAGq3kCAtadkkAV1Pf-r9XL0XF030EOxucg")

DATA_FILE = "data.json"

def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                return d.get("profiles", []), d.get("clubs", [])
        except Exception:
            pass
    return [], []

def save_data():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump({"profiles": profiles, "clubs": clubs}, f, ensure_ascii=False, indent=2)

bot = Bot(token=API_TOKEN)
dp = Dispatcher()
profiles, clubs = load_data()   # загружаем при старте

# ─── Справочники ──────────────────────────────────────────────────────────────
CUPS_OPTIONS = [
    ("5-20к 🏆",  "5-20"),
    ("20-40к 🏆", "20-40"),
    ("40-60к 🏆", "40-60"),
    ("80-100к 🏆","80-100"),
    ("100к+ 🏆",  "100+"),
]

LEAGUE_MAIN = [
    ("Бронза 🟤",    "bronze"),
    ("Серебро ⚪️",   "silver"),
    ("Золото 🟡",    "gold"),
    ("Алмаз 🔵",    "diamond"),
    ("Мифик 🟣",    "mythic"),
    ("Легенда 🔴",  "legend"),
    ("Мастер 🟠",   "master"),
    ("ПРО Игрок ⚡️","pro"),
]

TIERED_LEAGUES = {"bronze", "silver", "gold", "diamond", "mythic", "legend", "master"}
LEAGUE_LABELS  = {k: l for l, k in LEAGUE_MAIN}


# ─── FSM-состояния ───────────────────────────────────────────────────────────
class TeamForm(StatesGroup):
    selecting_cups        = State()
    selecting_league_main = State()
    selecting_league_tier = State()

class ClubForm(StatesGroup):
    entering_name         = State()
    selecting_cups        = State()
    selecting_league_main = State()
    selecting_league_tier = State()


# ─── ГЛАВНОЕ МЕНЮ ────────────────────────────────────────────────────────────
def main_keyboard():
    b = InlineKeyboardBuilder()
    b.row(types.InlineKeyboardButton(text="⚔️ Найти Тиму",    callback_data="main_search"))
    b.row(types.InlineKeyboardButton(text="🏰 Найти Клуб",    callback_data="club_main"))
    b.row(types.InlineKeyboardButton(text="📝 Создать анкету", callback_data="main_create"))
    b.row(types.InlineKeyboardButton(text="👤 Моя анкета",     callback_data="main_my"))
    return b.as_markup()

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Приветствую вас в боте блогера VVladlen! 👋\n"
        "Здесь вы можете искать тиму и клуб в БС!\n\n"
        "Выбери действие: 👇",
        reply_markup=main_keyboard()
    )

@dp.callback_query(lambda c: c.data == "back_to_start")
async def back_to_start(callback_query: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback_query.message.edit_text(
        "Приветствую вас в боте блогера VVladlen! 👋\nВыбери действие: 👇",
        reply_markup=main_keyboard()
    )


# ══════════════════════════════════════════════════════════════════════════════
#  РАЗДЕЛ «ТИМА»
# ══════════════════════════════════════════════════════════════════════════════

# ─── Поиск тимы ──────────────────────────────────────────────────────────────
@dp.callback_query(lambda c: c.data == "main_search")
async def search_menu(callback_query: types.CallbackQuery):
    b = InlineKeyboardBuilder()
    b.row(types.InlineKeyboardButton(text="🏆 Искать по кубкам", callback_data="search_by_cups"))
    b.row(types.InlineKeyboardButton(text="🏅 Искать по лиге",   callback_data="search_by_league"))
    b.row(types.InlineKeyboardButton(text="🔙 Назад",            callback_data="back_to_start"))
    await callback_query.message.edit_text("Как ты хочешь искать тиммейта? 👇", reply_markup=b.as_markup())

@dp.callback_query(lambda c: c.data == "search_by_cups")
async def cups_search_menu(callback_query: types.CallbackQuery):
    b = InlineKeyboardBuilder()
    for label, key in CUPS_OPTIONS:
        b.row(types.InlineKeyboardButton(text=label, callback_data=f"searchc_{key}"))
    b.row(types.InlineKeyboardButton(text="🔙 Назад", callback_data="main_search"))
    await callback_query.message.edit_text("Выбери диапазон кубков: 👇", reply_markup=b.as_markup())

@dp.callback_query(lambda c: c.data == "search_by_league")
async def league_search_menu(callback_query: types.CallbackQuery):
    b = InlineKeyboardBuilder()
    for label, key in LEAGUE_MAIN:
        b.row(types.InlineKeyboardButton(text=label, callback_data=f"slmain_{key}"))
    b.row(types.InlineKeyboardButton(text="🔙 Назад", callback_data="main_search"))
    await callback_query.message.edit_text("Выбери лигу для поиска: 👇", reply_markup=b.as_markup())

@dp.callback_query(lambda c: c.data.startswith("slmain_"))
async def search_league_main(callback_query: types.CallbackQuery):
    main_key = callback_query.data.replace("slmain_", "")
    main_label = LEAGUE_LABELS[main_key]
    if main_key not in TIERED_LEAGUES:
        found = [p for p in profiles if p.get("league_main") == main_key]
        await display_team_results(callback_query, found)
        return
    b = InlineKeyboardBuilder()
    name = main_label.split()[0]
    for tier in ["1", "2", "3"]:
        b.row(types.InlineKeyboardButton(text=f"{name} {tier}", callback_data=f"sltier_{main_key}_{tier}"))
    b.row(types.InlineKeyboardButton(text="🔙 Назад", callback_data="search_by_league"))
    await callback_query.message.edit_text(f"Выбери подранг {name}: 👇", reply_markup=b.as_markup())

@dp.callback_query(lambda c: c.data.startswith("sltier_"))
async def search_league_tier(callback_query: types.CallbackQuery):
    _, main_key, tier = callback_query.data.split("_", 2)
    found = [p for p in profiles if p.get("league_main") == main_key and p.get("league_tier") == tier]
    await display_team_results(callback_query, found)

@dp.callback_query(lambda c: c.data.startswith("searchc_"))
async def results_by_cups(callback_query: types.CallbackQuery):
    key = callback_query.data.replace("searchc_", "")
    found = [p for p in profiles if p.get("cups_key") == key]
    await display_team_results(callback_query, found)

async def display_team_results(callback_query: types.CallbackQuery, found: list):
    b = InlineKeyboardBuilder()
    b.row(types.InlineKeyboardButton(text="🔙 Назад в поиск", callback_data="main_search"))
    if not found:
        await callback_query.message.edit_text("😔 Игроков не найдено.", reply_markup=b.as_markup())
        return
    text = f"👥 Найдено игроков: {len(found)}\n\n"
    for p in found:
        text += f"{'─'*22}\n👤 @{p['username']}\n🏆 {p['cups_label']}\n🏅 {p['league_label']}\n"
    await callback_query.message.edit_text(text, reply_markup=b.as_markup())


# ─── Создание анкеты тимы ────────────────────────────────────────────────────
@dp.callback_query(lambda c: c.data == "main_create")
async def team_create_step1(callback_query: types.CallbackQuery, state: FSMContext):
    await state.clear()
    b = InlineKeyboardBuilder()
    for label, key in CUPS_OPTIONS:
        b.row(types.InlineKeyboardButton(text=label, callback_data=f"cups_{key}"))
    b.row(types.InlineKeyboardButton(text="🔙 Отмена", callback_data="back_to_start"))
    await callback_query.message.edit_text(
        "📝 Создание анкеты\n\nШаг 1 из 2 — Выбери свои кубки: 👇",
        reply_markup=b.as_markup()
    )
    await state.set_state(TeamForm.selecting_cups)

@dp.callback_query(TeamForm.selecting_cups, lambda c: c.data.startswith("cups_"))
async def team_create_step2(callback_query: types.CallbackQuery, state: FSMContext):
    key = callback_query.data.replace("cups_", "")
    label = next(l for l, k in CUPS_OPTIONS if k == key)
    await state.update_data(cups_key=key, cups_label=label)
    b = InlineKeyboardBuilder()
    for lbl, lkey in LEAGUE_MAIN:
        b.row(types.InlineKeyboardButton(text=lbl, callback_data=f"lmain_{lkey}"))
    b.row(types.InlineKeyboardButton(text="🔙 Отмена", callback_data="back_to_start"))
    await callback_query.message.edit_text(
        "📝 Создание анкеты\n\nШаг 2 из 2 — Выбери свою лигу: 👇",
        reply_markup=b.as_markup()
    )
    await state.set_state(TeamForm.selecting_league_main)

@dp.callback_query(TeamForm.selecting_league_main, lambda c: c.data.startswith("lmain_"))
async def team_create_step3(callback_query: types.CallbackQuery, state: FSMContext):
    main_key = callback_query.data.replace("lmain_", "")
    main_label = LEAGUE_LABELS[main_key]
    if main_key not in TIERED_LEAGUES:
        await state.update_data(league_main=main_key, league_label=main_label, league_tier="")
        await team_finish(callback_query, state)
        return
    b = InlineKeyboardBuilder()
    name = main_label.split()[0]
    for tier in ["1", "2", "3"]:
        b.row(types.InlineKeyboardButton(text=f"{name} {tier}", callback_data=f"ltier_{main_key}_{tier}"))
    b.row(types.InlineKeyboardButton(text="🔙 Отмена", callback_data="back_to_start"))
    await callback_query.message.edit_text(f"Выбери свой подранг в лиге {name}: 👇", reply_markup=b.as_markup())
    await state.set_state(TeamForm.selecting_league_tier)

@dp.callback_query(TeamForm.selecting_league_tier, lambda c: c.data.startswith("ltier_"))
async def team_create_finish(callback_query: types.CallbackQuery, state: FSMContext):
    _, main_key, tier = callback_query.data.split("_", 2)
    name  = LEAGUE_LABELS[main_key].split()[0]
    emoji = LEAGUE_LABELS[main_key].split()[-1]
    await state.update_data(league_main=main_key, league_label=f"{name} {tier} {emoji}", league_tier=tier)
    await team_finish(callback_query, state)

async def team_finish(callback_query: types.CallbackQuery, state: FSMContext):
    global profiles
    data = await state.get_data()
    await state.clear()
    profiles = [p for p in profiles if p["user_id"] != callback_query.from_user.id]
    profiles.append({
        "user_id":      callback_query.from_user.id,
        "username":     callback_query.from_user.username or str(callback_query.from_user.id),
        "cups_key":     data["cups_key"],
        "cups_label":   data["cups_label"],
        "league_main":  data["league_main"],
        "league_label": data["league_label"],
        "league_tier":  data.get("league_tier", ""),
    })
    save_data()
    b = InlineKeyboardBuilder()
    b.row(types.InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_start"))
    await callback_query.message.edit_text(
        f"✅ Анкета создана!\n\n🏆 {data['cups_label']}\n🏅 {data['league_label']}",
        reply_markup=b.as_markup()
    )


# ─── Моя анкета тимы ─────────────────────────────────────────────────────────
@dp.callback_query(lambda c: c.data == "main_my")
async def my_profile(callback_query: types.CallbackQuery):
    p = next((x for x in profiles if x["user_id"] == callback_query.from_user.id), None)
    b = InlineKeyboardBuilder()
    if p:
        text = f"👤 Твоя анкета:\n\n🏆 {p['cups_label']}\n🏅 {p['league_label']}"
        b.row(types.InlineKeyboardButton(text="📝 Изменить", callback_data="main_create"))
        b.row(types.InlineKeyboardButton(text="🗑 Удалить",   callback_data="delete_profile"))
    else:
        text = "У тебя нет анкеты.\nСоздай её через «Создать анкету»."
    b.row(types.InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_start"))
    await callback_query.message.edit_text(text, reply_markup=b.as_markup())

@dp.callback_query(lambda c: c.data == "delete_profile")
async def delete_profile(callback_query: types.CallbackQuery):
    global profiles
    before = len(profiles)
    profiles = [p for p in profiles if p["user_id"] != callback_query.from_user.id]
    save_data()
    b = InlineKeyboardBuilder()
    b.row(types.InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_start"))
    await callback_query.message.edit_text(
        "🗑 Анкета удалена." if before > len(profiles) else "У тебя не было анкеты.",
        reply_markup=b.as_markup()
    )


# ══════════════════════════════════════════════════════════════════════════════
#  РАЗДЕЛ «КЛУБ»
# ══════════════════════════════════════════════════════════════════════════════

# ─── Меню клуба ──────────────────────────────────────────────────────────────
@dp.callback_query(lambda c: c.data == "club_main")
async def club_main_menu(callback_query: types.CallbackQuery, state: FSMContext):
    await state.clear()
    b = InlineKeyboardBuilder()
    b.row(types.InlineKeyboardButton(text="🔍 Найти клуб",        callback_data="club_search"))
    b.row(types.InlineKeyboardButton(text="📋 Добавить клуб",     callback_data="club_create"))
    b.row(types.InlineKeyboardButton(text="🏰 Мой клуб",          callback_data="club_my"))
    b.row(types.InlineKeyboardButton(text="🔙 Назад",             callback_data="back_to_start"))
    await callback_query.message.edit_text(
        "🏰 Раздел «Клубы»\n\nИщи клуб по своим кубкам или лиге, "
        "или добавь свой клуб чтобы набрать игроков!\n\nВыбери действие: 👇",
        reply_markup=b.as_markup()
    )


# ─── Поиск клуба ─────────────────────────────────────────────────────────────
@dp.callback_query(lambda c: c.data == "club_search")
async def club_search_menu(callback_query: types.CallbackQuery):
    b = InlineKeyboardBuilder()
    b.row(types.InlineKeyboardButton(text="🏆 Искать по требованию кубков", callback_data="club_search_cups"))
    b.row(types.InlineKeyboardButton(text="🏅 Искать по требованию лиги",   callback_data="club_search_league"))
    b.row(types.InlineKeyboardButton(text="🔙 Назад",                       callback_data="club_main"))
    await callback_query.message.edit_text(
        "По какому требованию ищем клуб? 👇\n\n"
        "(выбери по своим кубкам или лиге — бот найдёт клубы, куда тебя возьмут)",
        reply_markup=b.as_markup()
    )

@dp.callback_query(lambda c: c.data == "club_search_cups")
async def club_search_cups_menu(callback_query: types.CallbackQuery):
    b = InlineKeyboardBuilder()
    for label, key in CUPS_OPTIONS:
        b.row(types.InlineKeyboardButton(text=label, callback_data=f"csearchc_{key}"))
    b.row(types.InlineKeyboardButton(text="🔙 Назад", callback_data="club_search"))
    await callback_query.message.edit_text("Сколько у тебя кубков? 👇", reply_markup=b.as_markup())

@dp.callback_query(lambda c: c.data == "club_search_league")
async def club_search_league_menu(callback_query: types.CallbackQuery):
    b = InlineKeyboardBuilder()
    for label, key in LEAGUE_MAIN:
        b.row(types.InlineKeyboardButton(text=label, callback_data=f"cslmain_{key}"))
    b.row(types.InlineKeyboardButton(text="🔙 Назад", callback_data="club_search"))
    await callback_query.message.edit_text("Какая у тебя лига? 👇", reply_markup=b.as_markup())

@dp.callback_query(lambda c: c.data.startswith("csearchc_"))
async def club_results_by_cups(callback_query: types.CallbackQuery):
    key = callback_query.data.replace("csearchc_", "")
    cups_order = ["5-20", "20-40", "40-60", "80-100", "100+"]
    idx = cups_order.index(key) if key in cups_order else 0
    eligible_keys = cups_order[:idx + 1]
    # "any" = без требований → подходит всем
    found = [c for c in clubs if c.get("min_cups_key") in eligible_keys or c.get("min_cups_key") == "any"]
    await display_club_results(callback_query, found)

@dp.callback_query(lambda c: c.data.startswith("cslmain_"))
async def club_search_league_main(callback_query: types.CallbackQuery):
    main_key = callback_query.data.replace("cslmain_", "")
    main_label = LEAGUE_LABELS[main_key]
    if main_key not in TIERED_LEAGUES:
        found = [c for c in clubs if c.get("min_league_main") == main_key]
        await display_club_results(callback_query, found)
        return
    b = InlineKeyboardBuilder()
    name = main_label.split()[0]
    for tier in ["1", "2", "3"]:
        b.row(types.InlineKeyboardButton(text=f"{name} {tier}", callback_data=f"csltier_{main_key}_{tier}"))
    b.row(types.InlineKeyboardButton(text="🔙 Назад", callback_data="club_search_league"))
    await callback_query.message.edit_text(f"Выбери свой подранг в {name}: 👇", reply_markup=b.as_markup())

@dp.callback_query(lambda c: c.data.startswith("csltier_"))
async def club_search_league_tier(callback_query: types.CallbackQuery):
    _, main_key, tier = callback_query.data.split("_", 2)
    league_order = ["bronze", "silver", "gold", "diamond", "mythic", "legend", "master", "pro"]
    tier_order   = ["1", "2", "3"]
    p_idx = league_order.index(main_key) * 3 + tier_order.index(tier) if main_key in league_order else 0
    found = []
    for c in clubs:
        # "any" = без требований → подходит всем
        if c.get("min_league_main") == "any":
            found.append(c)
            continue
        cl_main = c.get("min_league_main", "")
        cl_tier = c.get("min_league_tier", "1")
        if cl_main not in league_order:
            continue
        cl_idx = league_order.index(cl_main) * 3 + (tier_order.index(cl_tier) if cl_tier in tier_order else 0)
        if p_idx >= cl_idx:
            found.append(c)
    await display_club_results(callback_query, found)

async def display_club_results(callback_query: types.CallbackQuery, found: list):
    b = InlineKeyboardBuilder()
    b.row(types.InlineKeyboardButton(text="🔙 Назад в поиск клубов", callback_data="club_search"))
    if not found:
        await callback_query.message.edit_text("😔 Клубов не найдено.", reply_markup=b.as_markup())
        return
    text = f"🏰 Найдено клубов: {len(found)}\n\n"
    for c in found:
        text += (
            f"{'─'*22}\n"
            f"🏷 Тег: {c['club_tag']}\n"
            f"📋 Требования:\n"
            f"   🏆 Мин. кубки: {c['min_cups_label']}\n"
            f"   🏅 Мин. лига: {c['min_league_label']}\n"
            f"👤 Контакт: @{c['username']}\n"
        )
    await callback_query.message.edit_text(text, reply_markup=b.as_markup())


# ─── Создание анкеты клуба ───────────────────────────────────────────────────
@dp.callback_query(lambda c: c.data == "club_create")
async def club_create_step1(callback_query: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback_query.message.edit_text(
        "📋 Добавление клуба\n\nШаг 1 из 3 — Напиши тег своего клуба:\n(например: #ABCDE123)"
    )
    await state.set_state(ClubForm.entering_name)

@dp.message(ClubForm.entering_name)
async def club_create_step2(message: types.Message, state: FSMContext):
    await state.update_data(club_tag=message.text.strip())
    b = InlineKeyboardBuilder()
    b.row(types.InlineKeyboardButton(text="✅ Без требований по кубкам", callback_data="cmincups_any"))
    for label, key in CUPS_OPTIONS:
        b.row(types.InlineKeyboardButton(text=label, callback_data=f"cmincups_{key}"))
    b.row(types.InlineKeyboardButton(text="🔙 Отмена", callback_data="club_main"))
    await message.answer(
        "📋 Добавление клуба\n\nШаг 2 из 3 — Минимальные кубки для вступления: 👇",
        reply_markup=b.as_markup()
    )
    await state.set_state(ClubForm.selecting_cups)

@dp.callback_query(ClubForm.selecting_cups, lambda c: c.data.startswith("cmincups_"))
async def club_create_step3(callback_query: types.CallbackQuery, state: FSMContext):
    key = callback_query.data.replace("cmincups_", "")
    if key == "any":
        label = "Без требований ✅"
    else:
        label = next(l for l, k in CUPS_OPTIONS if k == key)
    await state.update_data(min_cups_key=key, min_cups_label=label)
    b = InlineKeyboardBuilder()
    b.row(types.InlineKeyboardButton(text="✅ Без требований по лиге", callback_data="cminlmain_any"))
    for lbl, lkey in LEAGUE_MAIN:
        b.row(types.InlineKeyboardButton(text=lbl, callback_data=f"cminlmain_{lkey}"))
    b.row(types.InlineKeyboardButton(text="🔙 Отмена", callback_data="club_main"))
    await callback_query.message.edit_text(
        "📋 Добавление клуба\n\nШаг 3 из 3 — Минимальная лига для вступления: 👇",
        reply_markup=b.as_markup()
    )
    await state.set_state(ClubForm.selecting_league_main)

@dp.callback_query(ClubForm.selecting_league_main, lambda c: c.data.startswith("cminlmain_"))
async def club_create_step4(callback_query: types.CallbackQuery, state: FSMContext):
    main_key = callback_query.data.replace("cminlmain_", "")
    if main_key == "any":
        await state.update_data(min_league_main="any", min_league_label="Без требований ✅", min_league_tier="")
        await club_finish(callback_query, state)
        return
    main_label = LEAGUE_LABELS[main_key]
    if main_key not in TIERED_LEAGUES:
        await state.update_data(min_league_main=main_key, min_league_label=main_label, min_league_tier="")
        await club_finish(callback_query, state)
        return
    b = InlineKeyboardBuilder()
    name = main_label.split()[0]
    for tier in ["1", "2", "3"]:
        b.row(types.InlineKeyboardButton(text=f"{name} {tier}", callback_data=f"cminltier_{main_key}_{tier}"))
    b.row(types.InlineKeyboardButton(text="🔙 Отмена", callback_data="club_main"))
    await callback_query.message.edit_text(f"Выбери минимальный подранг в {name}: 👇", reply_markup=b.as_markup())
    await state.set_state(ClubForm.selecting_league_tier)

@dp.callback_query(ClubForm.selecting_league_tier, lambda c: c.data.startswith("cminltier_"))
async def club_create_finish(callback_query: types.CallbackQuery, state: FSMContext):
    _, main_key, tier = callback_query.data.split("_", 2)
    name  = LEAGUE_LABELS[main_key].split()[0]
    emoji = LEAGUE_LABELS[main_key].split()[-1]
    await state.update_data(
        min_league_main=main_key,
        min_league_label=f"{name} {tier} {emoji}",
        min_league_tier=tier
    )
    await club_finish(callback_query, state)

async def club_finish(callback_query: types.CallbackQuery, state: FSMContext):
    global clubs
    data = await state.get_data()
    await state.clear()
    clubs = [c for c in clubs if c["user_id"] != callback_query.from_user.id]
    clubs.append({
        "user_id":         callback_query.from_user.id,
        "username":        callback_query.from_user.username or str(callback_query.from_user.id),
        "club_tag":        data["club_tag"],
        "min_cups_key":    data["min_cups_key"],
        "min_cups_label":  data["min_cups_label"],
        "min_league_main": data["min_league_main"],
        "min_league_label":data["min_league_label"],
        "min_league_tier": data.get("min_league_tier", ""),
    })
    save_data()
    b = InlineKeyboardBuilder()
    b.row(types.InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_start"))
    await callback_query.message.edit_text(
        f"✅ Клуб добавлен!\n\n"
        f"🏷 Тег: {data['club_tag']}\n"
        f"🏆 Мин. кубки: {data['min_cups_label']}\n"
        f"🏅 Мин. лига: {data['min_league_label']}",
        reply_markup=b.as_markup()
    )


# ─── Мой клуб ────────────────────────────────────────────────────────────────
@dp.callback_query(lambda c: c.data == "club_my")
async def my_club(callback_query: types.CallbackQuery):
    c = next((x for x in clubs if x["user_id"] == callback_query.from_user.id), None)
    b = InlineKeyboardBuilder()
    if c:
        text = (
            f"🏰 Твой клуб:\n\n"
            f"🏷 Тег: {c['club_tag']}\n"
            f"🏆 Мин. кубки: {c['min_cups_label']}\n"
            f"🏅 Мин. лига: {c['min_league_label']}"
        )
        b.row(types.InlineKeyboardButton(text="📝 Изменить", callback_data="club_create"))
        b.row(types.InlineKeyboardButton(text="🗑 Удалить",   callback_data="club_delete"))
    else:
        text = "У тебя нет анкеты клуба.\nДобавь через «Добавить клуб»."
    b.row(types.InlineKeyboardButton(text="🔙 Назад", callback_data="club_main"))

@dp.callback_query(lambda c: c.data == "club_delete")
async def club_delete(callback_query: types.CallbackQuery):
    global clubs
    before = len(clubs)
    clubs = [c for c in clubs if c["user_id"] != callback_query.from_user.id]
    save_data()
    b = InlineKeyboardBuilder()
    b.row(types.InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_start"))
    await callback_query.message.edit_text(
        "🗑 Анкета клуба удалена." if before > len(clubs) else "У тебя не было анкеты клуба.",
        reply_markup=b.as_markup()
    )


# ─── ЗАПУСК ──────────────────────────────────────────────────────────────────
async def main():
    print("Бот запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
