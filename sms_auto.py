import re, time, hashlib, sqlite3
from aiohttp import web

SMS_SECRET = "raybod_sms_998877"

def extract_amounts(txt: str):
    p, a = "۰۱۲۳۴۵۶۷۸۹", "٠١٢٣٤٥٦٧٨٩"
    for i in range(10):
        txt = txt.replace(p[i], str(i)).replace(a[i], str(i))
    kws = ["واريز", "واریز", "انتقال به", "بستانکار", "افزايش", "افزایش", "+"]
    if not any(k in txt for k in kws):
        return []
    out = []
    for n in re.findall(r'\d[\d,\.]{3,}', txt):
        d = re.sub(r'[^\d]', '', n)
        if d.isdigit() and int(d) >= 10000:
            out.append(int(d))
    return out

def setup_sms_routes(app, bot, db_path, admin_id, change_balance_fn):
    async def handler(request):
        if request.query.get("key", "") != SMS_SECRET:
            return web.json_response({"ok": False, "err": "auth"}, status=403)
        try:
            data = await request.json()
        except Exception:
            data = dict(await request.post()) or dict(request.query)
        txt = str(data.get("text") or data.get("message") or data.get("msg") or "")
        snd = str(data.get("sender") or data.get("from") or "")
        if not txt.strip():
            return web.json_response({"ok": False, "err": "empty"}, status=400)
        h = hashlib.sha256(f"{snd}:{txt}".encode("utf-8")).hexdigest()
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS sms_logs (msg_hash TEXT PRIMARY KEY, created_at INTEGER)")
        if cur.execute("SELECT 1 FROM sms_logs WHERE msg_hash=?", (h,)).fetchone():
            conn.close()
            return web.json_response({"ok": True, "st": "dup"})
        amts = extract_amounts(txt)
        if not amts:
            conn.close()
            return web.json_response({"ok": True, "st": "ign"})
        rows = cur.execute("SELECT id, user_id, amount, receipt_file_id FROM deposits WHERE status='pending' AND receipt_file_id LIKE 'AUTO_SMS:%' AND created_at > ?", (int(time.time()) - 2700,)).fetchall()
        match = None
        for did, uid, base, tag in rows:
            ex = int(tag.split(":")[1])
            if (ex * 10) in amts or ex in amts:
                match = (did, uid, base, ex)
                break
        cur.execute("INSERT INTO sms_logs (msg_hash, created_at) VALUES (?, ?)", (h, int(time.time())))
        if match:
            did, uid, base, ex = match
            cur.execute("UPDATE deposits SET status='approved' WHERE id=?", (did,))
            conn.commit()
            conn.close()
            nb = change_balance_fn(uid, base)
            try:
                await bot.send_message(uid, f"✅ <b>شارژ خودکار کیف پول انجام شد!</b>\n\n💰 مبلغ شارژ: <b>{base:,}</b> تومان\n💳 موجودی فعلی: <b>{nb:,}</b> تومان", parse_mode="HTML")
                await bot.send_message(admin_id, f"⚡ <b>شارژ خودکار پیامکی</b>\n👤 ID: <code>{uid}</code>\n💰 {base:,} تومان (واریزی: {ex:,})", parse_mode="HTML")
            except Exception:
                pass
            return web.json_response({"ok": True, "st": "credited", "id": did})
        conn.commit()
        conn.close()
        return web.json_response({"ok": True, "st": "no_match", "amts": amts})

    app.router.add_post("/sms", handler)
    app.router.add_get("/sms", handler)

    async def pay_page_handler(request):
        tx_id = request.match_info.get("tx_id", "")
        if not tx_id.isdigit():
            return web.Response(text="تراکنش نامعتبر است", status=404)
        conn = sqlite3.connect(db_path)
        row = conn.execute("SELECT amount, receipt_file_id, status FROM deposits WHERE id=?", (int(tx_id),)).fetchone()
        c_num = conn.execute("SELECT value FROM settings WHERE key='card_number'").fetchone()
        c_own = conn.execute("SELECT value FROM settings WHERE key='card_holder'").fetchone()
        conn.close()
        if not row or not str(row[1]).startswith("AUTO_SMS:"):
            return web.Response(text="فاکتور یافت نشد", status=404)
        exact_toman = int(str(row[1]).split(":")[1])
        rial_raw = exact_toman * 10
        card_raw = (c_num[0] if c_num else "6037000000000000").replace(" ", "").replace("-", "")
        card_fmt = " ".join([card_raw[i:i+4] for i in range(0, len(card_raw), 4)])
        owner = c_own[0] if c_own else "مدیریت"
        html = PAY_PAGE.format(
            amount_fmt=f"{rial_raw:,}",
            amount_raw=str(rial_raw),
            card_fmt=card_fmt,
            card_raw=card_raw,
            owner=owner,
            tx_id=tx_id
        )
        return web.Response(text=html, content_type="text/html")

    async def pay_status_handler(request):
        tx_id = request.match_info.get("tx_id", "")
        if not tx_id.isdigit():
            return web.json_response({"paid": False})
        conn = sqlite3.connect(db_path)
        row = conn.execute("SELECT status FROM deposits WHERE id=?", (int(tx_id),)).fetchone()
        conn.close()
        return web.json_response({"paid": bool(row and row[0] == "approved")})

    app.router.add_get("/pay/{tx_id}", pay_page_handler)
    app.router.add_get("/pay_status/{tx_id}", pay_status_handler)

