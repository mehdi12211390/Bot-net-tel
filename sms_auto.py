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
