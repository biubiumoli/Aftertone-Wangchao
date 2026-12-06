from pathlib import Path
import json
import math
from pathlib import Path
import unreal as ue

MAPS = [
    "/Game/Maps/L_Act1_Wangchao",
    "/Game/Maps/L_Clinic_Awakening",
    "/Game/Maps/L_Medical_Lower",
    "/Game/Maps/L_Relay_Upper",
]

LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
INTERACT_CLS = ue.load_class(None, "/Script/AftertoneUE.AftertoneInteractableActor")

def v3(v):
    return [round(float(v.x), 1), round(float(v.y), 1), round(float(v.z), 1)]

def dist(a, b):
    return round(math.sqrt((a.x-b.x)**2 + (a.y-b.y)**2 + (a.z-b.z)**2), 1)

report = {}

for mp in MAPS:
    assert LEVELS.load_level(mp), f"Failed to load {mp}"
    world = ue.EditorLevelLibrary.get_editor_world()
    all_actors = list(ACTORS.get_all_level_actors())
    interacts = [a for a in all_actors if a.get_class() == INTERACT_CLS]
    entries = []

    # Collect FocusVolume AABBs for overlap checks
    fv_boxes = []
    for a in interacts:
        lbl = a.get_actor_label()
        iid = str(a.get_editor_property("InteractId"))
        aloc = a.get_actor_location()
        pm = a.get_editor_property("PrimaryMesh")
        fv = a.get_editor_property("FocusVolume")
        sm = pm.get_editor_property("static_mesh") if pm else None
        pm_vis = bool(pm.is_visible()) if pm else False

        fv_org = fv.get_world_location() if fv else aloc
        fv_ext = fv.get_scaled_box_extent() if fv else ue.Vector(0,0,0)
        fv_col = str(fv.get_collision_enabled()) if fv else "NONE"
        fv_resp = str(fv.get_collision_response_to_channel(ue.CollisionChannel.ECC_VISIBILITY)) if fv else "NONE"

        if sm is not None and pm_vis:
            pm_bounds = pm.get_local_bounds()
            bmin, bmax = pm_bounds[0], pm_bounds[1]
            local_center = ue.Vector((bmin.x+bmax.x)*0.5, (bmin.y+bmax.y)*0.5, (bmin.z+bmax.z)*0.5)
            local_ext = ue.Vector((bmax.x-bmin.x)*0.5, (bmax.y-bmin.y)*0.5, (bmax.z-bmin.z)*0.5)
            xform = pm.get_world_transform()
            pm_world_center = ue.MathLibrary.transform_location(xform, local_center)
            pm_col = str(pm.get_collision_enabled())
            pm_resp = str(pm.get_collision_response_to_channel(ue.CollisionChannel.ECC_VISIBILITY))
        else:
            pm_world_center = None
            local_ext = None
            pm_col = "NO_MESH"
            pm_resp = "NO_MESH"

        offset_pm_fv = dist(pm_world_center, fv_org) if pm_world_center else 0.0

        # Test real ECC_Visibility raycasts from 4 cardinal eye positions 160cm away toward visual mesh center (or fv center)
        target_pt = pm_world_center if pm_world_center else fv_org
        ray_hits = []
        for dx, dy in ((0, -160), (0, 160), (-160, 0), (160, 0)):
            start = ue.Vector(target_pt.x + dx, target_pt.y + dy, max(target_pt.z, 155.0))
            end = ue.Vector(target_pt.x - dx * 0.25, target_pt.y - dy * 0.25, target_pt.z)
            hr = ue.SystemLibrary.line_trace_single(
                world, start, end,
                ue.TraceTypeQuery.TRACE_TYPE_QUERY1, # Visibility
                False, [], ue.DrawDebugTrace.NONE, True
            )
            if hr:
                ha = hr.to_tuple()[9] if len(hr.to_tuple()) > 9 else None
                hc = hr.to_tuple()[10] if len(hr.to_tuple()) > 10 else None
                hdist = round(float(hr.to_tuple()[3]), 1)
                hloc = hr.to_tuple()[4]
                hname = ha.get_actor_label() if ha else "None"
                cname = hc.get_name() if hc else "None"
                ray_hits.append(f"({dx},{dy})->{hname}.{cname}@{hdist}")
            else:
                ray_hits.append(f"({dx},{dy})->MISS")

        fv_boxes.append((lbl, iid, fv_org, fv_ext))
        entries.append({
            "label": lbl,
            "id": iid,
            "actor_loc": v3(aloc),
            "actor_rot": [round(a.get_actor_rotation().pitch,1), round(a.get_actor_rotation().yaw,1), round(a.get_actor_rotation().roll,1)],
            "mesh": sm.get_name() if sm else None,
            "pm_world_center": v3(pm_world_center) if pm_world_center else None,
            "pm_local_ext": v3(local_ext) if local_ext else None,
            "fv_world_center": v3(fv_org),
            "fv_ext": v3(fv_ext),
            "offset_pm_vs_fv_cm": offset_pm_fv,
            "fv_col": f"{fv_col}/{fv_resp}",
            "pm_col": f"{pm_col}/{pm_resp}",
            "dist_cm": round(float(a.get_editor_property("InteractDistanceCm")), 1),
            "rays": ray_hits,
        })

    # Pairwise FocusVolume overlaps
    overlaps = []
    for i in range(len(fv_boxes)):
        l1, id1, o1, e1 = fv_boxes[i]
        for j in range(i + 1, len(fv_boxes)):
            l2, id2, o2, e2 = fv_boxes[j]
            ox = (e1.x + e2.x) - abs(o1.x - o2.x)
            oy = (e1.y + e2.y) - abs(o1.y - o2.y)
            oz = (e1.z + e2.z) - abs(o1.z - o2.z)
            if ox > 0 and oy > 0 and oz > 0:
                overlaps.append(f"{l1}({id1}) <-> {l2}({id2}) overlap=({ox:.1f},{oy:.1f},{oz:.1f})")

    report[mp] = {"count": len(entries), "overlaps": overlaps, "interactables": entries}

out = (Path(__file__).resolve().parent.parent / "Saved/Audit/audit_interactables.json")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
ue.log("AUDIT_INTERACTABLES_DONE: " + str(out))
