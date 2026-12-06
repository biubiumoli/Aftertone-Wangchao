"""Validate M1 build inputs and evidence without loading the Unreal Editor."""
import ast
import hashlib
import json
import os
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('UE58_ROOT','/Users/Shared/Epic Games/UE_5.8'))/'Engine'
RAW = ROOT/'RawAssets'
SAVED = ROOT/'Saved/M1Build'
def read(p): return json.loads(p.read_text())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
project=read(ROOT/'AftertoneUE.uproject')
ver=read(ENGINE/'Build/Build.version')
assert project['EngineAssociation']=='5.8' and (ver['MajorVersion'],ver['MinorVersion'])==(5,8)
descs={p.stem:p for p in (ENGINE/'Plugins').rglob('*.uplugin')}
plugins={p['Name']:str(descs[p['Name']].relative_to(ENGINE)) for p in project['Plugins'] if p['Enabled']}
assert set(plugins)==set('MetaHumanCharacter MetaHumanSDK MetaHuman HairStrands PythonScriptPlugin EditorScriptingUtilities ControlRig FullBodyIK MovieRenderPipeline SequencerScripting GeometryScripting'.split())
mh=descs['MetaHumanCharacter'].parent/'Content'
examples=['example_'+n+'.py' for n in 'create_asset sculpt_face sculpt_body modify_skin add_grooms add_clothing auto_rig assembly spawn_metahuman_actor'.split()]
for filename in examples:
    ast.parse((mh/'Python/examples'/filename).read_text())
sources=sorted((ROOT/'Scripts').glob('*.py'))
for src in sources: compile(src.read_bytes(),str(src),'exec')
script02=(ROOT/'Scripts/02_build_metahuman_cenyao.py').read_text()
grooms=['Hair/WI_Hair_M_SideSweptFringe','Eyebrows/WI_Eyebrows_M_Natural','Eyelashes/WI_Eyelashes_S_Fine']
items=[mh/'Optional/Grooms/Bindings'/f'{n}.uasset' for n in grooms]+[mh/'Optional/Clothing/WI_DefaultGarment.uasset']
assert all(p.is_file() for p in items) and all(n in script02 for n in grooms)
mac=(ENGINE/'Config/Mac/DataDrivenPlatformInfo.ini').read_text()
sm6=mac.split('[ShaderPlatform METAL_SM6]')[1].split('\n[')[0].replace(' ','').lower()
assert 'bsupportshairstrandgeometry=true' in sm6 and 'bsupportslumengi=true' in sm6
for part in ['Hair','Eyebrows','Eyelashes']:
    assert (mh/'Optional/Grooms/Bindings'/part).is_dir()
axes=read(RAW/'Environment/clinic_anchors.json')
assert axes['anchors_cm']['right_palm_rim'][0]<0 and axes['hinge_cm'][0]>0
wardrobe=RAW/'Wardrobe'
jacket=read(wardrobe/'jacket.json')
assert 22000<=jacket['jacket_triangles']<=38000 and jacket['jacket_triangles']<jacket['triangles']<=64000 and jacket['min_uv_determinant']>0
assert all(struct.unpack('>II',(wardrobe/f'T_Jacket_Canvas_{k}.png').read_bytes()[16:24])==(2048,2048)
           for k in ('BC','N','R'))
assert all((mh/'Optional/Presets'/(n+'.uasset')).is_file() for n in ('Vivian','Aera','Tuya','Jelena'))
attrs=read(mh/'Optional/TextureSynthesis/TS-1.3-F_UE_res-1024_nchr-153/texture_attributes.json')
assert attrs['attributes']['Face Stubble']['values'][17]==0
geometry=read(SAVED/'environment_fbx_verification.json')
assert geometry['passed'] and len(geometry['assets'])==4
for key,info in geometry['assets'].items():
    assert sha(RAW/'Environment'/(key+'.fbx'))==info['sha256']
    assert not info['any_shading_normal_reversed_by_material']
    assert info['uv']['LightmapUV']['positive_area_overlap_pairs']==0
audio={}
for p in sorted((RAW/'Audio').glob('*.wav')):
    with wave.open(str(p),'rb') as w:
        assert w.getcomptype()=='NONE' and w.getnframes()>0 and w.getsampwidth()==2
        audio[p.stem]=round(w.getnframes()/w.getframerate(),3)
assert all(k in audio for k in ('wake_call','wake_grip','wake_rise','wake_breath','awake','clinic_ambience'))
assert 16.75+audio['awake']<=20.01
images={}
for p in sorted((RAW/'Environment').glob('T_*.png')):
    data=p.read_bytes()
    assert data.startswith(b'\x89PNG\r\n\x1a\n')
    images[p.stem]=struct.unpack('>II', data[16:24])
assert len(images)==7 and images['T_OrbitDome']==(4096,2048)
motion=read(SAVED/'03_pose_offline.json')
fixture=read(SAVED/'03_fixture_offline.json')
assert motion['frames']==480 and fixture['intersections']=={} and fixture['triangle_raycasts']==34560
for record in (motion,fixture):
    for name,h in record['source_sha256'].items():
        candidates=[RAW/'Environment'/name,ROOT/'Scripts'/name,Path(record['reference'])]
        assert any(p.name==name and p.is_file() and sha(p)==h for p in candidates),name
cameras=read(SAVED/'camera_sightlines.json')
assert len(cameras)==7 and all(not c['failures'] for c in cameras.values())
report={'engine':{k:ver[k] for k in ('MajorVersion','MinorVersion','PatchVersion','Changelist')},
        'plugin_descriptors':plugins,'official_examples':examples,'wardrobe_packages':[str(p.relative_to(mh)) for p in items],
        'scripts_compiled':len(sources),'audio_duration_seconds':audio,'texture_sizes':images,
        'raw_assets_sha256':{str(p.relative_to(RAW)):sha(p) for p in sorted(RAW.rglob('*')) if p.is_file()},
        'pose_and_fixture':'Offline reference skeleton only','editor_executed':False,'passed':True}
(SAVED/'preflight.json').write_text(json.dumps(report,indent=2)+'\n')
print(f"UE {ver['MajorVersion']}.{ver['MinorVersion']}.{ver['PatchVersion']}: {len(plugins)} plugins, {len(sources)} Python files, {len(report['raw_assets_sha256'])} raw inputs; offline gates passed.")
