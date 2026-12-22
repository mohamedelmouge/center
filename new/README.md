# center — برنامج إدارة السنتر

نظام إدارة سنتر تعليمي: لوحة إدارة على الويب + تطبيق أندرويد للمدير والمساعد + بوابة الطالب.
قاعدة بيانات واحدة، وكل شاشة في مكانها.

## التشغيل

```
run_windows.bat        ويندوز: يعمل بيئة بايثون، يثبّت Django، يعمل الجداول، ويشغّل السيرفر
./run.sh               لينكس/ماك
```

ثم افتح `http://127.0.0.1:8000` — أول مرة تظهر صفحة أول تشغيل لإنشاء حساب الإدارة.

## الشكل

```
smart_center_app/        إعدادات المشروع (كل همّ في ملف) + تجميع الروابط
center/                  التطبيق الأساسي: جداول قاعدة البيانات وقواعدها المشتركة
  models/                جدول لكل ملف: center, groups, students, money, attendance, exams,
                         videos, notices, tokens, devices, people, choices
  migrations/            تاريخ قاعدة البيانات كما هو من نسخة 3.0 (0001–0015)
  access/                الأدوار وحرّاس الصفحات (roles.py, guards.py)
  context/               قوائم التنقل ووسم الصفحة النشطة
  services/              حسابات مشتركة: تواريخ، تنسيق، مدرسة، أكواد، عدّادات
  demo/                  بيانات تجريبية
  templates/center/      الهيكل المشترك: base.html وبطاقات الدخول
  static/center/         base.css وملفات CSS لكل مكوّن
api/                     طبقة JSON المشتركة: ردود، توكنات، CORS
barcode/                 باركود Code128 و QR (توليد ورسم)
groupe/                  المجموعات والمواعيد: القواعد والنماذج
attendance/              الحضور: التسجيل، المسح، التعويض، مزامنة المسح
payment/                 الاشتراك والتحصيل الشهري
money/                   المصروفات والإيرادات والصافي
exam/                    الامتحانات والدرجات
video/                   الفيديوهات: يوتيوب غير مدرج، صلاحية تشغيل موقّعة، رفع على يوتيوب
report/                  أرقام التقارير: النسب، الترتيب، مستحقات المدرسين
manager/                 المدير — تطبيق بداخله تطبيقات فرعية لكل شاشة:
  dashboard/ attendance/ students/ groups/ exams/ payments/ money/ teachers/
  assistants/ accounts/ reports/ cards/ videos/ settings/ devices/ apps/
  app/                   واجهة JSON لتطبيق المدير على الأندرويد
assistant/               المساعد: shifts/ notices/ app/
parent/                  ولي الأمر: home/ attendance/ payments/ grades/ notices/ app/
comments/                تعليقات أولياء الأمور على السجلات ورد السنتر
announcement/            الإعلانات: الجمهور، وقت النشر، القراءة، ومن قرأ
student/                 الطالب: home/ attendance/ grades/ payments/ card/ account/ app/
teacher/                 المدرس: directory/ earnings/
android/                 تطبيق الطالب (WebView): كل شاشة في ملف
manager-app/             تطبيق المدير (WebView): كل شاشة في ملف
```

## قاعدة البيانات

كل تطبيق يملك جداول مجاله، وكل جدول اسمه `app_model`:

| التطبيق | الجداول |
| --- | --- |
| center | Center, Stage, Reference, Notice, NoticeRead |
| api | ApiToken, Session, Device |
| groupe | Group, Schedule |
| student | Student, Enrollment |
| teacher | Teacher |
| assistant | Assistant, AssistantShift, AssistantMonthNotice |
| attendance | Attendance, SyncMark |
| payment | Subscription, Payment |
| money | Expense, Revenue |
| exam | Exam, Grade |
| video | Video |
| parent | ParentProfile, ParentLink |
| comments | Comment |
| announcement | Announcement, AnnouncementRead |
| video | Video (يوتيوب غير مدرج أو ملف محلي) |

الهجرات جديدة من الصفر: `0001_initial` في كل تطبيق، والاعتماديات بين التطبيقات مكتوبة صريحة
(مثال: `student` يعتمد على `groupe`، و`payment` على `student`). الجداول المرجعية (أيام الأسبوع
والشهور) تُزرع في `center/migrations/0002_reference_calendar.py`.

## الاختبارات

```
DJANGO_SETTINGS_MODULE=smart_center_app.settings.test python manage.py test
```

369 اختباراً، نفس مجموعة نسخة 3.0.

## الفيديوهات

الفيديو بيتحفظ على يوتيوب بخصوصية «غير مدرج»، والسيرفر بيحفظ المعرّف بس. التطبيق بياخد
رابط تشغيل موقّع قصير العمر (`/play/<id>/<token>/`) بيتأكد كل مرة إن الطالب مشترك في المادة
(أو إن ولي الأمر ليه طالب مشترك)، والصفحة بتعرض المشغّل جوه التطبيق من غير أي لينك ظاهر.

لتفعيل الرفع من البرنامج على قناة السنتر: حط في بيئة السيرفر `YOUTUBE_CLIENT_ID`،
`YOUTUBE_CLIENT_SECRET`، و`YOUTUBE_REFRESH_TOKEN` (توكن حساب السنتر، مش في الريبو ولا في قاعدة
البيانات). من غيرهم البرنامج بيقول إن الرفع مش متظبط ويفضل شغال باللينك والملف المحلي.

اللي مش ممكن منعها: يوتيوب مالوش خيار «منع المشاركة» لفيديو غير مدرج. اللي بنعمله: اللينك مش
بيوصل للتطبيق، والصورة بتمر من السيرفر، والتشغيل محتاج صلاحية لحساب مشترك. أي حد عنده المعرّف
نفسه (مثلاً من شبكة المتصفح أو نسخة الصفحة) يقدر يفتح الفيديو على يوتيوب بره التطبيق.

## الأجهزة والوصول

- التطبيق بيسجل نفسه أول تشغيل (`/api/device/register/`) ويستنى موافقة المدير من شاشة «الأجهزة».
  قبل الموافقة كل نداء من الجهاز ده بيترفض برسالة واضحة، والمفتاح مربوط بالجهاز: مفتاح جهاز
  تاني مش بيشتغل. إيقاف جهاز بيمسح مفاتيحه في نفس اللحظة.
- لوحة الويب مش بتتاح من الشبكة: `LocalOnlyMiddleware` بيرفض كل صفحة إلا لو الطلب جاي من
  `127.0.0.1` أو عنوان في `SM_ADMIN_IPS`. الـ API وصفحات التشغيل والملفات الثابتة مفتوحة للشبكة
  لأنها سطح التطبيقات.
- في الإنتاج استخدم `smart_center_app.settings.production`: بيوقف DEBUG، بيطلب `SM_SECRET_KEY`
  و`SM_ALLOWED_HOSTS`، وبيثبت `ADMIN_ALLOWED_IPS`. السيرفر بيتفتح على `0.0.0.0` علشان الموبايلات،
  والحماية بتيجي من الوسيط مش من الـ bind.

## من الموبايل بس

شاشات المدير اليومية كلها متاحة من تطبيق المدير على الشبكة: الأجهزة (موافقة/إيقاف/تحديث)،
الإعلانات (كتابة/جدولة/إيقاف/قراء)، أولياء الأمور (حساب/ربط/فصل)، الفلوس (مصروفات وإيرادات)،
الإعدادات (بيانات السنتر/المراحل/تجريبي/مسح)، ونشر نسخة جديدة من التطبيقين.

لو محتاج تفتح لوحة الويب من لابتوب غير جهاز السيرفر، حدد عنوانه في نفس متغير البيئة:
`SM_ADMIN_IPS=127.0.0.1,::1,192.168.1.20` (بدل عنوان اللابتوب). ده حل مؤقت لحد ما التطبيق يغطي كل حاجة.
