[33mcommit e1852a344dc85181a1fcbbf3a8b868b9cd2fee50[m
Author: root <root@vmi3377570.contaboserver.net>
Date:   Fri Dec 11 11:15:21 2026 +0100

    Link web payment page to wallet button

[1mdiff --git a/lic_bot.py b/lic_bot.py[m
[1mindex 4ef00a7..d96ea9f 100644[m
[1m--- a/lic_bot.py[m
[1m+++ b/lic_bot.py[m
[36m@@ -553,30 +553,37 @@[m [masync def cb_wallet_pay_c2c(call: CallbackQuery, state: FSMContext):[m
 [m
     card_num = get_setting("card_number", "6037000000000000")[m
     card_holder = get_setting("card_holder", "تنظیم نشده")[m
[31m-    exact_amt = amount + random.randint(111, 989)[m
[32m+[m[32m    exact_amt = amount + random.randint(111, 909)[m
     rial_amount = exact_amt * 10[m
     conn_s = sqlite3.connect(DB_PATH)[m
[31m-    conn_s.execute("INSERT INTO deposits (user_id, username, amount, receipt_file_id, status, created_at) VALUES (?, ?, ?, ?, 'pending', ?)", (call.from_user.id, str(call.from_user.username or call.from_user.id), amount, f"AUTO_SMS:{exact_amt}", int(time.time())))[m
[32m+[m[32m    cur_s = conn_s.execute([m
[32m+[m[32m        "INSERT INTO deposits (user_id, username, amount, receipt_file_id, status, created_at) VALUES (?, ?, ?, ?, 'pending', ?)",[m
[32m+[m[32m        (call.from_user.id, str(call.from_user.username or call.from_user.id), amount, f"AUTO_SMS:{exact_amt}", int(time.time()))[m
[32m+[m[32m    )[m
[32m+[m[32m    tx_id = cur_s.lastrowid[m
     conn_s.commit()[m
     conn_s.close()[m
 [m
[31m-    await state.set_state(BotFSM.wallet_wait_receipt)[m
[31m-    kb = InlineKeyboardMarkup(inline_keyboard=[[m
[31m-        [[m
[31m-            InlineKeyboardButton(text="📋 کپی مبلغ (ریال)", callback_data=f"cp_rial:{rial_amount}"),[m
[31m-            InlineKeyboardButton(text="📋 کپی شماره کارت", callback_data="cp_card")[m
[31m-        ],[m
[31m-        [InlineKeyboardButton(text="❌ انصراف", callback_data="back_home")][m
[32m+[m[32m    pay_url = get_cf_pay_url(tx_id)[m
[32m+[m[32m    await state.clear()[m
[32m+[m[32m    btns = [][m
[32m+[m[32m    if pay_url:[m
[32m+[m[32m        btns.append([InlineKeyboardButton(text="💳 ورود به صفحه پرداخت کارت‌به‌کارت", url=pay_url)])[m
[32m+[m[32m    btns.append([[m
[32m+[m[32m        InlineKeyboardButton(text="📋 کپی مبلغ (ریال)", callback_data=f"cp_rial:{rial_amount}"),[m
[32m+[m[32m        InlineKeyboardButton(text="📋 کپی شماره کارت", callback_data="cp_card")[m
     ])[m
[32m+[m[32m    btns.append([InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="back_home")])[m
[32m+[m[32m    kb = InlineKeyboardMarkup(inline_keyboard=btns)[m
     await clean_replace([m
         call,[m
[31m-        f"💳 <b>اطلاعات واریز</b>\n"[m
[31m-        f"➖ ➖ ➖ ➖ ➖ ➖ ➖\n"[m
[31m-        f"💸 <b>مبلغ قابل پرداخت:</b> <b>{amount:,} تومان</b> (<code>{rial_amount:,}</code> ریال)\n\n"[m
[31m-        f"👇 <b>شماره کارت (جهت کپی لمس کنید):</b>\n"[m
[31m-        f"<code>{card_num}</code>\n\n"[m
[32m+[m[32m        f"💳 <b>فاکتور پرداخت کارت‌به‌کارت #{tx_id}</b>\n"[m
[32m+[m[32m        f"➖ ➖ ➖ ➖ ➖\n"[m
[32m+[m[32m        f"💰 <b>مبلغ دقیق واریز:</b> <code>{rial_amount:,}</code> ریال ({exact_amt:,} تومان)\n"[m
[32m+[m[32m        f"⚠️ <i>مبلغ را دقیقاً به ریال و بدون گرد کردن واریز کنید.</i>\n\n"[m
[32m+[m[32m        f"💳 <b>شماره کارت:</b> <code>{card_num}</code>\n"[m
         f"👤 <b>به نام:</b> {card_holder}\n\n"[m
[31m-        f"📸 لطفاً پس از واریز، <b>عکس رسید</b> را همین‌جا ارسال کنید:",[m
[32m+[m[32m        f"⚡ <b>تأیید کاملاً خودکار است؛ نیازی به ارسال رسید نیست.</b>",[m
         reply_markup=kb[m
     )[m
 [m

[33mcommit 27e283d3b72a1b2990d666fa74ed1ec0c85901ce[m
Author: root <root@vmi3377570.contaboserver.net>
Date:   Fri Dec 11 11:17:13 2026 +0100

    Add get_cf_pay_url helper function

[1mdiff --git a/lic_bot.py b/lic_bot.py[m
[1mindex d96ea9f..f56a237 100644[m
[1m--- a/lic_bot.py[m
[1m+++ b/lic_bot.py[m
[36m@@ -544,6 +544,12 @@[m [masync def handle_wallet_amount(message: Message, state: FSMContext):[m
     )[m
 [m
 @dp.callback_query(F.data == "wallet_pay_c2c")[m
[32m+[m[32mdef get_cf_pay_url(tx_id):[m
[32m+[m[32m    import subprocess, re[m
[32m+[m[32m    out = subprocess.getoutput("journalctl -u cf_sms -n 40 --no-pager")[m
[32m+[m[32m    m = re.findall(r"https://[-a-zA-Z0-9.]+trycloudflare\\.com", out)[m
[32m+[m[32m    return f"{m[-1]}/pay/{tx_id}" if m else ""[m
[32m+[m
 async def cb_wallet_pay_c2c(call: CallbackQuery, state: FSMContext):[m
     data = await state.get_data()[m
     amount = data.get("dep_amount", 0)[m

[33mcommit 483a3f2ced80fc35ab203926623e71174a19437f[m[33m ([m[1;36mHEAD[m[33m -> [m[1;32mmain[m[33m, [m[1;31morigin/main[m[33m)[m
Author: root <root@vmi3377570.contaboserver.net>
Date:   Fri Dec 11 11:20:33 2026 +0100

    Fix decorator placement and tunnel regex

[1mdiff --git a/lic_bot.py b/lic_bot.py[m
[1mindex f56a237..51bd3ba 100644[m
[1m--- a/lic_bot.py[m
[1m+++ b/lic_bot.py[m
[36m@@ -543,13 +543,13 @@[m [masync def handle_wallet_amount(message: Message, state: FSMContext):[m
         reply_markup=kb[m
     )[m
 [m
[31m-@dp.callback_query(F.data == "wallet_pay_c2c")[m
 def get_cf_pay_url(tx_id):[m
     import subprocess, re[m
     out = subprocess.getoutput("journalctl -u cf_sms -n 40 --no-pager")[m
[31m-    m = re.findall(r"https://[-a-zA-Z0-9.]+trycloudflare\\.com", out)[m
[32m+[m[32m    m = re.findall(r"https://[-a-zA-Z0-9.]+trycloudflare\.com", out)[m
     return f"{m[-1]}/pay/{tx_id}" if m else ""[m
 [m
[32m+[m[32m@dp.callback_query(F.data == "wallet_pay_c2c")[m
 async def cb_wallet_pay_c2c(call: CallbackQuery, state: FSMContext):[m
     data = await state.get_data()[m
     amount = data.get("dep_amount", 0)[m
