"""Generate the CODESYS visualisation Visu_Reactor as a native-export XML file.

Why a generator: the CODESYS script API cannot place visualisation elements, so this file
builds them from element templates. The templates (a text rectangle, a lamp and a 180-degree
meter) come from a native export of the RefrigeratorControl example that ships with CODESYS;
each clone gets a new identity, position, text and variable.

Usage (one-off, the result is committed as codesys/visu/Visu_Reactor.xml):
    python codesys/visu/make_visu.py <example_visu_export.xml> <empty_Visu_Reactor_export.xml>

Afterwards the five buttons were given their input actions by hand in the CODESYS editor
(Tap / Toggle, see BUTTONS below), the visualisation was exported again, and the three meters
were rescaled to 0..100 (property 3837067714 = scale end 100, 2867424708 = main tick 20).
That final export, codesys/visu/Visu_Reactor.xml, is what build_and_test.py imports.
In the Visualization Manager, "Support client animations and overlay of native elements" is off:
with it on, the integrated (in-IDE) visualisation could not load the meter and lamp images.
"""
import copy
import os
import sys
import uuid
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))

# Property ids (hashed property names, decoded from the example export by their values)
P_X, P_Y, P_W, P_H, P_CX, P_CY = "1649127785", "357335551", "2422045748", "2134141914", "550940142", "1473355128"
P_TEXT, P_TEXTVAR = "390574330", "2477733581"
P_FILL, P_FILLSTYLE = "493260384", "1782330054"
P_LAMP_VAR, P_IMAGE = "743958181", "4062784938"
P_METER_VAR, P_METER_LABEL, P_METER_FMT = "2216112", "2511968087", "1500670465"

GREY, LIGHT = 4292072403, 4294967295            # 0xFFD3D3D3, white (ARGB, unsigned)
TPL_TITLE, TPL_TEXTVAR, TPL_LAMP, TPL_METER = 1, 42, 26, 46   # element index in the example export

# ---------------------------------------------------------------- screen layout
ELEMENTS = []


def text(x, y, w, h, s, var="", fill=None):
    ELEMENTS.append(("textvar" if var else "title", dict(x=x, y=y, w=w, h=h, text=s, var=var, fill=fill)))


def lamp(x, y, var, colour, size=28):
    ELEMENTS.append(("lamp", dict(x=x, y=y, w=size, h=size, var=var, image=f"Element-Lamp-Lamp1-{colour}")))


def meter(x, y, var, label):
    ELEMENTS.append(("meter", dict(x=x, y=y, w=200, h=140, var=var, label=label)))


text(10, 10, 960, 36, "Batch reactor R-101: fill, heat, hold, drain  (CODESYS simulation, plant model in PLC_PRG)")
text(10, 56, 300, 34, "State: %s", "GVL_Sim.StateText")
text(320, 56, 200, 34, "Batches: %d", "PLC_PRG.fbReactor.BatchCount")
text(530, 56, 200, 34, "First-out alarm: %d", "PLC_PRG.fbReactor.FirstOut")
text(740, 56, 230, 34, "Alarm word: %d", "PLC_PRG.fbReactor.AlarmWord")

meter(10, 100, "GVL_Sim.Plant.Level", "Level %")
meter(225, 100, "GVL_Sim.Plant.Temp", "Temp degC")
meter(440, 100, "PLC_PRG.fbReactor.HeaterPct", "Heater %")
text(10, 245, 200, 30, "LT-101 level %.1f %%", "GVL_Sim.Plant.Level")
text(225, 245, 200, 30, "TT-101 temp %.1f degC", "GVL_Sim.Plant.Temp")
text(440, 245, 200, 30, "H-101 heater %.1f %%", "PLC_PRG.fbReactor.HeaterPct")

EQUIP = [("XV-101 inlet valve", "PLC_PRG.fbReactor.VIn"), ("XV-102 outlet valve", "PLC_PRG.fbReactor.VOut"),
         ("M-101 agitator", "PLC_PRG.fbReactor.Agitator"), ("H-101 heater on", "GVL_Sim.HeaterOn"),
         ("HN-101 alarm horn", "PLC_PRG.fbReactor.Horn"), ("ES-101 E-stop healthy", "GVL_Sim.EStopOk")]
for i, (label, var) in enumerate(EQUIP):
    y = 100 + i * 34
    lamp(670, y, var, "Red" if "horn" in label else "Green")
    text(705, y, 265, 28, label)

ALARMS = ["A01 Sensor fault", "A02 High-high level (95 %)", "A03 Over-temperature (75 degC)", "A04 Fill timeout (120 s)",
          "A05 Heat-up timeout (300 s)", "A06 Drain timeout (120 s)", "A07 Low level while heating (20 %)"]
text(10, 290, 460, 30, "Alarms - latched, lamp on = active")
for i, label in enumerate(ALARMS):
    y = 325 + i * 32
    lamp(10, y, f"GVL_Sim.Alarm[{i + 1}]", "Red", 26)
    text(45, y, 425, 26, label)

BUTTONS = [  # (x, y, w, h, caption, what the input action is set to in the editor)
    (500, 325, 140, 50, "START", "Tap GVL_Sim.StartPb"),
    (660, 325, 140, 50, "STOP", "Tap GVL_Sim.StopPb"),
    (820, 325, 150, 50, "ACK / RESET", "Tap GVL_Sim.AckPb"),
    (500, 395, 470, 50, "E-STOP (toggle ES-101 contact)", "Toggle GVL_Sim.EStopOk"),
    (500, 465, 470, 50, "Simulate fault: heater stuck on (toggle)", "Toggle GVL_Sim.Plant.HeaterStuckOn"),
]
for x, y, w, h, caption, _ in BUTTONS:
    text(x, y, w, h, caption, fill=GREY)


# ---------------------------------------------------------------- XML plumbing
def kid(node, name):
    for c in node:
        if c.get("Name") == name:
            return c
    return None


def set_prop(el, pid, value):
    """Set the Value of the property whose Id is pid. Returns False if the template lacks it."""
    for n in el.iter():
        i, v = kid(n, "Id"), kid(n, "Value")
        if i is not None and v is not None and i.text == pid:
            v.text = str(value)
            return True
    return False


def build(example_path, empty_visu_path, out_path):
    ex = ET.parse(example_path).getroot()
    templates = [n for n in ex.iter("Single") if kid(n, "VisualElementTypeName") is not None]
    tpl = {"title": templates[TPL_TITLE], "textvar": templates[TPL_TEXTVAR],
           "lamp": templates[TPL_LAMP], "meter": templates[TPL_METER]}

    tree = ET.parse(empty_visu_path)
    root = tree.getroot()
    visu_guid = next(n for n in root.iter("Single") if n.get("Name") == "Guid").text
    elist = next(n for n in root.iter("List") if n.get("Name") == "VisualElementList")
    gen = next(n for n in root.iter("Single") if n.get("Name") == "UniqueIdGenerator")

    for idx, (kind, a) in enumerate(ELEMENTS):
        el = copy.deepcopy(tpl[kind])
        kid(el, "VisualElementIdentification").text = str(uuid.uuid4())
        kid(el, "VisualElementId").text = str(idx)
        kid(el, "VisualElementIdentifier").text = f"GenElemInst_{idx + 1}"
        kid(el, "VisualElementOwningObjectGuid").text = visu_guid
        for pid, v in ((P_X, a["x"]), (P_Y, a["y"]), (P_W, a["w"]), (P_H, a["h"])):
            assert set_prop(el, pid, v), (kind, pid)
        set_prop(el, P_CX, a["x"] + a["w"] // 2)
        set_prop(el, P_CY, a["y"] + a["h"] // 2)
        if kind in ("title", "textvar"):
            assert set_prop(el, P_TEXT, a["text"])
            if kind == "textvar":
                assert set_prop(el, P_TEXTVAR, a["var"])
            if a.get("fill") is not None:
                set_prop(el, P_FILL, a["fill"])
                set_prop(el, P_FILLSTYLE, "BS_SOLID")
        elif kind == "lamp":
            assert set_prop(el, P_LAMP_VAR, a["var"]) and set_prop(el, P_IMAGE, a["image"])
        elif kind == "meter":
            assert set_prop(el, P_METER_VAR, a["var"]) and set_prop(el, P_METER_LABEL, a["label"])
            set_prop(el, P_METER_FMT, "%.0f")
        elist.append(el)
    gen.text = str(len(ELEMENTS) + 1)
    tree.write(out_path, encoding="utf-8", xml_declaration=True)
    print(f"{len(ELEMENTS)} elements written to {out_path}")


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, "Visu_Reactor_generated.xml"))
