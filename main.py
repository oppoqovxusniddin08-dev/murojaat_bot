import asyncio
import logging
import pandas as pd
import os
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, FSInputFile

# --- 1. SOZLAMALAR ---
TOKEN = "8157275785:AAFy4QHU41nRExIT5CAq3oWeKqhp-2Kse_U"
ADMINS = [133185848, 2082610092] # Adminlar ID raqamlari
EXCEL_FILE = "murojaatlar.xlsx"

bot = Bot(token=TOKEN)
dp = Dispatcher()

class Murojaat(StatesGroup):
    ism = State()
    familiya = State()
    tel = State()
    tuman = State()
    savol = State()

# Asosiy menyu funksiyasi (qayta-qayta ishlatish uchun)
def main_menu_btn():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="🎓 O'qishga hujjat topshirish")],
        [KeyboardButton(text="🏫 Maktabimiz haqida ma'lumot")],
        [KeyboardButton(text="📧 Adminga savol yuborish")]
    ], resize_keyboard=True)

def save_to_excel(data):
    if not os.path.exists(EXCEL_FILE):
        df = pd.DataFrame(columns=["User_ID", "Ism", "Familiya", "Tel", "Tuman"])
    else:
        df = pd.read_excel(EXCEL_FILE)
    df = pd.concat([df, pd.DataFrame([data])], ignore_index=True)
    df.to_excel(EXCEL_FILE, index=False)

# --- START ---
@dp.message(Command("start"))
async def start_handler(message: types.Message, state: FSMContext):
    await message.answer("Assalomu alaykum! Ismingizni kiriting:", reply_markup=ReplyKeyboardRemove())
    await state.set_state(Murojaat.ism)

@dp.message(Murojaat.ism)
async def get_name(message: types.Message, state: FSMContext):
    await state.update_data(ism=message.text)
    await message.answer("Familiyangizni kiriting:")
    await state.set_state(Murojaat.familiya)

@dp.message(Murojaat.familiya)
async def get_surname(message: types.Message, state: FSMContext):
    await state.update_data(familiya=message.text)
    btn_tel = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True)]], resize_keyboard=True)
    await message.answer("Telefon raqamingizni tugma orqali yuboring:", reply_markup=btn_tel)
    await state.set_state(Murojaat.tel)

@dp.message(Murojaat.tel)
async def get_phone(message: types.Message, state: FSMContext):
    if message.contact:
        await state.update_data(tel=message.contact.phone_number)
        tumanlar = ["Andijon shahar", "Andijon tumani", "Asaka", "Buloqboshi", "Baliqchi", "Bo'ston", "Izboskan", "Jalaquduq", "Marhamat", "Oltinko'l", "Paxtaobod", "Qo'rg'ontepa", "Shahrihon", "Ulug'nor", "Xonobod", "Xo'jaobod"]
        buttons = [[KeyboardButton(text=tumanlar[i]), KeyboardButton(text=tumanlar[i+1])] for i in range(0, len(tumanlar), 2)]
        await message.answer("Tumanni tanlang:", reply_markup=ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True))
        await state.set_state(Murojaat.tuman)
    else:
        await message.answer("Iltimos, tugmani bosing!")

@dp.message(Murojaat.tuman)
async def get_district(message: types.Message, state: FSMContext):
    tuman = message.text
    data = await state.get_data()
    save_to_excel({"User_ID": message.from_user.id, "Ism": data['ism'], "Familiya": data['familiya'], "Tel": data['tel'], "Tuman": tuman})
    
    caption = f"🆕 YANGI MUROJAAT:\n👤 {data['ism']} {data['familiya']}\n🆔 ID: {message.from_user.id}\n📞 {data['tel']}\n📍 Tuman: {tuman}"
    for admin_id in ADMINS:
        try:
            await bot.send_message(admin_id, caption)
            if os.path.exists(EXCEL_FILE):
                await bot.send_document(admin_id, FSInputFile(EXCEL_FILE), caption="Excel yangilandi ✅")
        except: continue

    await message.answer("Ma'lumotlar saqlandi! Bo'limni tanlang:", reply_markup=main_menu_btn())
    await state.set_state(None)

# --- MEDIA ---
@dp.message(F.text == "🎓 O'qishga hujjat topshirish")
async def study_info(message: types.Message):
    try: await message.answer_video(FSInputFile("hujjat.mp4"), caption="🎓 Hujjat topshirish tartibi.", reply_markup=main_menu_btn())
    except: await message.answer("Video topilmadi.", reply_markup=main_menu_btn())

@dp.message(F.text == "🏫 Maktabimiz haqida ma'mulot")
async def school_info(message: types.Message):
    try: await message.answer_photo(FSInputFile("maktab.jpg"), caption="🏫 Maktabimiz haqida.", reply_markup=main_menu_btn())
    except: await message.answer("Rasm topilmadi.", reply_markup=main_menu_btn())

# --- SAVOL YUBORISH ---
@dp.message(F.text == "📧 Adminga savol yuborish")
async def ask_admin(message: types.Message, state: FSMContext):
    await message.answer("Savolingizni yozing:", reply_markup=ReplyKeyboardRemove())
    await state.set_state(Murojaat.savol)

@dp.message(Murojaat.savol)
async def forward_to_admins(message: types.Message, state: FSMContext):
    for admin_id in ADMINS:
        try:
            await bot.send_message(
                admin_id, 
                f"❓ YANGI SAVOL\n👤 {message.from_user.full_name}\n🆔 ID: {message.from_user.id}\n💬 Savol: {message.text}\n\n"
                f"<i>Javob berish uchun 'Reply' qiling.</i>",
                parse_mode="HTML"
            )
        except: continue
    await message.answer("Savolingiz yuborildi. Adminlar javobini kuting.", reply_markup=main_menu_btn())
    await state.set_state(None)

# --- ADMIN REPLY VA NAZORAT ---
@dp.message(lambda message: message.from_user.id in ADMINS and message.reply_to_message)
async def admin_reply(message: types.Message):
    try:
        orig = message.reply_to_message.text or message.reply_to_message.caption
        if orig and "🆔 ID:" in orig:
            # ID ni ajratib olish
            user_id = int(orig.split("🆔 ID:")[1].split("\n")[0].strip())
            
            # Foydalanuvchiga javob
            await bot.send_message(user_id, f"📧 Admin javobi:\n\n{message.text}", reply_markup=main_menu_btn())
            
            # Boshqa adminlarga hisobot (Ismi bilan)
            admin_name = message.from_user.full_name
            report = (f"✅ **Javob berildi**\n"
                      f"✍️ **Admin:** {admin_name}\n"
                      f"👤 **Kimga (ID):** {user_id}\n"
                      f"💬 **Matn:** {message.text}")
            
            for admin_id in ADMINS:
                if admin_id != message.from_user.id:
                    try: await bot.send_message(admin_id, report, parse_mode="HTML")
                    except: continue
            
            await message.answer("✅ Javob foydalanuvchiga yuborildi va adminlar xabardor qilindi.")
        else:
            await message.answer("❌ Xabarda foydalanuvchi ID si topilmadi.")
    except Exception as e:
        await message.answer(f"❌ Xatolik: {e}")

async def main():
    logging.basicConfig(level=logging.INFO)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
