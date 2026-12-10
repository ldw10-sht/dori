# MIT App Inventor 프로젝트(LED_Control.aia)를 코드로 만드는 스크립트
# 사용법: python make_aia.py LED_Control.aia
import json
import sys
import zipfile
import xml.dom.minidom

OUT = sys.argv[1]
PKG = "appinventor/ai_pico/LED_Control"


def comp(t, name, ver, uuid, **props):
    d = {"$Name": name, "$Type": t, "$Version": ver, "Uuid": str(uuid)}
    d.update(props)
    return d


hz = comp("HorizontalArrangement", "IpRow", "3", 102, Width="-2", AlignVertical="2")
hz["$Components"] = [
    comp("TextBox", "IpBox", "5", 103, Hint="192.168.0.200", Width="-2", Text=""),
    comp("Button", "ConnectButton", "6", 104, Text="연결"),
]
form = {
    "$Name": "Screen1", "$Type": "Form", "$Version": "20", "Uuid": "0",
    "AppName": "LED_Control", "Title": "LED 제어", "AlignHorizontal": "3",
    "$Components": [
        comp("Label", "StatusLabel", "3", 101, Text="연결 안 됨", FontSize="24",
             Width="-2", Height="80", TextAlignment="1", BackgroundColor="&HFFCCCCCC"),
        hz,
        comp("Button", "OnButton", "6", 105, Text="켜기", FontSize="22", Width="-2",
             Height="90", BackgroundColor="&HFF16A34A", TextColor="&HFFFFFFFF"),
        comp("Button", "OffButton", "6", 106, Text="끄기", FontSize="22", Width="-2",
             Height="90", BackgroundColor="&HFF4B5563", TextColor="&HFFFFFFFF"),
        comp("Web", "Web1", "4", 107, Timeout="3000"),
        comp("Clock", "Clock1", "1", 108, TimerInterval="2000"),
        comp("TinyDB", "TinyDB1", "1", 109),
    ],
}
scm = ("#|\n$JSON\n" + json.dumps({"authURL": ["ai2.appinventor.mit.edu"], "YaVersion": "200",
                                    "Source": "Form", "Properties": form}, ensure_ascii=False) + "\n|#")


# ---------- blocks ----------
# 문장 블록 함수는 닫는 </block> 없이 돌려주고 chain()이 next로 연결하며 닫는다.
def text(s): return '<block type="text"><field name="TEXT">%s</field></block>' % s
def num(n): return '<block type="math_number"><field name="NUM">%s</field></block>' % n
def get(v): return '<block type="lexical_variable_get"><field name="VAR">%s</field></block>' % v


def setv(v, val):
    return '<block type="lexical_variable_set"><field name="VAR">%s</field><value name="VALUE">%s</value>' % (v, val)


def prop_set(ctype, inst, prop, val):
    return ('<block type="component_set_get"><mutation component_type="%s" set_or_get="set" '
            'property_name="%s" is_generic="false" instance_name="%s"></mutation>'
            '<field name="COMPONENT_SELECTOR">%s</field><field name="PROP">%s</field>'
            '<value name="VALUE">%s</value>') % (ctype, prop, inst, inst, prop, val)


def prop_get(ctype, inst, prop):
    return ('<block type="component_set_get"><mutation component_type="%s" set_or_get="get" '
            'property_name="%s" is_generic="false" instance_name="%s"></mutation>'
            '<field name="COMPONENT_SELECTOR">%s</field><field name="PROP">%s</field></block>'
            ) % (ctype, prop, inst, inst, prop)


def method(ctype, inst, name, args):
    a = "".join('<value name="ARG%d">%s</value>' % (i, x) for i, x in enumerate(args))
    return ('<block type="component_method"><mutation component_type="%s" method_name="%s" '
            'is_generic="false" instance_name="%s"></mutation>'
            '<field name="COMPONENT_SELECTOR">%s</field>%s') % (ctype, name, inst, inst, a)


def join(*parts):
    v = "".join('<value name="ADD%d">%s</value>' % (i, p) for i, p in enumerate(parts))
    return '<block type="text_join"><mutation items="%d"></mutation>%s</block>' % (len(parts), v)


def chain(*stmts):
    out = ""
    for s in reversed(stmts):
        out = s + ("<next>%s</next>" % out if out else "") + "</block>"
    return out


def event(ctype, inst, ev, body, x, y):
    return ('<block type="component_event" x="%d" y="%d"><mutation component_type="%s" '
            'is_generic="false" instance_name="%s" event_name="%s"></mutation>'
            '<field name="COMPONENT_SELECTOR">%s</field><statement name="DO">%s</statement></block>'
            ) % (x, y, ctype, inst, ev, inst, body)


def call(name, args):
    m = "".join('<arg name="%s"></arg>' % a for a, _ in args)
    v = "".join('<value name="ARG%d">%s</value>' % (i, x) for i, (_, x) in enumerate(args))
    return ('<block type="procedures_callnoreturn"><mutation name="%s">%s</mutation>'
            '<field name="PROCNAME">%s</field>%s') % (name, m, name, v)


def if_(cond, then, els=None):
    m = '<mutation else="1"></mutation>' if els else ""
    e = '<statement name="ELSE">%s</statement>' % els if els else ""
    return ('<block type="controls_if">%s<value name="IF0">%s</value>'
            '<statement name="DO0">%s</statement>%s') % (m, cond, then, e)


def color(name, hexv):
    return '<block type="color_%s"><field name="COLOR">%s</field></block>' % (name, hexv)


blocks = []
blocks.append('<block type="global_declaration" x="20" y="20"><field name="NAME">ip</field>'
              '<value name="VALUE">%s</value></block>' % text(""))

blocks.append(event("Form", "Screen1", "Initialize", chain(
    setv("global ip", method("TinyDB", "TinyDB1", "GetValue", [text("ip"), text("")]) + "</block>"),
    prop_set("TextBox", "IpBox", "Text", get("global ip")),
    call("checkStatus", []),
), 20, 80))

blocks.append(event("Button", "ConnectButton", "Click", chain(
    setv("global ip", prop_get("TextBox", "IpBox", "Text")),
    method("TinyDB", "TinyDB1", "StoreValue", [text("ip"), get("global ip")]),
    call("checkStatus", []),
), 20, 260))

blocks.append(
    '<block type="procedures_defnoreturn" x="20" y="420"><mutation><arg name="path"></arg></mutation>'
    '<field name="NAME">send</field><field name="VAR0">path</field><statement name="STACK">'
    + chain(prop_set("Web", "Web1", "Url", join(text("http://"), get("global ip"), get("path"))),
            method("Web", "Web1", "PostText", [text("")]))
    + "</statement></block>")

notempty = ('<block type="logic_negate"><value name="BOOL"><block type="text_isEmpty">'
            '<value name="VALUE">%s</value></block></value></block>') % get("global ip")
blocks.append(
    '<block type="procedures_defnoreturn" x="20" y="560"><mutation></mutation>'
    '<field name="NAME">checkStatus</field><statement name="STACK">'
    + chain(if_(notempty, chain(
        prop_set("Web", "Web1", "Url", join(text("http://"), get("global ip"), text("/api/status"))),
        method("Web", "Web1", "Get", []))))
    + "</statement></block>")

blocks.append(event("Button", "OnButton", "Click", chain(call("send", [("path", text("/api/on"))])), 520, 20))
blocks.append(event("Button", "OffButton", "Click", chain(call("send", [("path", text("/api/off"))])), 520, 120))
blocks.append(event("Clock", "Clock1", "Timer", chain(call("checkStatus", [])), 520, 220))

is200 = ('<block type="math_compare"><field name="OP">EQ</field><value name="A">%s</value>'
         '<value name="B">%s</value></block>') % (get("responseCode"), num(200))
has_true = ('<block type="text_contains"><mutation mode="CONTAINS"></mutation><field name="OP">CONTAINS</field>'
            '<value name="TEXT">%s</value><value name="PIECE">%s</value></block>') % (get("responseContent"), text("true"))
on_view = chain(prop_set("Label", "StatusLabel", "Text", text("💡 켜짐")),
                prop_set("Label", "StatusLabel", "BackgroundColor", color("yellow", "#FFFF00")))
off_view = chain(prop_set("Label", "StatusLabel", "Text", text("꺼짐")),
                 prop_set("Label", "StatusLabel", "BackgroundColor", color("light_gray", "#CCCCCC")))
err_view = chain(prop_set("Label", "StatusLabel", "Text", join(text("오류 "), get("responseCode"))))
blocks.append(event("Web", "Web1", "GotText",
                    chain(if_(is200, chain(if_(has_true, on_view, off_view)), err_view)), 520, 320))
blocks.append(event("Web", "Web1", "TimedOut", chain(
    prop_set("Label", "StatusLabel", "Text", text("연결 끊김 (주소/Wi-Fi 확인)")),
    prop_set("Label", "StatusLabel", "BackgroundColor", color("light_gray", "#CCCCCC"))), 520, 620))

bky = ('<xml xmlns="http://www.w3.org/1999/xhtml">' + "".join(blocks)
       + '<yacodeblocks ya-version="200" language-version="30"></yacodeblocks></xml>')

props = "\n".join([
    "main=appinventor.ai_pico.LED_Control.Screen1",
    "name=LED_Control",
    "assets=../assets",
    "source=../src",
    "build=../build",
    "versioncode=1",
    "versionname=1.0",
    "useslocation=False",
    "aname=LED_Control",
    "sizing=Responsive",
    "showlistsasjson=True",
    "actionbar=True",
    "theme=AppTheme.Light.DarkActionBar",
    "color.primary=&HFF16A34A",
    "color.primary.dark=&HFF15803D",
    "color.accent=&HFFF59E0B",
]) + "\n"

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("youngandroidproject/project.properties", props)
    z.writestr("src/%s/Screen1.scm" % PKG, scm)
    z.writestr("src/%s/Screen1.bky" % PKG, bky)

xml.dom.minidom.parseString(bky.encode("utf-8"))
json.loads(scm.split("$JSON\n")[1].rsplit("\n|#")[0])
print("OK", zipfile.ZipFile(OUT).namelist())
