import aiohttp, random, string, time, re
from urllib.parse import urlparse

def gen_creds(custom_user=None, prefix="panel"):
    if custom_user:
        clean_u = re.sub(r'[^a-zA-Z0-9_]', '', custom_user)
        username = clean_u if len(clean_u) >= 3 else f"{prefix}_{''.join(random.choices(string.digits, k=5))}"
    else:
        username = f"{prefix}_{''.join(random.choices(string.digits, k=5))}"
    
    letters = ''.join(random.choices(string.ascii_letters, k=9))
    digits = ''.join(random.choices(string.digits, k=3))
    specials = ''.join(random.choices("@#$!", k=2))
    raw_pass = list(letters + digits + specials)
    random.shuffle(raw_pass)
    password = ''.join(raw_pass)
    return username, password

def clean_root_url(raw_url):
    parsed = urlparse(raw_url.strip())
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return raw_url.rstrip("/").replace("/dashboard", "")

async def get_panel_token(session, root_url, sudo_user, sudo_pass):
    last_err = ""
    for url in (f"{root_url}/api/admins/token", f"{root_url}/api/admin/token"):
        try:
            resp = await session.post(url, data={"username": sudo_user, "password": sudo_pass})
            if resp.status == 200:
                tdata = await resp.json()
                tok = tdata.get("access_token")
                if tok:
                    return tok, ""
            else:
                last_err = f"{resp.status}: {await resp.text()}"
        except Exception as e:
            last_err = str(e)
    return None, last_err

async def ping_panel_connection(base_url, sudo_user, sudo_pass):
    root_url = clean_root_url(base_url)
    t0 = time.monotonic()
    connector = aiohttp.TCPConnector(ssl=False)
    timeout = aiohttp.ClientTimeout(total=8)
    try:
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            tok, err = await get_panel_token(session, root_url, sudo_user, sudo_pass)
            ms = int((time.monotonic() - t0) * 1000)
            if tok:
                return True, f"✅ اتصال موفق به پنل!\n⏱ پینگ API: {ms} ms"
            return False, f"❌ سرور در دسترس است ({ms} ms) اما ورود ناموفق بود:\n{err[:100]}"
    except Exception as e:
        return False, f"❌ عدم ارتباط با سرور پنل:\n{str(e)[:100]}"

async def create_reseller_admin(panel_type, base_url, sudo_user, sudo_pass, days=0, hours=0, volume_gb=0, user_limit=0, custom_username=None):
    root_url = clean_root_url(base_url)
    new_user, new_pass = gen_creds(custom_username, "panel")
    
    data_limit_bytes = int(volume_gb) * (1024 ** 3) if int(volume_gb) > 0 else None
    max_users = int(user_limit) if int(user_limit) > 0 else None
    total_sec = (int(days) * 86400) + (int(hours) * 3600)
    expire_ts = int(time.time()) + total_sec if total_sec > 0 else None

    connector = aiohttp.TCPConnector(ssl=False)
    async with aiohttp.ClientSession(connector=connector) as session:
        access_token, last_err = await get_panel_token(session, root_url, sudo_user, sudo_pass)
        if not access_token:
            return False, f"خطا در ورود به API پنل:\n{last_err}"

        headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}

        operator_roles = []
        for r_url in (f"{root_url}/api/roles", f"{root_url}/api/admin/roles", f"{root_url}/api/role"):
            try:
                r_resp = await session.get(r_url, headers=headers)
                if r_resp.status == 200:
                    rdata = await r_resp.json()
                    rlist = rdata if isinstance(rdata, list) else rdata.get("roles", rdata.get("items", []))
                    for item in rlist:
                        if isinstance(item, dict) and "id" in item:
                            rname = str(item.get("name", "")).lower()
                            if "operator" in rname or "اپراتور" in rname or "reseller" in rname:
                                operator_roles.insert(0, item["id"])
                            elif rname not in ("sudo", "owner", "superadmin", "administrator", "admin"):
                                operator_roles.append(item["id"])
                    if operator_roles:
                        break
            except Exception:
                pass

        candidate_roles = list(dict.fromkeys(operator_roles + [3, 4, 2, 1]))
        create_url = f"{root_url}/api/admin"

        for rid in candidate_roles:
            payload = {
                "username": new_user,
                "password": new_pass,
                "role_id": rid,
                "is_sudo": False,
                "telegram_id": None,
                "discord_webhook": None
            }
            if data_limit_bytes is not None:
                payload["data_limit"] = data_limit_bytes
            if max_users is not None:
                payload["users_limit"] = max_users
                payload["max_users"] = max_users
            if expire_ts is not None:
                payload["expire"] = expire_ts

            resp = await session.post(create_url, json=payload, headers=headers)
            if resp.status in (200, 201):
                return True, {"username": new_user, "password": new_pass}
            if resp.status == 409:
                return False, "این نام کاربری قبلاً در پنل ثبت شده است! نام دیگری انتخاب کنید."
            
            err_body = await resp.text()
            last_err = f"role_id={rid} -> {resp.status}: {err_body}"
            if "role" not in err_body.lower():
                break

        return False, f"خطا در ساخت اوپراتور:\n{last_err}"

async def get_reseller_info(base_url, sudo_user, sudo_pass, target_username):
    root_url = clean_root_url(base_url)
    connector = aiohttp.TCPConnector(ssl=False)
    async with aiohttp.ClientSession(connector=connector) as session:
        access_token, err = await get_panel_token(session, root_url, sudo_user, sudo_pass)
        if not access_token:
            return False, f"AUTH_ERR: {err}"
        headers = {"Authorization": f"Bearer {access_token}"}

        def _parse_admin(d):
            d_limit = d.get("data_limit") or 0
            d_used = d.get("used_traffic") or d.get("data_used") or 0
            st_val = str(d.get("status", "")).lower()
            is_dis = bool(
                d.get("is_disabled") is True
                or d.get("disabled") is True
                or d.get("is_active") is False
                or d.get("active") is False
                or st_val in ("disabled", "inactive", "off", "banned")
            )
            return {
                "total_gb": round(d_limit / (1024 ** 3), 2) if d_limit else 0,
                "used_gb": round(d_used / (1024 ** 3), 2),
                "is_disabled": is_dis
            }

        for ep in (f"{root_url}/api/admin/{target_username}", f"{root_url}/api/admins/{target_username}"):
            resp = await session.get(ep, headers=headers)
            if resp.status == 200:
                return True, _parse_admin(await resp.json())

        list_resp = await session.get(f"{root_url}/api/admins", headers=headers)
        if list_resp.status == 200:
            ldata = await list_resp.json()
            items = ldata if isinstance(ldata, list) else ldata.get("admins", ldata.get("items", []))
            for item in items:
                if isinstance(item, dict) and item.get("username") == target_username:
                    return True, _parse_admin(item)
            return False, "NOT_FOUND_IN_PANEL"

        return False, f"API_ERR ({list_resp.status})"

async def modify_reseller_volume(base_url, sudo_user, sudo_pass, target_username, delta_gb):
    root_url = clean_root_url(base_url)
    connector = aiohttp.TCPConnector(ssl=False)
    async with aiohttp.ClientSession(connector=connector) as session:
        access_token, err = await get_panel_token(session, root_url, sudo_user, sudo_pass)
        if not access_token:
            return False, err
        headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
        g_resp = await session.get(f"{root_url}/api/admin/{target_username}", headers=headers)
        if g_resp.status != 200:
            return False, "اوپراتور در پنل یافت نشد."
        adata = await g_resp.json()
        cur_bytes = adata.get("data_limit") or 0
        new_bytes = max(0, cur_bytes + int(delta_gb * (1024 ** 3)))
        resp = await session.put(f"{root_url}/api/admin/{target_username}", json={"data_limit": new_bytes, "is_disabled": False, "password": None}, headers=headers)
        if resp.status in (200, 201):
            return True, round(new_bytes / (1024 ** 3), 2)
        return False, f"خطا ({resp.status}): {await resp.text()}"

async def set_reseller_ban(base_url, sudo_user, sudo_pass, target_username, ban_state: bool):
    root_url = clean_root_url(base_url)
    connector = aiohttp.TCPConnector(ssl=False)
    async with aiohttp.ClientSession(connector=connector) as session:
        access_token, err = await get_panel_token(session, root_url, sudo_user, sudo_pass)
        if not access_token:
            return False, err
        headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
        payload = {
            "is_disabled": ban_state,
            "is_active": not ban_state,
            "status": "disabled" if ban_state else "active",
            "password": None
        }
        for ep in (f"{root_url}/api/admin/{target_username}", f"{root_url}/api/admins/{target_username}"):
            resp = await session.put(ep, json=payload, headers=headers)
            if resp.status in (200, 201):
                return True, ""
        return False, "FAILED"

async def disable_reseller_admin(base_url, sudo_user, sudo_pass, target_username):
    if not target_username:
        return False
    root_url = clean_root_url(base_url)
    connector = aiohttp.TCPConnector(ssl=False)
    async with aiohttp.ClientSession(connector=connector) as session:
        access_token, _ = await get_panel_token(session, root_url, sudo_user, sudo_pass)
        if not access_token:
            return False
        headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
        r1 = await session.put(f"{root_url}/api/admin/{target_username}", json={"is_disabled": True, "password": None}, headers=headers)
        if r1.status in (200, 204):
            return True
        r2 = await session.delete(f"{root_url}/api/admin/{target_username}", headers=headers)
        return r2.status in (200, 204)

async def delete_reseller_admin_hard(base_url, sudo_user, sudo_pass, target_username):
    if not target_username:
        return False
    root_url = clean_root_url(base_url)
    connector = aiohttp.TCPConnector(ssl=False)
    async with aiohttp.ClientSession(connector=connector) as session:
        access_token, _ = await get_panel_token(session, root_url, sudo_user, sudo_pass)
        if not access_token:
            return False
        headers = {"Authorization": f"Bearer {access_token}"}
        r = await session.delete(f"{root_url}/api/admin/{target_username}", headers=headers)
        return r.status in (200, 204, 404)

async def create_test_sub_user(base_url, sudo_user, sudo_pass, hours=24, volume_gb=1, custom_username=None):
    root_url = clean_root_url(base_url)
    new_user, _ = gen_creds(custom_username, "test")
    data_limit_bytes = int(volume_gb) * (1024 ** 3) if int(volume_gb) > 0 else 0
    total_sec = int(hours) * 3600
    expire_ts = int(time.time()) + total_sec if total_sec > 0 else 0

    connector = aiohttp.TCPConnector(ssl=False)
    async with aiohttp.ClientSession(connector=connector) as session:
        access_token, last_err = await get_panel_token(session, root_url, sudo_user, sudo_pass)
        if not access_token:
            return False, f"خطا در ورود به API پنل:\n{last_err}"

        headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}

        inbounds_map = {}
        group_ids = []
        try:
            g_resp = await session.get(f"{root_url}/api/groups", headers=headers)
            if g_resp.status == 200:
                gdata = await g_resp.json()
                glist = gdata if isinstance(gdata, list) else gdata.get("groups", gdata.get("items", []))
                group_ids = [g["id"] for g in glist if isinstance(g, dict) and "id" in g]
        except Exception:
            pass

        try:
            i_resp = await session.get(f"{root_url}/api/inbounds", headers=headers)
            if i_resp.status == 200:
                idata = await i_resp.json()
                if isinstance(idata, dict):
                    for proto, items in idata.items():
                        if isinstance(items, list):
                            inbounds_map[proto] = [x.get("tag") for x in items if isinstance(x, dict) and x.get("tag")]
        except Exception:
            pass

        payload_pg = {
            "username": new_user,
            "data_limit": data_limit_bytes,
            "expire": expire_ts,
            "status": "active",
            "note": "Test Bot"
        }
        if group_ids:
            payload_pg["group_ids"] = group_ids
        if inbounds_map:
            payload_pg["inbounds"] = inbounds_map
            payload_pg["proxies"] = {k: {} for k in inbounds_map.keys()}

        payload_min = {
            "username": new_user,
            "data_limit": data_limit_bytes,
            "expire": expire_ts
        }

        for pld in (payload_pg, payload_min):
            resp = await session.post(f"{root_url}/api/user", json=pld, headers=headers)
            if resp.status in (200, 201):
                udata = await resp.json()
                sub_url = udata.get("subscription_url") or udata.get("sub_url") or ""
                if sub_url and sub_url.startswith("/"):
                    sub_url = f"{root_url}{sub_url}"
                if not sub_url and udata.get("token"):
                    sub_url = f"{root_url}/sub/{udata['token']}"
                if not sub_url:
                    sub_url = f"{root_url}/sub/{new_user}"
                return True, {"username": new_user, "sub_url": sub_url}
            if resp.status == 409:
                return False, "این نام کاربری قبلاً وجود دارد! نام دیگری وارد کنید."
            last_err = f"{resp.status}: {await resp.text()}"

        return False, f"خطا در ساخت اکانت تست:\n{last_err}"

async def renew_reseller_admin(base_url, sudo_user, sudo_pass, target_username, add_days=0, add_volume_gb=0, add_user_limit=0):
    if not target_username:
        return False, "نام کاربری اوپراتور ثبت نشده است."
    root_url = clean_root_url(base_url)
    connector = aiohttp.TCPConnector(ssl=False)
    async with aiohttp.ClientSession(connector=connector) as session:
        access_token, last_err = await get_panel_token(session, root_url, sudo_user, sudo_pass)
        if not access_token:
            return False, f"خطا در ورود به API پنل:\n{last_err}"

        headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}

        cur_data_limit = 0
        cur_users_limit = 0
        cur_expire = 0
        try:
            g_resp = await session.get(f"{root_url}/api/admin/{target_username}", headers=headers)
            if g_resp.status == 200:
                adata = await g_resp.json()
                cur_data_limit = adata.get("data_limit") or 0
                cur_users_limit = adata.get("users_limit") or adata.get("max_users") or 0
                cur_expire = adata.get("expire") or 0
        except Exception:
            pass

        now_ts = int(time.time())
        base_exp = cur_expire if cur_expire > now_ts else now_ts
        new_expire = base_exp + (int(add_days) * 86400) if int(add_days) > 0 else None

        if int(add_volume_gb) == 0 and int(add_user_limit) > 0:
            new_data_limit = None
            new_users_limit = int(add_user_limit)
        elif int(add_volume_gb) > 0 and int(add_user_limit) == 0:
            new_data_limit = cur_data_limit + (int(add_volume_gb) * (1024 ** 3))
            new_users_limit = None
        else:
            new_data_limit = (cur_data_limit + (int(add_volume_gb) * (1024 ** 3))) if int(add_volume_gb) > 0 else None
            new_users_limit = (cur_users_limit + int(add_user_limit)) if int(add_user_limit) > 0 else None

        payload = {
            "is_disabled": False,
            "password": None,
            "data_limit": new_data_limit,
            "users_limit": new_users_limit,
            "max_users": new_users_limit
        }
        if new_expire is not None:
            payload["expire"] = new_expire

        resp = await session.put(f"{root_url}/api/admin/{target_username}", json=payload, headers=headers)
        if resp.status in (200, 201):
            return True, {"new_expire": new_expire or 0}
        return False, f"خطا در تمدید/تبدیل اوپراتور ({resp.status}): {await resp.text()}"

async def change_reseller_password(base_url, sudo_user, sudo_pass, target_username, new_password):
    root_url = clean_root_url(base_url)
    connector = aiohttp.TCPConnector(ssl=False)
    async with aiohttp.ClientSession(connector=connector) as session:
        access_token, _ = await get_panel_token(session, root_url, sudo_user, sudo_pass)
        if not access_token:
            return False, "خطا در اتصال به پنل"
        headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
        resp = await session.put(f"{root_url}/api/admin/{target_username}", json={"password": new_password}, headers=headers)
        if resp.status in (200, 201):
            return True, "رمز عبور با موفقیت تغییر کرد."
        return False, f"خطا ({resp.status}): {await resp.text()}"
