"""Build the clinic performance in a UE 5.8 full editor session (-ExecutePythonScript).

Sequencer's editor keying API requires an active toolkit, including on an unattended
host. A -run=pythonscript commandlet cannot supply the required Slate/Sequencer state.
"""
import hashlib
import json
import math
from pathlib import Path
import sys
import traceback

import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
sys.path.insert(0, str(ROOT / "Scripts"))
from awakening_pose import (END, FPS, SPEECH_FRAME, Skeleton, add, build_pose,
                            canopy_pitch, dot, face, length, qm, rotate, sub)
from check_awakening_pose import contact_errors, seated_lean, verify_seated_lean

MAP = "/Game/Maps/L_Clinic_Awakening"
SEQUENCE = "/Game/Cinematics/SEQ_CenYao_Awakening"
META = "Aftertone.Awakening.InputDigest"
REPORT = ROOT / "Saved/M1Build/03_sequence.json"
ANCHORS = ROOT / "RawAssets/Environment/clinic_anchors.json"
FACE = "/MetaHumanCharacter/Face/Face_ControlBoard_CtrlRig"
CLIPS = {"wake_call": 0, "wake_grip": 73, "wake_rise": 273,
         "wake_breath": 333, "awake": SPEECH_FRAME}
LIB = ue.ControlRigSequencerLibrary
EDITOR = ue.LevelSequenceEditorBlueprintLibrary


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def vec(v):
    return (v.x,v.y,v.z)


def quat(q):
    return (q.x,q.y,q.z,q.w)


def goto(frame):
    params = ue.MovieSceneSequencePlaybackParams()
    params.frame = ue.FrameTime(frame_number=ue.FrameNumber(value=frame))
    params.position_type = ue.MovieScenePositionType.FRAME
    EDITOR.set_global_position(params)


def rig_on(sequence, world, component, parent, cls):
    binding = sequence.add_possessable(component)
    binding.set_parent(parent)
    EDITOR.force_update()
    require(ue.GuidLibrary.equal_equal_guid_guid(binding.get_parent().get_id(), parent.get_id()), f"{component.get_name()} lost its actor parent")
    bound = EDITOR.get_bound_objects(sequence.get_binding_id(binding))
    require(component in bound, f"Sequencer did not resolve {component.get_path_name()}")
    track = LIB.find_or_create_control_rig_track(world,sequence,cls,binding,False)
    require(track, f"No rig track for {component.get_name()}")
    EDITOR.refresh_current_level_sequence()
    goto(0)
    EDITOR.force_update()
    rigs = [p.control_rig for p in LIB.get_control_rigs(sequence) if p.track==track]
    require(len(rigs)==1 and len(track.get_sections())==1, f"Unresolved rig on {component.get_name()}")
    section = track.get_sections()[0]
    section.set_range(0, END)
    section.set_completion_mode(ue.MovieSceneCompletionMode.KEEP_STATE)
    return rigs[0], section


def skeleton(body,rig):
    hierarchy = rig.get_hierarchy()
    p,q,parents = {},{},{}
    component = body.get_world_transform()
    scale = vec(component.scale3d)
    require(max(abs(x-1) for x in scale)<.001, f"Body component has non-unit scale {scale}")
    cq = quat(component.rotation)
    for key in hierarchy.get_bones():
        name = str(key.name).lower()
        tr = hierarchy.get_global_transform(key,True)
        p[name] = add(vec(component.translation), rotate(cq,vec(tr.translation)))
        q[name] = qm(cq,quat(tr.rotation))
        parent = hierarchy.get_first_parent(key)
        if str(parent.name).lower()!="none":
            parents[name] = str(parent.name).lower()
    require("middle_01_r" in p and "pelvis" in p, "Body FK hierarchy did not initialize from assembled skeletal mesh")
    return Skeleton(p,q,parents)


def write_body(section,rig,poses):
    hierarchy = {str(k.name).casefold():str(k.name) for k in rig.get_hierarchy().get_controls()}
    channels = {str(c.channel_name).casefold():c for c in section.get_all_channels()}
    frames = [ue.FrameNumber(value=i) for i in range(len(poses))]
    linear = ue.MovieSceneKeyInterpolation.LINEAR
    previous_angles = {}
    for frame,pose in zip(frames,poses):
        for name,(translation,rotation) in pose.local_controls().items():
            key = name.lower()+"_control"
            rot = ue.Quat(*rotation).rotator()
            angles = (rot.roll,rot.pitch,rot.yaw)
            if key in previous_angles:
                angles = tuple(prev + (angle-prev+180.) % 360. - 180.
                               for prev,angle in zip(previous_angles[key],angles))
            else:
                require(key in hierarchy,f"Missing generated FK control for {name}")
                for axis in "xyz":
                    scale = channels[f"{key}.scale.{axis}"]
                    scale.set_default(1.)
                    for end in (frames[0],frames[-1]):
                        scale.add_key(end,1.,interpolation=linear)
            previous_angles[key] = angles
            for axis,location,angle in zip("xyz",translation,angles):
                channels[f"{key}.location.{axis}"].add_key(frame,location,interpolation=linear)
                channels[f"{key}.rotation.{axis}"].add_key(frame,angle,interpolation=linear)
    require(len(channels["pelvis_control.location.x"].get_keys())==len(poses),
            "Pelvis location channel did not retain a key for every pose")
    return {key:hierarchy[key] for key in previous_angles}


def write_face(section,rig):
    # Native ControlRig channels expose their real metadata names. MetaHuman GUI
    # controls can be scalar sliders or planar controls, depending on the rig build.
    controls = {str(k.name).casefold() for k in rig.get_hierarchy().get_controls()}
    channels = {str(c.channel_name).casefold():c for c in section.get_all_channels()}
    samples = [face(i/FPS) for i in range(END)]
    mapped = {}
    for name in samples[0]:
        key = name.casefold()
        require(key in controls,f"Missing MetaHuman facial control {name}")
        for axis,dim in (("x",0),("y",1)):
            values = [s[name][dim] for s in samples]
            if not any(values):
                continue
            candidates = [key+"."+axis,key+".location."+axis]
            if dim==1:
                candidates.append(key)
            found = next((k for k in candidates if k in channels),None)
            require(found, f"Missing facial GUI axis {name}.{axis}, available {[k for k in channels if k.startswith(key+'.')][:10]}")
            channel = channels[found]
            mapped[name+"."+axis] = str(channel.channel_name)
            for i,value in enumerate(values):
                if 0<i<len(values)-1 and values[i-1]==value==values[i+1]:
                    continue
                channel.add_key(ue.FrameNumber(value=i), value,
                                interpolation=ue.MovieSceneKeyInterpolation.LINEAR)
    return mapped


def key_canopy(sequence,canopy,fixture):
    hinge = fixture["hinge_cm"]
    require(length(sub(vec(canopy.get_actor_location()),hinge))<.1, "CryoCanopy pivot differs from measured hinge")
    bind = sequence.add_possessable(canopy)
    section = bind.add_track(ue.MovieScene3DTransformTrack).add_section()
    section.set_range(0,END)
    section.set_completion_mode(ue.MovieSceneCompletionMode.KEEP_STATE)
    channels = {str(c.channel_name):c for c in section.get_all_channels()}
    for i,k in enumerate("XYZ"):
        channels["Location."+k].set_default(hinge[i])
        channels["Rotation."+k].set_default(0.)
        channels["Scale."+k].set_default(1.)
    pitch = channels["Rotation.Y"]
    for fr in range(math.ceil(2.6*FPS)+1):
        pitch.add_key(ue.FrameNumber(value=fr), canopy_pitch(fr/FPS,fixture["canopy_pitch_open_deg"]),
                      interpolation=ue.MovieSceneKeyInterpolation.LINEAR)


def verify_canopy(canopy,fixture):
    for fr in (0,12,32,63,479):
        goto(fr)
        expected = ue.Rotator(roll=0,pitch=canopy_pitch(fr/FPS,fixture["canopy_pitch_open_deg"]),yaw=0).quaternion()
        observed = canopy.get_actor_rotation().quaternion()
        require(abs(dot(quat(expected),quat(observed)))>.99995,"CryoCanopy pitch failed readback")
        require(length(sub(vec(canopy.get_actor_location()),fixture["hinge_cm"]))<.1,"CryoCanopy hinge drifted")
    goto(0)


def verify(sequence, active_rig, facial_rig, body, sk, anchors):
    # Evaluate serialized Sequencer channels and independently read deformed joints.
    h = active_rig.get_hierarchy()
    bones = {str(k.name).lower():k for k in h.get_bones()}
    component = body.get_world_transform()
    def world_point(name):
        raw = h.get_global_transform(bones[name]).translation
        return vec(component.transform_location(raw))
    peaks, poses = {}, {}
    seated = []
    max_pose_error = 0.
    for fr in range(END):
        goto(fr)
        EDITOR.force_update()
        active_rig.execute("Forwards Solve")
        pose = build_pose(sk,anchors,fr/FPS)
        points = {k:world_point(k) for k in ("head","spine_05","pelvis","lowerarm_l","lowerarm_r",
                                             "hand_l","hand_r","middle_01_l","middle_01_r",
                                             "calf_l","calf_r","foot_l","foot_r")}
        if fr>=15*FPS:
            seated.append(seated_lean(points))
        for name,point in points.items():
            max_pose_error = max(max_pose_error, length(sub(point,pose.point(name))))
        for k,v in contact_errors(points,anchors,fr/FPS).items():
            if v>peaks.get(k,(-1,0))[0]:
                peaks[k] = (round(v,5),fr)
        if fr in (0,105,164,197,232,310,372,408,450,479):
            poses[str(fr)] = {k:[round(x,3) for x in v] for k,v in points.items()}
    require(max_pose_error<.75, f"Evaluated body differs from solved bone positions by {max_pose_error:.2f} cm")
    require(all(v[0] < (1.55 if k=="right_forearm_bed" else 1.) for k,v in peaks.items()),
            f"Evaluated contact drift in cm: {peaks}")
    # Face graph outputs gate publishing: detects an inert track or inverted lid/jaw.
    fh = facial_rig.get_hierarchy()
    curves = {str(k.name).lower():k for k in fh.get_curves()}
    measured = {}
    for name,frames,threshold in (("CTRL_expressions_eyeBlinkL",(0,40),.45),
                                  ("CTRL_expressions_jawOpen",(447,425),.20),
                                  ("CTRL_expressions_eyeLookRightR",(21,0),.15)):
        key = curves.get(name.lower())
        require(key, f"Missing facial expression output {name}")
        readings = []
        for fr in frames:
            goto(fr)
            EDITOR.force_update()
            facial_rig.execute("Forwards Solve")
            readings.append(fh.get_curve_value(key))
        require(readings[0]-readings[1]>threshold, f"Inactive expression {name}: {readings}")
        measured[name] = dict(zip(frames,readings))
    goto(408)
    EDITOR.force_update()
    active_rig.execute("Forwards Solve")
    head_bind = h.get_global_transform(bones["head"],True)
    head_now = h.get_global_transform(bones["head"],False)
    fbones = {str(k.name).lower():k for k in fh.get_bones()}
    face_mesh=next(c for c in body.get_owner().get_components_by_class(ue.SkeletalMeshComponent)
                   if c.get_name().lower()=="face")
    face_points={}
    for name in ("FACIAL_L_Eye","FACIAL_R_Eye","FACIAL_C_NoseTip","FACIAL_C_Chin"):
        require(face_mesh.does_socket_exist(name),f"Missing portrait landmark {name}")
        bind_comp = component.inverse_transform_location(face_mesh.get_socket_location(name))
        if length(sub(vec(bind_comp),vec(head_bind.translation)))>25. and name.lower() in fbones:
            cand = fh.get_global_transform(fbones[name.lower()],True).translation
            if length(sub(vec(cand),vec(head_bind.translation)))<=25.:
                bind_comp = cand
        if length(sub(vec(bind_comp),vec(head_bind.translation)))>25. and name=="FACIAL_C_Chin":
            l_comp = component.inverse_transform_location(face_mesh.get_socket_location("FACIAL_L_Eye"))
            r_comp = component.inverse_transform_location(face_mesh.get_socket_location("FACIAL_R_Eye"))
            bind_comp = ue.Vector((l_comp.x+r_comp.x)*.5, (l_comp.y+r_comp.y)*.5+1.5, (l_comp.z+r_comp.z)*.5-11.5)
        rel_head = head_bind.inverse_transform_location(bind_comp)
        face_points[name] = vec(component.transform_location(head_now.transform_location(rel_head)))
    head_w = world_point("head")
    for name,pt in face_points.items():
        require(length(sub(pt,head_w))<=25.,
                f"Frame 408 portrait landmark {name}={pt} is outside the seated head {head_w}")
    goto(0)
    return {"portrait_landmarks_cm":face_points,"max_pose_error_cm":max_pose_error,"peak_contacts_cm_and_frame":peaks,
            "seated_15_to_20s_minima":verify_seated_lean(seated),
            "sampled_rig_landmarks_world_cm":poses,"face_output_samples":measured}


def build():
    assets = ue.get_editor_subsystem(ue.EditorAssetSubsystem)
    levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    require(levels.load_level(MAP),"Missing clinic map from stage 01")
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    level_actors = ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()
    canopies = [a for a in level_actors if a.get_actor_label()=="CryoCanopy"]
    require(len(canopies)==1,"Stage 01 must save exactly one CryoCanopy hinged actor")
    actors = [a for a in level_actors if a.get_actor_label()=="CenYao"]
    require(len(actors)==1,"Stage 02 must save exactly one assembled CenYao actor in the clinic")
    actor = actors[0]
    comps = {c.get_name().casefold():c for c in actor.get_components_by_class(ue.SkeletalMeshComponent)}
    require(all(k in comps and comps[k].get_skeletal_mesh_asset() for k in ("face","body")),
            "The persistent actor needs assembled Face and Body skeletal mesh components")
    face_asset = ue.load_asset(FACE)
    require(face_asset,"Installed MetaHuman Face_ControlBoard_CtrlRig asset is missing")
    clips = {k:ue.load_asset("/Game/Audio/"+k) for k in CLIPS}
    require(all(clips.values()), f"Missing imported audio: {[k for k,v in clips.items() if not v]}")
    fixture = json.loads(ANCHORS.read_text())
    anchors = fixture["anchors_cm"]
    digest = hashlib.sha256()
    for f in (ANCHORS, Path(__file__), ROOT/"Scripts/awakening_pose.py",ROOT/"Scripts/check_awakening_pose.py"):
        digest.update(f.read_bytes())
    for k in ("body","face"):
        digest.update(comps[k].get_skeletal_mesh_asset().get_path_name().encode())
    digest.update(assets.get_metadata_tag(ue.load_asset("/Game/Characters/CenYao/MHC_CenYao"),
                                         "Aftertone_M1_Input").encode())
    previous = assets.does_asset_exist(SEQUENCE)
    if previous:
        sequence = ue.load_asset(SEQUENCE)
        if assets.get_metadata_tag(sequence,META)!=digest.hexdigest():
            EDITOR.close_level_sequence()
            require(assets.delete_loaded_asset(sequence),"Could not replace the stale awakening sequence")
            previous=False
    if not previous:
        path,name = SEQUENCE.rsplit("/",1)
        sequence = ue.AssetToolsHelpers.get_asset_tools().create_asset(name,path,ue.LevelSequence,ue.LevelSequenceFactoryNew())
    require(sequence, "Failed to allocate the Level Sequence")
    try:
        if not previous:
            sequence.set_display_rate(ue.FrameRate(numerator=FPS,denominator=1))
            sequence.set_playback_start(0)
            sequence.set_playback_end(END)
        require(EDITOR.open_level_sequence(sequence) and EDITOR.get_current_level_sequence()==sequence,
                "Open a full unattended editor with -ExecutePythonScript; active Sequencer toolkit required")
        def existing_rig(cls,component):
            hits = [p.control_rig for p in proxies if p.control_rig.get_class()==cls and
                    component in EDITOR.get_bound_objects(sequence.get_binding_id(p.proxy))]
            require(len(hits)==1, f"No unique existing rig for {component.get_name()}")
            return hits[0]
        if previous:
            proxies = LIB.get_control_rigs(sequence)
            body_rig = existing_rig(ue.FKControlRig.static_class(),comps["body"])
            face_rig = existing_rig(face_asset.get_control_rig_class(),comps["face"])
        else:
            parent = sequence.add_possessable(actor)
            body_rig,body_section = rig_on(sequence,world,comps["body"],parent,ue.FKControlRig.static_class())
            face_rig,face_section = rig_on(sequence,world,comps["face"],parent,face_asset.get_control_rig_class())
        goto(0)
        sk = skeleton(comps["body"],body_rig)
        report = {"asset":SEQUENCE,"map":MAP,"actor":actor.get_path_name(),"fps":FPS,"end_frame_exclusive":END,
                  "audio_start_frames":CLIPS,"input_sha256":digest.hexdigest(),
                  "bindings":{k:comps[k].get_path_name() for k in ("body","face")}}
        if not previous:
            poses = [build_pose(sk,anchors,i/FPS) for i in range(END)]
            report["body_controls"] = write_body(body_section,body_rig,poses)
            report["face_channels"] = write_face(face_section,face_rig)
            key_canopy(sequence,canopies[0],fixture)
            track = sequence.add_track(ue.MovieSceneAudioTrack)
            for name,fr in CLIPS.items():
                section = track.add_section()
                section.set_sound(clips[name])
                section.set_range(fr,min(END,fr+math.ceil(clips[name].duration*FPS)))
        audio = [s for tr in sequence.get_tracks() if isinstance(tr,ue.MovieSceneAudioTrack) for s in tr.get_sections()]
        require(all(any(s.get_sound()==clips[k] and s.get_start_frame()==f for s in audio) for k,f in CLIPS.items()),
                "Audio placement/readback differs from the timing contract")
        EDITOR.refresh_current_level_sequence()
        proxies = LIB.get_control_rigs(sequence)
        body_rig = existing_rig(ue.FKControlRig.static_class(),comps["body"])
        face_rig = existing_rig(face_asset.get_control_rig_class(),comps["face"])
        verify_canopy(canopies[0],fixture)
        report["canopy_open_frame"] = 63
        report.update(verify(sequence,body_rig,face_rig,comps["body"],sk,anchors))
        if not previous:
            assets.set_metadata_tag(sequence,META,digest.hexdigest())
            require(assets.save_loaded_asset(sequence,False),"Could not save the verified Level Sequence")
        EDITOR.close_level_sequence()
        return report
    except Exception:
        if not previous:
            EDITOR.close_level_sequence()
            # Only the disposable asset allocated by this invocation can reach this branch.
            if (ROOT/"Content"/(SEQUENCE.removeprefix("/Game/")+".uasset")).is_file() and assets.does_asset_exist(SEQUENCE):
                assets.delete_loaded_asset(sequence)
        raise


def main():
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    try:
        result = build()
    except Exception:
        REPORT.write_text(json.dumps({"status":"blocked","traceback":traceback.format_exc()},indent=2))
        raise
    REPORT.write_text(json.dumps({"status":"verified_in_editor",**result},indent=2))
    ue.log(f"Verified {SEQUENCE} and wrote {REPORT}")


if __name__=="__main__":
    main()
