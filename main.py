import asyncio
import re
import json
from datetime import datetime
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes, CommandHandler

TOKEN = "7865470231:AAFDEWCI39JvqqC4DGAGeWyErjB7WE0PMHg"
CHANNEL_ID = -1002708998336
ALLOWED_USER_ID = 7316706820
SIGNATURE = "\n\n📢 <b>تابع قناة عقل الكورة لمزيد من التحليلات والتوقعات اليومية ⚽🔥</b>\n👉 @AqlKorahPro"

SCHEDULE_FILE = "scheduled_posts.json"
scheduled_posts = []

# تحويل أسماء الأشهر للعربي إلى أرقام
MONTHS = {
    "يناير":1, "فبراير":2, "مارس":3, "أبريل":4, "مايو":5, "يونيو":6,
    "يوليو":7, "أغسطس":8, "سبتمبر":9, "أكتوبر":10, "نوفمبر":11, "ديسمبر":12
}

def save_schedule():
    """حفظ المنشورات المجدولة في ملف JSON"""
    with open(SCHEDULE_FILE, "w", encoding="utf-8") as f:
        json.dump([
            {"content": p["content"], "time": p["time"].strftime("%Y-%m-%d %H:%M"), "user_id": p["user_id"]}
            for p in scheduled_posts
        ], f, ensure_ascii=False, indent=2)

def load_schedule():
    """تحميل المنشورات المجدولة من ملف JSON"""
    try:
        with open(SCHEDULE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            for p in data:
                post_time = datetime.strptime(p["time"], "%Y-%m-%d %H:%M")
                scheduled_posts.append({"content": p["content"], "time": post_time, "user_id": p["user_id"]})
    except FileNotFoundError:
        pass

def extract_datetime(text):
    pattern = r"(\d{1,2})\s*(\w+)\s*(\d{4})\s*(?:الساعة|:)?\s*(\d{1,2}):(\d{2})"
    match = re.search(pattern, text)
    if match:
        day, month_name, year, hour, minute = match.groups()
        month = MONTHS.get(month_name, 11)  # افتراضي نوفمبر
        return datetime(int(year), month, int(day), int(hour), int(minute))
    return None

def extract_teams(text):
    patterns = [
        r"⚽\s*(.+?)\s*🆚\s*(.+)",
        r"(.+?)\s*(?:ضد|×|x|-)\s*(.+)"
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip(), match.group(2).strip()
    return "فريق1", "فريق2"

def format_analysis(text):
    team1, team2 = extract_teams(text)
    match_time = extract_datetime(text) or datetime.now()

    corners_pattern = r"الركنيات\s*المتوقعة\s*[:：]?\s*(\d+)"
    match_corners = re.search(corners_pattern, text)
    corners = match_corners.group(1) if match_corners else "0"

    both_score_pattern = r"كلا\s*الفريقين\s*سيسجل\s*[:：]?\s*(نعم|لا)"
    match_both = re.search(both_score_pattern, text)
    both_score = match_both.group(1) if match_both else "غير محدد"

    formatted = f"""🎯 <b>تحليل وتوقع مباراة اليوم</b>
📅 {match_time.strftime('%d/%m/%Y')}
⚽ <b>{team1}</b> 🆚 <b>{team2}</b>
⏰ <b>الساعة:</b> {match_time.strftime('%H:%M')}

📊 <b>الركنيات المتوقعة:</b> {corners}
✅ <b>كلا الفريقين سيسجل:</b> {both_score}

{SIGNATURE}"""
    return formatted, match_time

async def schedule_post(context: ContextTypes.DEFAULT_TYPE, post):
    now = datetime.now()
    delay = (post["time"] - now).total_seconds()
    if delay < 0:
        delay = 0
    await asyncio.sleep(delay)
    try:
        await context.bot.send_message(chat_id=CHANNEL_ID, text=post["content"], parse_mode="HTML")
        await context.bot.send_message(chat_id=post["user_id"], text="✅ تم نشر المنشور بنجاح 💪")
        if post in scheduled_posts:
            scheduled_posts.remove(post)
            save_schedule()
    except Exception as e:
        await context.bot.send_message(chat_id=post["user_id"], text=f"⚠️ فشل نشر المنشور: {e}")

async def forward_to_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    if update.message.from_user.id != ALLOWED_USER_ID:
        await update.message.reply_text("❌ غير مسموح لك بالنشر.")
        return

    text = update.message.text or ""
    if not text.strip():
        await update.message.reply_text("⚠️ أرسل نص التحليل فقط.")
        return

    if "انشر" in text:
        text = text.replace("انشر", "").strip()
        formatted_text, _ = format_analysis(text)
        await context.bot.send_message(chat_id=CHANNEL_ID, text=formatted_text, parse_mode="HTML")
        await update.message.reply_text("✅ تم النشر الفوري في القناة 💥")
        return

    formatted_text, post_time = format_analysis(text)
    post = {"content": formatted_text, "time": post_time, "user_id": update.message.from_user.id}
    scheduled_posts.append(post)
    save_schedule()
    asyncio.create_task(schedule_post(context, post))
    await update.message.reply_text(f"⏳ تم جدولة المنشور للنشر الساعة {post_time.strftime('%H:%M')}")

async def show_schedule(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.from_user.id != ALLOWED_USER_ID:
        await update.message.reply_text("❌ غير مسموح لك بالاطلاع على الجدول.")
        return
    if not scheduled_posts:
        await update.message.reply_text("📭 لا توجد منشورات مجدولة حالياً.")
        return
    msg = "🗓️ المنشورات المجدولة:\n"
    for i, post in enumerate(scheduled_posts, 1):
        msg += f"{i}. وقت النشر: {post['time'].strftime('%d/%m %H:%M')}\n"
    await update.message.reply_text(msg)

async def cancel_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.from_user.id != ALLOWED_USER_ID:
        await update.message.reply_text("❌ غير مسموح لك بإلغاء المنشورات.")
        return
    try:
        if not context.args:
            await update.message.reply_text("⚠️ استخدم: /cancel رقم_المنشور")
            return
        index = int(context.args[0]) - 1
        if 0 <= index < len(scheduled_posts):
            post = scheduled_posts.pop(index)
            save_schedule()
            await update.message.reply_text(f"❌ تم إلغاء المنشور رقم {index + 1} بنجاح.")
        else:
            await update.message.reply_text("⚠️ رقم المنشور غير صحيح.")
    except Exception as e:
        await update.message.reply_text(f"⚠️ خطأ: {e}")

if __name__ == "__main__":
    load_schedule()  # تحميل المنشورات المجدولة عند بدء البوت
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, forward_to_channel))
    app.add_handler(CommandHandler("schedule", show_schedule))
    app.add_handler(CommandHandler("cancel", cancel_post))

    # إعادة جدولة المنشورات عند التشغيل
    for post in scheduled_posts:
        asyncio.create_task(schedule_post(app, post))

    app.run_polling()