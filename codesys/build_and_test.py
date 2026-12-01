# -*- coding: utf-8 -*-
"""Build the CODESYS project from codesys/src/*.st and run the OQ tests on the runtime.

Runs INSIDE CODESYS (IronPython script engine), headless:
    CODESYS.exe --profile="CODESYS V3.5 SP22 Patch 4" --noUI --runscript="<repo>\\codesys\\build_and_test.py"
(codesys/run.ps1 does exactly that, then calls codesys/report.py to write the docs.)

Steps:
 1. create codesys/BatchReactor.project with a CODESYS Control Win V3 x64 device
 2. add the DUTs, GVLs and POUs from codesys/src (one object per .st file)
 3. MainTask 100 ms -> PLC_PRG (real-time simulation for the HMI); OQTask -> PRG_OQ
 4. build, and record every compiler message (errors and warnings)
 5. switch the device to simulation, log in, download, start
 6. wait for GVL_OQ.AllDone, read GVL_OQ.Pass / Val, write codesys/out/oq_raw.txt
"""
from __future__ import print_function
import os
import re
import sys

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = os.environ["BRC_CODESYS_DIR"]
SRC = os.path.join(HERE, "src")
OUT = os.path.join(HERE, "out")
PROJECT = os.path.join(HERE, "BatchReactor.project")
DEVICE_NAME = "CODESYS Control Win V3 x64"
N_TESTS = 17

if not os.path.isdir(OUT):
    os.makedirs(OUT)
log = open(os.path.join(OUT, "build_log.txt"), "w")


def say(*a):
    log.write(" ".join(str(x) for x in a) + "\n")
    log.flush()


def split_pou(text):
    """Split an IEC POU text into (declaration, implementation) as CODESYS stores them."""
    lines = text.replace("\r\n", "\n").split("\n")
    last_end_var = max(i for i, l in enumerate(lines) if l.strip().upper().startswith("END_VAR"))
    decl = "\n".join(lines[:last_end_var + 1])
    body = lines[last_end_var + 1:]
    while body and not body[-1].strip():
        body.pop()
    if body and re.match(r"\s*END_(FUNCTION_BLOCK|FUNCTION|PROGRAM)\b", body[-1], re.I):
        body.pop()
    return decl, "\n".join(body).strip("\n") + "\n"


def first_keyword(text):
    for l in text.split("\n"):
        s = l.strip()
        if s and not s.startswith("//") and not s.startswith("(*"):
            return s.split()[0].upper()
    return ""


def add_sources(app):
    files = sorted(f for f in os.listdir(SRC) if f.endswith(".st"))
    # data types first, then globals, then functions/FBs, then programs
    order = {"TYPE": 0, "VAR_GLOBAL": 1, "FUNCTION": 2, "FUNCTION_BLOCK": 2, "PROGRAM": 3}
    items = []
    for f in files:
        text = open(os.path.join(SRC, f)).read()
        items.append((order.get(first_keyword(text), 9), f, text))
    for _, f, text in sorted(items):
        name = f[:-3]
        kw = first_keyword(text)
        if kw == "TYPE":
            obj = app.create_dut(name)
            obj.textual_declaration.replace(text)
        elif kw == "VAR_GLOBAL":
            obj = app.create_gvl(name)
            obj.textual_declaration.replace(text)
        else:
            decl, body = split_pou(text)
            if kw == "FUNCTION_BLOCK":
                obj = app.create_pou(name, PouType.FunctionBlock)
            elif kw == "FUNCTION":
                rtype = re.search(r"FUNCTION\s+\w+\s*:\s*(\w+)", text).group(1)
                obj = app.create_pou(name, PouType.Function, return_type=rtype)
            else:
                obj = app.create_pou(name, PouType.Program)
            obj.textual_declaration.replace(decl)
            obj.textual_implementation.replace(body)
        say("added", kw, name)


def collect_messages():
    msgs = []
    for cat in system.get_message_categories():
        desc = system.get_message_category_description(cat)
        for m in system.get_message_objects(cat):
            msgs.append((desc, str(m.severity), m.text, getattr(m, "position_info", "")))
    return msgs


def main():
    if os.path.exists(PROJECT):
        os.remove(PROJECT)
    proj = projects.create(PROJECT, True)
    devid = [d.device_id for d in device_repository.get_all_devices() if d.device_info.name == DEVICE_NAME][0]
    proj.add("Device", devid)
    app = proj.find("Application", True)[0]
    say("device", DEVICE_NAME, devid.version)

    add_sources(app)

    tc = app.create_task_configuration()
    main_task = tc.create_task("MainTask")
    main_task.interval = "t#100ms"
    main_task.priority = "1"
    main_task.pous.add("PLC_PRG")
    oq_task = tc.create_task("OQTask")
    oq_task.interval = "t#500ms"
    oq_task.priority = "20"
    oq_task.pous.add("PRG_OQ")
    say("tasks: MainTask 100 ms -> PLC_PRG, OQTask 500 ms -> PRG_OQ")

    # ---- HMI: visualisation libraries, manager, task and the screen (native exports) ----
    visu_dir = os.path.join(HERE, "visu")
    lm = [o for o in app.get_children() if o.get_name() == "Library Manager"][0]
    lm.remove()
    # (importing the Visualization Manager creates VISU_TASK in the task configuration by itself)
    for fname, target in (("LibraryManager.xml", app), ("VisualizationManager.xml", app),
                          ("Visu_Reactor.xml", app)):
        target.import_native(os.path.join(visu_dir, fname))
        say("imported", fname)
    say("task configuration:", ", ".join(o.get_name() for o in tc.get_children()))

    app.build()
    msgs = collect_messages()
    n_err = sum(1 for m in msgs if "Error" in m[1] or "Fatal" in m[1])
    n_warn = sum(1 for m in msgs if "Warning" in m[1])
    say("BUILD errors=%d warnings=%d" % (n_err, n_warn))
    for m in msgs:
        say("MSG", " | ".join(str(x) for x in m))
    proj.save()
    if n_err:
        say("STOP: build has errors")
        return

    # ---- run on the simulation runtime ----
    dev = proj.find("Device", True)[0]
    dev.set_simulation_mode(True)
    onl = online.create_online_application(app)
    onl.login(OnlineChangeOption.Never, True)
    say("logged in, application state:", onl.application_state)
    onl.start()
    say("started")
    for _ in range(240):                       # up to 2 minutes
        system.delay(500)
        if onl.read_value("GVL_OQ.AllDone").upper().endswith("TRUE"):
            break
    raw = open(os.path.join(OUT, "oq_raw.txt"), "w")
    raw.write("AllDone=%s\n" % onl.read_value("GVL_OQ.AllDone"))
    raw.write("NPassed=%s\n" % onl.read_value("GVL_OQ.NPassed"))
    for k in range(1, N_TESTS + 1):
        vals = [onl.read_value("GVL_OQ.Val[%d,%d]" % (k, v)) for v in range(1, 7)]
        raw.write("%d|%s|%s|%s\n" % (k, onl.read_value("GVL_OQ.Done[%d]" % k),
                                     onl.read_value("GVL_OQ.Pass[%d]" % k), "|".join(vals)))
    # a few seconds of the real-time 100 ms simulation, as a sanity check of PLC_PRG
    onl.set_prepared_value("GVL_Sim.StartPb", "TRUE")
    onl.write_prepared_values()
    system.delay(500)
    onl.set_prepared_value("GVL_Sim.StartPb", "FALSE")
    onl.write_prepared_values()
    system.delay(5000)
    raw.write("rt_state=%s\n" % onl.read_value("PLC_PRG.fbReactor.State"))
    raw.write("rt_level=%s\n" % onl.read_value("GVL_Sim.Plant.Level"))
    raw.write("rt_vin=%s\n" % onl.read_value("PLC_PRG.fbReactor.VIn"))
    raw.close()
    onl.logout()
    say("done")


try:
    main()
except Exception as e:
    import traceback
    say("EXCEPTION", e, traceback.format_exc())
finally:
    log.close()
