"""Construct the C-07 playable level from the M1 centimeter FBXs."""
import json
import re
import traceback
import sys
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0,str(ROOT/"Scripts"))
from clinic_detail_views import ensure, DETAIL_FRAMES
ENV = ROOT / 'RawAssets/Environment'
REPORT = ROOT / 'Saved/M1Build/01_environment.json'
MAP = '/Game/Maps/L_Clinic_Awakening'
FOLDER = '/Game/Environment/C07'
MANAGED = 'AftertoneM1Environment'
lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
mesh_editor = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
mel = u.MaterialEditingLibrary
V = u.Vector

def save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError('Save failed: ' + asset.get_path_name())

def import_file(path, directory):
    task = u.AssetImportTask()
    task.filename = str(path)
    task.destination_path = directory
    task.destination_name = path.stem
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    if path.suffix == '.fbx':
        options = u.FbxImportUI()
        options.set_editor_property('automated_import_should_detect_type', False)
        options.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        options.import_as_skeletal = False
        options.import_mesh = True
        options.override_full_name = True
        options.import_materials = False
        options.import_textures = False
        data = options.static_mesh_import_data
        for key,value in dict(combine_meshes=True,generate_lightmap_u_vs=False,
                auto_generate_collision=False,convert_scene=False,convert_scene_unit=True,
                force_front_x_axis=False,coordinate_system_policy=u.CoordinateSystemPolicy.KEEP_XYZ_AXES,
                normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS).items():
            data.set_editor_property(key,value)
        task.options = options
        task.factory = u.FbxFactory()
    tools.import_asset_tasks([task])
    paths = task.imported_object_paths
    asset = lib.load_asset(directory + '/' + path.stem)
    if not paths or not asset:
        raise RuntimeError(f'Import failed for {path}: {paths}')
    return asset

def token(s):
    return re.sub('[^a-z0-9]', '', str(s).lower())

def make_material(name, values, textures):
    safe = re.sub('[^A-Za-z0-9]+', '_', name).strip('_')
    path = FOLDER + '/Materials'
    key = 'M_' + safe
    m = lib.load_asset(path+'/'+key) if lib.does_asset_exist(path+'/'+key) else tools.create_asset(
        key,path,u.Material,u.MaterialFactoryNew())
    mel.delete_all_material_expressions(m)
    m.set_editor_property('two_sided', name in ('OrbitalSky','CanopyCondensate','Quilted thermal liner'))
    def node(cls, x=0, y=0):
        return mel.create_material_expression(m, cls, x, y)
    def plug(n, slot, output=''):
        if not mel.connect_material_property(n,output,getattr(u.MaterialProperty,'MP_'+slot)):
            raise RuntimeError(f'{key}: failed material connection {output} -> {slot}')
    def scalar(n):
        expr=node(u.MaterialExpressionConstant);expr.set_editor_property('r',n);return expr
    def tex(key):
        expr=node(u.MaterialExpressionTextureSample)
        expr.set_editor_property('texture', textures[key])
        ty = ('NORMAL' if key.endswith('Normal') else 'MASKS' if key.endswith('Roughness') else 'COLOR')
        expr.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+ty))
        return expr
    colour=node(u.MaterialExpressionConstant3Vector)
    colour.set_editor_property('constant',u.LinearColor(*values['rgb'],1))
    if name in ('OrbitalSky','TelemetryLCD'):
        m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
        emission=node(u.MaterialExpressionMultiply)
        emission.set_editor_property('const_b',6.5 if name=='OrbitalSky' else 4.8)
        source=tex('T_OrbitDome' if name=='OrbitalSky' else 'T_Telemetry')
        if not mel.connect_material_expressions(source,'RGB',emission,'A'):
            raise RuntimeError(f'{key}: failed emissive texture connection')
        plug(emission,'EMISSIVE_COLOR')
    else:
        if name == 'CanopyCondensate':
            m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
            m.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
            # Retain clear glass between frost islands; the source includes a real alpha channel.
            frost=tex('T_FrostOpacity')
            add=node(u.MaterialExpressionMultiply)
            mel.connect_material_expressions(frost,'A',add,'A')
            add.set_editor_property('const_b',.18)
            plug(add,'OPACITY')
            plug(tex('T_FrostNormal'),'NORMAL','RGB')
            plug(tex('T_FrostRoughness'),'ROUGHNESS','R')
        elif name == 'Quilted thermal liner':
            # Rigid static sheet intersects Cen Yao's animated knees; trousers + mattress sit cleanly underneath.
            m.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)
            plug(scalar(0.0),'OPACITY_MASK')
            plug(scalar(values['rough']),'ROUGHNESS')
        else:
            plug(scalar(values['rough']),'ROUGHNESS')
        if name=='MattressFabric': plug(tex('T_MattressNormal'),'NORMAL','RGB')
        if name in ('CoamingSteel','Bead-blasted steel'):
            plug(tex('T_Rim'),'BASE_COLOR','RGB')
        else:
            plug(colour,'BASE_COLOR')
        plug(scalar(values['metal']),'METALLIC')
        if name in ('Diffuser','Medical CRT phosphor','Opal work light'): plug(colour,'EMISSIVE_COLOR')
    mel.recompile_material(m)
    save(m)
    return m

def spawn(cls,label,xyz,aim=None):
    pos=V(*xyz)
    rot=u.MathLibrary.find_look_at_rotation(pos,V(*aim)) if aim else u.Rotator()
    actor=actors.spawn_actor_from_class(cls,pos,rot)
    if not actor: raise RuntimeError(f'Could not spawn {label}')
    actor.set_actor_label(label)
    actor.set_editor_property('tags',[u.Name(MANAGED)])
    return actor

def static_actor(mesh,label,pos,movable=False):
    a=spawn(u.StaticMeshActor,label,pos)
    c=a.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE if movable else u.ComponentMobility.STATIC)
    c.set_static_mesh(mesh)
    return a,c

def studio_light(cls,label,xyz,aim,temperature,lumens):
    a=spawn(cls,label,xyz,aim)
    l=a.get_component_by_class(u.LocalLightComponent)
    l.set_mobility(u.ComponentMobility.MOVABLE)
    l.set_use_temperature(True);l.set_temperature(temperature)
    l.set_intensity_units(u.LightUnits.LUMENS);l.set_intensity(lumens)
    l.set_attenuation_radius(680);l.set_cast_shadows(True)
    return l

def build():
    textures={}
    for p in sorted(ENV.glob('T_*.png')):
        t=import_file(p,FOLDER+'/Textures')
        if p.stem.endswith('Normal'):
            t.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP)
            t.set_editor_property('srgb',False)
            t.set_editor_property('flip_green_channel',True)  # Blender +Y tangent maps -> DirectX
        elif p.stem.endswith('Roughness'):
            t.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
            t.set_editor_property('srgb',False)
        save(t);textures[p.stem]=t
    mats={token(n):make_material(n,val,textures) for n,val in json.loads((ENV/'material_palette.json').read_text()).items()}
    meshes={}
    for p in sorted(ENV.glob('SM_*.fbx')):
        sm=import_file(p,FOLDER+'/Meshes')
        if mesh_editor.get_num_uv_channels(sm,0)<2: raise RuntimeError(f'{p.name}: missing lightmap UV')
        for idx,slot in enumerate(sm.get_editor_property('static_materials')):
            keys=[token(slot.get_editor_property(k)) for k in ('imported_material_slot_name','material_slot_name')]
            mat=next((mats[k] for k in keys if k in mats),None)
            if not mat: raise RuntimeError(f'{p.name} unknown FBX material slot {keys}')
            sm.set_material(idx,mat)
        sm.set_editor_property('light_map_coordinate_index',1)
        if p.stem in ('SM_CryoPod_Base','SM_Clinic_Room'):
            body=sm.get_editor_property('body_setup')
            body.set_editor_property('collision_trace_flag',u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        save(sm);meshes[p.stem]=sm
    sounds={p.stem:import_file(p,'/Game/Audio') for p in sorted((ROOT/'RawAssets/Audio').glob('*.wav'))}
    ambient=sounds['clinic_ambience'];ambient.set_editor_property('looping',True);save(ambient)
    anchors=json.loads((ENV/'clinic_anchors.json').read_text())
    if lib.does_asset_exist(MAP):
        if not levels.load_level(MAP): raise RuntimeError('Map load failed')
        # Component bindings in the wake sequence reference this actor. Preserve the
        # canopy actor itself across imports, along with the character and its bindings.
        canopies=[a for a in actors.get_all_level_actors() if a.get_actor_label()=='CryoCanopy']
        for a in actors.get_all_level_actors():
            if MANAGED in [str(t) for t in a.tags] and a not in canopies:
                actors.destroy_actor(a)
    else:
        lib.make_directory('/Game/Maps')
        if not levels.new_level(MAP,False): raise RuntimeError('Map creation failed')
        canopies=[]
    static_actor(meshes['SM_Clinic_Room'],'ClinicPressureCell',(0,0,0))
    static_actor(meshes['SM_CryoPod_Base'],'CryoPod',(0,0,0))
    if canopies:
        canopy=canopies[0]
        canopy.static_mesh_component.set_static_mesh(meshes['SM_CryoPod_Canopy'])
        canopy.set_actor_location_and_rotation(V(*anchors['hinge_cm']),u.Rotator(),False,True)
    else:
        canopy,_=static_actor(meshes['SM_CryoPod_Canopy'],'CryoCanopy',anchors['hinge_cm'],True)
    canopy.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    _,dome=static_actor(meshes['SM_OrbitalSky'],'OrbitHorizon',(0,0,0))
    dome.set_cast_shadow(False);dome.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    # Transparent pressure windows close the physical boundary without a convex hull
    # across the whole room. The floor and coaming use per-triangle static collision.
    cube=lib.load_asset('/Engine/BasicShapes/Cube')
    for side in [-1,1]:
        _,c=static_actor(cube,'PressureWindow_'+str(side),(side*399,0,180))
        c.set_world_scale3d(V(.08,9,2.6));c.set_visibility(False);c.set_cast_shadow(False)
        c.set_collision_profile_name('BlockAll')
    key=studio_light(u.RectLight,'AmberServiceKey',(-146,81,223),(0,-10,138),3300,950)
    key.set_source_width(118);key.set_source_height(78)
    rim=studio_light(u.SpotLight,'GroomEdge',(-90,-134,192),(0,-23,144),3000,460)
    rim.set_inner_cone_angle(24);rim.set_outer_cone_angle(44);rim.set_source_radius(48)
    fill=studio_light(u.RectLight,'ColdViewportBounce',(155,18,203),(0,0,128),7800,380)
    fill.set_source_width(145);fill.set_source_height(85)
    sky=spawn(u.SkyLight,'OrbitalSkylight',(0,0,240)).get_component_by_class(u.SkyLightComponent)
    sky.set_mobility(u.ComponentMobility.MOVABLE);sky.set_intensity(.18)
    sky.set_light_color(u.LinearColor(.72,.89,1,1));sky.set_editor_property('sky_distance_threshold',16000)
    fog=spawn(u.ExponentialHeightFog,'ClinicAir',(0,0,60)).get_component_by_class(u.ExponentialHeightFogComponent)
    fog.set_fog_density(.008);fog.set_volumetric_fog(True);fog.set_volumetric_fog_distance(1500)
    fog.set_fog_cutoff_distance(15000);fog.set_fog_inscattering_color(u.LinearColor(.13,.26,.30,1))
    for side in (-1,1):
        f=spawn(u.LocalFogVolume,'CoamingMist_'+str(side),(side*49,47,78))
        f.set_actor_scale3d(V(.085,.085,.085))
        fc=f.get_component_by_class(u.LocalFogVolumeComponent)
        fc.set_radial_fog_extinction(.18);fc.set_height_fog_extinction(.10)
        fc.set_fog_albedo(u.LinearColor(.43,.69,.72,1))
    post=spawn(u.PostProcessVolume,'C07ColorGrade',(0,0,180))
    post.set_editor_property('unbound',True)
    pp=post.get_editor_property('settings')
    for n,value in dict(vignette_intensity=.24,bloom_intensity=.10,auto_exposure_min_brightness=5.6,
                        auto_exposure_max_brightness=5.6,auto_exposure_bias=-1.10).items():
        pp.set_editor_property('override_'+n,True);pp.set_editor_property(n,value)
    post.set_editor_property('settings',pp)
    spawn(u.PlayerStart,'PlayerEntry',(-94,177,88),(0,-16,88))
    sound=spawn(u.AmbientSound,'ClinicVent',(0,0,290)).get_component_by_class(u.AudioComponent)
    sound.set_sound(ambient)
    cameras={
        'SupineStart':((-155,45,195),(0,15,96),34),
        'Front':((-56,138,165),(2,22,144),70),
        'ThreeQuarter':((-155,112,162),(-6,22,122),42),
        'Side':((-192,18,150),(-2,15,114),36),
        'Rear':((-36,-195,176),(0,18,128),45),
        'Overhead':((2,-16,245),(-4,-10,108),40)}
    for name,(pos,look,lens) in cameras.items():
        cam=spawn(u.CineCameraActor,'Audit_'+name,pos,look).get_cine_camera_component()
        film=cam.get_editor_property('filmback')
        film.set_editor_property('sensor_width',36.0);film.set_editor_property('sensor_height',20.25)
        cam.set_editor_property('filmback',film)
        cam.set_editor_property('current_focal_length', float(lens))
        focus=cam.get_editor_property('focus_settings')
        focus.set_editor_property('focus_method',u.CameraFocusMethod.DISABLE)
        cam.set_editor_property('focus_settings',focus)
    ensure(u, ROOT)
    if not levels.save_current_level(): raise RuntimeError('Map save failed')
    return dict(status='built',level=MAP,mesh_count=len(meshes),textures=list(textures),
                sounds=list(sounds),cameras=list(cameras)+[n.removeprefix("Audit_") for n in DETAIL_FRAMES])

REPORT.parent.mkdir(parents=True,exist_ok=True)
try:
    result=build()
except Exception:
    result={'status':'failed','error':traceback.format_exc()}
    REPORT.write_text(json.dumps(result,indent=2));u.log_error(result['error']);raise
REPORT.write_text(json.dumps(result,indent=2))
u.log('C-07 level built: '+MAP)
