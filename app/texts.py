"""Все сообщения бота на русском и узбекском."""
from datetime import date
from html import escape

MONTHS = {
    "ru": "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split(),
    "uz": "yanvar fevral mart aprel may iyun iyul avgust sentabr oktabr noyabr dekabr".split(),
}

T = {
    "ru": {
        "hello_owner": "Здравствуйте! Здесь ваши квартиры, арендаторы и оплаты. Нажмите кнопку, чтобы открыть.",
        "hello_tenant": "Здравствуйте! Здесь видно дату оплаты, договор и счета за коммуналку.",
        "share": "Чтобы найти вашу квартиру, нужен номер телефона. Нажмите кнопку внизу.",
        "share_btn": "Отправить мой номер",
        "own_contact": "Нужен именно ваш номер. Нажмите кнопку «Отправить мой номер».",
        "not_found": "Номер +{phone} не привязан к квартире. Попросите хозяина указать этот номер в договоре, затем нажмите /start.",
        "linked": "Готово, квартира подключена: <b>{flat}</b>.",
        "next": "Следующая оплата {date}: <b>{sum}</b>.",
        "open": "Открыть",
        "lang_ok": "Язык: русский",
        "unknown": "Нажмите кнопку, чтобы открыть приложение.",
        "owner_linked": "<b>{name}</b> подключился к боту.\nКвартира: {flat}",
        "claim": "<b>{name}</b> сообщает об оплате: <b>{sum}</b>\nКвартира: {flat}\nДеньги пришли?",
        "claim_yes": "Получил всё", "claim_part": "Другая сумма", "claim_no": "Не получил",
        "claim_done": "Записал: получено {sum}.",
        "claim_refused": "Отметил: деньги не получены.",
        "claim_old": "Эта оплата уже обработана.",
        "claim_sent": "Сообщили хозяину. Он подтвердит, когда получит деньги.",
        "claim_wait": "Вы уже сообщили об оплате, ждём подтверждения хозяина.",
        "claim_none": "Сейчас платить не нужно.",
        "paid": "Оплата получена: <b>{sum}</b>.",
        "still_debt": "Осталось доплатить <b>{sum}</b>.",
        "refused": "Хозяин пока не получил оплату {sum}. Свяжитесь с ним, пожалуйста.",
        "soon": "Через {days} оплата аренды: <b>{sum}</b>, {date}.\nКвартира: {flat}",
        "today": "Сегодня день оплаты аренды: <b>{sum}</b>.\nКвартира: {flat}",
        "overdue": "Аренда не оплачена: <b>{sum}</b>. Просрочка {days}.\nКвартира: {flat}",
        "i_paid": "Я оплатил",
        "contract": "Договор аренды заканчивается {date}, осталось {days}.\nКвартира: {flat}",
        "contract_today": "Договор аренды заканчивается сегодня.\nКвартира: {flat}",
        "ask_renew": "Спросить о продлении",
        "renew_owner": "<b>{name}</b> хочет продлить договор.\nКвартира: {flat}, договор до {date}",
        "renew_sent": "Хозяин получил ваш вопрос о продлении.",
        "renewed": "Договор обновлён.\nКвартира: {flat}\nСрок: {until}\nОплата: {sum} в месяц",
        "open_ended": "бессрочно",
        "ended": "Аренда завершена, квартира <b>{flat}</b> отключена от бота. Спасибо!",
        "msg": "Сообщение от <b>{name}</b>, +{phone}\nКвартира: {flat}\n\n{text}",
        "broken": "Поломка! Сообщает <b>{name}</b>, +{phone}\nКвартира: {flat}\n\n{text}",
        "d_title": "<b>Сводка на {date}</b>",
        "d_calm": "На сегодня всё спокойно: просрочек и срочных дел нет.",
        "d_claims": "Ждут вашего подтверждения",
        "d_overdue": "Просрочка", "d_today": "Платят сегодня", "d_soon": "Скоро оплата",
        "d_contracts": "Заканчивается договор", "d_reg": "Заканчивается регистрация договора",
        "d_free": "Свободные квартиры", "d_debt": "Всего вам должны за аренду",
        "expired": "закончился {date}", "till": "до {date}, осталось {days}", "last_day": "сегодня последний день",
        "left_flat": "съехал", "no_name": "Без имени", "row": "{name}, {flat}", "flat_row": "{flat}",
        "d_tasks": "Дела", "d_loans": "Долги с людьми", "d_bills": "Долги за коммуналку", "bill_electricity": "свет", "not_done": "ещё не сделано",
        "lent_due": "{name} должен вернуть {sum} {date}", "borrowed_due": "Вы должны вернуть: {name}, {sum} {date}",
        "remind": "<b>{text}</b>", "remind_flat": "<b>{text}</b>\nКвартира: {flat}",
        "r_done": "Сделано", "r_hour": "Через час", "r_day": "Завтра", "r_ok": "Отмечено.", "r_later": "Напомню {when}.", "r_old": "Это напоминание уже закрыто.",
        "heard": "Услышал: «{text}»", "say": "Прослушать", "right": "Верно", "wrong": "Отменить",
        "ai_off": "Помощник пока не подключён. Откройте приложение, там всё можно записать вручную.", "ai_key": "Ключ помощника не подходит. Нужен программист.", "ai_money": "На счёте помощника закончились деньги. Нужно пополнить баланс.", "ai_busy": "Помощник сейчас не отвечает. Попробуйте через минуту.", "ai_limit": "На сегодня вопросов достаточно, лимит исчерпан. Завтра помощник снова ответит.", "ai_silent": "Не расслышал. Скажите ещё раз, чуть громче.", "ai_long": "Голосовое длиннее двух минут. Скажите короче.", "ai_unsure": "Не уверен в цифрах. Посмотрите, пожалуйста, в разделе «Деньги».",
        "dr_yes": "Готово, записал.", "dr_no": "Отменил, ничего не записано.", "dr_old": "Это уже неактуально.", "dr_fail": "Не получилось записать: данные изменились или время прошло. Попробуйте ещё раз.",
        "dr_reminder": "Напоминание: {text}\n{when}", "dr_in": "Приход: {sum}\n{what}", "dr_out": "Расход: {sum}\n{what}", "dr_lent": "Дали в долг: {name}, {sum}", "dr_borrowed": "Взяли в долг: {name}, {sum}", "dr_due": "вернуть до {date}", "dr_back_lent": "{name} вернул вам {sum}", "dr_back_borrowed": "Вы вернули: {name}, {sum}", "dr_rent": "Получена аренда: {sum}\n{name}, {flat}",
        "rep_week": "каждую неделю", "rep_month": "каждый месяц", "rep_year": "каждый год",
        "cat_salary": "Зарплата, пенсия", "cat_sale": "Продажа", "cat_repair": "Ремонт", "cat_utility": "Коммуналка", "cat_tax": "Налоги", "cat_furniture": "Мебель, техника", "cat_family": "Семья и дом", "cat_transport": "Транспорт", "cat_other": "Другое",
        "app_btn": "Приложение на телефон", "app_file": "Приложение для телефона Android. Нажмите на файл и установите его.", "app_copy": "Скопировать код", "app_new": "Новый код",
        "app_code": "Откройте приложение и введите код:\n\n<b>{code}</b>\n\nОн подходит один раз и действует 10 минут. Никому его не передавайте.\nДля iPhone и компьютера: откройте {url} в браузере и введите там этот же код.",
        "app_in": "Выполнен вход в приложение: <b>{name}</b>.\nЕсли это не вы, нажмите кнопку.", "app_off": "Отключить это устройство", "app_offed": "Устройство отключено.",
        "usd": "$", "uzs": "сум",
    },
    "uz": {
        "hello_owner": "Assalomu alaykum! Bu yerda kvartiralaringiz, ijarachilar va to‘lovlar. Ochish uchun tugmani bosing.",
        "hello_tenant": "Assalomu alaykum! Bu yerda to‘lov sanasi, shartnoma va kommunal hisob raqamlari ko‘rinadi.",
        "share": "Kvartirangizni topish uchun telefon raqamingiz kerak. Pastdagi tugmani bosing.",
        "share_btn": "Raqamimni yuborish",
        "own_contact": "Aynan sizning raqamingiz kerak. «Raqamimni yuborish» tugmasini bosing.",
        "not_found": "+{phone} raqami kvartiraga bog‘lanmagan. Uy egasidan shartnomada shu raqamni ko‘rsatishini so‘rang, keyin /start ni bosing.",
        "linked": "Tayyor, kvartira ulandi: <b>{flat}</b>.",
        "next": "Keyingi to‘lov {date}: <b>{sum}</b>.",
        "open": "Ochish",
        "lang_ok": "Til: o‘zbekcha",
        "unknown": "Ilovani ochish uchun tugmani bosing.",
        "owner_linked": "<b>{name}</b> botga ulandi.\nKvartira: {flat}",
        "claim": "<b>{name}</b> to‘lov qilganini aytdi: <b>{sum}</b>\nKvartira: {flat}\nPul keldimi?",
        "claim_yes": "Hammasini oldim", "claim_part": "Boshqa summa", "claim_no": "Olmadim",
        "claim_done": "Yozildi: {sum} olindi.",
        "claim_refused": "Belgilandi: pul olinmagan.",
        "claim_old": "Bu to‘lov allaqachon ko‘rib chiqilgan.",
        "claim_sent": "Uy egasiga xabar berdik. Pulni olgach, tasdiqlaydi.",
        "claim_wait": "To‘lov haqida xabar bergansiz, uy egasining tasdig‘ini kutyapmiz.",
        "claim_none": "Hozir to‘lash shart emas.",
        "paid": "To‘lov qabul qilindi: <b>{sum}</b>.",
        "still_debt": "Yana <b>{sum}</b> to‘lash kerak.",
        "refused": "Uy egasi {sum} to‘lovni hali olmagan. Iltimos, u bilan bog‘laning.",
        "soon": "Ijara to‘loviga {days} qoldi: <b>{sum}</b>, {date}.\nKvartira: {flat}",
        "today": "Bugun ijara to‘lovi kuni: <b>{sum}</b>.\nKvartira: {flat}",
        "overdue": "Ijara to‘lanmagan: <b>{sum}</b>. Kechikish: {days}.\nKvartira: {flat}",
        "i_paid": "Men to‘ladim",
        "contract": "Ijara shartnomasi {date} kuni tugaydi, {days} qoldi.\nKvartira: {flat}",
        "contract_today": "Ijara shartnomasi bugun tugaydi.\nKvartira: {flat}",
        "ask_renew": "Uzaytirishni so‘rash",
        "renew_owner": "<b>{name}</b> shartnomani uzaytirmoqchi.\nKvartira: {flat}, shartnoma muddati: {date}",
        "renew_sent": "Uzaytirish haqidagi savolingiz uy egasiga yetkazildi.",
        "renewed": "Shartnoma yangilandi.\nKvartira: {flat}\nMuddati: {until}\nTo‘lov: oyiga {sum}",
        "open_ended": "muddatsiz",
        "ended": "Ijara tugadi, <b>{flat}</b> kvartirasi botdan uzildi. Rahmat!",
        "msg": "<b>{name}</b> xabar yubordi, +{phone}\nKvartira: {flat}\n\n{text}",
        "broken": "Nosozlik! <b>{name}</b> xabar berdi, +{phone}\nKvartira: {flat}\n\n{text}",
        "d_title": "<b>{date} uchun hisobot</b>",
        "d_calm": "Bugun hammasi joyida: kechikish va shoshilinch ishlar yo‘q.",
        "d_claims": "Tasdig‘ingizni kutmoqda",
        "d_overdue": "Kechikkan to‘lovlar", "d_today": "Bugun to‘laydi", "d_soon": "Yaqinda to‘lov",
        "d_contracts": "Shartnoma tugayapti", "d_reg": "Shartnoma ro‘yxati tugayapti",
        "d_free": "Bo‘sh kvartiralar", "d_debt": "Ijara bo‘yicha sizga jami qarz",
        "expired": "{date} kuni tugagan", "till": "{date} gacha, {days} qoldi", "last_day": "bugun oxirgi kun",
        "left_flat": "ko‘chib ketgan", "no_name": "Ismsiz", "row": "{name}, {flat}", "flat_row": "{flat}",
        "d_tasks": "Ishlar", "d_loans": "Odamlar bilan qarzlar", "d_bills": "Kommunal qarzlar", "bill_electricity": "elektr", "not_done": "hali bajarilmagan",
        "lent_due": "{name} qaytarishi kerak: {sum}, {date}", "borrowed_due": "Siz qaytarishingiz kerak: {name}, {sum}, {date}",
        "remind": "<b>{text}</b>", "remind_flat": "<b>{text}</b>\nKvartira: {flat}",
        "r_done": "Bajarildi", "r_hour": "Bir soatdan keyin", "r_day": "Ertaga", "r_ok": "Belgilandi.", "r_later": "Eslataman: {when}.", "r_old": "Bu eslatma allaqachon yopilgan.",
        "heard": "Eshitdim: «{text}»", "say": "Tinglash", "right": "To‘g‘ri", "wrong": "Bekor qilish",
        "ai_off": "Yordamchi hali ulanmagan. Ilovani oching, u yerda hammasini qo‘lda yozish mumkin.", "ai_key": "Yordamchi kaliti mos emas. Dasturchi kerak.", "ai_money": "Yordamchi hisobida pul tugadi. Balansni to‘ldirish kerak.", "ai_busy": "Yordamchi hozir javob bermayapti. Bir daqiqadan keyin urining.", "ai_limit": "Bugungi savollar soni tugadi. Ertaga yana javob beradi.", "ai_silent": "Eshitolmadim. Yana bir marta, balandroq ayting.", "ai_long": "Ovozli xabar ikki daqiqadan uzun. Qisqaroq ayting.", "ai_unsure": "Raqamlarga ishonchim komil emas. Iltimos, «Pul» bo‘limiga qarang.",
        "dr_yes": "Tayyor, yozib qo‘ydim.", "dr_no": "Bekor qilindi, hech narsa yozilmadi.", "dr_old": "Bu endi dolzarb emas.", "dr_fail": "Yozib bo‘lmadi: ma’lumot o‘zgargan yoki vaqt o‘tgan. Qayta urining.",
        "dr_reminder": "Eslatma: {text}\n{when}", "dr_in": "Kirim: {sum}\n{what}", "dr_out": "Chiqim: {sum}\n{what}", "dr_lent": "Qarz berdingiz: {name}, {sum}", "dr_borrowed": "Qarz oldingiz: {name}, {sum}", "dr_due": "qaytarish muddati {date}", "dr_back_lent": "{name} sizga {sum} qaytardi", "dr_back_borrowed": "Siz qaytardingiz: {name}, {sum}", "dr_rent": "Ijara olindi: {sum}\n{name}, {flat}",
        "rep_week": "har hafta", "rep_month": "har oy", "rep_year": "har yili",
        "cat_salary": "Oylik, pensiya", "cat_sale": "Sotuv", "cat_repair": "Ta’mirlash", "cat_utility": "Kommunal", "cat_tax": "Soliqlar", "cat_furniture": "Mebel, texnika", "cat_family": "Oila va uy", "cat_transport": "Transport", "cat_other": "Boshqa",
        "app_btn": "Telefon uchun ilova", "app_file": "Android telefon uchun ilova. Faylni bosing va o‘rnating.", "app_copy": "Koddan nusxa olish", "app_new": "Yangi kod",
        "app_code": "Ilovani oching va kodni kiriting:\n\n<b>{code}</b>\n\nKod bir marta ishlaydi va 10 daqiqa amal qiladi. Uni hech kimga bermang.\niPhone va kompyuter uchun: {url} sahifasini brauzerda oching va shu kodni kiriting.",
        "app_in": "Ilovaga kirildi: <b>{name}</b>.\nBu siz bo‘lmasangiz, tugmani bosing.", "app_off": "Bu qurilmani uzish", "app_offed": "Qurilma uzildi.",
        "usd": "$", "uzs": "so‘m",
    },
}


def plain(lang: str, key: str, **kw) -> str:
    """Без экранирования: для приложения и базы."""
    return T.get(lang, T["ru"])[key].format(**kw)


def t(lang: str, key: str, **kw) -> str:
    """Подставляемые значения экранируются: имя с символом < не сломает сообщение."""
    text = T.get(lang, T["ru"])[key]
    return text.format(**{k: escape(str(v), quote=False) for k, v in kw.items()}) if kw else text


def money(amount: int, currency: str, lang: str) -> str:
    return f"{amount:,}".replace(",", "\u00a0") + "\u00a0" + T[lang]["usd" if currency == "USD" else "uzs"]


def day(d: date, lang: str, today: date | None = None) -> str:
    m = MONTHS[lang][d.month - 1]
    other_year = today is None or d.year != today.year
    if lang == "uz":
        return (f"{d.year}-yil " if other_year else "") + f"{d.day}-{m}"
    return f"{d.day} {m}" + (f" {d.year}" if other_year else "")


def days(n: int, lang: str) -> str:
    if lang == "uz":
        return f"{n} kun"
    if n % 10 == 1 and n % 100 != 11:
        return f"{n} день"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return f"{n} дня"
    return f"{n} дней"
