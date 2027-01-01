"""Modern Standard Arabic for the checks. Edit the word lists here.

Write words with their normal spelling and separate them with an Arabic comma.
"""

import re
import unicodedata

# Signs that writers may add or leave out: diacritics, stretching, text direction.
SIGNS = re.compile(
    "[\u0610-\u061a\u061c\u0640\u064b-\u065f\u0670\u06d6-\u06ed\u200c-\u200f"
    "\u202a-\u202e\u2066-\u2069]"
)
# Arabic digits, percent, decimal and thousands signs, and yeh without dots.
LETTERS = {0x660 + i: str(i) for i in range(10)}
LETTERS |= {0x66A: "%", 0x66B: ".", 0x66C: ",", 0x649: "\u064a"}
# Old one-piece shapes of letters and pairs of letters. The riyal sign is not here.
SHAPES = re.compile("[\ufb50-\ufdfb\ufe70-\ufefc]+")
# Letters joined to the next word: and, so, with, like, for.
AND = "[\u0648\u0641]?"
JOINED = AND + "[\u0628\u0643\u0644]?"


def fold(text):
    """One spelling for matching. Reports keep the text as it was written."""
    text = SHAPES.sub(lambda m: unicodedata.normalize("NFKC", m[0]), text)
    # Doubling the m turns "guaranteed" into "included".
    text = re.sub("(\u0636\u0645)[\u064b-\u0650]*\u0651", "\\1\u0645", text)
    text = SIGNS.sub("", text).translate(LETTERS)
    # A hamza at the end stays, because it separates "start" from "never".
    return re.sub("[\u0623\u0625\u0671](?=\\w)", "\u0627", text)


def words(text):
    return "|".join(re.escape(fold(w.strip())) for w in text.split("،"))


def word(text, before=AND, after=""):
    """Any listed word or phrase as a whole, with the letters joined to it."""
    return rf"(?<!\w){before}(?:{words(text)}){after}(?!\w)"


def then(text):
    return rf"\s(?:{words(text)})(?!\w)"


def near(most):
    """Words between a negation and what it negates. Some start a new thought instead,
    such as "don't worry", "no doubt" and "so we", and end the search."""
    stop = words(
        "نحن، ونحن، فنحن، فإننا، فإن، فهو، فهي، فلدينا، ففريقنا، وفريقنا، لكن، لكننا"
        "، ولكن، ولكننا، داعي، داع، شك، بد، تقلق، تقلقوا، تقلقي، تتردد، تترددوا"
        "، تترددي، تخف، تخافوا، تخافي، تنتظر، تنتظروا، تنتظري"
    )
    return rf"\s(?:(?!(?:{stop})\s)\w+\s){{0,{most}}}?"


def unless(text):
    return rf"(?!\s(?:{words(text)})(?!\w))"


QUESTION = "|".join(
    (
        word("كيف، كيفية، ماذا، بماذا، لماذا، متى، أين، هل، كم، أيهما"),
        word("من أين، إلى أين، إلى متى، منذ متى، حتى متى، عن ماذا، على ماذا"),
        # "What", unless it means before, after, still, unless or approximately.
        word("ما")
        + unless(
            "بعد، قبل، وراء، بين، فوق، عدا، لم، إن، من، زال، زالت، زلت، زلنا، زلتم"
            "، دام، دامت، دمت، دمتم، يلي، يقارب، يقرب، يزيد، لا يقل، شاء"
        )
        + r"\s\w",
        # "Which", unless it means "any".
        word("أي، أية")
        + unless("شخص، أحد، شيء، وقت، مكان، سؤال، أسئلة، استفسار، استفسارات، أن")
        + r"\s\w",
        # "Who" and "from" look the same, so the next word decides.
        word("من")
        + then(
            "هو، هي، هم، هن، نحن، أنتم، أنت، أنا، الذي، التي، الذين، المسؤول"
            "، نخدم، نساعد"
        ),
        word("من")
        + unless("يوم، يومين، يومك، يومكم، يد، يمين، يسار، يناير، يونيو، يوليو")
        + "\\s\u064a\\w\\w",
        # "For whom", unless it means "for anyone who".
        word("لمن") + "(?!\\s(?:\u064a|(?:\u0644\u0627|\u0644\u0645)\\s))\\s\\w",
    )
)

ABOVE = words("أعلاه، أدناه")
PREVIOUS = (
    rf"(?:{words('القسم، الفقرة، الإجابة، الجواب، السؤال، الجدول، الصفحة، الشرح')}"
    rf"|{words('المثال، الخطوة، الخطوات، البند، النقطة، الجزء، الفصل')})"
    rf"\s(?:{words('السابق، السابقة')})"
)
DEPENDS = (
    rf"(?:(?:{words('نعم، لا، أجل، كلا، بلى')})[،,.]?\s+)?\(?(?:"
    + "|".join(
        (
            word("كما، مثلما، حسبما، وفق ما، حسب ما")
            + then(
                "ذكرنا، ذُكر، سبق، ورد، أشرنا، أُشير، أوضحنا، وضّحنا، بيّنا، شرحنا"
                "، قلنا، ناقشنا، أسلفنا، هو مذكور، هو موضّح، هو مبيّن، هو مشروح"
                "، هو وارد"
            ),
            word("كما، مثل، نفس، حسب، وفق")
            + rf"\s(?:\w+\s){{0,3}}?(?:{ABOVE}|{PREVIOUS})(?!\w)",
            word("سبق")
            + then(
                "أن ذكرنا، أن أوضحنا، أن شرحنا، أن أجبنا، أن أشرنا، ذكره، ذكرها"
                "، شرحه، شرحها، توضيحه، توضيحها"
            ),
            word(
                "انظر، انظروا، انظري، راجع، راجعوا، راجعي، اقرأ، اقرؤوا، اقرئي"
                "، ارجع، ارجعوا، ارجعي، عد، عودوا، عودي، يرجى مراجعة"
                "، يرجى الرجوع"
            )
            + rf"\s(?:\w+\s){{0,3}}?(?:{ABOVE}|{PREVIOUS}|{words('ما سبق')})(?!\w)",
        )
    )
    + ")"
)

AMOUNT = (
    r"\d[\d,.]{0,20}\+?\s?"
    rf"(?:(?:{words('ألف، ألفًا، آلاف، مليون، مليونًا، ملايين، مليار، مليارات')})\s)?"
)
# Short forms such as those for the Jordanian dinar and the Saudi riyal.
SHORT = (
    "(?:\u062f\\.\\s?[\u0627\u0623\u0625\u0643\u0628\u0639\u0644\u062a\u062c\u0645]"
    "|\u0631\\.\\s?[\u0633\u0642\u0639\u064a])"
)
PRICE = "|".join(
    (
        AMOUNT
        + rf"(?:{words('دينار، ريال، درهم، دولار، جنيه')})"
        + "(?:\u0627|\u0627\u0646|\u064a\u0646|\u0627\u062a)?(?!\\w)",
        AMOUNT + rf"(?:{words('دنانير، دراهم، يورو، ليرة، ليرات')})(?!\w)",
        rf"\d\s?{SHORT}(?!\w)",
        rf"(?<!\w){SHORT}\.?\s?\d",
    )
)

PEOPLE = words(
    "عميل، عميلًا، عملاء، عملائنا، زبون، زبونًا، زبائن، زبائننا، مستخدم، مستخدمًا"
    "، مستخدمين، مستخدمون، مستخدمينا، شركة، شركات، فريق، فريقًا، فرق، دولة، دول"
    "، بلد، بلدًا، بلدان، تقييم، تقييمًا، تقييمات، مراجعة، مراجعات"
)
NUMBER = "|".join(
    (
        AMOUNT + rf"(?:{words('من')}\s)?(?:\u0627\u0644)?(?:{PEOPLE})(?!\w)",
        word("عدد", AND + "(?:\u0627\u0644)?")
        + rf"\s(?:\u0627\u0644)?(?:{PEOPLE})\s(?:\w+\s){{0,4}}?\d",
        rf"\d\s?(?:{words('بالمئة، بالمائة، في المئة، في المائة، أضعاف، ضعفًا')})(?!\w)",
        # The sign may come first, but "%20" in an English text is not a number.
        "(?<=[\u0621-\u064a]\\s)%\\s?\\d|(?<!\\w)%\\s?\\d[\\d,.]{0,20}\\s[\u0621-\u064a]",
    )
)

MOST = "أفضل، أحسن، أسرع، أرخص، أكبر"
PLACES = (
    "في الأردن، في السعودية، في المملكة، في الإمارات، في قطر، في الكويت، في البحرين"
    "، في عمان، في مصر، في العراق، في فلسطين، في لبنان، في سوريا، في اليمن، في ليبيا"
    "، في تونس، في الجزائر، في المغرب، في السودان، في الخليج، في المنطقة، في العالم"
    "، في الشرق، في الوطن، في البلاد، في السوق، في مجال، في مجاله، في مجالها"
    "، في فئته، في فئتها، على مستوى، عالميًا، عربيًا، محليًا، إقليميًا، أردنيًا، خليجيًا"
    "، من نوعه، من نوعها، بلا منازع"
)
RANKING = "|".join(
    (
        word(
            "الأفضل، الأحسن، الأسرع، الأرخص، الأكبر، الرائد، الرائدة، الأكثر ثقة"
            "، الأكثر موثوقية، الأكثر مبيعًا، الأعلى تقييمًا",
            AND + "[\u0628\u0643]?",
        ),
        # The same word means "better" and "best". It is "best" only before a noun, so
        # skip small words, the joined letters for and, for and with, and the ending
        # of phrases such as "larger in size". These nouns only look like that.
        word(MOST, JOINED)
        + unless(
            "من، في، على، عن، إلى، مع، عند، عندما، بعد، قبل، كل، كلما، حين، حيث، إذا"
            "، لو، ما، مما، هنا، الآن، دون، حتى، خلال، أو، ثم، بل، لا، بين، كما، عبر"
            "، منذ، أكثر، أقل، أيضًا، دائمًا، فقط، لأن"
        )
        + r"\s(?:"
        + words(
            "وكالة، وكالات، وكيل، وكلاء، وجهة، وجهات، وجبة، وجبات، وسيلة، وسائل، وسيط"
            "، وسطاء، ورشة، ورش، وحدة، وحدات، وظيفة، وظائف، واجهة، واجهات، وصفة، وصفات"
            "، لغة، لغات، لوحة، لوحات، لعبة، لاعب، لاعبين، لحوم، لباس، لون، لابتوب"
            "، بنك، بنوك، بوابة، بوابات، بيئة، بديل، بدائل، بطاقة، بطاقات، بيت، بيوت"
            "، بائع، باقة، باقات، برنامج، برامج، برمجية، برمجيات، بطارية، بطاريات"
            "، بضاعة، بضائع، بناء، بث، بيانات، بداية، بن، بيتزا، شاورما، باستا، كاميرا"
            "، هدايا، مزايا، زوايا، مرايا، سينما، دراما، تكنولوجيا"
        )
        + "|(?![\u0648\u0644\u0628]|\\w+\u0627(?!\\w))\\w)",
        word("رائدة، رائد في، رواد في", JOINED),
        word("رقم 1، رقم واحد، الرقم 1، الرقم واحد") + r"(?![.,]\d)",
        word("المرتبة الأولى، المركز الأول، المكانة الأولى", JOINED),
        word("الأول، الأولى، الأوائل") + then(PLACES),
        word(
            "عالمي المستوى، عالمية المستوى، بمستوى عالمي، ذات مستوى عالمي"
            "، بمعايير عالمية، من الطراز العالمي"
        ),
        word("حائز، حائزة، حاصل، حاصلة، فائز، فائزة", AND + "(?:\u0627\u0644)?")
        + "\\s(?:\u0639\u0644\u064a\\s|\u0628)(?:\\w+\\s)?"
        + rf"(?:{words('جائزة، جوائز')})(?!\w)",
    )
)

PROMISE = "|".join(
    (
        word("نضمن، أضمن، يضمن، تضمن", AND + "\u0633?", "(?:\u0647|\u0647\u0627|\u0643\u0645?)?"),
        word("مضمون، مضمونة، مضمونًا، المضمونة", AND + "[\u0628\u0643]?"),
        word("ضمان، ضمانة، ضمانات، الضمان، الضمانات", AND + "[\u0628\u0643]?"),
        word("دائمًا، دومًا، على الدوام"),
        rf"(?<=\s){words('أبدًا')}(?!\w)",
        word("لا، لن، لم")
        + rf"\s(?:\w+\s){{1,6}}?(?:{words('مطلقًا، إطلاقًا')})(?!\w)",
        word("بلا حدود، دون حدود، بدون حدود، غير محدود، غير محدودة، لا محدود"),
        word("لا محدودة، اللامحدود، اللامحدودة، لا حدود له، لا حدود لها"),
        word("مجاني، مجانية، مجانًا", JOINED)
        + then("إلى الأبد، للأبد، مدى الحياة"),
        word("بلا مخاطر، دون مخاطر، بدون مخاطر، بلا مخاطرة، دون مخاطرة"),
        word("بدون مخاطرة، خالٍ من المخاطر، خالية من المخاطر"),
        word("معتمد، معتمدة، المعتمد، المعتمدة، معتمدون، معتمدين", JOINED),
        word("ممتثل، ممتثلة", JOINED),
        word("متوافق مع، متوافقة مع", JOINED)
        + then(
            "معايير، المعايير، لوائح، اللوائح، قانون، القانون، قوانين، القوانين"
            "، أنظمة، الأنظمة، متطلبات، أحكام، الشريعة"
        ),
    )
)

# "The best way" or "the fastest ways", in either word order.
FIRST = words("أفضل، أحسن، أسرع، أرخص")
LAST = words("الأفضل، الأحسن، الأسرع، الأرخص")
WAY = (
    rf"(?:(?:{FIRST})\s(?:{words('طريقة، سبيل')})"
    rf"|(?:{words('الطريقة، السبيل')})\s(?:{LAST}))(?!\w)"
)
WAYS = (
    rf"(?:(?:{FIRST})\s(?:{words('طرق، الطرق، السبل')})"
    rf"|(?:{words('الطرق، السبل')})\s(?:{LAST}))(?!\w)"
)
# Is postponed, late, lost, broken, repeated, cut off or forgotten.
TROUBLE = (
    rf"{AND}(?:{words('ت، ي')})"
    rf"(?:{words('تأجل، تأخر، ضيع، تعطل، تكرر، نقطع، نسى')})\w*"
)
# Common phrases that use the same words without claiming anything. A phrase that could
# also be a claim does not belong here. Missing a claim is worse than listing too much.
IDIOMS = "|".join(
    (
        # As in English, "our app is the best way" stays a claim, and so does a slogan.
        rf"(?<!\w){JOINED}{WAYS}",
        word("ما") + rf"\s(?:(?:{words('هي، هو')})\s)?{WAY}",
        rf"(?<!\w)(?<!^)(?<!{fold('هي')}\s)(?<!{fold('هو')}\s){JOINED}{WAY}",
        rf"^{WAY}(?=.*\s(?:{words('هي، هو، أن، تعتمد، يعتمد')})(?!\w))",
        word("بشكل، بصورة، على نحو") + then(MOST),
        word("من الأفضل، إلى الأفضل، نحو الأفضل، الأفضل أن، الأفضل ألا"),
        word(MOST, JOINED)
        + then(
            "جزء، وقت، الأوقات، لحظة، اللحظات، يوم، شيء، الأشياء، مثال، ممارسة"
            "، ممارسات، الممارسات، نصيحة، النصائح، وجه، حال، شكل، صورة، قدر"
            "، عدد ممكن، التحيات، الأمنيات"
        ),
        word("الأفضل، الأسرع، الأرخص، الأكبر") + "\\s\\w+\u0627(?!\\w)",
        word("الوقت، الجزء، القدر، العدد، التحدي")
        + then("الأفضل، الأسرع، الأرخص، الأكبر"),
        word("رائد، رائدة، رواد، الرائد", JOINED)
        + then("أعمال، الأعمال، فضاء، الفضاء"),
        word(
            "خطوة، سؤال، مثال، جدول، شكل، صفحة، قاعدة، طلب، فاتورة، بند، نسخة، إصدار"
            "، مرحلة، فصل، قسم، درس، وحدة، مادة، تذكرة، مهمة، طابق، غرفة، خيار، يوم"
            "، أسبوع، شهر، عام، ربع، نصف، مرة، فرع، فرعنا، مكتب، مكتبنا، مشروعنا",
            JOINED + "(?:\u0627\u0644)?",
        )
        + then("رقم 1، رقم واحد، الأول، الأولى"),
        word("على") + then("رقم واحد"),
        word("رقم واحد") + then("على الأقل، فقط، لكل"),
        word("اضغط، اضغطوا، أدخل، أدخلوا، اختر، اختاروا، اكتب، اكتبوا")
        + then("الرقم 1، الرقم واحد"),
        # A disclaimer is the opposite of a promise, unless it says "not only".
        word("لا، لن، لم")
        + near(4)
        + rf"(?:{words('نضمن، أضمن، يضمن، تضمن')})"
        + rf"(?!.{{0,120}}\s(?:{words('فقط، فحسب')})(?!\w))\w*",
        word("غير، ليس، ليست")
        + then("مضمون، مضمونة، مضمونًا، مضمونين، معتمد، معتمدة، دائمًا"),
        word("بلا، دون، بدون، لا، لا يوجد، لا توجد، أي") + then("ضمان، ضمانة، ضمانات"),
        word("لا، لن، لم") + near(3) + rf"(?:{words('دائمًا، دومًا')})(?!\w)",
        word("ضمان الجودة، الضمان الاجتماعي، الضمان الصحي", JOINED),
        word("من أجل، بهدف، بغية") + then("ضمان"),
        word("مضمون", AND + "[\u0628\u0643]?") + "\\s\u0627\u0644\\w",
        word("معتمد، معتمدة، المعتمد، المعتمدة", JOINED) + then("على"),
        word("أطباء، مراسلون") + then("بلا حدود"),
        # Everyday trouble, such as repairs that never get done, is not a promise.
        word("لا، لم، لن")
        + rf"\s(?:(?:{words('ت، ي')})(?:{words('نجز، صلح، كتمل، حل، تطابق')})"
        + rf"|(?:{words('تتم، يتم')})\s(?:{words('إنجاز، إصلاح، إكمال، حل')}))"
        + r"\w*"
        + near(4)
        + rf"(?:{words('أبدًا')})(?!\w)",
        rf"(?<!\w){TROUBLE}{near(4)}(?:{words('دائمًا، دومًا')})(?!\w)",
        word("دائمًا، دومًا، دائمًا ما") + rf"\s{TROUBLE}",
        # "Guarantees" and "included" look the same. Only these things include others.
        "(?:^|" + word("كما، قد، ماذا") + r"\s)"
        + word("تضمن")
        + then(
            "المشروع، العمل، الموقع، التطبيق، النظام، البرنامج، الاجتماع، العرض"
            "، التقرير، الكتاب، الحفل، المؤتمر، المعرض، الدليل، المقال، الملف، القسم"
            "، العقد، الاتفاق، التحديث، الإصدار، التصميم، اللقاء، ذلك"
        ),
    )
)

LINKS = {
    fold(x.strip())
    for x in (
        "اضغط هنا، اضغطوا هنا، انقر هنا، انقروا هنا، هنا، من هنا، اقرأ المزيد"
        "، اقرؤوا المزيد، قراءة المزيد، اعرف المزيد، اعرفوا المزيد، معرفة المزيد"
        "، لمعرفة المزيد، تعرّف على المزيد، تعرّفوا على المزيد، المزيد، للمزيد"
        "، رابط، الرابط"
    ).split("،")
}
NEGATIVE = AND + f"(?:{words('لا، ليس، ليست، لن، لم، غير، دون، بدون، بلا')})"
