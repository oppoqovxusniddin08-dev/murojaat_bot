import asyncio
import logging
import sqlite3
import os
import pandas as pd
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# --- SOZLAMALAR ---
BOT_TOKEN = "8941747456:AAGT6pQTFQFasOf10EmJsvCw6icG92ghSJ4" 
ADMIN_ID = 133185848
KANAL_ID = -1002570907027
KANAL_LINK = "t.me/ima_buloqboshi"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

class VoteState(StatesGroup):
    request_contact = State()
    check_subscription = State()
    select_class = State()
    select_student = State()
    select_teacher = State()

def init_db():
    conn = sqlite3.connect("vote_bot.db")
    cursor = conn.cursor()
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        phone TEXT,
        class_name TEXT,
        student_name TEXT,
        teacher_name TEXT
    )
    """)
    cursor.execute("CREATE TABLE IF NOT EXISTS students (id INTEGER PRIMARY KEY AUTOINCREMENT, class_name TEXT, name TEXT)")
    cursor.execute("CREATE TABLE IF NOT EXISTS teachers (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT)")
    
    cursor.execute("DELETE FROM students")
    cursor.execute("DELETE FROM teachers")
    
    # 📥 1. EXCEL FAYLDAN O'QUVCHILARNI YUKLASH
    student_excel = "oquvchilar.xlsx"
    if os.path.exists(student_excel):
        try:
            df_stud = pd.read_excel(student_excel)
            df_stud = df_stud.dropna(subset=['Sinf', 'Ism'])
            for index, row in df_stud.iterrows():
                class_name = str(row['Sinf']).strip()
                student_name = str(row['Ism']).strip()
                if class_name.lower() != 'nan' and student_name.lower() != 'nan' and class_name != '':
                    cursor.execute("INSERT INTO students (class_name, name) VALUES (?, ?)", (class_name, student_name))
            print("📊 O'quvchilar muvaffaqiyatli yuklandi.")
        except Exception as e:
            print(f"❌ O'quvchilar Excelini o'qishda xatolik: {e}")

    # 📥 2. EXCEL FAYLDAN O'QITUVCHILARNI YUKLASH
    teacher_excel = "oqituvchilar.xlsx"
    if os.path.exists(teacher_excel):
        try:
            df_teach = pd.read_excel(teacher_excel)
            df_teach = df_teach.dropna(subset=['Ism'])
            for index, row in df_teach.iterrows():
                teacher_name = str(row['Ism']).strip()
                if teacher_name.lower() != 'nan' and teacher_name != '':
                    cursor.execute("INSERT INTO teachers (name) VALUES (?)", (teacher_name,))
            print("🏆 O'qituvchilar muvaffaqiyatli yuklandi.")
        except Exception as e:
            print(f"❌ O'qituvchilar Excelini o'qishda xatolik: {e}")
        
    conn.commit()
    conn.close()

async def is_subscribed(user_id: int) -> bool:
    if user_id == ADMIN_ID:
        return True
    try:
        member = await bot.get_chat_member(chat_id=KANAL_ID, user_id=user_id)
        return member.status not in ["left", "kicked"]
    except Exception as e:
        logging.error(f"Obuna tekshirishda xato: {e}")
        return False

def has_voted(user_id: int) -> bool:
    if user_id == ADMIN_ID:
        return False  # Admin cheksiz ovoz bera oladi
    conn = sqlite3.connect("vote_bot.db")
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM users WHERE user_id = ?", (user_id,))
    res = cursor.fetchone()
    conn.close()
    return res is not None

def is_student_voted(student_name: str, user_id: int) -> bool:
    if user_id == ADMIN_ID:
        return False  # Admin test uchun cheksiz ism tanlay oladi
    conn = sqlite3.connect("vote_bot.db")
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM users WHERE student_name = ?", (student_name,))
    res = cursor.fetchone()
    conn.close()
    return res is not None

@dp.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    if has_voted(message.from_user.id):
        await message.answer("Siz allaqachon ovoz bergansiz! Qayta ovoz berish imkonsiz.")
        return

    builder = ReplyKeyboardBuilder()
    builder.button(text="📱 Telefon raqamni yuborish", request_contact=True)
    
    await message.answer(
        "Assalomu alaykum! Ovoz berish botiga xush kelibsiz.\n\n"
        "Ovoz berishni boshlash uchun pastdagi 'Telefon raqamni yuborish' tugmasini bosing:",
        reply_markup=builder.as_markup(resize_keyboard=True, one_time_keyboard=True)
    )
    await state.set_state(VoteState.request_contact)

@dp.message(VoteState.request_contact, F.contact)
async def process_contact(message: types.Message, state: FSMContext):
    await state.update_data(phone=message.contact.phone_number)
    
    builder = InlineKeyboardBuilder()
    builder.button(text="📢 Kanalga a'zo bo'lish", url=KANAL_LINK)
    builder.button(text="✅ A'zo bo'ldim / Tekshirish", callback_data="check_sub")
    builder.adjust(1)
    
    await message.answer(
        "Davom etish uchun quyidagi asosiy kanalimizga a'zo bo'lishingiz shart:",
        reply_markup=builder.as_markup()
    )
    await state.set_state(VoteState.check_subscription)

@dp.callback_query(VoteState.check_subscription, F.data == "check_sub")
async def check_subscription_callback(callback: types.CallbackQuery, state: FSMContext):
    if not await is_subscribed(callback.from_user.id):
        await callback.answer("Siz hali kanalga a'zo bo'lmadingiz! Iltimos, avval a'zo bo'ling.", show_alert=True)
        return
    
    await callback.answer()
    
    conn = sqlite3.connect("vote_bot.db")
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT class_name FROM students WHERE class_name IS NOT NULL AND class_name != ''")
    classes = cursor.fetchall()
    conn.close()
    
    builder = InlineKeyboardBuilder()
    for c in classes:
        c_name = str(c[0]).strip()  # [0] INDEKS ORQALI TOZA MATN OLINDI
        if c_name.lower() != 'nan':
            builder.button(text=c_name, callback_data=f"cls_{c_name}")
    builder.adjust(2)
    
    await callback.message.edit_text(
        "O'zingiz o'qiydigan sinfni tanlang:",
        reply_markup=builder.as_markup()
    )
    await state.set_state(VoteState.select_class)

@dp.callback_query(VoteState.select_class, F.data.startswith("cls_"))
async def process_class(callback: types.CallbackQuery, state: FSMContext):
    class_name = callback.data.replace("cls_", "")
    await state.update_data(class_name=class_name)
    
    conn = sqlite3.connect("vote_bot.db")
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM students WHERE class_name = ?", (class_name,))
    students = cursor.fetchall()
    conn.close()
    
    builder = InlineKeyboardBuilder()
    for row in students:
        s_id = row[0]    # [0] INDEKS — TALABA ID RAQAMI
        s_text = str(row[1]).strip()  # [1] INDEKS — O'QUVCHINING TO'LIQ ISMI
        builder.button(text=s_text, callback_data=f"std_{s_id}")
    builder.adjust(1)
    
    await callback.message.edit_text(
        f"📊 {class_name} sinfi o'quvchilari ro'yxati.\nIsm-familiyangizni tanlang:",
        reply_markup=builder.as_markup()
    )
    await state.set_state(VoteState.select_student)

@dp.callback_query(VoteState.select_student, F.data.startswith("std_"))
async def process_student(callback: types.CallbackQuery, state: FSMContext):
    student_id = callback.data.replace("std_", "")
    user_id = callback.from_user.id
    
    conn = sqlite3.connect("vote_bot.db")
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM students WHERE id = ?", (student_id,))
    res = cursor.fetchone()
    conn.close()
    
    student_name = str(res[0]).strip() if res else ""  # [0] INDEKS ORQALI ISMI TO'LIQ AJRATILDI
    if is_student_voted(student_name, user_id):
        await callback.answer("Bu o'quvchi nomidan allaqachon ovoz berib bo'lingan!", show_alert=True)
        return
        
    await state.update_data(student_name=student_name)
    
    conn = sqlite3.connect("vote_bot.db")
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM teachers")
    teachers = cursor.fetchall()
    conn.close()
    
    builder = InlineKeyboardBuilder()
    for row in teachers:
        t_id = row[0]    # [0] INDEKS — O'QITUVCHI IDSI
        t_text = str(row[1]).strip()  # [1] INDEKS — O'QITUVCHINING TO'LIQ ISMI
        builder.button(text=t_text, callback_data=f"tch_{t_id}")
    builder.adjust(1)
    
    await callback.message.edit_text(
        "Siz o'z shaxsingizni tasdiqladingiz. Endi o'qituvchiga ovoz bering:",
        reply_markup=builder.as_markup()
    )
    await state.set_state(VoteState.select_teacher)

@dp.callback_query(VoteState.select_teacher, F.data.startswith("tch_"))
async def process_vote(callback: types.CallbackQuery, state: FSMContext):
    teacher_id = callback.data.replace("tch_", "")
    user_id = callback.from_user.id
    
    conn = sqlite3.connect("vote_bot.db")
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM teachers WHERE id = ?", (teacher_id,))
    res = cursor.fetchone()
    conn.close()
    
    teacher_name = str(res[0]).strip() if res else ""  # [0] INDEKS ORQALI ISMI TO'LIQ AJRATILDI
    data = await state.get_data()
    
    if has_voted(user_id) or is_student_voted(data['student_name'], user_id):
        await callback.answer("Tizimda xatolik: Siz yoki ushbu o'quvchi allaqachon ovoz bergan!", show_alert=True)
        await state.clear()
        return

    conn = sqlite3.connect("vote_bot.db")
    cursor = conn.cursor()
    
    if user_id == ADMIN_ID:
        cursor.execute(
            "INSERT INTO users (user_id, phone, class_name, student_name, teacher_name) VALUES (NULL, ?, ?, ?, ?)",
            (data['phone'], data['class_name'], data['student_name'], teacher_name)
        )
    else:
        cursor.execute(
            "INSERT INTO users (user_id, phone, class_name, student_name, teacher_name) VALUES (?, ?, ?, ?, ?)",
            (user_id, data['phone'], data['class_name'], data['student_name'], teacher_name)
        )
    conn.commit()
    conn.close()
    
    await callback.message.edit_text(
        f"🎉 Rahmat! Sizning ovozingiz muvaffaqiyatli qabul qilindi.\n\n"
        f"Siz ovoz bergan o'qituvchi: {teacher_name}"
    )
    await state.clear()
    
    try:
        await send_excel_report()
    except Exception as e:
        logging.error(f"Excel yuborishda xatolik: {e}")

@dp.message(Command("report"), F.from_user.id == ADMIN_ID)
async def manual_report(message: types.Message):
    await message.answer("Hisobot tayyorlanmoqda, iltimos kuting...")
    await send_excel_report()

async def send_excel_report():
    conn = sqlite3.connect("vote_bot.db")
    query_ranking = """
    SELECT teacher_name as 'Oqituvchi ism-familiyasi', COUNT(*) as 'Ovozlar soni'
    FROM users 
    GROUP BY teacher_name 
    ORDER BY "Ovozlar soni" DESC
    """
    df_ranking = pd.read_sql_query(query_ranking, conn)
    
    query_details = """
    SELECT phone as 'Telefon', class_name as 'Sinf', student_name as 'Oquvchi', teacher_name as 'Ovoz berilgan oqituvchi'
    FROM users
    """
    df_details = pd.read_sql_query(query_details, conn)
    conn.close()
    
    file_path = "Ovoz_Berish_Natijalari.xlsx"
    with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
        df_ranking.to_excel(writer, sheet_name='Oqituvchilar Reytingi', index=False)
        df_details.to_excel(writer, sheet_name='Batafsil Royxat', index=False)
        
    await bot.send_document(
        chat_id=ADMIN_ID, 
        document=types.FSInputFile(file_path),
        caption="🏆 Ovoz berish natijalari yangilandi.\nO'qituvchilar eng ko'p ovozdan kamiga qarab tartiblandi."
    )

async def main():
    try:
        init_db()
        await bot.delete_webhook(drop_pending_updates=True)
        print("🚀 Bot muvaffaqiyatli ishga tushdi. Telegramda tekshirishingiz mumkin!")
        await dp.start_polling(bot)
    except Exception as e:
        logging.error(f"Botni yurgizishda kutilmagan xatolik: {e}")

if __name__ == "__main__":
    import sys
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Bot qo'lda to'xtatildi")
