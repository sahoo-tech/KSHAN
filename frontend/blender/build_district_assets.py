"""Blender 4.3 procedural architectural maquette GLB builder for KSHAN Commercial District.

Run with:
    "C:\\Program Files\\Blender Foundation\\Blender 4.3\\blender.exe" --background --python frontend/blender/build_district_assets.py
"""
from __future__ import annotations

import math
import os
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

OUT_DIR = Path(__file__).resolve().parents[1] / "public" / "models"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_rgba(hex_str: str) -> tuple[float, float, float, float]:
    h = hex_str.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), 1.0)


def make_mat(name: str, hex_color: str, roughness: float = 0.72, metallic: float = 0.0, alpha: float = 1.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = hex_rgba(hex_color)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if alpha < 1.0:
            bsdf.inputs["Alpha"].default_value = alpha
            mat.blend_method = "BLEND" if hasattr(mat, "blend_method") else "OPAQUE"
    return mat


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def init_palette():
    return {
        "ivory": make_mat("Maquette_Ivory", "#F3F0E8", roughness=0.82),
        "ivory_warm": make_mat("Maquette_IvoryWarm", "#EAE4D6", roughness=0.85),
        "charcoal": make_mat("Maquette_Charcoal", "#20211F", roughness=0.62),
        "graphite": make_mat("Maquette_Graphite", "#30312E", roughness=0.55, metallic=0.15),
        "cobalt": make_mat("Maquette_Cobalt", "#526B91", roughness=0.58),
        "orange": make_mat("Maquette_Orange", "#C56C45", roughness=0.66),
        "sage": make_mat("Maquette_Sage", "#89947D", roughness=0.78),
        "stone": make_mat("Maquette_Stone", "#B9B5AB", roughness=0.88),
        "glass": make_mat("Maquette_Glass", "#DCE3EC", roughness=0.15, metallic=0.05, alpha=0.62),
        "timber": make_mat("Maquette_Timber", "#A97D56", roughness=0.72),
        "metal": make_mat("Maquette_Metal", "#787B7A", roughness=0.38, metallic=0.75),
    }


def add_box(name: str, loc: tuple[float, float, float], size: tuple[float, float, float], mat, bevel: float = 0.02, rot=(0.0, 0.0, 0.0)):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.18), segments=2, affect="EDGES")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    return obj


def add_cyl(name: str, loc: tuple[float, float, float], radius: float, depth: float, mat, segs: int = 16, rot=(0.0, 0.0, 0.0)):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius, depth=depth)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    return obj


def add_wedge(name: str, loc: tuple[float, float, float], size: tuple[float, float, float], mat):
    """Pitched roof prism along X axis."""
    w, d, h = size
    verts = [
        (-w / 2, -d / 2, 0),
        (w / 2, -d / 2, 0),
        (w / 2, d / 2, 0),
        (-w / 2, d / 2, 0),
        (-w / 2, 0, h),
        (w / 2, 0, h),
    ]
    faces = [
        (0, 3, 2, 1),
        (0, 1, 5, 4),
        (2, 3, 4, 5),
        (0, 4, 3),
        (1, 2, 5),
    ]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    return obj


def export_all(filename: str):
    bpy.ops.object.select_all(action="SELECT")
    out_path = str(OUT_DIR / filename)
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
    )
    print(f"Exported {out_path}")


def build_kirana():
    clear_scene()
    m = init_palette()
    # Stone plinth + step
    add_box("plinth", (0, 0, 0.12), (4.2, 3.6, 0.24), m["stone"], 0.03)
    add_box("front_step", (0, 1.92, 0.07), (2.4, 0.36, 0.14), m["stone"], 0.02)
    # Main plaster volume
    add_box("body", (0, -0.1, 1.38), (3.8, 3.1, 2.3), m["ivory"], 0.04)
    # Upper cornice & parapet
    add_box("cornice", (0, -0.1, 2.62), (4.05, 3.35, 0.20), m["ivory_warm"], 0.03)
    add_box("parapet_cap", (0, -0.1, 2.82), (3.9, 3.2, 0.22), m["charcoal"], 0.02)
    # Storefront recessed window & timber counter
    add_box("shopfront_frame", (0, 1.44, 1.12), (3.1, 0.14, 1.68), m["graphite"], 0.015)
    add_box("shopfront_glass", (0, 1.45, 1.18), (2.86, 0.06, 1.44), m["glass"], 0.005)
    add_box("counter", (0, 1.64, 0.62), (2.8, 0.38, 0.68), m["timber"], 0.02)
    # Striped oxidised orange + ivory awning
    for i in range(7):
        x = -1.35 + i * 0.45
        mat = m["orange"] if i % 2 == 0 else m["ivory"]
        add_box(f"awning_{i}", (x, 1.92, 2.02), (0.43, 0.92, 0.08), mat, 0.01, rot=(0.34, 0, 0))
    # Signage fascia board
    add_box("sign_board", (0, 1.54, 2.36), (2.9, 0.12, 0.34), m["charcoal"], 0.015)
    add_box("sign_accent", (-1.18, 1.61, 2.36), (0.28, 0.04, 0.22), m["orange"], 0.01)
    # Grain sacks & display crate outside
    add_box("crate_base", (-1.35, 1.78, 0.42), (0.68, 0.48, 0.36), m["timber"], 0.02)
    add_cyl("sack_1", (1.28, 1.74, 0.45), 0.22, 0.42, m["ivory_warm"], 12)
    add_cyl("sack_2", (1.58, 1.72, 0.40), 0.18, 0.34, m["sage"], 12)
    # Rooftop water tank (authentic neighbourhood detail)
    add_cyl("water_tank", (-1.1, -0.8, 3.25), 0.45, 0.72, m["cobalt"], 16)
    export_all("kirana_shop.glb")


def build_clothing():
    clear_scene()
    m = init_palette()
    add_box("plinth", (0, 0, 0.12), (4.0, 3.8, 0.24), m["stone"], 0.03)
    add_box("lower_body", (0, -0.05, 1.45), (3.7, 3.3, 2.45), m["ivory_warm"], 0.04)
    add_box("upper_body", (0, -0.15, 3.15), (3.55, 3.1, 1.15), m["ivory"], 0.04)
    add_box("roof_slab", (0, -0.15, 3.82), (3.85, 3.35, 0.22), m["charcoal"], 0.02)
    # Tall architectural display bays
    for x in (-0.95, 0.95):
        add_box(f"bay_frame_{x}", (x, 1.60, 1.38), (1.35, 0.16, 2.15), m["graphite"], 0.02)
        add_box(f"bay_glass_{x}", (x, 1.61, 1.38), (1.16, 0.06, 1.92), m["glass"], 0.005)
        add_box(f"pedestal_{x}", (x, 1.32, 0.55), (0.65, 0.45, 0.56), m["stone"], 0.02)
    # Center portal door
    add_box("door_frame", (0, 1.56, 1.28), (0.85, 0.20, 2.0), m["charcoal"], 0.02)
    add_box("canopy", (0, 1.95, 2.42), (3.5, 0.72, 0.10), m["cobalt"], 0.02)
    # Upper floor vertical fins
    for i in range(5):
        x = -1.2 + i * 0.6
        add_box(f"fin_{i}", (x, 1.45, 3.15), (0.10, 0.18, 0.92), m["graphite"], 0.01)
    export_all("clothing_store.glb")


def build_electronics():
    clear_scene()
    m = init_palette()
    add_box("plinth", (0, 0, 0.12), (4.2, 3.6, 0.24), m["stone"], 0.03)
    add_box("main_box", (0, -0.05, 1.52), (3.85, 3.2, 2.55), m["ivory"], 0.04)
    # Cantilevered cobalt fascia & overhang
    add_box("canopy", (0, 1.85, 2.25), (4.1, 0.95, 0.16), m["charcoal"], 0.02)
    add_box("cobalt_band", (0, 2.30, 2.25), (4.12, 0.10, 0.26), m["cobalt"], 0.01)
    # Horizontal architectural louvers above fascia
    for i in range(4):
        z = 2.55 + i * 0.14
        add_box(f"louver_{i}", (0, 1.62, z), (3.7, 0.18, 0.05), m["graphite"], 0.01)
    # Wide glazed frontage
    add_box("glass_wall", (0, 1.54, 1.18), (3.35, 0.08, 1.82), m["glass"], 0.01)
    add_box("mullion_l", (-1.1, 1.55, 1.18), (0.08, 0.12, 1.84), m["graphite"], 0.01)
    add_box("mullion_r", (1.1, 1.55, 1.18), (0.08, 0.12, 1.84), m["graphite"], 0.01)
    # Rooftop HVAC boxes
    add_box("hvac_1", (-0.9, -0.6, 3.05), (0.9, 0.7, 0.48), m["metal"], 0.02)
    add_box("hvac_2", (0.4, -0.6, 2.98), (0.65, 0.55, 0.36), m["graphite"], 0.02)
    export_all("electronics_store.glb")


def build_hardware():
    clear_scene()
    m = init_palette()
    add_box("plinth", (0, 0, 0.12), (4.4, 3.8, 0.24), m["stone"], 0.03)
    add_box("body", (0, -0.1, 1.48), (4.0, 3.3, 2.5), m["ivory_warm"], 0.04)
    # Industrial corrugated charcoal roof deck
    add_box("roof_base", (0, -0.1, 2.82), (4.2, 3.5, 0.18), m["charcoal"], 0.02)
    for i in range(6):
        x = -1.75 + i * 0.7
        add_box(f"rib_{i}", (x, -0.1, 2.94), (0.14, 3.52, 0.08), m["graphite"], 0.01)
    # Wide roller-shutter bay
    add_box("shutter_frame", (-0.45, 1.55, 1.25), (2.4, 0.18, 2.0), m["graphite"], 0.02)
    for i in range(5):
        z = 0.7 + i * 0.32
        add_box(f"slat_{i}", (-0.45, 1.56, z), (2.2, 0.06, 0.26), m["metal"], 0.005)
    # Side entry & orange accent sign
    add_box("side_door", (1.35, 1.56, 1.15), (0.8, 0.12, 1.8), m["orange"], 0.015)
    # Pipe rack outside
    add_box("rack", (1.35, 1.85, 0.55), (0.95, 0.45, 0.58), m["timber"], 0.02)
    export_all("hardware_store.glb")


def build_stationery():
    clear_scene()
    m = init_palette()
    add_box("plinth", (0, 0, 0.12), (3.8, 3.4, 0.24), m["stone"], 0.03)
    add_box("body", (0, -0.05, 1.32), (3.4, 3.0, 2.2), m["ivory"], 0.04)
    add_wedge("pitched_roof", (0, -0.05, 2.42), (3.75, 3.35, 0.95), m["orange"])
    # Corner glazing & timber mullions
    add_box("window_f", (-0.35, 1.44, 1.15), (2.3, 0.08, 1.5), m["glass"], 0.01)
    add_box("window_frame", (-0.35, 1.45, 1.15), (2.36, 0.12, 1.56), m["timber"], 0.015)
    add_box("glass_inset", (-0.35, 1.46, 1.15), (2.18, 0.06, 1.38), m["glass"], 0.005)
    add_box("door", (1.15, 1.45, 1.12), (0.75, 0.12, 1.75), m["cobalt"], 0.015)
    add_box("book_table", (-0.5, 1.85, 0.52), (1.6, 0.48, 0.46), m["timber"], 0.02)
    export_all("stationery_shop.glb")


def build_warehouse():
    clear_scene()
    m = init_palette()
    # Heavy raised concrete loading deck
    add_box("deck", (0, 0, 0.26), (7.4, 5.4, 0.52), m["stone"], 0.04)
    add_box("ramp", (2.4, 3.05, 0.13), (1.6, 0.9, 0.26), m["stone"], 0.02, rot=(0.26, 0, 0))
    # Main warehouse hall
    add_box("hall", (0, -0.25, 2.05), (6.8, 4.4, 3.1), m["ivory_warm"], 0.05)
    # 3 Sawtooth north-light roof bays
    for i in range(3):
        x = -2.1 + i * 2.1
        add_wedge(f"saw_{i}", (x, -0.25, 3.60), (2.05, 4.55, 0.95), m["charcoal"])
        add_box(f"skylight_{i}", (x + 0.55, -0.25, 3.92), (0.18, 4.1, 0.48), m["glass"], 0.01)
    # Two loading dock bays
    for x in (-1.75, 0.35):
        add_box(f"dock_{x}", (x, 1.96, 1.55), (1.65, 0.20, 2.05), m["graphite"], 0.02)
        add_box(f"dock_door_{x}", (x, 1.97, 1.55), (1.45, 0.08, 1.82), m["cobalt"], 0.01)
        add_box(f"dock_canopy_{x}", (x, 2.38, 2.65), (1.9, 0.92, 0.12), m["charcoal"], 0.02)
    # Exterior pallet crates
    add_box("pallet_1", (-2.6, 2.25, 0.72), (0.75, 0.65, 0.48), m["timber"], 0.02)
    add_box("pallet_2", (-2.6, 2.25, 1.16), (0.65, 0.55, 0.38), m["orange"], 0.02)
    export_all("warehouse.glb")


def build_supplier_facility():
    clear_scene()
    m = init_palette()
    add_box("plinth", (0, 0, 0.20), (6.4, 4.8, 0.40), m["stone"], 0.04)
    add_box("depot_hall", (-0.6, -0.1, 1.9), (4.6, 4.0, 3.0), m["ivory"], 0.04)
    add_box("office_wing", (2.15, 0.2, 1.45), (1.5, 3.4, 2.1), m["graphite"], 0.03)
    add_box("office_glass", (2.15, 1.91, 1.55), (1.15, 0.08, 1.15), m["glass"], 0.01)
    add_box("roof_cap", (-0.6, -0.1, 3.5), (4.85, 4.25, 0.22), m["charcoal"], 0.02)
    add_box("cobalt_stripe", (-0.6, 1.92, 3.12), (4.65, 0.08, 0.24), m["cobalt"], 0.01)
    add_box("loading_bay", (-0.8, 1.92, 1.35), (2.4, 0.16, 1.9), m["metal"], 0.02)
    add_box("bay_canopy", (-0.8, 2.38, 2.42), (2.8, 0.95, 0.12), m["orange"], 0.02)
    export_all("supplier_facility.glb")


def build_delivery_hub():
    clear_scene()
    m = init_palette()
    add_box("pad", (0, 0, 0.10), (5.0, 4.2, 0.20), m["stone"], 0.03)
    # Dispatch office core
    add_box("kiosk", (-1.1, -0.6, 1.30), (2.2, 2.2, 2.2), m["ivory"], 0.03)
    add_box("kiosk_win", (-1.1, 0.51, 1.35), (1.6, 0.08, 1.1), m["glass"], 0.01)
    # Open steel pergola canopy over scooter bays
    add_box("canopy_roof", (0.2, 0.1, 2.65), (4.6, 3.6, 0.14), m["charcoal"], 0.02)
    add_box("canopy_trim", (0.2, 1.92, 2.65), (4.62, 0.08, 0.16), m["cobalt"], 0.01)
    for x in (2.2, 2.2):
        pass
    for px, py in [(2.25, 1.65), (2.25, -1.45), (-2.0, 1.65)]:
        add_cyl(f"col_{px}_{py}", (px, py, 1.38), 0.09, 2.45, m["graphite"], 12)
    # Sorting bench & orange dispatch pylon
    add_box("bench", (1.1, -0.9, 0.62), (1.5, 0.7, 0.85), m["timber"], 0.02)
    add_box("pylon", (2.15, 1.85, 1.15), (0.32, 0.32, 2.1), m["orange"], 0.02)
    export_all("delivery_hub.glb")


def build_delivery_van():
    clear_scene()
    m = init_palette()
    # Chassis
    add_box("chassis", (0, 0, 0.34), (1.15, 2.35, 0.24), m["charcoal"], 0.03)
    # Cargo box
    add_box("cargo", (0, -0.35, 0.96), (1.12, 1.55, 1.05), m["ivory"], 0.04)
    add_box("stripe_l", (-0.57, -0.35, 0.98), (0.04, 1.35, 0.22), m["cobalt"], 0.01)
    add_box("stripe_r", (0.57, -0.35, 0.98), (0.04, 1.35, 0.22), m["cobalt"], 0.01)
    # Cab
    add_box("cab", (0, 0.72, 0.76), (1.06, 0.72, 0.74), m["ivory_warm"], 0.05)
    add_box("windshield", (0, 1.08, 0.86), (0.90, 0.08, 0.38), m["glass"], 0.01)
    # 4 Wheels
    for wx in (-0.56, 0.56):
        for wy in (-0.72, 0.74):
            add_cyl(f"wheel_{wx}_{wy}", (wx, wy, 0.24), 0.24, 0.14, m["charcoal"], 16, rot=(0, math.pi / 2, 0))
    export_all("delivery_van.glb")


def build_delivery_scooter():
    clear_scene()
    m = init_palette()
    add_box("frame", (0, 0, 0.34), (0.34, 1.15, 0.24), m["cobalt"], 0.03)
    add_box("front_shield", (0, 0.48, 0.62), (0.38, 0.22, 0.58), m["ivory"], 0.03, rot=(-0.18, 0, 0))
    add_box("cargo_box", (0, -0.42, 0.72), (0.48, 0.48, 0.42), m["orange"], 0.03)
    add_box("seat", (0, -0.02, 0.55), (0.30, 0.44, 0.14), m["charcoal"], 0.02)
    for wy in (-0.48, 0.48):
        add_cyl(f"wheel_{wy}", (0, wy, 0.20), 0.20, 0.10, m["charcoal"], 14, rot=(0, math.pi / 2, 0))
    export_all("delivery_scooter.glb")


def build_crates():
    clear_scene()
    m = init_palette()
    add_box("pallet", (0, 0, 0.08), (1.2, 1.0, 0.16), m["timber"], 0.015)
    add_box("crate_a", (-0.25, -0.15, 0.42), (0.52, 0.48, 0.52), m["orange"], 0.02)
    add_box("crate_b", (0.28, 0.12, 0.36), (0.46, 0.46, 0.40), m["ivory_warm"], 0.02)
    add_box("crate_c", (-0.08, 0.05, 0.82), (0.44, 0.40, 0.32), m["sage"], 0.02)
    export_all("crate_cluster.glb")


def build_street_furniture():
    clear_scene()
    m = init_palette()
    # Planter + architectural tree
    add_box("planter", (0, 0, 0.18), (0.85, 0.85, 0.36), m["stone"], 0.02)
    add_cyl("trunk", (0, 0, 0.82), 0.08, 1.1, m["timber"], 10)
    add_cyl("canopy_1", (0, 0, 1.55), 0.58, 0.82, m["sage"], 12)
    add_cyl("canopy_2", (0.18, -0.12, 1.92), 0.42, 0.55, m["sage"], 12)
    export_all("street_furniture.glb")


def main():
    build_kirana()
    build_clothing()
    build_electronics()
    build_hardware()
    build_stationery()
    build_warehouse()
    build_supplier_facility()
    build_delivery_hub()
    build_delivery_van()
    build_delivery_scooter()
    build_crates()
    build_street_furniture()
    print("All KSHAN architectural maquette GLB assets exported successfully.")


if __name__ == "__main__":
    main()
