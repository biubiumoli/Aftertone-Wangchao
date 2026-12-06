"""Centimetre-space detail cameras, centred on evaluated joints when the sequence exists."""
from awakening_pose import add,sub,mul,unit,cross,dot,mix
import json

DETAIL_FRAMES = {"Audit_Sleeve":197,"Audit_NeutralFace":408}


def placements(samples, landmarks=None):
    head=samples["408"]["head"]
    face=(head[0],head[1]+4.,head[2]+7.5)
    arm=samples["197"]
    sleeve=tuple((a+b)*.5 for a,b in zip(arm["lowerarm_l"],arm["hand_l"]))
    def shot(target,offset,lens):
        return tuple(a+b for a,b in zip(target,offset)),target,lens
    direction=(0,1,0)
    if landmarks:
        l,r,chin,nose=(landmarks[n] for n in ("FACIAL_L_Eye","FACIAL_R_Eye","FACIAL_C_Chin","FACIAL_C_NoseTip"))
        eyes=mix(l,r,.5)
        direction=unit(cross(sub(l,r),sub(eyes,chin)))
        if dot(direction,sub(nose,eyes))<0:
            direction=mul(direction,-1)
        face=mix(eyes,chin,.27)
    return {"Audit_NeutralFace":shot(face,mul(direction,102),84.),
            "Audit_Sleeve":shot(sleeve,(27,68,58),55.),
            "Audit_Rear":((-36.,-195.,176.),(0.,18.,128.),45.)}


def ensure(ue,root,measured=False):
    landmarks=None
    if measured:
        report=json.loads((root/"Saved/M1Build/03_sequence.json").read_text())
        if report["status"]!="verified_in_editor":
            raise ValueError("Detail views require evaluated native sequence joints")
        samples=report["sampled_rig_landmarks_world_cm"]
        landmarks=report["portrait_landmarks_cm"]
    else:
        # Initial clinic layout; capture updates against the solved character on every run.
        samples={"408":{"head":(2.4,8.25,150.8)},
                 "197":{"lowerarm_l":(33.3,-28.6,100.1),"hand_l":(27.5,-9.9,88.)}}
    actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
    for name,(pos,target,lens) in placements(samples,landmarks).items():
        matches=[a for a in actors.get_all_level_actors() if a.get_actor_label()==name]
        if len(matches)>1:
            raise ValueError(f"Duplicate detail camera {name}")
        p=ue.Vector(*pos)
        rot=ue.MathLibrary.find_look_at_rotation(p,ue.Vector(*target))
        a=matches[0] if matches else actors.spawn_actor_from_class(ue.CineCameraActor,p,rot)
        if not isinstance(a,ue.CineCameraActor):
            raise ValueError(name)
        a.set_actor_location_and_rotation(p,rot,False,True)
        a.set_actor_label(name)
        a.set_editor_property("tags",[ue.Name("AftertoneM1Environment")])
        cam=a.get_cine_camera_component()
        film=cam.get_editor_property("filmback")
        film.set_editor_property("sensor_width",36.)
        film.set_editor_property("sensor_height",20.25)
        cam.set_editor_property("filmback",film)
        cam.set_editor_property("current_focal_length",float(lens))
        focus=cam.get_editor_property("focus_settings")
        focus.set_editor_property("focus_method",ue.CameraFocusMethod.DISABLE)
        cam.set_editor_property("focus_settings",focus)
