import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_materials():
    # 1. Carapace Material
    mat_carapace = bpy.data.materials.new(name="Carapace_Mat")
    mat_carapace.use_nodes = True
    nodes = mat_carapace.node_tree.nodes
    links = mat_carapace.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Roughness'].default_value = 0.25
        tex_noise = nodes.new(type='ShaderNodeTexNoise')
        tex_noise.inputs['Scale'].default_value = 12.0
        tex_noise.inputs['Detail'].default_value = 4.0
        
        ramp = nodes.new(type='ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position = 0.2
        ramp.color_ramp.elements[0].color = (0.12, 0.02, 0.01, 1.0)
        ramp.color_ramp.elements[1].position = 0.8
        ramp.color_ramp.elements[1].color = (0.35, 0.06, 0.02, 1.0)
        
        links.new(tex_noise.outputs['Factor'], ramp.inputs['Factor'])
        links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # 2. Dominant Claw Material (Red gradient to white tips)
    mat_claw_dom = bpy.data.materials.new(name="ClawDom_Mat")
    mat_claw_dom.use_nodes = True
    nodes_c = mat_claw_dom.node_tree.nodes
    links_c = mat_claw_dom.node_tree.links
    bsdf_c = nodes_c.get("Principled BSDF")
    if bsdf_c:
        bsdf_c.inputs['Roughness'].default_value = 0.2
        tex_coord = nodes_c.new(type='ShaderNodeTexCoord')
        mapping = nodes_c.new(type='ShaderNodeMapping')
        mapping.inputs['Rotation'].default_value = (0, 0, 0)
        
        gradient = nodes_c.new(type='ShaderNodeTexGradient')
        gradient.gradient_type = 'LINEAR'
        
        ramp_c = nodes_c.new(type='ShaderNodeValToRGB')
        ramp_c.color_ramp.elements[0].position = 0.2
        ramp_c.color_ramp.elements[0].color = (0.7, 0.05, 0.02, 1.0)
        ramp_c.color_ramp.elements[1].position = 0.75
        ramp_c.color_ramp.elements[1].color = (0.92, 0.88, 0.80, 1.0)
        
        links_c.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
        links_c.new(mapping.outputs['Vector'], gradient.inputs['Vector'])
        links_c.new(gradient.outputs['Factor'], ramp_c.inputs['Factor'])
        links_c.new(ramp_c.outputs['Color'], bsdf_c.inputs['Base Color'])

    # 3. Leg Material (Orange-Brown)
    mat_leg = bpy.data.materials.new(name="Leg_Mat")
    mat_leg.use_nodes = True
    bsdf_l = mat_leg.node_tree.nodes.get("Principled BSDF")
    if bsdf_l:
        bsdf_l.inputs['Base Color'].default_value = (0.55, 0.18, 0.03, 1.0)
        bsdf_l.inputs['Roughness'].default_value = 0.35

    # 4. Eyestalk & Eye Materials
    mat_stalk = bpy.data.materials.new(name="Stalk_Mat")
    mat_stalk.use_nodes = True
    bsdf_s = mat_stalk.node_tree.nodes.get("Principled BSDF")
    if bsdf_s:
        bsdf_s.inputs['Base Color'].default_value = (0.88, 0.85, 0.75, 1.0)
        bsdf_s.inputs['Roughness'].default_value = 0.3

    mat_eye = bpy.data.materials.new(name="Eye_Mat")
    mat_eye.use_nodes = True
    bsdf_e = mat_eye.node_tree.nodes.get("Principled BSDF")
    if bsdf_e:
        bsdf_e.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
        bsdf_e.inputs['Roughness'].default_value = 0.05

    return {
        'carapace': mat_carapace,
        'claw_dom': mat_claw_dom,
        'leg': mat_leg,
        'stalk': mat_stalk,
        'eye': mat_eye
    }

def build_carapace(materials):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=1.0)
    
    # Reshape sphere into wide shore-crab carapace
    for v in bm.verts:
        x, y, z = v.co
        
        # Flatten top and bottom
        z_scale = 0.35 if z >= 0 else 0.25
        z *= z_scale
        
        # Broad fan shape (widest in front-middle)
        x_width = 1.6 * (1.0 - 0.25 * (y - 0.2)**2)
        x *= x_width
        
        # Taper posterior
        if y < 0:
            x *= (1.0 + y * 0.3)
            
        # Lateral teeth / serrations along margins
        dist_xy = math.sqrt(x*x + y*y)
        if dist_xy > 0.7 and abs(x) > 0.5:
            tooth = math.sin(math.atan2(y, abs(x)) * 12.0) * 0.04
            x += math.copysign(tooth, x)
            
        # Front central margin & eye notches
        if y > 0.6:
            if 0.2 < abs(x) < 0.5:
                y -= 0.08  # Orbit sockets
                z -= 0.03
            elif abs(x) <= 0.2:
                y += 0.05  # Rostrum
                
        v.co = Vector((x, y, z))

    mesh = bpy.data.meshes.new("CarapaceMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    for p in mesh.polygons: p.use_smooth = True
    obj.data.materials.append(materials['carapace'])
    
    return obj

def build_eyestalks(carapace, materials):
    for side in [-1, 1]:
        # Stalk
        bm_s = bmesh.new()
        bmesh.ops.create_cone(bm_s, cap_ends=True, segments=12, radius1=0.03, radius2=0.04, depth=0.18)
        mesh_s = bpy.data.meshes.new("StalkMesh")
        bm_s.to_mesh(mesh_s)
        bm_s.free()
        
        stalk = bpy.data.objects.new("Eyestalk", mesh_s)
        bpy.context.collection.objects.link(stalk)
        stalk.parent = carapace
        stalk.location = Vector((side * 0.32, 0.68, 0.05))
        stalk.rotation_euler = Euler((math.radians(35), math.radians(-side * 25), math.radians(side * 20)), 'XYZ')
        stalk.data.materials.append(materials['stalk'])
        
        # Black eye cornea
        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=12, v_segments=10, radius=0.045)
        mesh_e = bpy.data.meshes.new("EyeMesh")
        bm_e.to_mesh(mesh_e)
        bm_e.free()
        
        eye = bpy.data.objects.new("Eye", mesh_e)
        bpy.context.collection.objects.link(eye)
        eye.parent = stalk
        eye.location = Vector((0, 0, 0.09))
        eye.data.materials.append(materials['eye'])
        
        for p in mesh_s.polygons: p.use_smooth = True
        for p in mesh_e.polygons: p.use_smooth = True

def build_claw(carapace, side, is_dominant, materials):
    # Scale: Dominant claw is substantially larger
    scale = 1.4 if is_dominant else 0.85
    mat = materials['claw_dom'] if is_dominant else materials['carapace']
    
    # Palm (Propodus) & Fixed finger
    bm_palm = bmesh.new()
    bmesh.ops.create_uvsphere(bm_palm, u_segments=20, v_segments=14, radius=0.22)
    for v in bm_palm.verts:
        x, y, z = v.co
        x *= 0.8 * scale
        y *= 1.4 * scale
        z *= 0.75 * scale
        
        # Curve fixed finger forward
        if y > 0:
            t = y / (0.3 * scale)
            x -= side * t**1.5 * 0.08 * scale
            z -= t**1.5 * 0.05 * scale
            x *= max(0.1, 1.0 - t*0.5)
            z *= max(0.1, 1.0 - t*0.5)
            
        v.co = Vector((x, y, z))
        
    mesh_palm = bpy.data.meshes.new("PalmMesh")
    bm_palm.to_mesh(mesh_palm)
    bm_palm.free()
    
    palm = bpy.data.objects.new("ClawPalm", mesh_palm)
    bpy.context.collection.objects.link(palm)
    palm.parent = carapace
    palm.data.materials.append(mat)
    
    # Movable Upper Finger (Dactylus)
    bm_dact = bmesh.new()
    bmesh.ops.create_uvsphere(bm_dact, u_segments=16, v_segments=12, radius=0.15)
    for v in bm_dact.verts:
        x, y, z = v.co
        x *= 0.65 * scale
        y *= 1.5 * scale
        z *= 0.5 * scale
        
        if y > 0:
            t = y / (0.22 * scale)
            x -= side * t**1.5 * 0.07 * scale
            z -= t**1.5 * 0.12 * scale
            x *= max(0.1, 1.0 - t*0.55)
            z *= max(0.1, 1.0 - t*0.55)
            
        v.co = Vector((x, y, z))
        
    mesh_dact = bpy.data.meshes.new("DactMesh")
    bm_dact.to_mesh(mesh_dact)
    bm_dact.free()
    
    dact = bpy.data.objects.new("ClawDactyl", mesh_dact)
    bpy.context.collection.objects.link(dact)
    dact.parent = palm
    dact.location = Vector((0, 0.08 * scale, 0.12 * scale))
    dact.rotation_euler = Euler((math.radians(-25 if is_dominant else -15), math.radians(side * 8), 0), 'XYZ')
    dact.data.materials.append(mat)
    
    # Arm Joint (Merus / Carpus)
    bm_arm = bmesh.new()
    bmesh.ops.create_cone(bm_arm, cap_ends=True, segments=12, radius1=0.11 * scale, radius2=0.15 * scale, depth=0.35 * scale)
    mesh_arm = bpy.data.meshes.new("ArmMesh")
    bm_arm.to_mesh(mesh_arm)
    bm_arm.free()
    
    arm = bpy.data.objects.new("ClawArm", mesh_arm)
    bpy.context.collection.objects.link(arm)
    arm.parent = palm
    arm.location = Vector((-side * 0.12 * scale, -0.2 * scale, -0.05 * scale))
    arm.rotation_euler = Euler((math.radians(70), math.radians(-side * 40), math.radians(side * 15)), 'XYZ')
    arm.data.materials.append(mat)
    
    for obj in [palm, dact, arm]:
        mod = obj.modifiers.new("Subsurf", 'SUBSURF')
        mod.levels = 1
        mod.render_levels = 2
        for p in obj.data.polygons: p.use_smooth = True
        
    # Positioning on carapace
    posX = side * (0.95 + (0.3 if is_dominant else 0.05))
    posY = 0.55 + (0.1 if is_dominant else 0.0)
    posZ = -0.08
    
    palm.location = Vector((posX, posY, posZ))
    palm.rotation_euler = Euler((math.radians(10), math.radians(-side * 25), math.radians(-side * 30)), 'XYZ')

def build_walking_legs(carapace, materials):
    # 4 legs per side, spreading outwards and arching downwards
    leg_configs = [
        {'y_off': 0.35, 'angle': 30, 'len': 1.0},
        {'y_off': 0.10, 'angle': 10, 'len': 1.05},
        {'y_off': -0.15, 'angle': -15, 'len': 1.0},
        {'y_off': -0.40, 'angle': -40, 'len': 0.88},
    ]
    
    for side in [-1, 1]:
        for idx, cfg in enumerate(leg_configs):
            base = bpy.data.objects.new(f"LegBase_{idx}_{'R' if side>0 else 'L'}", None)
            bpy.context.collection.objects.link(base)
            base.parent = carapace
            base.location = Vector((side * 0.75, cfg['y_off'], -0.1))
            base.rotation_euler = Euler((0, 0, math.radians(side * cfg['angle'])), 'XYZ')
            
            sc = cfg['len']
            
            # Segment 1: Merus (extends outward and upward)
            bm1 = bmesh.new()
            bmesh.ops.create_cone(bm1, cap_ends=True, segments=10, radius1=0.065 * sc, radius2=0.045 * sc, depth=0.5 * sc)
            mesh1 = bpy.data.meshes.new("LegSeg1")
            bm1.to_mesh(mesh1)
            bm1.free()
            
            seg1 = bpy.data.objects.new("Merus", mesh1)
            bpy.context.collection.objects.link(seg1)
            seg1.parent = base
            seg1.location = Vector((side * 0.22 * sc, 0, 0.08 * sc))
            seg1.rotation_euler = Euler((0, math.radians(side * 70), 0), 'XYZ')
            seg1.data.materials.append(materials['leg'])
            
            # Segment 2: Propodus (bends downward)
            bm2 = bmesh.new()
            bmesh.ops.create_cone(bm2, cap_ends=True, segments=10, radius1=0.042 * sc, radius2=0.028 * sc, depth=0.52 * sc)
            mesh2 = bpy.data.meshes.new("LegSeg2")
            bm2.to_mesh(mesh2)
            bm2.free()
            
            seg2 = bpy.data.objects.new("Propodus", mesh2)
            bpy.context.collection.objects.link(seg2)
            seg2.parent = seg1
            seg2.location = Vector((0, 0, 0.24 * sc))
            seg2.rotation_euler = Euler((0, math.radians(-side * 60), 0), 'XYZ')
            seg2.data.materials.append(materials['leg'])
            
            # Segment 3: Dactylus / Curved Claw Tip
            bm3 = bmesh.new()
            bmesh.ops.create_cone(bm3, cap_ends=True, segments=10, radius1=0.025 * sc, radius2=0.005 * sc, depth=0.4 * sc)
            for v in bm3.verts:
                if v.co.z > 0:
                    v.co.x += (v.co.z / (0.4 * sc))**2 * 0.05 * side
            mesh3 = bpy.data.meshes.new("LegSeg3")
            bm3.to_mesh(mesh3)
            bm3.free()
            
            seg3 = bpy.data.objects.new("Dactylus", mesh3)
            bpy.context.collection.objects.link(seg3)
            seg3.parent = seg2
            seg3.location = Vector((0, 0, 0.24 * sc))
            seg3.rotation_euler = Euler((0, math.radians(-side * 35), 0), 'XYZ')
            seg3.data.materials.append(materials['leg'])
            
            for s in [seg1, seg2, seg3]:
                mod = s.modifiers.new("Subsurf", 'SUBSURF')
                mod.levels = 1
                mod.render_levels = 2
                for p in s.data.polygons: p.use_smooth = True

def main():
    clear_scene()
    materials = create_materials()
    
    carapace = build_carapace(materials)
    build_eyestalks(carapace, materials)
    
    # Right claw dominant, left claw minor
    build_claw(carapace, side=1.0, is_dominant=True, materials=materials)
    build_claw(carapace, side=-1.0, is_dominant=False, materials=materials)
    
    build_walking_legs(carapace, materials)
    
    bpy.context.view_layer.objects.active = carapace
    carapace.select_set(True)

if __name__ == "__main__":
    main()