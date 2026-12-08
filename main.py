# -*- coding: utf-8 -*-
import os, re, shutil, sqlite3, uuid
from kivy.app import App
from kivy.core.text import LabelBase
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import platform
import arabic_reshaper
from bidi.algorithm import get_display
from xml.sax.saxutils import escape

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "DejaVuSans.ttf")
LabelBase.register("AR", FONT)

def ar(s): return get_display(arabic_reshaper.reshape(str(s))) if s else ""

def parse_date(s):
    m = re.match(r"^(\d{1,4})[-/\.](\d{1,2})[-/\.](\d{1,4})$", (s or "").strip())
    if not m: return (None, None, None, None)
    a, b, d = m.groups()
    if len(a) == 4: return (int(a), int(b), int(d), "g")
    return (int(d), int(b), int(a), "h")

SCHEMA = """
CREATE TABLE IF NOT EXISTS categories(id INTEGER PRIMARY KEY, name TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS basaer(id INTEGER PRIMARY KEY, title TEXT, governorate TEXT, directorate TEXT,
 mikhlaf TEXT, uzla TEXT, village TEXT, places TEXT, deed_date TEXT, witnesses TEXT, scribe TEXT, body TEXT,
 image TEXT, coords TEXT, owner TEXT, category_id INTEGER, y INTEGER, m INTEGER, d INTEGER, kind TEXT);
CREATE TABLE IF NOT EXISTS parties(id INTEGER PRIMARY KEY, basera_id INTEGER, role TEXT, name TEXT);
"""
FIELDS = [("title","عنوان/رقم البصيرة",0),("governorate","المحافظة",0),("directorate","المديرية",0),
 ("mikhlaf","المخلاف",0),("uzla","العزلة",0),("village","الأطيان / القرية",0),("places","المواضع (سطر لكل موضع)",1),
 ("deed_date","تاريخ البصيرة (هجري ي/ش/س - ميلادي س/ش/ي)",0),("witnesses","الشهود (سطر لكل شاهد)",1),
 ("scribe","الكاتب",0),("owner","المالك الحالي",0)]

def lbl(t, **k):
    k.setdefault("font_name","AR"); k.setdefault("halign","right")
    l = Label(text=ar(t), **k); l.bind(size=lambda i,s: setattr(i,"text_size",(s[0],None))); return l

def btn(t, cb, **k):
    b = Button(text=ar(t), font_name="AR", **k); b.bind(on_release=lambda *_: cb()); return b

def tin(multi=False, h=None, **k):
    return TextInput(multiline=multi, size_hint_y=None, height=h or dp(44), font_name="AR", halign="right", **k)

def msg(t): Popup(title="", content=lbl(t), size_hint=(.8,.25)).open()

class Basair(App):
    def build(self):
        self.db = sqlite3.connect(os.path.join(self.user_data_dir,"basair.db"))
        self.db.executescript(SCHEMA)
        self.imgdir = os.path.join(self.user_data_dir,"images"); os.makedirs(self.imgdir,exist_ok=True)
        self.adv = ("",[])
        root = BoxLayout(orientation="vertical", padding=dp(6), spacing=dp(6))
        bar = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(4))
        for t,c in (("إضافة",lambda: self.form()),("بحث متقدم",self.advanced),("إلغاء التصفية",self.clear)): bar.add_widget(btn(t,c))
        root.add_widget(bar)
        self.q = tin(hint_text=ar("بحث...")); self.q.bind(text=lambda *_: self.refresh()); root.add_widget(self.q)
        self.sv = ScrollView(); self.lst = GridLayout(cols=1, size_hint_y=None, spacing=dp(4)); self.lst.bind(minimum_height=self.lst.setter("height"))
        self.sv.add_widget(self.lst); root.add_widget(self.sv)
        if platform=="android":
            from android.permissions import request_permissions, Permission
            request_permissions([Permission.READ_EXTERNAL_STORAGE, Permission.WRITE_EXTERNAL_STORAGE])
        self.refresh(); return root

    def refresh(self,*_):
        self.lst.clear_widgets(); q=f"%{self.q.text}%"
        sql = """SELECT b.id,b.title,b.governorate,b.directorate,b.owner,b.deed_date FROM basaer b
         LEFT JOIN categories c ON c.id=b.category_id WHERE (b.title LIKE ? OR b.governorate LIKE ? OR b.directorate LIKE ?
         OR b.mikhlaf LIKE ? OR b.uzla LIKE ? OR b.village LIKE ? OR b.places LIKE ? OR b.owner LIKE ? OR b.body LIKE ?
         OR b.witnesses LIKE ? OR b.scribe LIKE ? OR b.id IN (SELECT basera_id FROM parties WHERE name LIKE ?))"""
        a=[q]*12
        if self.adv[0]: sql += " AND "+self.adv[0]; a += self.adv[1]
        for r in self.db.execute(sql+" ORDER BY b.id DESC",a):
            b=btn(f"{r[1]} | {r[2] or ''} {r[3] or ''} | {r[4] or ''} | {r[5] or ''}", lambda i=r[0]: self.show(i), size_hint_y=None, height=dp(60))
            b.bind(size=lambda i,s: setattr(i,"text_size",(s[0]-dp(10),None))); self.lst.add_widget(b)

    def clear(self): self.adv=("",""); self.q.text=""; self.refresh()

    def show(self,i):
        b=self.db.execute("SELECT * FROM basaer WHERE id=?",(i,)).fetchone()
        ps=lambda r:"، ".join(x[0] for x in self.db.execute("SELECT name FROM parties WHERE basera_id=? AND role=?",(i,r)))
        t=(f"العنوان: {b[1]}\nالمحافظة: {b[2]} | المديرية: {b[3]} | المخلاف: {b[4]} | العزلة: {b[5]}\nالقرية/الأطيان: {b[6]}\n"
           f"المواضع: {b[7]}\nالتاريخ: {b[8]}\nالبائعون: {ps('seller')}\nالمشترون: {ps('buyer')}\nالشهود: {b[9]}\nالكاتب: {b[10]}\n"
           f"المالك: {b[14]}\n\nالنص:\n{b[11]}\n\nالإحداثيات:\n{b[13]}")
        box=BoxLayout(orientation="vertical",spacing=dp(4)); sv=ScrollView()
        l=Label(text="\n".join(ar(x) for x in t.split("\n")),font_name="AR",size_hint_y=None,halign="right")
        l.bind(texture_size=lambda i,s: setattr(i,"height",s[1])); l.bind(width=lambda i,w: setattr(i,"text_size",(w,None)))
        sv.add_widget(l); box.add_widget(sv); p=Popup(title="",content=box,size_hint=(.96,.94))
        if b[12] and os.path.exists(b[12]):
            from kivy.uix.image import Image
            box.add_widget(Image(source=b[12],size_hint_y=.5))
        row=BoxLayout(size_hint_y=None,height=dp(48),spacing=dp(4))
        row.add_widget(btn("تعديل",lambda:(p.dismiss(),self.form(i))))
        row.add_widget(btn("حذف",lambda:(self.db.execute("DELETE FROM parties WHERE basera_id=?",(i,)),self.db.execute("DELETE FROM basaer WHERE id=?",(i,)),self.db.commit(),p.dismiss(),self.refresh())))
        row.add_widget(btn("KML",lambda:self.kml(i))); row.add_widget(btn("إغلاق",p.dismiss)); box.add_widget(row); p.open()

    def kml(self,i):
        t,c,o=self.db.execute("SELECT title,coords,owner FROM basaer WHERE id=?",(i,)).fetchone()
        try: pts=[tuple(map(float,l.split(","))) for l in (c or "").splitlines() if l.strip()]
        except Exception: return msg("صيغة الإحداثيات غير صحيحة")
        if len(pts)<3: return msg("يلزم 3 نقاط على الأقل")
        if pts[0]!=pts[-1]: pts.append(pts[0])
        co=" ".join(f"{lo},{la},0" for la,lo in pts)
        k=(f'<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Placemark><name>{escape(t)}</name>'
           f'<description>{escape(o or "")}</description><Style><LineStyle><color>ff0000ff</color><width>3</width></LineStyle>'
           f'<PolyStyle><color>4d00ff00</color></PolyStyle></Style><Polygon><outerBoundaryIs><LinearRing><coordinates>{co}</coordinates>'
           f'</LinearRing></outerBoundaryIs></Polygon></Placemark></kml>')
        dd="/storage/emulated/0/Download" if platform=="android" else self.user_data_dir
        os.makedirs(dd,exist_ok=True); path=os.path.join(dd,f"basera_{i}.kml")
        try: open(path,"w",encoding="utf-8").write(k); msg("تم الحفظ في: "+path)
        except Exception as e: msg(str(e))

    def form(self,bid=None):
        v={}; box=GridLayout(cols=1,size_hint_y=None,spacing=dp(4),padding=dp(6)); box.bind(minimum_height=box.setter("height"))
        def add(k,l,multi=False,h=None):
            box.add_widget(lbl(l,size_hint_y=None,height=dp(28))); w=tin(multi,h or (dp(90) if multi else None)); v[k]=w; box.add_widget(w)
        for k,l,m in FIELDS: add(k,l,bool(m))
        add("sellers","البائعون (سطر لكل اسم)",True); add("buyers","المشترون (سطر لكل اسم)",True)
        add("cat","التصنيف"); add("body","نص البصيرة",True,dp(160))
        add("coords","الإحداثيات (سطر لكل نقطة: lat,lon)",True,dp(130)); add("image","مسار الصورة")
        box.add_widget(btn("اختيار صورة",lambda:self.pick(v["image"]),size_hint_y=None,height=dp(44)))
        if bid:
            r=self.db.execute("SELECT * FROM basaer WHERE id=?",(bid,)).fetchone()
            cols=[x[1] for x in self.db.execute("PRAGMA table_info(basaer)")]; row=dict(zip(cols,r))
            for k in v:
                if k in row and row[k] is not None: v[k].text=str(row[k])
            for role,k in (("seller","sellers"),("buyer","buyers")):
                v[k].text="\n".join(x[0] for x in self.db.execute("SELECT name FROM parties WHERE basera_id=? AND role=?",(bid,role)))
            c=self.db.execute("SELECT name FROM categories WHERE id=?",(row["category_id"],)).fetchone(); v["cat"].text=c[0] if c else ""
        p=Popup(title="",size_hint=(.98,.98)); outer=BoxLayout(orientation="vertical"); sv=ScrollView(); sv.add_widget(box); outer.add_widget(sv)
        bt=BoxLayout(size_hint_y=None,height=dp(50),spacing=dp(4))
        bt.add_widget(btn("حفظ",lambda:self.save(v,bid,p))); bt.add_widget(btn("إلغاء",p.dismiss)); outer.add_widget(bt); p.content=outer; p.open()

    def pick(self,target):
        start="/storage/emulated/0" if platform=="android" else os.path.expanduser("~")
        fc=FileChooserListView(path=start,filters=["*.jpg","*.jpeg","*.png","*.pdf"]); box=BoxLayout(orientation="vertical"); box.add_widget(fc)
        p=Popup(title="",content=box,size_hint=(.96,.9))
        box.add_widget(btn("اختيار",lambda:(setattr(target,"text",fc.selection[0]) if fc.selection else None,p.dismiss()),size_hint_y=None,height=dp(48))); p.open()

    def save(self,v,bid,p):
        g=lambda k:v[k].text.strip()
        if not g("title"): return msg("أدخل عنوان البصيرة")
        try:
            for ln in g("coords").splitlines():
                if ln.strip(): a,b=ln.split(","); float(a); float(b)
        except Exception: return msg("صيغة الإحداثيات: lat,lon في كل سطر")
        img=g("image")
        if img and os.path.isfile(img) and os.path.dirname(os.path.abspath(img))!=self.imgdir:
            dst=os.path.join(self.imgdir,f"{uuid.uuid4().hex[:8]}_{os.path.basename(img)}"); shutil.copy(img,dst); img=dst
        cid=None
        if g("cat"):
            self.db.execute("INSERT OR IGNORE INTO categories(name) VALUES(?)",(g("cat"),))
            cid=self.db.execute("SELECT id FROM categories WHERE name=?",(g("cat"),)).fetchone()[0]
        y,m,d,kind=parse_date(g("deed_date"))
        cols=[k for k,_,_ in FIELDS]+["body","image","coords","category_id","y","m","d","kind"]
        vals=[g(k) for k,_,_ in FIELDS]+[g("body"),img,g("coords"),cid,y,m,d,kind]
        if bid:
            self.db.execute(f"UPDATE basaer SET {','.join(c+'=?' for c in cols)} WHERE id=?",vals+[bid]); self.db.execute("DELETE FROM parties WHERE basera_id=?",(bid,))
        else: bid=self.db.execute(f"INSERT INTO basaer({','.join(cols)}) VALUES({','.join('?'*len(cols))})",vals).lastrowid
        for role,k in (("seller","sellers"),("buyer","buyers")):
            for n in g(k).splitlines():
                if n.strip(): self.db.execute("INSERT INTO parties(basera_id,role,name) VALUES(?,?,?)",(bid,role,n.strip()))
        self.db.commit(); p.dismiss(); self.refresh()

    def advanced(self):
        cols=[("governorate","المحافظة"),("directorate","المديرية"),("mikhlaf","المخلاف"),("uzla","العزلة"),("village","الأطيان/القرية"),
              ("places","الموضع"),("witnesses","الشاهد"),("scribe","الكاتب"),("owner","المالك"),("body","كلمة في النص")]
        extra=[("seller","اسم البائع"),("buyer","اسم المشتري"),("party","اسم أي طرف"),("cat","التصنيف"),
               ("h1","هجري من (ي/ش/س)"),("h2","هجري إلى (ي/ش/س)"),("g1","ميلادي من (س/ش/ي)"),("g2","ميلادي إلى (س/ش/ي)")]
        v={}; box=GridLayout(cols=1,size_hint_y=None,spacing=dp(4),padding=dp(6)); box.bind(minimum_height=box.setter("height"))
        for k,l in cols+extra: box.add_widget(lbl(l,size_hint_y=None,height=dp(26))); v[k]=tin(); box.add_widget(v[k])
        r1=BoxLayout(size_hint_y=None,height=dp(40)); ci=CheckBox(); r1.add_widget(ci); r1.add_widget(lbl("لها صورة فقط")); box.add_widget(r1)
        r2=BoxLayout(size_hint_y=None,height=dp(40)); cg=CheckBox(); r2.add_widget(cg); r2.add_widget(lbl("لها إحداثيات فقط")); box.add_widget(r2)
        p=Popup(title="",size_hint=(.98,.98)); outer=BoxLayout(orientation="vertical"); sv=ScrollView(); sv.add_widget(box); outer.add_widget(sv)
        def go():
            g=lambda k:v[k].text.strip(); w=[]; a=[]
            for k,_ in cols:
                if g(k): w.append(f"b.{k} LIKE ?"); a.append(f"%{g(k)}%")
            for k in ("seller","buyer"):
                if g(k): w.append("b.id IN (SELECT basera_id FROM parties WHERE role=? AND name LIKE ?)"); a+=[k,f"%{g(k)}%"]
            if g("party"): w.append("b.id IN (SELECT basera_id FROM parties WHERE name LIKE ?)"); a.append(f"%{g('party')}%")
            if g("cat"): w.append("c.name LIKE ?"); a.append(f"%{g('cat')}%")
            for k,kind,lo in (("h1","h",1),("g1","g",1),("h2","h",0),("g2","g",0)):
                if g(k):
                    y,m,d,kk=parse_date(g(k))
                    if kk!=kind: return msg("صيغة التاريخ غير صحيحة")
                    op,dm=(">=",0) if lo else ("<=",99)
                    w.append(f"(b.kind='{kind}' AND (b.y,b.m,b.d){op}(?,COALESCE(?,{dm}),COALESCE(?,{dm})))"); a+=[y,m,d]
            if ci.active: w.append("IFNULL(b.image,'')<>''")
            if cg.active: w.append("IFNULL(b.coords,'')<>''")
            self.adv=(" AND ".join(w),a); p.dismiss(); self.refresh()
        bt=BoxLayout(size_hint_y=None,height=dp(50),spacing=dp(4)); bt.add_widget(btn("بحث",go)); bt.add_widget(btn("إلغاء",p.dismiss))
        outer.add_widget(bt); p.content=outer; p.open()

Basair().run()
