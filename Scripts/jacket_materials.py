"""Author importable UE materials with shared, colour-space-correct tiled fabric maps."""
def assign(ue, mesh, folder, raw, save):
    tools=ue.AssetToolsHelpers.get_asset_tools()
    lib=ue.EditorAssetLibrary
    mel=ue.MaterialEditingLibrary
    textures={}
    for suffix in ("BC","N","R"):
        name="T_Jacket_Canvas_"+suffix
        task=ue.AssetImportTask()
        task.filename=str(raw/(name+".png"))
        task.destination_path=folder+"/Textures"
        task.automated=True
        task.replace_existing=True
        tools.import_asset_tasks([task])
        tex=lib.load_asset(task.destination_path+"/"+name)
        if not isinstance(tex,ue.Texture2D) or tex.blueprint_get_size_x()!=2048 or tex.blueprint_get_size_y()!=2048:
            raise RuntimeError(f"Invalid 2K cloth texture {name}")
        compression={"N":ue.TextureCompressionSettings.TC_NORMALMAP,
            "R":ue.TextureCompressionSettings.TC_MASKS,"BC":ue.TextureCompressionSettings.TC_DEFAULT}[suffix]
        tex.set_editor_property("compression_settings",compression)
        tex.set_editor_property("srgb",suffix=="BC")
        if suffix=="N":
            tex.set_editor_property("flip_green_channel",False)
        save(tex)
        textures[suffix]=tex
    inner_cloth = {
        "M_CY_Undershirt": ((.018,.022,.026),.35,.91,.14),
        "M_CY_Trousers": ((.024,.029,.034),.65,.88,.18),
    }
    for i,slot in enumerate(mesh.static_materials):
        name=str(slot.material_slot_name)
        if name not in ("M_CY_Canvas","M_CY_Facings","M_CY_Seam","M_CY_Snaps",*inner_cloth):
            raise ValueError(f"Unknown FBX material {name}")
        path=folder+"/"+name
        m=lib.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset(name,folder,ue.Material,ue.MaterialFactoryNew())
        mel.delete_all_material_expressions(m)
        m.set_editor_property("two_sided",True)
        def node(cls,x,y):
            return mel.create_material_expression(m,cls,x,y)
        def wire(a,output,b,input_name):
            if not mel.connect_material_expressions(a,output,b,input_name):
                raise ValueError(f"{name}: shader connection {input_name}")
        def plug(a,out,prop):
            if not mel.connect_material_property(a,out,getattr(ue.MaterialProperty,"MP_"+prop)):
                raise ValueError(f"{name}: material property {prop}")
        def scalar(value,y):
            n=node(ue.MaterialExpressionConstant,-160,y)
            n.set_editor_property("r",value)
            return n
        coord=node(ue.MaterialExpressionTextureCoordinate,-800,0)
        coord.set_editor_property("UTiling",4.)
        coord.set_editor_property("VTiling",4.)
        # Select the woven or twin-needle strip without baking repeated seams onto the main panels.
        seam=name=="M_CY_Seam"
        scale=node(ue.MaterialExpressionConstant2Vector,-1100,220)
        scale.set_editor_property("r",1.)
        scale.set_editor_property("g",.125 if seam else .875)
        wrap=node(ue.MaterialExpressionFrac,-990,0)
        wire(coord,"",wrap,"")
        def scaled(uv,y):
            n=node(ue.MaterialExpressionMultiply,-780,y)
            wire(uv,"",n,"A")
            wire(scale,"",n,"B")
            return n
        atlas=scaled(wrap,30)
        if seam:
            offset=node(ue.MaterialExpressionConstant2Vector,-730,170)
            offset.set_editor_property("g",.875)
            shifted=node(ue.MaterialExpressionAdd,-560,30)
            wire(atlas,"",shifted,"A")
            wire(offset,"",shifted,"B")
            atlas=shifted
        unwrapped=scaled(coord,400)
        derivatives=[]
        for cls,y in ((ue.MaterialExpressionDDX,580),(ue.MaterialExpressionDDY,710)):
            derivative=node(cls,-530,y)
            wire(unwrapped,"",derivative,"")
            derivatives.append(derivative)
        def sample(key,typ,y):
            n=node(ue.MaterialExpressionTextureSample,-570,y)
            n.set_editor_property("texture",textures[key])
            n.set_editor_property("sampler_type",getattr(ue.MaterialSamplerType,"SAMPLERTYPE_"+typ))
            n.set_editor_property("mip_value_mode",ue.TextureMipValueMode.TMVM_DERIVATIVE)
            wire(atlas,"",n,"UVs")
            for derivative,pin in zip(derivatives,("DDX(UVs)","DDY(UVs)")):
                wire(derivative,"",n,pin)
            return n
        if name=="M_CY_Snaps":
            tint=node(ue.MaterialExpressionConstant3Vector,-360,0)
            tint.set_editor_property("constant",ue.LinearColor(.43,.39,.32,1))
            plug(tint,"","BASE_COLOR")
            plug(scalar(.85,120),"","METALLIC")
            plug(scalar(.42,220),"","ROUGHNESS")
            # Finer, shallow brushed machining marks on the press studs.
            coord.set_editor_property("UTiling",2.0)
            coord.set_editor_property("VTiling",24.0)
            flatten=node(ue.MaterialExpressionLinearInterpolate,-150,350)
            flat=node(ue.MaterialExpressionConstant3Vector,-360,550)
            flat.set_editor_property("constant",ue.LinearColor(0,0,1,1))
            wire(flat,"",flatten,"A")
            wire(sample("N","NORMAL",350),"RGB",flatten,"B")
            flatten.set_editor_property("const_alpha",.12)
            plug(flatten,"","NORMAL")
        elif name in inner_cloth:
            rgb,strength,roughness,specular = inner_cloth[name]
            tint=node(ue.MaterialExpressionConstant3Vector,-360,0)
            tint.set_editor_property("constant",ue.LinearColor(*rgb,1.))
            plug(tint,"","BASE_COLOR")
            flat=node(ue.MaterialExpressionConstant3Vector,-360,550)
            flat.set_editor_property("constant",ue.LinearColor(0,0,1,1))
            normal=node(ue.MaterialExpressionLinearInterpolate,-150,350)
            wire(flat,"",normal,"A")
            wire(sample("N","NORMAL",350),"RGB",normal,"B")
            normal.set_editor_property("const_alpha",strength)
            plug(normal,"","NORMAL")
            plug(scalar(roughness,500),"","ROUGHNESS")
            plug(scalar(specular,700),"","SPECULAR")
        else:
            tint=node(ue.MaterialExpressionMultiply,-250,0)
            tint.set_editor_property("const_b",{"M_CY_Canvas":1.0,"M_CY_Facings":.73,"M_CY_Seam":.83}[name])
            wire(sample("BC","COLOR",0),"RGB",tint,"A")
            wear=node(ue.MaterialExpressionVertexColor,-550,-190)
            worn=node(ue.MaterialExpressionMultiply,-40,0)
            wire(tint,"",worn,"A")
            wire(wear,"R",worn,"B")
            plug(worn,"","BASE_COLOR")
            plug(sample("N","NORMAL",250),"RGB","NORMAL")
            floor=node(ue.MaterialExpressionMax,-200,480)
            floor.set_editor_property("const_b",.82)
            wire(sample("R","MASKS",510),"R",floor,"A")
            rough=node(ue.MaterialExpressionLinearInterpolate,0,500)
            rough.set_editor_property("const_b",.82)
            wire(floor,"",rough,"A")
            wire(wear,"B",rough,"Alpha")
            plug(rough,"","ROUGHNESS")
            plug(scalar(.20,700),"","SPECULAR")
        mel.recompile_material(m)
        save(m)
        mesh.set_material(i,m)
    save(mesh)
