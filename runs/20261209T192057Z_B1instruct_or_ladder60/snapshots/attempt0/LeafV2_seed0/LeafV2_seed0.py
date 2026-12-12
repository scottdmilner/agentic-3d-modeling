import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene objects
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# Leaf dimensions and resolution parameters
N_u = 130  # Longitudinal steps
N_v = 16  # Transverse steps (even)
L_total = 2.4  # Total leaf length
u_petiole_end = 0.15  # Fraction of length for petiole stem
N_teeth = 16  # Number of serration teeth along blade
tau_p = 0.72  # Tooth tip phase (forward slanting)

# Create mesh object
mesh = bpy.data.meshes.new("SerratedLeafMesh")
obj = bpy.data.objects.new("SerratedLeaf", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

grid_verts = []

# Generate surface grid
for i in range(N_u + 1):
    u = i / N_u
    y_pos = (u - 0.1) * L_total

    if u < u_petiole_end:
        # Stem / Petiole region
        factor = u / u_petiole_end
        w_stem = 0.024 + 0.008 * (1.0 - factor) ** 2
        if factor > 0.6:
            flare = ((factor - 0.6) / 0.4) ** 2
            w_stem = w_stem * (1.0 - flare) + 0.07 * flare
        half_width = w_stem
    else:
        # Blade region
        t = (u - u_petiole_end) / (1.0 - u_petiole_end)

        # Ovate shape envelope
        w_ovate = (
            0.42 * math.sin(math.pi * math.pow(t, 0.62)) * (1.0 - 0.12 * t)
        )
        w_ovate = max(0.004, w_ovate)

        # Sawtooth serration profile
        p = t * N_teeth
        k = math.floor(p)
        tau = p - k

        if tau <= tau_p:
            s = tau / tau_p
            saw = 0.1 + 0.9 * (1.1 * s - 0.1 * s * s)
        else:
            s = (tau - tau_p) / (1.0 - tau_p)
            saw = 1.0 - 0.9 * math.pow(s, 0.75)

        if t < 0.05:
            amp = 0.15 * (t / 0.05)
        elif t < 0.85:
            amp = 0.18 + 0.04 * math.sin(math.pi * t)
        else:
            amp = 0.22 * (1.0 - t) / 0.15

        serr_factor = 1.0 + amp * (saw - 0.5)
        half_width = w_ovate * serr_factor

    # Longitudinal organic curve
    z_length = -0.12 * math.sin(math.pi * math.pow(u, 0.85)) + 0.035 * math.sin(
        2.2 * math.pi * u
    )

    row = []
    for j in range(N_v + 1):
        v = -1.0 + 2.0 * (j / N_v)
        abs_v = abs(v)

        x_pos = v * half_width

        z_vshape = 0.0
        z_vein = 0.0
        z_ruffle = 0.0

        if u >= u_petiole_end:
            t = (u - u_petiole_end) / (1.0 - u_petiole_end)

            # Transverse dihedral V-fold
            z_vshape = 0.11 * math.pow(abs_v, 1.2) * half_width

            # Secondary lateral veins pointing toward serration tips
            for tooth_idx in range(N_teeth):
                t_peak = (tooth_idx + tau_p) / N_teeth
                t_start = t_peak - 0.08
                t_vein = t_start + abs_v * (t_peak - t_start)
                dt = t - t_vein
                v_dist_sq = (dt / 0.022) ** 2
                if v_dist_sq < 9.0:
                    vein_h = (
                        0.009 * math.exp(-v_dist_sq) * abs_v * (1.0 - 0.4 * t)
                    )
                    z_vein += vein_h

            # Subtle margin waviness
            z_ruffle = (
                0.007 * abs_v * abs_v * math.sin(4.0 * math.pi * t + 0.6 * v)
            )

        z_pos = z_length + z_vshape + z_vein + z_ruffle

        vert = bm.verts.new((x_pos, y_pos, z_pos))
        row.append(vert)

    grid_verts.append(row)

bm.verts.ensure_lookup_table()

# Create top surface quad faces
top_faces = []
for i in range(N_u):
    for j in range(N_v):
        v0 = grid_verts[i][j]
        v1 = grid_verts[i + 1][j]
        v2 = grid_verts[i + 1][j + 1]
        v3 = grid_verts[i][j + 1]
        face = bm.faces.new((v0, v1, v2, v3))
        top_faces.append(face)

bm.faces.ensure_lookup_table()
bm.normal_update()

orig_verts = set(bm.verts)

# Extrude surface to create 3D volumetric thickness
extruded = bmesh.ops.extrude_face_region(bm, geom=top_faces)
new_verts = set(
    elem for elem in extruded["geom"] if isinstance(elem, bmesh.types.BMVert)
)
extruded_edges = set(
    elem for elem in extruded["geom"] if isinstance(elem, bmesh.types.BMEdge)
)

# Pair original vertices with extruded top vertices
vert_map = {}
for edge in extruded_edges:
    v1, v2 = edge.verts
    if v1 in orig_verts and v2 in new_verts:
        vert_map[v1] = v2
    elif v2 in orig_verts and v1 in new_verts:
        vert_map[v2] = v1

# Offset top and bottom surfaces to form petiole stem & central midrib
for i in range(N_u + 1):
    u = i / N_u
    for j in range(N_v + 1):
        v = -1.0 + 2.0 * (j / N_v)
        abs_v = abs(v)

        v_orig = grid_verts[i][j]
        v_new = vert_map[v_orig]

        base_co = Vector(v_orig.co)

        if u < u_petiole_end:
            # Round petiole cross-section
            thick_top = 0.013 * math.sqrt(max(0.04, 1.0 - 0.8 * v * v))
            thick_bot = 0.013 * math.sqrt(max(0.04, 1.0 - 0.8 * v * v))
        else:
            # Blade cross-section with prominent underside midrib
            t = (u - u_petiole_end) / (1.0 - u_petiole_end)
            midrib_factor = math.exp(-((v / 0.16) ** 2)) * (1.0 - 0.6 * t)
            thick_midrib_bot = 0.024 * midrib_factor
            thick_midrib_top = -0.002 * midrib_factor

            thick_blade = 0.005 * (1.0 - 0.4 * abs_v)

            thick_top = thick_blade + thick_midrib_top
            thick_bot = thick_blade + thick_midrib_bot

        norm = v_orig.normal.normalized()
        if norm.length < 0.1:
            norm = Vector((0, 0, 1))

        v_new.co = base_co + norm * thick_top
        v_orig.co = base_co - norm * thick_bot

# Transfer bmesh to mesh
bm.to_mesh(mesh)
bm.free()

# Set up object, active view, and smooth shading
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.object.shade_smooth()

# Add Subdivision Surface modifier
subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf.levels = 2
subsurf.render_levels = 2

# Orient for a dynamic three-quarter perspective view
obj.rotation_euler = (math.radians(22), math.radians(-12), math.radians(35))

# Set origin to geometry bounds
bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
obj.location = (0, 0, 0)
