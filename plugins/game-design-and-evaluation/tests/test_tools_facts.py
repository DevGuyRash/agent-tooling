"""Asks for facts the way an agent would and checks each against a model whose answer is worked out here on paper, never by the code under test."""

import ast
import base64
import io
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import tokenize
import unittest
import wave
import zlib

HERE = Path(__file__).resolve().parent / "facts"
KIT = HERE.parents[1] / "skills" / "game-assets" / "scripts"

NONE = object()  # the model has nothing of the kind, and the answer has to say so instead of giving a number
UNSURE = object()  # there's no telling, and the answer has to say why instead of giving a number
SOME = object()  # more than nothing. How much can't be told on paper


class Colours(dict):
    """Colours and how much of it each has to be, to within one part in a hundred and three steps of 255."""


# What is known of each model without measuring it: a number and how far off the answer may be, or the answer itself.
SHAPE = {
    "Stone.glb": dict(
        size=[1, 0.5, 2], beside_a_person=2 / 1.75, triangles=12, corner_points=8, four_sided=NONE, parts=1, heaviest_part=NONE, shells=1,
        groups_that_touch=1, stops_just_short=0, open_edges=0, overfull_edges=0, clashing_faces=0, inside_out=0, doubled_faces=0, runs_through_itself=0, loose_points=0, empty_faces=0,
        slivers=0, surface_area=2 * (1 * 0.5 + 1 * 2 + 0.5 * 2), space_it_fills=(1, 0.002), depth=0.5, proportions=0.5, fills_its_outline=(1, 0.01), left_matches_right=1,
        would_it_stand=(0.25, 0.005), stands_on=1, thinnest=0.5, not_closed=0, hidden_surface=0, corners_in_one_step=1, folds_back=0, shaded_as_if_cut=0,
        # Its front and back are four triangles of one square metre each, more than half of the surface, and nothing on it is larger.
        triangle_size=math.sqrt(1 * 4 / math.sqrt(3)),
        big_middle_and_small=1, gaps_in_its_outline=(0, 0.01), how_high_its_weight_is=(0.5, 0.003), crumbs=0, placed_copies=0, pivots_far_off=NONE, uneven_scales=0, steps_left_open=NONE, fine_forms=(0, 0.01),
        sculpted_in_levels=NONE, points_it_could_do_without=0, corners_in_its_curves=NONE, cut_down_from=NONE,
        finest_mark=2 * math.sqrt(0.25 * 4 / math.sqrt(3)),  # its top and bottom, a seventh of it, are triangles of a quarter of a square metre
        file=SOME, draws=1, fewest_draws=1, stored_corners=24, hidden_triangles=0, missing_files=0, structure_faults=0, extensions_needed=0, names_nobody_gave=0,
        what_fills_it="the rest",  # which is what the file says about itself
        shape_memory=(24 * 24 + 36 * 2) / 1e6,  # 24 corners with a place and a direction of three numbers each, and 36 whole numbers of two bytes
    ),
    "Stone.blend": dict(size=[1, 0.5, 2], triangles=12, four_sided=1, structure_faults=NONE, far_copies=NONE, stored_corners=NONE, missing_files=0),
    "Trough.glb": dict(triangles=10, open_edges=4, not_closed=1, surface_area=6.5, inside_out=0, clashing_faces=0, thinnest=NONE, hidden_surface=0, space_it_fills=UNSURE, would_it_stand=UNSURE, depth=0.5),
    "Turned.glb": dict(inside_out=1, clashing_faces=0, open_edges=0, not_closed=0, space_it_fills=NONE, depth=0.5, would_it_stand=NONE),
    "Dented.glb": dict(clashing_faces=4, open_edges=0, overfull_edges=0, inside_out=0, not_closed=1),
    "Finned.glb": dict(overfull_edges=1, open_edges=3, clashing_faces=0),
    "Doubled.glb": dict(doubled_faces=4, overfull_edges=5, shells=1),
    "Heap.glb": dict(shells=3, groups_that_touch=2, stops_just_short=1, space_it_fills=(1 + 1 - 0.25 + 0.001, 0.004), runs_through_itself=SOME),
    "Cross.glb": dict(runs_through_itself=1, triangles=2, groups_that_touch=1, shells=2, open_edges=6, space_it_fills=UNSURE, depth=(0.5, 0.005)),
    "Nested.glb": dict(hidden_surface=(6 / 30, 0.04), hidden_triangles=0.5, shells=2, groups_that_touch=2, stops_just_short=0, space_it_fills=(8, 0.02), thinnest=1, surface_area=30),
    "Table.glb": dict(stands_on=4, space_it_fills=(2 * 0.1 + 4 * 0.01 * 0.9, 0.002), would_it_stand=(0.5, 0.01), left_matches_right=1, shells=5, groups_that_touch=1),
    # Its post weighs 0.04 at 0 and its arm 0.048 at half a metre out, and it stands on 10 cm to that side.
    "Crane.glb": dict(would_it_stand=(0.1 - 0.048 * 0.5 / 0.088, 0.005), space_it_fills=(0.088, 0.0005), stands_on=1),
    "Lifted.glb": dict(size=[0.2, 0.2, 0.2]),
    "Board.glb": dict(depth=(0.04, 1e-4), thinnest=0.04, proportions=1),
    "Ball.glb": dict(
        size=[2, 2, 2], space_it_fills=(4 / 3 * math.pi, 0.03), surface_area=(4 * math.pi, 0.05), depth=(1, 0.01), fills_its_outline=(math.pi / 4, 0.005), corners_in_one_step=NONE,
        shaded_as_if_cut=1, stands_on=1, left_matches_right=1, hidden_surface=0, what_fills_it="shape",
    ),
    "Smooth.glb": dict(shaded_as_if_cut=0),
    # The arm is 0.42 of 7.42 square metres. Of its mirror image only what lies within a hundredth of the size of the stone, and the end that touches it, has anything there.
    "One arm.glb": dict(left_matches_right=((7 + 0.4 * 0.01 * math.hypot(2, 0.5, 2) + 0.01) / 7.42, 0.01), corners_in_one_step=1),
    "Fence.glb": dict(placed_copies=2, parts=4, triangles=48, heaviest_part=0.25, stands_on=3, draws=4, stored_corners=48),
    "Loose.blend": dict(loose_points=5, names_nobody_gave=1, size=[1, 0.5, 2], missing_files=0),
    "Stray.glb": dict(shells=3, parts=1, triangles=64 * 31 * 2 + 24, doubled_faces=0, inside_out=0, not_closed=0, stops_just_short=0),
    "Mixed.blend": dict(four_sided=0.5, triangles=6, empty_faces=1, slivers=0.2),
    "Sizes.glb": dict(big_middle_and_small=6 / (6 + 6 * 0.3**2 + 6 * 0.05**2)),
    # From the front three squares out of four and a half that a band around it would hold. Two thirds of its weight have their middle at 1 m, the rest at half a metre.
    "Ell.glb": dict(gaps_in_its_outline=(1 / 7, 0.005), how_high_its_weight_is=(2.5 / 3 / 2, 0.003)),
    "Crumbly.glb": dict(crumbs=3, shells=5),
    "Parts apart.glb": dict(pivots_far_off=1, uneven_scales=2, parts=5, placed_copies=0),
    "Unfinished.blend": dict(steps_left_open=2, sculpted_in_levels=0),
    "Clay.blend": dict(sculpted_in_levels=3, steps_left_open=1),
    "Grid.glb": dict(points_it_could_do_without=(121 - 4) / 121, corner_points=121),
    "Halved.glb": dict(points_it_could_do_without=18 / 26, not_closed=0, triangles=48, how_high_its_weight_is=(0.5, 0.003)),
    "Grooved.glb": dict(fine_forms=(20, 1)),
    "Pipe.glb": dict(corners_in_its_curves=22.5),
    "Kept.glb": dict(cut_down_from=100),
}
SURFACE = {  # a card is 2 metres wide and 1 tall, and its picture 256 by 128 dots
    "Painted.glb": dict(
        materials=1, memory=256 * 128 * 4 / 3 / 1e6, pictures=1, what_pictures_tell=["colour"], colours=Colours({"#c8281e": 0.5, "#28a03c": 0.25, "#3250c8": 0.25}), how_rough=(0.3, 0.001), how_much_metal=0, half_metal=0,
        made_by_code=0, seen_through=0, drawn_from_both_sides=1, false_relief=0, painted_relief=NONE, dots_a_metre=128, sheet_in_use=(1, 0.01), used_more_than_once=0, patches=1,
        room_between_patches=8, stretched=0, without_a_layout=0, repeats=1, mirrored=0, seams_that_show=NONE, cannot_be_squeezed=0, without_a_mark=(1, 0.05), lighter_on_top=NONE,
        detail_it_holds=32,  # its stripes begin at 128 and 192 dots, so blocks of 8 by 8 hold all of it
        layouts=1, outside_its_sheet=0, shreds=0, length_of_its_seams=0, seams_in_the_open=NONE, unevenly_fine=1, printed_from_its_shape=[], points_inward=NONE, came_out_flat=NONE, hard_edges_inside_a_patch=NONE,
        paint_past_the_rims=16, kept_as=["PNG"], same_picture_twice=0, pictures_nobody_wears=0, what_each_covers=1, special_surfaces=[], twins=0, materials_nobody_wears=0, strands=NONE, colour_map=256, roughness_map=0,
        range_of_roughness=0, metal_map=0, light_its_metal_gives_back=NONE, normal_map=0, ambient_occlusion_map=0, shade_fits_the_shape=NONE, height_map=0, opacity_map=0, mixed_with_whats_behind=0,
        paid_for_and_empty=NONE, glow_map=0, how_brightly_it_glows=NONE, colour_of_its_glow=NONE, open_to_its_surroundings=1, darker_in_its_hollows=NONE, gone_from_behind=0,
    ),
    "Stone.glb": dict(memory=0, pictures=0, what_pictures_tell=[], without_a_mark=1, dots_a_metre=NONE, detail_it_holds=NONE, sheet_in_use=NONE, used_more_than_once=NONE, patches=NONE, room_between_patches=NONE,
                      stretched=NONE, without_a_layout=1, repeats=NONE, mirrored=NONE, seams_that_show=NONE, colours=Colours({"#e7e7e7": 1}), how_vivid=(0, 0.1), how_rough=0.5, how_much_metal=0, layouts=0, kept_as=NONE,
                      outside_its_sheet=NONE, shreds=NONE, length_of_its_seams=NONE, unevenly_fine=NONE, paint_past_the_rims=NONE, open_to_its_surroundings=1, drawn_from_both_sides=0, gone_from_behind=0),
    "Trough.glb": dict(gone_from_behind=1),
    "Tiled.glb": dict(repeats=4, dots_a_metre=512, sheet_in_use=NONE, colours=Colours({"#c8281e": 0.5, "#28a03c": 0.25, "#3250c8": 0.25}), outside_its_sheet=1, printed_from_its_shape=[], paint_past_the_rims=NONE),
    "Backward.glb": dict(mirrored=1, repeats=1, stretched=0),
    "Shared.glb": dict(used_more_than_once=(1, 0.01), patches=2, room_between_patches=8, sheet_in_use=(1, 0.01)),
    "Squeezed.glb": dict(stretched=1, dots_a_metre=math.sqrt(32 * 128), sheet_in_use=(0.25, 0.01), colours=Colours({"#c8281e": 1})),
    "Close.glb": dict(room_between_patches=3, patches=2, used_more_than_once=0, sheet_in_use=(2 * 50 * 50 / (256 * 128), 0.003)),
    "Unlaid.glb": dict(without_a_layout=0.5),
    "Even seam.glb": dict(seams_that_show=1, patches=2),
    "Loud seam.glb": dict(seams_that_show=SOME, patches=2, length_of_its_seams=1, seams_in_the_open=1),
    "Uneven.glb": dict(unevenly_fine=4),
    "Confetti.glb": dict(shreds=3, patches=4),
    "Two layouts.glb": dict(layouts=2),
    "Boxed.glb": dict(length_of_its_seams=12, seams_in_the_open=0, hard_edges_inside_a_patch=0, printed_from_its_shape=["relief"], came_out_flat=1),
    "Folded.glb": dict(hard_edges_inside_a_patch=1, length_of_its_seams=0),
    "Bad bake.glb": dict(points_inward=(0.25, 0.01), came_out_flat=(0.25, 0.01)),
    "Margin.glb": dict(paint_past_the_rims=6),
    "All one colour.glb": dict(paint_past_the_rims=16),
    "Leaning.glb": dict(painted_relief=(20, 0.5), what_pictures_tell=["relief"], false_relief=0, normal_map=256, printed_from_its_shape=["relief"], points_inward=0, came_out_flat=0, colour_map=0),
    "Bumps.glb": dict(painted_relief=SOME, false_relief=0),
    "No relief.glb": dict(false_relief=1),
    # Of what a square sees in front of it, another one that stands on its edge takes a fifth: the sum is in every book about heat, and gives 0.20004.
    "Corner.glb": dict(open_to_its_surroundings=(0.8, 0.01), ambient_occlusion_map=64, shade_fits_the_shape=(0.9, 0.08), darker_in_its_hollows=(95, 6), roughness_map=64, range_of_roughness=(0.6, 0.01), metal_map=64,
                       how_much_metal=(0.5, 0.01), printed_from_its_shape=["ambient occlusion"]),
    "Wrong shade.glb": dict(shade_fits_the_shape=(-0.9, 0.08), darker_in_its_hollows=(0, 0.5)),
    "Raised.blend": dict(height_map=64, strands=25),
    "Sign.glb": dict(glow_map=256, glows=(0.25, 0.01), colour_of_its_glow=Colours({"#ff0000": 1})),
    "Metals.glb": dict(how_much_metal=(1 / 3, 0.002), half_metal=(1 / 3, 0.002), how_rough=(0.5, 0.001), materials=3, draws=3, fewest_draws=1, what_each_covers=1 / 3, range_of_roughness=(0.8, 0.001), light_its_metal_gives_back=(0.5, 0.001)),
    "Iron.glb": dict(special_surfaces=["clear coat"]),
    "Odd greys.glb": dict(how_light=(116 * (((128 / 255 + 0.055) / 1.055) ** 2.4) ** (1 / 3) - 16, 0.1), how_vivid=(0, 0.1)),
    "Lit.glb": dict(drawn_from_both_sides=2 / 3, how_brightly_it_glows=(2 * (0.2126 + 0.5 * 0.7152), 0.001), colour_of_its_glow=Colours({"#ffbc00": 1})),
    "Panes.glb": dict(seen_through=(1 / 3, 0.002), mixed_with_whats_behind=1),
    "Snowy.glb": dict(lighter_on_top=(100, 0.1)),
    "Leaf.glb": dict(seen_through=(0.75, 0.01), what_pictures_tell=["colour", "cut-outs"], opacity_map=256, paid_for_and_empty=(0.75, 0.01)),
    "Loud.glb": dict(cannot_be_squeezed=1, memory=150 * 131 * 4 * 4 / 3 / 1e6),
    "Fine.glb": dict(detail_it_holds=512, dots_a_metre=math.sqrt(256 * 512)),
    "Blown up.glb": dict(detail_it_holds=128),
    "Blocky.glb": dict(detail_it_holds=256),
    "Coded.blend": dict(made_by_code=(0.5, 0.001), colours=Colours({"#7c7c7c": 1})),
    "Brushed.glb": dict(what_pictures_tell=["paint on its corners"], made_by_code=0, how_vivid=SOME, colour_map=0),
    "Brushed.blend": dict(what_pictures_tell=["paint on its corners"], made_by_code=0),
}


ARM = math.hypot(1, 0.1)  # from the hinge of the chest's lid to its far edge
MOVEMENT = {  # every clip lasts a second
    "Stone.glb": dict(clips=0, clips_that_loop=NONE, farthest_from_rest=NONE, fastest_moment=NONE, travels=NONE, never_moves=NONE, goes_into_the_ground=NONE, off_the_ground_for=NONE, feet_slide=NONE,
                      walking_speed=NONE, pulled_out_of_shape=NONE, runs_into_itself=NONE, comes_apart=NONE, keeps_its_volume=NONE, outline_changes=NONE, room_to_move_in=NONE, bones=0, longest_chain=NONE,
                      bones_that_move_nothing=NONE, bones_to_a_point=NONE, points_no_bone_holds=NONE, expressions=0, leaps=NONE, holds_still_for=NONE, starts_from_another_pose=NONE, keys_a_second=NONE,
                      expressions_that_do_nothing=NONE, strongest_expression=NONE, expressions_trackers_know=NONE, bones_in_pairs=NONE, where_its_first_bone_is=NONE, places_to_attach_something=0, controls=NONE,
                      held_by_one_bone=NONE, most_stretched_edge=NONE, rows_at_its_joints=NONE, particles=NONE, smoke_and_mist=NONE, moved_by_rules=NONE, not_written_down=NONE),
    "Slider.glb": dict(clips=1, clips_that_loop=0, farthest_from_rest=2, fastest_moment=(2, 1e-4), travels=2, never_moves=0, goes_into_the_ground=0, off_the_ground_for=0, pulled_out_of_shape=0, runs_into_itself=0,
                       comes_apart=0, keeps_its_volume=1, room_to_move_in=[1, 3, 1], bones=0, walking_speed=(2, 1e-4), feet_slide=(0, 1e-4), leaps=0, holds_still_for=0, starts_from_another_pose=NONE, most_stretched_edge=(0, 1e-5)),
    "Hopper.glb": dict(clips_that_loop=1, farthest_from_rest=0.5, fastest_moment=(1, 1e-4), travels=0, off_the_ground_for=(1 - 2 * 0.01 * math.sqrt(3), 1e-4), room_to_move_in=[1, 1, 1.5], feet_slide=NONE),
    "Sinker.glb": dict(goes_into_the_ground=0.2, off_the_ground_for=0, clips_that_loop=1),
    # Half as large about the middle of its foot. From any side the small one lies inside the large one and covers a quarter of it.
    "Shrinker.glb": dict(keeps_its_volume=(0.125, 1e-5), farthest_from_rest=math.sqrt(1.5) / 2, outline_changes=(0.75, 0.02), pulled_out_of_shape=0),
    "Chest.glb": dict(clips=1, farthest_from_rest=(ARM * math.sqrt(2), 1e-4), fastest_moment=(ARM * math.pi / 2, 1e-3), never_moves=(6 / 8.4, 0.01), comes_apart=0, keeps_its_volume=1, clips_that_loop=0),
    "Walker.glb": dict(walking_speed=(0.5, 1e-4), feet_slide=(0, 1e-4), clips_that_loop=1, clips=1),
    "Limper.glb": dict(walking_speed=(0.4, 1e-4), feet_slide=(0.05, 1e-4)),  # one foot asks for 0.5 and one for 0.3. Halfway between, each is off by 0.1 for half a second
    "Leaver.glb": dict(comes_apart=(1, 1e-5), runs_into_itself=0),
    "Crasher.glb": dict(runs_into_itself=SOME, comes_apart=0),
    "Pulled.glb": dict(pulled_out_of_shape=1, expressions=2, farthest_from_rest=2.5, keeps_its_volume=NONE, most_stretched_edge=2.5, expressions_that_do_nothing=1, strongest_expression=2.5, expressions_trackers_know=0),
    "Rigged.blend": dict(bones=5, longest_chain=4, bones_that_move_nothing=2, bones_to_a_point=2, points_no_bone_holds=1, clips=0, where_its_first_bone_is=0, bones_in_pairs=NONE, keys_a_second=NONE),
    "Three rows.glb": dict(rows_at_its_joints=3, held_by_one_bone=8 / 11, bones_to_a_point=2),
    "No row.glb": dict(rows_at_its_joints=0, held_by_one_bone=1),
    "Sided.blend": dict(bones_in_pairs=2 / 3, where_its_first_bone_is=1, held_by_one_bone=NONE, rows_at_its_joints=NONE),
    "Leaper.glb": dict(leaps=1, holds_still_for=(0.5, 1e-3)),
    "Two clips.glb": dict(clips=2, starts_from_another_pose=(1, 1e-4), leaps=0),
    "Face.glb": dict(expressions=4, expressions_trackers_know=2, strongest_expression=0.3, expressions_that_do_nothing=0),
}
NEAR = [2 / ((i / 5 - 0.8) ** 2 + 0.95**2) for i in range(9)]  # what nine candles of two candela each bring to the middle of the shelf, by how far off they are
LIT = {
    "Stone.glb": dict(lamps=0, strongest_lamp=NONE, lamps_on_one_part=NONE, lamps_without_end=NONE, colour_of_its_lamps=NONE, glows=0, layers_seen_through=NONE, covered_by_see_through=NONE, cards=NONE,
                      come_and_go=NONE, main_light=NONE, where_the_main_light_is=NONE, light_all_around_it=NONE, shades_itself=0, holes_in_its_shadow=0, lamps_without_a_shadow=NONE, how_large_its_main_lamp_looks=NONE,
                      mirrors=0, largest_flat_mirror=0, places_that_catch_reflections=NONE, surfaces_in_a_row=(2, 0.01), makes_rays_stop_and_ask=0, sorted_anew_every_frame=0, bounces_it_is_given=NONE,
                      cameras=0, width_of_its_view=NONE, blur_before_and_behind=NONE, rendered_with=NONE, light_into_colours=NONE),
    "Lamps.glb": dict(lamps=12, strongest_lamp=(100, 0.01), lamps_on_one_part=10, lamps_without_end=1, main_light=(100 / 4.95**2 / (100 / 4.95**2 + 1 / 8.95**2 + 3 + sum(NEAR)), 0.001)),
    "Lit.glb": dict(glows=(1 / 3, 0.002)),
    "Smoke.glb": dict(layers_seen_through=5, covered_by_see_through=1, cards=5, seen_through=1),
    "Spark.glb": dict(come_and_go=1),
    "Slider.glb": dict(come_and_go=0, sorted_anew_every_frame=0),
    # From 45 degrees up the shadow of the upper plate falls on the lower one and stays on it: one square metre in the dark of the five that face the lamp.
    "Plates.glb": dict(shades_itself=(0.2, 0.01), holes_in_its_shadow=0),
    "Plates turned.glb": dict(shades_itself=(0.25, 0.01), holes_in_its_shadow=(0.25, 0.01)),  # light goes through the back of the upper one, a quarter of what the lamp sees
    "Metals.glb": dict(mirrors=(1 / 3, 0.002), largest_flat_mirror=1),
    "Painted.glb": dict(boxes_entered_for_nothing=2, makes_rays_stop_and_ask=0),
    "Leaf.glb": dict(makes_rays_stop_and_ask=1),
    "Pulled.glb": dict(sorted_anew_every_frame=2),
    "Studio.blend": dict(
        lamps=2, main_light=2 / 3, where_the_main_light_is=[45, 45], how_large_its_main_lamp_looks=2 * math.degrees(math.atan(0.5 / 4)), lamps_without_a_shadow=1, light_all_around_it="one colour",
        places_that_catch_reflections=1, cameras=1, width_of_its_view=(2 * math.degrees(math.atan(18 / 50)), 1e-3), blur_before_and_behind=2.8, rendered_with="Cycles", bounces_it_is_given=7,
        light_into_colours="Standard", places_to_attach_something=1, controls=1, particles=0, smoke_and_mist=0, moved_by_rules=0, not_written_down=0),
    "Workshop.blend": dict(particles=30, smoke_and_mist=1, moved_by_rules=1, not_written_down=2),
}
AWAY = 1080 / 2 / math.tan(math.radians(30))  # how many dots of a screen 1080 tall show a metre that is a metre away, where it shows 60 degrees
REACH = 0.01 * math.hypot(2, 0.5, 2)  # a hundredth of the size of the stone with one arm
IN_A_GAME = {
    "Stone.glb": dict(sharp_from=NONE, far_copies=0, lighter_copies_from=NONE, kept_at_each_step=NONE, outline_they_keep=NONE, movements_they_lost=NONE, ball_around_it=(math.hypot(1, 0.5, 2), 0.002),
                      fit_in_at_once=2000,  # 2,000 draw calls at once are light work, and it takes one
                      shape_to_bump_into=NONE, off_its_bump_shape=NONE, sticks_out_of_its_bump_shape=NONE, hollow_bump_shapes=NONE, off_the_ground=0, off_its_middle=0, ground_it_takes=(0.5, 0.005), through_a_door=False,
                      on_a_grid=0.5, ends_that_match=1, drawn_over_itself=1, corners_it_moves=0, kinds_of_shader=1, typical_frame=NONE, slow_frame=NONE, late_frames=NONE,
                      opens=True, faults=0, stages_left_out=15, held_against_its_master=NONE, licence=NONE, can_be_changed=True, names_tools_trip_over=0, same_name_twice=0,
                      sounds=0, movements_without_a_sound=NONE, loudest_moment=NONE, silence_before_it=NONE, time_in_each_stage=NONE, from_start_to_end=NONE, time_commands_took=NONE, tries=NONE, tries_that_failed=NONE,
                      cost=NONE, tokens=NONE, made_by=NONE),
    "Lifted.glb": dict(off_the_ground=0.3, off_its_middle=math.hypot(1.1, 2.1), through_a_door=True),
    "Ell.glb": dict(on_a_grid=1),
    "Wedge.glb": dict(ends_that_match=0),
    "Ball.glb": dict(ends_that_match=NONE),
    "Nested.glb": dict(drawn_over_itself=(1.25, 0.01)),  # the inner one lies behind a quarter of the outer
    "Painted.glb": dict(sharp_from=AWAY / 128, triangles_too_small_from=AWAY * math.sqrt(1 / 2 / 10)),  # two triangles of a square metre, seen at a slant
    "Slider.glb": dict(ball_around_it=(math.hypot(1, 3, 1), 0.003), movements_they_lost=1),
    "Round.glb": dict(lighter_copies_from=(AWAY * 0.01, 0.1), outline_they_keep=(1 / 1.03**2, 0.004), far_copies=2),  # a centimetre larger all round, and then three
    "Near.glb": dict(far_copies=2, shape_to_bump_into=12, kept_at_each_step=0.5, outline_they_keep=SOME),
    "Wall.glb": dict(off_its_bump_shape=(0.05, 1e-4), sticks_out_of_its_bump_shape=0, hollow_bump_shapes=0),
    "Step.glb": dict(hollow_bump_shapes=1),
    # Of the arm's four sides and its end, whatever is farther from the stone than that.
    "Arm.glb": dict(sticks_out_of_its_bump_shape=((4 * 0.1 * (1 - REACH) + 0.01) / 7.42, 0.004)),
    "Panes.glb": dict(kinds_of_shader=2),
    "Pulled.glb": dict(corners_it_moves=4),
    "Kept.glb": dict(held_against_its_master=0.02),
}
# What the first of these facts once got wrong, each as a model that shows it.
MISSED = {
    "Open case.glb": dict(depth=0.2),
    "Bench.glb": dict(depth=1 / 6),
    "Slim top.glb": dict(depth=(2.1 / 3, 0.002)),
    "Wide.glb": dict(depth=0.5),
    "Poster.glb": dict(doubled_faces=SOME),
    "Road.glb": dict(doubled_faces=SOME),
    "Flush.glb": dict(doubled_faces=SOME),
    "Flush inside.glb": dict(doubled_faces=0),
    "Crates.glb": dict(groups_that_touch=1, runs_through_itself=0, doubled_faces=0),  # their fronts are flush, but beside each other
    "On a floor.glb": dict(groups_that_touch=1, runs_through_itself=0, doubled_faces=0),
    "Dips.glb": dict(goes_into_the_ground=(0.3, 1e-4), farthest_from_rest=(0.3, 1e-4)),
    "Fist.glb": dict(runs_into_itself=(math.hypot(0.2, 0.5, 0.5), 0.01), comes_apart=0),  # where it stands in the wall, from corner to corner
    "Knob.glb": dict(comes_apart=(0.95, 1e-4)),
    "Hops off.glb": dict(comes_apart=(0.5, 1e-4), groups_that_touch=1),
    "Hops off a twin.glb": dict(comes_apart=(0.5, 1e-4), groups_that_touch=1),
    "Squashed.glb": dict(keeps_its_volume=(0.2, 1e-4)),
    "Slowed strip.blend": dict(clips=2, keeps_its_volume=(0.2, 1e-4)),
    "Backward strip.blend": dict(clips=2, keeps_its_volume=(0.2, 1e-4)),
    "Stretched tall.glb": dict(pulled_out_of_shape=(16 / 18, 1e-3), most_stretched_edge=(3, 1e-3)),  # its four sides are pulled, and top and bottom aren't
    "Dash.glb": dict(fastest_moment=(24, 0.01)),
    "Wheels.glb": dict(runs_into_itself=0),
    "Door.glb": dict(runs_into_itself=0),
    "Door renamed.glb": dict(runs_into_itself=0),
    "Uneven feet.glb": dict(would_it_stand=(0.45, 0.01), stands_on=2),
    "On its tip.glb": dict(would_it_stand=(-0.001 * math.hypot(2, 2, 2), 1e-3)),
    "Two bricks.glb": dict(not_closed=0, thinnest=1, shells=2, groups_that_touch=1),
    "Edge to edge.glb": dict(not_closed=0, shells=2, inside_out=1, groups_that_touch=1),
    "Fin.glb": dict(shells=1, overfull_edges=1, open_edges=3),
    "Seamed.glb": dict(not_closed=0, thinnest=(0.98, 0.03), open_edges=0),
    "Shut in.glb": dict(layers_seen_through=0, covered_by_see_through=0),
    "Inked.glb": dict(triangles=36, inside_out=0, surface_area=7, hidden_surface=0, hidden_triangles=0, open_to_its_surroundings=1, shades_itself=0, holes_in_its_shadow=0, off_the_ground=0,
                      what_each_covers=1, colours=Colours({"#bcbcbc": 1}), runs_through_itself=0, not_closed=0),
    "Rivets.glb": dict(shells=5, groups_that_touch=3, stops_just_short=1, crumbs=1),
    "Head 15 mm off.glb": dict(stops_just_short=1),
    "Head 40 mm off.glb": dict(stops_just_short=1),
    "Head 80 mm off.glb": dict(stops_just_short=0),
    "Ball.glb": dict(ball_around_it=(2, 0.005)),
    "Centimetres.blend": dict(lamps_on_one_part=1, lamps=2, size=[2, 0.4, 0.1]),
    "Corner.glb": dict(pictures=2, memory=2 * 64 * 64 * 4 / 3 / 1e6),
    "Lid.glb": dict(copies_in_another_pose=1, lighter_copies_from=(0, 0.01), outline_they_keep=(1, 1e-3)),
    "Spoilt.glb": dict(false_relief=0, points_inward=0),
}
# And what a second one did.
MISLED = {
    "Two stops.blend": dict(main_light=0.8, lamps=2),
    "Short reach.blend": dict(main_light=1),
    "Scaled panel.blend": dict(how_large_its_main_lamp_looks=(2 * math.degrees(math.atan(1.5 / 3.9999)), 0.5)),
    "Switched off.blend": dict(lamps=1),
    "Fifty millimetres.blend": dict(width_of_its_view=(2 * math.degrees(math.atan(18 / 50)), 0.01)),
    "Fifty millimetres.glb": dict(width_of_its_view=(2 * math.degrees(math.atan(18 / 50)), 0.01)),
    "Sloping wall.glb": dict(ends_that_match=0.5),
    "Bonnet.glb": dict(points_it_could_do_without=0, largest_flat_mirror=0, corners_in_its_curves=(0.09, 0.005)),
    "Two names.blend": dict(layouts=1),
    "Falling.blend": dict(moved_by_rules=1, not_written_down=1),
    "Turned.glb": dict(inside_out=1, faults=1),
    "Plain shade.glb": dict(shade_fits_the_shape=NONE, ambient_occlusion_map=64),
}
KNOWN = SHAPE, SURFACE, MOVEMENT, LIT, IN_A_GAME, MISSED, MISLED


def grey(path, rows):
    """A picture of one value for each dot, in 16 bits."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    data = b"".join(b"\0" + struct.pack(f">{len(row)}H", *row) for row in rows)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", len(rows[0]), len(rows), 16, 0, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(data)) + chunk(b"IEND", b""))


def png(wide, tall, ground, *boxes):
    """A picture of one colour, with rectangles on it, each (left, top, width, height, colour). A colour of four numbers says how solid it is too."""
    rows = [bytearray(bytes(ground) * wide) for _ in range(tall)]
    for left, top, across, down, colour in boxes:
        for row in rows[top : top + down]:
            row[left * len(ground) : (left + across) * len(ground)] = bytes(colour) * across

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b"".join(b"\0" + row for row in rows)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", wide, tall, 8, 6 if len(ground) == 4 else 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


class Handmade:
    """A triangle that wears a picture and hangs on two bones, of which one turns, written down byte by byte. Nothing of it comes from an exporter."""

    def __init__(self):
        self.views, self.lists, self.data = [], [], b""
        still, half = (0, 0, 0, 1), (0, 0, math.sin(0.5), math.cos(0.5))
        one = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
        places = self.add("VEC3", 5126, [(0, 0, 0), (1, 0, 0), (0, 2, 0)], min=[0, 0, 0], max=[1, 2, 0])
        ways, layout = self.add("VEC3", 5126, [(0, 0, 1)] * 3), self.add("VEC2", 5126, [(0, 1), (1, 1), (0, 0)])
        joints, weights = self.add("VEC4", 5121, [(0, 1, 0, 0)] * 3), self.add("VEC4", 5126, [(1, 0, 0, 0), (0.5, 0.5, 0, 0), (0, 1, 0, 0)])
        corners, binds = self.add("SCALAR", 5123, [(0,), (1,), (2,)]), self.add("MAT4", 5126, [one, one])
        times, turns = self.add("SCALAR", 5126, [(0,), (1.5,)], min=[0], max=[1.5]), self.add("VEC4", 5126, [still, half])
        self.picture = png(4, 2, (200, 100, 50))
        self.views.append(dict(buffer=0, byteOffset=len(self.data), byteLength=len(self.picture)))
        self.data += self.picture + bytes(-len(self.picture) % 4)
        self.told = dict(
            asset=dict(version="2.0", generator="a pencil"), scene=0, scenes=[dict(nodes=[0, 1])],
            nodes=[dict(mesh=0, skin=0, name="Flag"), dict(name="Root", children=[2]), dict(name="Tip")],
            meshes=[dict(name="Flag", primitives=[dict(attributes=dict(POSITION=places, NORMAL=ways, TEXCOORD_0=layout, JOINTS_0=joints, WEIGHTS_0=weights), indices=corners, material=0)])],
            materials=[dict(name="Cloth", pbrMetallicRoughness=dict(baseColorTexture=dict(index=0)))], textures=[dict(source=0)], images=[dict(bufferView=len(self.views) - 1, mimeType="image/png")],
            skins=[dict(joints=[1, 2], inverseBindMatrices=binds)],
            animations=[dict(name="Wave", samplers=[dict(input=times, output=turns)], channels=[dict(sampler=0, target=dict(node=2, path="rotation"))])],
            accessors=self.lists, bufferViews=self.views, buffers=[dict(byteLength=len(self.data))],
        )

    def add(self, shape, kind, rows, **more):
        letter = {5121: "B", 5122: "h", 5123: "H", 5126: "f"}[kind]
        data = b"".join(struct.pack(f"<{len(row)}{letter}", *row) for row in rows)
        self.views.append(dict(buffer=0, byteOffset=len(self.data), byteLength=len(data)))
        self.lists.append(dict(bufferView=len(self.views) - 1, componentType=kind, count=len(rows), type=shape, **more))
        self.data += data + bytes(-len(data) % 4)
        return len(self.lists) - 1

    def poke(self, which, row, *numbers):
        """Put other numbers into one row of one of its lists, by what the list is for."""
        one = self.lists[which]
        letter, width = {5121: ("B", 1), 5123: ("H", 2), 5126: ("f", 4)}[one["componentType"]]
        at = self.views[one["bufferView"]]["byteOffset"] + row * len(numbers) * width
        self.data = self.data[:at] + struct.pack(f"<{len(numbers)}{letter}", *numbers) + self.data[at + len(numbers) * width :]

    def write(self, path, longer=0):
        text = json.dumps(self.told).encode()
        text += b" " * (-len(text) % 4)
        body = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(self.data), 0x004E4942) + self.data
        path.write_bytes(struct.pack("<4sII", b"glTF", 2, 12 + len(body) + longer) + body)


PLACES, WAYS, LAYOUT, JOINTS, WEIGHTS, CORNERS, BINDS, TIMES, TURNS = range(9)
piece = lambda hand: hand.told["meshes"][0]["primitives"][0]
# How to break it, and what has to be said about that.
BROKEN = {
    "another size than it is": lambda h: h.poke(PLACES, 1, 5.0, 0.0, 0.0),
    "doesn't say how large it is": lambda h: h.lists[PLACES].pop("min"),
    "normals that aren't one long": lambda h: h.poke(WAYS, 1, 0.0, 0.0, 3.0),
    "has normal that isn't a number": lambda h: h.poke(WAYS, 1, 0.0, 0.0, math.nan),
    "has no layout for it": lambda h: piece(h)["attributes"].pop("TEXCOORD_0"),
    "don't pull with one whole strength": lambda h: h.poke(WEIGHTS, 1, 0.5, 0.1, 0.0, 0.0),
    "pulled by a bone that isn't there": lambda h: h.poke(JOINTS, 1, 0, 7, 0, 0),
    "doesn't say which bones pull it": lambda h: piece(h)["attributes"].pop("JOINTS_0"),
    "asks for corner 9 and has 3": lambda h: h.poke(CORNERS, 1, 9),
    "times that don't run forward": lambda h: h.poke(TIMES, 1, 0.0),
    "has 1 values for 2 times": lambda h: h.lists[TURNS].update(count=1),
    "says it's JPEG and is PNG": lambda h: h.told["images"][0].update(mimeType="image/jpeg"),
    "is of no kind a game can read": lambda h: setattr(h, "data", h.data.replace(b"\x89PNG", b"\x89XYZ")),
    "asks for node 9, which isn't there": lambda h: h.told["scenes"][0]["nodes"].append(9),
    "asks for texture 4, which isn't there": lambda h: h.told["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"].update(index=4),
    "hangs on itself": lambda h: h.told["nodes"][2].update(children=[1]),
    "hangs on two others": lambda h: h.told["nodes"][0].update(children=[2]),
    "runs past the end of its stretch": lambda h: h.lists[PLACES].update(count=30),
    "runs past the end of its buffer": lambda h: h.views[PLACES].update(byteLength=10**6),
    "a different number of corners": lambda h: h.lists[WAYS].update(count=2),
    "doesn't say which version of glTF": lambda h: h.told.pop("asset"),
}


def rewrite(path, change):
    """Change something in the description of a file and leave the rest of it as it is."""
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    told = json.loads(data[20 : 20 + size])
    change(told)
    text = json.dumps(told).encode()
    body = struct.pack("<II", len(text) + -len(text) % 4, 0x4E4F534A) + text + b" " * (-len(text) % 4) + data[20 + size :]
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body)


def put_beside(work):
    """What lies beside some of the models: lighter copies, shapes to bump into, and the record of how one was made."""
    for name, like in (("Near", "Fence"), ("Near_lod1", "Nested"), ("Near_lod2", "Stone"), ("Near_collision", "Stone"), ("Slider_lod1", "Stone"), ("Wall", "Stone"), ("Wall_collision", "Stone swollen"),
                       ("Step", "Ell"), ("Step_collision", "Stair"), ("Arm", "One arm"), ("Arm_collision", "Stone"), ("Kept", "Stone"), ("Wide", "Stone"), ("Lid", "Chest"), ("Lid_lod1", "Chest")):
        shutil.copy(work / f"{like}.glb", work / f"{name}.glb")
    half = math.sqrt(0.5)
    rewrite(work / "Lid_lod1.glb", lambda told: next(node for node in told["nodes"] if node["name"] == "Lid").update(rotation=[-half, 0, 0, half]))  # saved while it stood open
    (work / "Kept.json").write_text(json.dumps(dict(made_from=dict(model="Sculpt.blend"), master=dict(triangles=1200), game_triangles=12, difference_percent=2.0, worst_percent=30, faults=[])), encoding="utf-8")


class Beside(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        # 100 and 50 pixels per metre. The pictures occupy different places on the same sheet.
        card = (180, 35, 30)
        (self.work / "card.png").write_bytes(png(440, 180, (255, 255, 255), (90, 50, 80, 70, card), (305, 60, 40, 35, card)))
        view = dict(art="card.png", crop=[20, 0, 200, 160], rotation=[[1, 0, 0], [0, 0, -1], [0, 1, 0]], shift=[0, 0, 2], focal_px=200)
        far = dict(view, crop=[220, 0, 200, 160], shift=[0, -.1, 4])
        measured = dict(views=dict(front=view, far=far), points=dict(side=[.5, 0, .1]))
        (self.work / "card.json").write_text(json.dumps(measured), encoding="utf-8")
        (self.work / "second.obj").write_text("v -.3 -.4 0\nv .5 -.4 0\nv .5 .3 0\nv -.3 .3 0\nf 1 2 3 4\n", encoding="utf-8")

    def see(self, *args, ok=True):
        done = subprocess.run([sys.executable, KIT / "beside.py", "card.json", *args], cwd=self.work, text=True, capture_output=True, timeout=300)
        self.assertEqual(done.returncode == 0, ok, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def read(self, what, picture="beside.png"):
        check = subprocess.run([sys.executable, KIT / "run.py", HERE / "beside.py", what, self.work / picture], cwd=self.work, text=True, capture_output=True, timeout=120)
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
        return [list(map(int, row.split()[1:])) for row in check.stdout.splitlines() if row.startswith(what.upper() + " ")]

    def test_what_a_model_was_photographed_on_is_left_out_unless_somebody_wants_it(self):
        made = subprocess.run([sys.executable, KIT / "run.py", HERE.parent / "compare" / "staged.py", self.work / "thing.blend"], text=True, capture_output=True, timeout=120)
        self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
        asked = "thing.blend", "--near", "0,0,0,.16", "--stats"
        self.assertRegex(self.see(*asked), r"left out Floor, .*--ground keeps it")
        for kept in "--ground", "--all":
            self.assertNotIn("left out", self.see(*asked, kept))

    def test_one_place_two_distances_and_a_known_offset(self):
        made = subprocess.run([sys.executable, KIT / "run.py", HERE / "card.py", self.work / "first.blend"], cwd=self.work, text=True, capture_output=True, timeout=120)
        self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
        told = self.see("Before=first.blend", "After=second.obj", "--near", "side,.16", "--as", "lines,clay", "--bare", "--pictures", "tiles")
        self.assertIn("(134, 54)", told)
        self.assertIn("(117, 62)", told)
        for expected, actual in zip((5, 2.5, 0, 0), re.findall(r"Median ([0-9.]+)", told)):
            self.assertAlmostEqual(float(actual), expected, delta=.15)
        self.assertEqual(told.count("Median"), 4)
        for expected, actual in zip((50, 50, 0, 0), re.findall(r"~([0-9.]+) /", told)):
            self.assertAlmostEqual(float(actual), expected, delta=2)
        self.assertEqual(len(re.findall(r"~[0-9.]+ / [0-9.]+ mm", told)), 4)
        # The first version sticks out by 5 and 2.5 pixels, from wherever along the picture's edge. The second one doesn't part from it.
        for expected, actual in zip((5, 2.5), re.findall(r"widest ([0-9.]+) px, ~", told)):
            self.assertAlmostEqual(float(actual), expected, delta=.4)
        bands = self.read("edges")
        self.assertEqual(len(bands), 2, bands)
        # 50 mm out of 320 mm occupies 160 of the 1024 pixels in both columns.
        for x in (528, 1568):
            self.assertTrue(any(abs(at-x-160) <= 2 for at in bands[0]), bands)
            self.assertTrue(any(abs(at-x) <= 2 for at in bands[1]), bands)
        # Each tile by itself too, at its full size: the picture, its grey twin, and two versions in two looks, from two distances.
        tiles = sorted((self.work / "tiles").iterdir())
        self.assertEqual(len(tiles), 2 * (2 + 2 * 2), tiles)
        self.assertEqual({struct.unpack(">II", tile.read_bytes()[16:24]) for tile in tiles}, {(1024, 1024)})
        # Only numbers, and the same ones.
        sheet = (self.work / "beside.png").read_bytes()
        numbers = self.see("Before=first.blend", "After=second.obj", "--near", "side,.16", "--stats", "-o", "card.png")
        self.assertEqual(numbers.count("Median"), 4)
        self.assertNotIn("sheet:", numbers)
        self.assertEqual((self.work / "beside.png").read_bytes(), sheet)
        # On the full sheet those 50 mm out of 320 are red in the first version's frame, which is on the left and 826 dots wide.
        self.see("Before=first.blend", "After=second.obj", "--near", "side,.16")
        bands = self.read("red")
        self.assertEqual(len(bands), 2, bands)
        for both, left in bands:
            self.assertAlmostEqual(left, 826 * 50 / 320, delta=8)
            self.assertLess(both - left, 8)

    def test_a_table_that_is_lit_from_one_side_and_a_glint_are_no_part_of_the_thing(self):
        table = [(x, 0, 1, 160, (round(245 - 50 * (x / 199)**2),) * 3) for x in range(200)]
        card, glint, hole = (70, 50, 80, 70, (180, 35, 30)), (90, 70, 2, 2, (238, 238, 238)), (105, 80, 12, 12, (233, 233, 233))
        measured = json.loads((self.work / "card.json").read_text(encoding="utf-8"))
        measured["views"] = dict(front=dict(measured["views"]["front"], crop=[0, 0, 200, 160]))
        (self.work / "card.json").write_text(json.dumps(measured), encoding="utf-8")
        most = []
        for more in (), (hole,):
            (self.work / "card.png").write_bytes(png(200, 160, (255, 255, 255), *table, card, glint, *more))
            told = self.see("second.obj")
            self.assertIn("plain rim", told)
            most.append(float(re.search(r"p95 ([0-9.]+)", told)[1]))
        self.assertLess(most[0], .6)
        self.assertGreater(most[1], 20)

    def test_a_look_says_the_same_whatever_else_is_asked_for_and_references_stay(self):
        # A panel nobody can see, which clay would show, and a small block before it.
        (self.work / "glass.py").write_text("""import bpy
glass = bpy.data.materials.new("Glass")
glass.use_nodes = True
glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0
for name, size, far in ("Panel", .35, 0), ("Block", .1, -.2):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(.1 - size, far, -size), (.1 + size, far, -size), (.1 + size, far, size), (.1 - size, far, size)], [], [(0, 1, 2, 3)])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, mesh))
bpy.data.meshes["Panel"].materials.append(glass)
""", encoding="utf-8")
        args = "glass.py", "--box", "front,60,20,100,100", "--size", "200", "--bare", "--as"
        self.see(*args, "lines", "--pictures", "alone")
        self.see(*args, "clay,mesh,lines", "--pictures", "among")
        lines = "1-detail-front-glass-lines.png"
        self.assertEqual((self.work / "alone" / lines).read_bytes(), (self.work / "among" / lines).read_bytes())
        # One of our own tiles may be a reference by now. Then it stays, and so does everything else.
        measured = json.loads((self.work / "card.json").read_text(encoding="utf-8"))
        measured["views"] = dict(front=dict(measured["views"]["front"], art=f"alone/{lines}", crop=[0, 0, 200, 160]))
        (self.work / "card.json").write_text(json.dumps(measured), encoding="utf-8")
        before = {path: path.read_bytes() for path in (self.work / "alone" / lines, self.work / "beside.png")}
        self.assertIn("stays", self.see(*args, "lines", "--pictures", "alone", ok=False))
        self.assertEqual({path: path.read_bytes() for path in before}, before)

    def discs(self, **versions):
        """A disc of 300 mm in the picture, whose middle is 100 mm right of and above the board's, and versions of it that are scripts."""
        rows = [(y, math.sqrt(900 - (y + .5 - 70)**2)) for y in range(40, 100)]
        (self.work / "card.png").write_bytes(png(200, 160, (255, 255, 255), (20, 20, 160, 120, (230, 230, 230)), *((round(110 - half), y, round(2 * half), 1, (180, 35, 30)) for y, half in rows)))
        measured = json.loads((self.work / "card.json").read_text(encoding="utf-8"))
        measured["views"] = dict(front=dict(measured["views"]["front"], crop=[0, 0, 200, 160]))
        (self.work / "card.json").write_text(json.dumps(measured), encoding="utf-8")
        for name, disc in versions.items():
            (self.work / f"{name}.py").write_text(f"import os, runpy\nos.environ['DISC'] = {disc!r}\nrunpy.run_path({str(HERE / 'disc.py')!r})\n", encoding="utf-8")
        ring = [[110 + 30 * math.cos(at), 70 + 30 * math.sin(at)] for at in (.3, 1.9, 3, 4.4, 5.5)]
        return dict(ring=dict(circle=ring, part="Disc"), patch=dict(inside=[115, 72], part="Disc"), loose=dict(ellipse=ring))

    def test_a_shape_in_the_picture_is_held_against_the_same_on_the_model(self):
        # 50 mm right, 40 mm lower and a tenth wider. Once more with a bar over its left half, and once without a disc.
        shapes = self.discs(right=".1 .1 .3", off=".15 .06 .33", lid=".15 .06 .33 lid", bare="0 0 1 bare")
        (self.work / "shapes.json").write_text(json.dumps(dict(front=shapes)), encoding="utf-8")
        told = self.see("right.py", "off.py", "lid.py", "bare.py", "--trace", "shapes.json", "--stats")
        says = {(one[1].strip(), one[2]): one[3] for one in re.finditer(r"^  ([a-z]+), ([A-Za-z]+): (.*)$", told, re.M)}
        self.assertIn("In place", says["ring", "right"])
        self.assertNotRegex(says["patch", "right"], "further|lower|higher")
        for shape, version in ("ring", "off"), ("patch", "off"), ("loose", "off"), ("ring", "lid"), ("patch", "lid"):
            right, lower, larger = map(float, re.search(r"([0-9.]+) mm further right, ([0-9.]+) mm lower, ([0-9.]+) % larger", says[shape, version]).groups())
            self.assertAlmostEqual(right, 50, delta=3, msg=(shape, version))
            self.assertAlmostEqual(lower, 40, delta=3, msg=(shape, version))
            self.assertAlmostEqual(larger, 10, delta=2, msg=(shape, version))
            # At most as far off as the two rims are on the side it moved to: 64 mm between the middles and 30 more in width.
            self.assertAlmostEqual(float(re.search(r"widest ([0-9.]+)", says[shape, version])[1]), 94, delta=3)
        self.assertIn("Unclear", says["loose", "lid"])
        self.assertIn("bare has no Disc", told)
        self.assertIn("nothing of it", says["ring", "bare"])
        self.assertFalse((self.work / "beside.png").exists())
        for wrong, why in (dict(back=shapes), "back"), (dict(front=dict(ring=dict(circle=[[1, 2]]))), "ring"), (dict(front=dict(ring=dict(blob=[[1, 2]]))), "ring"), (dict(front=dict(ring=dict(line=[[1, 2], [900, 2]]))), "outside"):
            (self.work / "wrong.json").write_text(json.dumps(wrong), encoding="utf-8")
            self.assertIn(why, self.see("right.py", "--trace", "wrong.json", "--stats", ok=False))

    def test_the_model_over_the_picture_and_what_is_lighter_or_darker(self):
        self.discs(right=".1 .1 .3", off=".15 .06 .33")
        told = self.see("right.py", "off.py", "--as", "over,edges,levels,difference,together", "--bare", "--pictures", "tiles")
        shares = [float(one) for one in re.findall(r"([0-9]+) % of the picture's lines", told)]
        self.assertEqual(len(shares), 2, told)
        self.assertGreater(shares[0], 90)
        self.assertLess(shares[1], 25)
        self.assertRegex(self.see("off.py", "--as", "edges", "--stats"), f"  {shares[1]:.0f} % of the picture's lines lie within [0-9.]+ mm of the model's")
        tiles = {path.name: path for path in (self.work / "tiles").iterdir()}

        def one(*words):
            found = [name for name in tiles if all(word in name for word in words)]
            self.assertEqual(len(found), 1, (words, sorted(tiles)))
            return self.read("shares", f"tiles/{found[0]}")[0]

        # Nothing is lighter or darker by much on the version that's right. On the other, a moon of 19500 dots is dark on the side it moved to and another of 4000 light where it left.
        # Both have soft rims, which don't count.
        blue, red, black, white = one("right", "difference")
        self.assertLess(black + white, 500)
        blue, red, black, white = one("off", "difference")
        self.assertTrue(13000 < black < 20000, black)
        self.assertTrue(1800 < white < 4200, white)
        # Both outlines run along the same board, and both can be seen.
        blue, red, *_ = one("together")
        self.assertGreater(blue, 1000)
        self.assertGreater(red, 1000)
        self.assertIn("up to 6", self.see(*["right.py"] * 7, "--as", "together", ok=False))

    def size(self, picture):
        return struct.unpack(">II", picture.read_bytes()[16:24])

    def flat(self, name, **shapes):
        """Flat shapes that face front, each as (how far it stands before the rest, its corners) in metres, in a file of their own."""
        lines, count = [], 0
        for shape, (near, corners) in shapes.items():
            lines += [f"o {shape}", *(f"v {x} {z} {near}" for x, z in corners), "f " + " ".join(str(count + i + 1) for i in range(len(corners)))]
            count += len(corners)
        (self.work / name).write_text("\n".join(lines) + "\n", encoding="utf-8")

    def front(self, shapes):
        """Only the nearer view, and a file with these traced in it."""
        measured = json.loads((self.work / "card.json").read_text(encoding="utf-8"))
        measured["views"] = dict(front=measured["views"]["front"])
        (self.work / "card.json").write_text(json.dumps(measured), encoding="utf-8")
        (self.work / "shapes.json").write_text(json.dumps(dict(front=shapes)), encoding="utf-8")

    def test_another_shape_is_never_said_to_fit(self):
        def oval(wide, tall):
            return 0, [(wide * math.cos(i * math.tau / 180), .2 + tall * math.sin(i * math.tau / 180)) for i in range(180)]

        # The bar is 20 mm too far right and otherwise right, so its top runs where it should. The ovals cover as much as the one in the picture, one of them upright and the other too wide.
        bar = 0, [(-.48, -.6), (.52, -.6), (.52, -.3), (-.48, -.3)]
        self.flat("upright.obj", Oval=oval(.18, .3), Bar=bar)
        self.flat("wide.obj", Oval=oval(.36, .15), Bar=bar)
        self.front(dict(oval=dict(ellipse=[[100 + 30 * math.cos(i), 60 + 18 * math.sin(i)] for i in range(7)], part="Oval"), top=dict(line=[[50, 110], [150, 110]], part="Bar")))
        told = self.see("upright.obj", "wide.obj", "--trace", "shapes.json", "--stats")
        says = {(one[1], one[2]): one[3] for one in re.finditer(r"^  ([a-z]+), ([a-z]+): (.*)$", told, re.M)}
        self.assertAlmostEqual(float(re.search(r"urned ([0-9.]+)", says["oval", "upright"])[1]), 90, delta=1)
        self.assertLess(float(re.search(r"alf within ([0-9.]+)", says["oval", "upright"])[1]), 5)
        # It sticks out by 60 mm at its ends and lacks 30 above and below.
        self.assertNotRegex(says["oval", "wide"], "larger|smaller|urned|n place")
        self.assertIn("nother shape", says["oval", "wide"])
        self.assertTrue(18 < float(re.search(r"alf within ([0-9.]+)", says["oval", "wide"])[1]) < 60, says)
        for version in "upright", "wide":
            self.assertNotRegex(says["top", version], "lower|higher|urned")

    def test_what_cannot_be_measured_says_so(self):
        self.flat("aside.obj", Card=(0, [(-.95, -.4), (-.6, -.4), (-.6, .3), (-.95, .3)]))
        self.flat("small.obj", Card=(0, [(0, 0), (.1, 0), (.1, .1), (0, .1)]))
        self.front(dict(nothing=dict(circle=[[120, 85], [110, 95], [100, 85]], snap=4)))
        told = self.see("aside.obj", "--as", "difference", "--stats")
        self.assertIn("nothing to compare", told)
        self.assertIn("No pair of outlines", self.see("small.obj", "--box", "front,90,60,40,40", "--stats"))  # where the card fills the frame
        self.assertIn("no edge within 4", self.see("second.obj", "--trace", "shapes.json", "--stats", ok=False))
        # Clear dots may have the very colour of what they surround.
        self.front(dict(card=dict(inside=[110, 85], part="Card")))
        (self.work / "card.png").write_bytes(png(440, 180, (180, 35, 30, 0), (90, 50, 80, 70, (180, 35, 30, 255))))
        self.flat("card.obj", Card=(0, [(-.3, -.4), (.5, -.4), (.5, .3), (-.3, .3)]), Lid=(.1, [(-.9, -.7), (.9, -.7), (.9, .7), (-.9, .7)]))
        told = self.see("card.obj", "--trace", "shapes.json")
        self.assertRegex(told, "idden by something else. As if it weren't: ")
        self.assertLess(float(re.search(r"card, card: median ([0-9.]+) mm", told)[1]), 5)
        # What a traced shape has anyway, and what somebody asks for on top of it.
        plain = self.size(self.work / "beside.png")
        self.see("card.obj", "--trace", "shapes.json", "--as", "color,apart,lines")
        self.assertGreater(self.size(self.work / "beside.png")[1], plain[1] + 400)
        # Every one of six outlines has a name, under a tile of 320 by 256 dots.
        told = self.see(*(f"V{i}=card.obj" for i in range(6)), "--as", "together", "--size", "320", "--bare", "--pictures", "tiles")
        self.assertIn("teal V5", told)
        tile, = (self.work / "tiles").glob("*together*")
        wide, tall = self.size(tile)
        self.assertEqual(wide, 320)
        self.assertGreater(tall, 256 + 6 * 20)

    def test_what_is_missing_counts_and_what_is_covered_does_not(self):
        # A plate with an arm of 300 mm in the picture. One version lacks the arm, and one is right and has a lid 2 mm in front of its left third. In a third the whole plate is 400 mm further left.
        plate = [(-.1, -.4), (.5, -.4), (.5, .2), (-.1, .2)]
        arm = [(-.1, -.4), (.5, -.4), (.5, .2), (.25, .2), (.25, .5), (.15, .5), (.15, .2), (-.1, .2)]
        lid = .002, [(-.3, -.6), (.1, -.6), (.1, .6), (-.3, .6)]
        self.flat("short.obj", Plate=(0, plate))
        self.flat("lid.obj", Plate=(0, arm), Lid=lid)
        self.flat("aside.obj", Plate=(0, [(x - .4, y) for x, y in arm]))
        self.flat("none.obj", Lid=lid)
        self.front(dict(plate=dict(area=[[100 + 100 * x, 80 - 100 * y] for x, y in arm], part="Plate")))
        told = self.see("none.obj", "short.obj", "lid.obj", "aside.obj", "--trace", "shapes.json", "--stats")  # the part is new in the second of them
        says = {one[1]: one[2] for one in re.finditer(r"^  plate, ([a-z]+): (.*)$", told, re.M)}
        self.assertIn("none has no Plate", told)
        self.assertAlmostEqual(float(re.search(r"widest ([0-9.]+) mm", says["short"])[1]), 300, delta=5)
        self.assertIn("nother shape", says["short"])
        self.assertRegex(says["lid"], "In place and as large, half within [0-9.]+ mm, all within [0-9.]+$")
        self.assertLess(float(re.search(r"widest ([0-9.]+) mm", says["lid"])[1]), 15)
        self.assertAlmostEqual(float(re.search(r"([0-9.]+) mm further left", says["aside"])[1]), 400, delta=5)
        inches = self.see("aside.obj", "--trace", "shapes.json", "--stats", "--unit", "in")
        self.assertAlmostEqual(float(re.search(r"plate, aside: .*?([0-9.]+) in further left", inches)[1]), 400 / 25.4, delta=.3)
        self.assertIn("no version has that part", self.see("none.obj", "--trace", "shapes.json", "--stats", ok=False))

    def test_a_backdrop_is_looked_through_and_a_material_ends_where_it_ends(self):
        # A light square in a dark one, as one mesh that shares its corners, 2 m away with a wall 4 m behind it.
        (self.work / "pane.py").write_text("""import bpy
def add(name, places, faces, colours):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(places, [], faces)
    for i, (paint, light) in enumerate(colours):
        made = bpy.data.materials.new(paint)
        made.use_nodes = True
        made.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (light, light, light, 1)
        mesh.materials.append(made)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, mesh))
    return mesh
square = lambda half: [(-half, 0, -half), (half, 0, -half), (half, 0, half), (-half, 0, half)]
pane = add("Pane", square(.4) + square(.2), [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], [("Border", .02), ("Inset", .9)])
pane.polygons[4].material_index = 1
add("Backdrop", [(-9, 4, -9), (9, 4, -9), (9, 4, 9), (-9, 4, 9)], [(0, 1, 2, 3)], [("Wall", .5)])
bpy.ops.wm.save_as_mainfile(filepath="pane.blend")
""", encoding="utf-8")
        made = subprocess.run([sys.executable, KIT / "run.py", self.work / "pane.py"], cwd=self.work, text=True, capture_output=True, timeout=120)
        self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
        (self.work / "card.png").write_bytes(png(440, 180, (255, 255, 255), (80, 40, 80, 80, (30, 30, 30)), (100, 60, 40, 40, (240, 240, 240))))
        self.front(dict(border=dict(inside=[90, 80], part="Border")))
        self.assertIn("~10 mm/px", self.see("pane.blend", "--stats"))
        self.see("pane.blend", "--trace", "shapes.json", "--bare", "--pictures", "tiles")
        tile, = (self.work / "tiles").glob("*pane-traced*")
        red = self.read("shares", f"tiles/{tile.name}")[0][1]
        # Its frame is 128 pixels wide and 1024 dots. Both rims are drawn about 3 dots thick, the outer one 320 pixels long and the inner one 160.
        self.assertGreater(red, 1.25 * 320 * 8 * 3)

    def test_which_way_stripes_run(self):
        def stripe(x, y, turned):
            """Whether a place, in pixels from the middle and up, lies on a dark one of the stripes that run that many degrees up from level."""
            return (y * math.cos(math.radians(turned)) - x * math.sin(math.radians(turned))) % 12 < 6

        rows = [[((70,) * 3 if stripe(x - 100, 80 - y, 30) else (160,) * 3) if (x - 100) ** 2 + (y - 80) ** 2 < 45**2 else (255,) * 3 for x in range(200)] for y in range(160)]
        (self.work / "card.png").write_bytes(png(440, 180, (255, 255, 255), *((20 + x, y, 1, 1, colour) for y, row in enumerate(rows) for x, colour in enumerate(row) if colour != (255,) * 3)))
        self.front({})
        for turned in 30, 50:  # boards of 60 mm, every other one dark, in a frame that goes on past the picture's disc
            (self.work / f"by{turned}.py").write_text(f"""import math
import bpy
ways = math.cos(math.radians({turned})), math.sin(math.radians({turned}))
for dark in False, True:
    boards = [k for k in range(-12, 12) if (k % 2 == 0) is dark]
    places = [(a * ways[0] - b * ways[1], 0, a * ways[1] + b * ways[0]) for k in boards for a, b in ((-.6, k * .06), (.6, k * .06), (.6, k * .06 + .06), (-.6, k * .06 + .06))]
    mesh = bpy.data.meshes.new("Boards")
    mesh.from_pydata(places, [], [tuple(range(4 * i, 4 * i + 4)) for i in range(len(boards))])
    paint = bpy.data.materials.new("Paint")
    paint.use_nodes = True
    paint.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.06, .06, .06, 1) if dark else (.35, .35, .35, 1)
    mesh.materials.append(paint)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("Boards", mesh))
""", encoding="utf-8")
        told = self.see("by30.py", "by50.py", "--as", "direction", "--bare", "--pictures", "tiles")
        for expected, actual in zip((0, 20), re.findall(r"direction: half within ([0-9]+)°", told)):
            self.assertAlmostEqual(float(actual), expected, delta=2)
        self.assertEqual(told.count("direction: half within"), 2)
        self.assertEqual(sorted(tile.name.split("whole-front-")[1] for tile in (self.work / "tiles").iterdir()),
                         ["by30-direction-map.png", "by30-direction.png", "by50-direction-map.png", "by50-direction.png", "picture-direction-map.png", "picture-direction.png", "picture.png"])
        # The file for other programs says the same of the picture: red is the cosine of twice the angle and green the sine.
        red, green, clear = self.read("middle", next((self.work / "tiles").glob("*picture-direction-map.png")))[0]
        self.assertAlmostEqual(math.degrees(math.atan2(green - 127.5, red - 127.5)) / 2, 30, delta=2)
        self.assertGreater(clear, 200)
        # What's all of one colour runs nowhere.
        self.flat("plain.obj", Card=(0, [(-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)]))
        self.assertRegex(self.see("plain.obj", "--as", "direction", "--stats"), r"direction: on (9[0-9]|100) % of what runs clearly in the picture the model has no direction")

    def test_how_far_away_it_is_by_what_another_program_guessed(self):
        # Three boards, 0, 100 and 200 mm nearer than 2 m, and a fourth version whose middle one stands out by 40 mm more.
        boards = (-.6, 0), (-.2, .1), (.2, .2)
        corners = lambda left: [(left, -.5), (left + .4, -.5), (left + .4, .5), (left, .5)]
        self.flat("right.obj", **{f"B{i}": (near, corners(left)) for i, (left, near) in enumerate(boards)})
        self.flat("out.obj", **{f"B{i}": (near + .04 * (i == 1), corners(left)) for i, (left, near) in enumerate(boards)})

        def far(x, y):
            return min((2 - near for left, near in boards if left <= (x - 100) / 200 * (2 - near) < left + .4 and abs((80 - y) / 200 * (2 - near)) < .5), default=None)

        deep = [[far(x + .5, y + .5) for x in range(200)] for y in range(160)]
        (self.work / "card.png").write_bytes(png(440, 180, (255, 255, 255), *((20 + x, y, 1, 1, (90, 110, 130)) for y, row in enumerate(deep) for x, one in enumerate(row) if one)))
        self.front({})
        grey(self.work / "near is light.png", [[round(200000 / one - 90000) if one else 0 for one in row] for row in deep])
        grey(self.work / "far is light.png", [[round(20000 * one) if one else 65535 for one in row] for row in deep])
        for file in "near is light.png", "far is light.png":
            told = self.see("right.obj", "out.obj", "--depth", f"front={file}", "--stats")
            right, out = re.findall(r"^  distance: (.*)$", told, re.M)
            self.assertIn("by the model itself", right)
            # Put to scale by the model that has the fault, the 40 mm spread over all three boards.
            self.assertLess(float(re.search(r"half within ([0-9.]+)", right)[1]), 1)
            self.assertTrue(10 < float(re.search(r"half within ([0-9.]+)", out)[1]) < 30, out)
        # Places that were measured say how large it all is, whatever the model does. One of them lies behind the boards, where nobody can see it.
        measured = json.loads((self.work / "card.json").read_text(encoding="utf-8"))
        measured["points"] = dict(a=[-.5, 0, .3], b=[-.4, 0, -.3], c=[0, -.1, .2], d=[.4, -.2, .3], e=[.5, -.2, -.3], hidden=[0, .6, 0])
        (self.work / "card.json").write_text(json.dumps(measured), encoding="utf-8")
        told = self.see("right.obj", "out.obj", "--depth", "front=near is light.png", "--as", "distance")
        right, out = re.findall(r"^  distance: (.*)$", told, re.M)
        for says in right, out:
            self.assertIn("by 5 of 6 measured points", says)
        self.assertNotIn("too near", right)
        self.assertAlmostEqual(float(re.search(r"([0-9.]+) mm too near", out)[1]), 40, delta=2)
        x = float(re.search(r"too near around \(([0-9]+), ", out)[1])
        self.assertTrue(79 < x < 122, out)
        self.assertNotIn("too far", out)
        # A file that can't be of that picture, and one that's missing.
        grey(self.work / "other.png", [[i * j for j in range(90)] for i in range(90)])
        self.assertIn("neither the shape", self.see("right.obj", "--depth", "front=other.png", "--stats", ok=False))
        self.assertIn("needs --depth", self.see("right.obj", "--as", "distance", ok=False))
        picture = [(x, y, 1, 1, (round(255 * (one - 1.75) / .25), 40, 200)) for y, row in enumerate(deep) for x, one in enumerate(row) if one]
        (self.work / "colours.png").write_bytes(png(200, 160, (255, 255, 255), *picture))
        self.assertIn("is in colour", self.see("right.obj", "--depth", "front=colours.png", "--stats", ok=False))
        alone = subprocess.run([sys.executable, KIT / "beside.py", "card.png", "--depth", "card=other.png"], cwd=self.work, text=True, capture_output=True, timeout=120)
        self.assertIn("error", alone.stderr)
        self.assertIn("one file for each", self.see("right.obj", "--depth", "front=beside.png", "--depth", "front=far is light.png", ok=False))
        # Where the picture has the very shape of the view that's a part of it, its size says which of them a file is of.
        measured["views"]["front"].update(crop=[0, 0, 200, 160])
        measured["views"]["side"] = dict(measured["views"]["front"])
        (self.work / "card.json").write_text(json.dumps(measured), encoding="utf-8")
        (self.work / "card.png").write_bytes(png(400, 320, (255, 255, 255), *((x, y, 1, 1, (90, 110, 130)) for y, row in enumerate(deep) for x, one in enumerate(row) if one)))
        grey(self.work / "whole.png", [[round(20000 * one) if one else 65535 for one in [*row, *[None] * 200]] for row in deep] + [[65535] * 400] * 160)
        self.assertIn("none of the places", self.see("right.obj", "--depth", "side=whole.png", "--box", "front,10,10,90,90", "--stats", ok=False))
        self.assertRegex(self.see("right.obj", "--depth", "side=whole.png", "--stats"), r"side .*, right, distance: half within")  # since that view isn't the last that was spoken of
        for file in "whole.png", "far is light.png":
            out, = re.findall(r"distance: (.*)$", self.see("out.obj", "--depth", f"side={file}", "--as", "distance", "--bare", "--unit", "px"), re.M)
            self.assertAlmostEqual(float(re.search(r"([0-9.]+) mm too near", out)[1]), 40, delta=2)  # no number of the picture's dots
            self.assertGreater(min(self.size(self.work / "beside.png")), 500)  # although the first view has nothing to show

    def test_points_that_cannot_tell_which_kind_of_distance_a_file_has(self):
        # A board that runs from 2 to 4 m away. All that was measured lies within 340 mm of depth, and the file is coarse.
        self.flat("board.obj")
        (self.work / "board.obj").write_text("o Board\nv -1 -.6 0\nv 1 -.6 -2\nv 1 .6 -2\nv -1 .6 0\nf 1 2 3 4\n", encoding="utf-8")

        def far(x, y):  # where the line through a dot comes to the board
            way = (x - 100) / 200
            deep = 3 / (1 - way)  # since it's as far away as 3 m and what it is to the right
            return deep if abs(way * deep) <= 1 and abs((80 - y) / 200 * deep) <= .6 else None

        deep = [[far(x + .5, y + .5) for x in range(200)] for y in range(160)]
        (self.work / "card.png").write_bytes(png(440, 180, (255, 255, 255), *((20 + x, y, 1, 1, (90, 110, 130)) for y, row in enumerate(deep) for x, one in enumerate(row) if one)))
        self.front({})
        measured = json.loads((self.work / "card.json").read_text(encoding="utf-8"))
        measured["points"] = {f"p{i}": [x, x + 1, z] for i, (x, z) in enumerate([(-.17, -.3), (0, .3), (.17, -.2), (-.1, .1), (.1, .4)])}
        (self.work / "card.json").write_text(json.dumps(measured), encoding="utf-8")
        for name, made in ("plain", lambda one: one / 4), ("inverse", lambda one: 2 / one):
            grey(self.work / f"{name}.png", [[round(60 * made(one)) * 1000 if one else 0 for one in row] for row in deep])
            says = re.search(r"^  distance: (.*)$", self.see("board.obj", "--depth", f"front={name}.png", "--stats"), re.M)[1]
            self.assertIn("by 5 of 5 measured points. They lie too close together", says)
            self.assertLess(float(re.search(r"half within ([0-9.]+)", says)[1]), 100, says)  # by the wrong kind it's 152

    def test_a_picture_by_itself_has_its_own_dots_on_its_frame(self):
        picture = self.work / "card.png"
        told = subprocess.run([sys.executable, KIT / "beside.py", "card.png", "--box", "card,80,40,120,90"], cwd=self.work, text=True, capture_output=True, timeout=120)
        self.assertEqual(told.returncode, 0, told.stdout + told.stderr)
        self.assertIn("(80, 40)  ·  120 × 90 px", told.stdout)
        self.assertTrue((self.work / "beside.png").is_file())
        self.assertEqual(picture.read_bytes(), png(440, 180, (255, 255, 255), (90, 50, 80, 70, (180, 35, 30)), (305, 60, 40, 35, (180, 35, 30))))
        self.assertIn("without a model", self.see("--stats", ok=False))
        told = subprocess.run([sys.executable, KIT / "beside.py", "card.png", "--near", "1,2,3"], cwd=self.work, text=True, capture_output=True, timeout=120)
        self.assertIn("--box card,X,Y,W,H", told.stdout + told.stderr)
        # What sight.py measured may go without a model too, from any folder and whatever its name is spelled like.
        (self.work / "card.json").rename(self.work / "Card.JSON")
        told = subprocess.run([sys.executable, KIT / "beside.py", self.work / "Card.JSON", "-o", self.work / "other.png"], text=True, capture_output=True, timeout=120)
        self.assertEqual(told.returncode, 0, told.stdout + told.stderr)
        (self.work / "Card.JSON").rename(self.work / "card.json")
        self.assertIn(" px", self.see("second.obj", "--near", "side,.16", "--unit", "px", "--stats"))

    def test_repeat_boxes_and_keep_originals(self):
        (self.work / "places.txt").write_text("front,102,2,80,72,4\n", encoding="utf-8")
        # The same card out of a script, in a file of its own.
        (self.work / "second.py").write_text("import bpy\nmesh = bpy.data.meshes.new('Card')\nmesh.from_pydata([(-.3, 0, -.4), (.5, 0, -.4), (.5, 0, .3), (-.3, 0, .3)], [], [(0, 1, 2, 3)])\n"
                                             "bpy.context.scene.collection.objects.link(bpy.data.objects.new('Card', mesh))\n", encoding="utf-8")
        told = self.see("second.py", "--places", "places.txt", "--contrast", "--light", "front=-1,2,1", "--cpu")
        self.assertIn("CPU", told)
        self.assertIn("p95 0.", told)
        self.assertIn("~10 mm/px", told)
        out = self.work / "beside.png"
        before = out.read_bytes()
        self.see("second.py", "--places", "places.txt", "--light", "front=-1,2,1", "--cpu")
        self.assertNotEqual(out.read_bytes(), before)  # the large pictures had their tones stretched
        before = out.read_bytes()
        self.assertIn("inside front", self.see("second.obj", "--box", "front,180,0,50,60", ok=False))
        self.assertEqual(out.read_bytes(), before)
        self.assertIn("stays", self.see("second.obj", "-o", "card.png", ok=False))
        # A picture with no single background colour on its rim cannot support the same measurement.
        (self.work / "card.png").write_bytes(png(440, 180, (180, 35, 30), (120, 0, 100, 180, (40, 90, 190))))
        told = self.see("second.obj", "--box", "front,102,2,80,72,4")
        self.assertIn("No plain background", told)
        self.assertNotIn("Median", told)
        self.assertNotEqual(out.read_bytes(), before)


class Places(unittest.TestCase):
    """A fault that's counted is also named and placed, so that somebody can go there."""

    def test_which_parts_run_through_each_other_and_where_a_surface_folds_back(self):
        def box(name, half, across):  # OBJ is Y up
            places = [(across + x * half, y * half, z * half) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
            return f"o {name}\n" + "".join(f"v {x} {y} {z}\n" for x, y, z in places) + "f -8 -7 -5 -6\nf -4 -2 -1 -3\nf -8 -4 -3 -7\nf -6 -5 -1 -2\nf -8 -6 -2 -4\nf -7 -3 -1 -5\n"

        # A fastener that goes through a wide wall near one of its corners.
        wall = "o wall\nv 20 0 0\nv 32 0 0\nv 20 6 0\nf -3 -2 -1\n"
        pin = "o pin\nv 20.05 .1 -.1\nv 20.05 .1 .1\nv 20.05 .15 0\nf -3 -2 -1\n"
        flap = "o flap\nv 5 0 0\nv 6 0 0\nv 5 0 1\nv 5 .05 .9\nf -4 -3 -2\nf -3 -4 -1\n"  # two triangles on one edge a metre long, one nearly flat on the other
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder, "parts.obj")
            file.write_text(box("lid", 0.1, 0) + box("rim", 0.05, 0.1) + box("knob", 0.1, 1) + wall + pin + flap, encoding="utf-8")
            done = subprocess.run([sys.executable, KIT / "facts", file, "--pick", "runs_through_itself", "folds_back", "--json"], text=True, capture_output=True, timeout=600)
        known = json.loads(done.stdout)["models"][0]["known"]
        place = lambda said: [float(one) for one in re.search(r"near (\S+?),(\S+?),([-.\de]+)", said).groups()]
        through, folds = (known[name]["note"] for name in ("runs_through_itself", "folds_back"))
        self.assertIn("lid and rim", through)
        self.assertNotIn("knob", through)
        for at, middle in zip(place(through), (0.1, 0, 0)):
            self.assertAlmostEqual(at, middle, delta=0.06)  # somewhere along where the rim enters the lid
        for at, middle in zip(place(through[through.index("wall"):]), (20.05, 0, 0.12)):
            self.assertAlmostEqual(at, middle, delta=0.03)
        self.assertEqual(known["folds_back"]["value"], 1)
        self.assertIn("1.00 m in all, the longest on flap", folds)
        for at, middle in zip(place(folds), (5.5, 0, 0)):  # halfway along the edge
            self.assertAlmostEqual(at, middle, delta=1e-4)


class Facts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.work = Path(cls.tmp.name)
        subprocess.run([sys.executable, KIT / "run.py", HERE / "models.py", cls.work], check=True, capture_output=True, timeout=600)
        put_beside(cls.work)
        cls.known, cls.slow = {}, {}
        for table in KNOWN:  # each model only for what its table asks of any, because everything about all of them takes a quarter of an hour
            for one in json.loads(cls.ask(*table, "--pick", *sorted({name for facts in table.values() for name in facts}), "--json"))["models"]:
                cls.known.setdefault(Path(one["file"]).name, {}).update(one["known"])
                cls.slow.update({(Path(one["file"]).name, name): took for name, took in one["slow"].items()})

    @classmethod
    def ask(cls, *args, ok=True, told=None):
        """What it says, or what it complains about if it has to. told: which of the two to give back, where it's the other one."""
        done = subprocess.run([sys.executable, KIT / "facts", *args], text=True, capture_output=True, cwd=cls.work, timeout=600)
        if (done.returncode == 0) != ok:
            raise AssertionError((done.stderr + done.stdout)[:5000])
        return getattr(done, told or ("stdout" if ok else "stderr"))

    def test_a_file_put_together_wrongly_is_told_even_where_blender_cannot_open_it(self):
        Handmade().write(self.work / "sound.glb")
        Handmade().write(self.work / "cut.glb", longer=100)
        names = {f"broken{i}.glb": says for i, says in enumerate(BROKEN)}
        for name, says in names.items():
            hand = Handmade()
            BROKEN[says](hand)
            hand.write(self.work / name)
        told = json.loads(self.ask("sound.glb", "cut.glb", *names, "--pick", "structure_faults", "what_fills_it", "--json"))
        known = {Path(one["file"]).name: one["known"] for one in told["models"]}
        self.assertEqual(known["sound.glb"]["structure_faults"]["value"], 0, known["sound.glb"])
        self.assertIn("was cut off", known["cut.glb"]["structure_faults"]["note"])
        for name, says in names.items():
            with self.subTest(says):
                self.assertEqual(known[name]["structure_faults"]["value"], 1, known[name])
                self.assertIn(says, known[name]["structure_faults"]["note"])
                self.assertTrue(known[name]["structure_faults"]["wrong"])
        # Two pieces that share a list of corners, of which each uses its own half, in a file without a scene.
        hand = Handmade()
        six = hand.add("VEC3", 5126, [(0, 0, 0), (1, 0, 0), (0, 2, 0), (3, 0, 0), (4, 0, 0), (3, 2, 0)], min=[0, 0, 0], max=[4, 2, 0])
        halves = hand.add("SCALAR", 5123, [(0,), (1,), (2,)]), hand.add("SCALAR", 5123, [(3,), (4,), (5,)])
        hand.told["meshes"][0]["primitives"] = [dict(attributes=dict(POSITION=six), indices=half) for half in halves]
        hand.told["buffers"][0]["byteLength"] = len(hand.data)
        del hand.told["nodes"][0]["skin"], hand.told["scene"], hand.told["scenes"]
        hand.write(self.work / "shared.glb")
        self.check(self.known_of("shared.glb", "--pick", "loose_points", "triangles", "draws", "size", "structure_faults")["shared.glb"], loose_points=0, triangles=2, draws=2, size=[4, 0, 2], structure_faults=0)
        # A movement that is only a pose.
        hand = Handmade()
        hand.lists[TIMES].update(count=1, max=[0])
        hand.lists[TURNS].update(count=1)
        hand.write(self.work / "pose.glb")
        self.check(self.known_of("pose.glb", "--pick", "movement")["pose.glb"], clips=1, clips_that_loop=1, fastest_moment=0, farthest_from_rest=0, leaps=0, goes_into_the_ground=0, keys_a_second=NONE)
        # What an importer puts right before anybody can count it: a corner no bone holds, and one no triangle uses.
        hand = Handmade()
        hand.poke(WEIGHTS, 1, 0.0, 0.0, 0.0, 0.0)
        hand.write(self.work / "unheld.glb")
        hand = Handmade()
        hand.poke(CORNERS, 2, 1)
        hand.write(self.work / "unused.glb")
        known_ = self.known_of("unheld.glb", "unused.glb", "sound.glb", "--pick", "points_no_bone_holds", "loose_points", "empty_faces", "triangles", "keys_a_second", "corners_it_moves", ok=False)  # Blender won't open the second
        self.check(known_["unheld.glb"], points_no_bone_holds=1, loose_points=0)
        self.check(known_["unused.glb"], loose_points=1, empty_faces=1, triangles=1)
        self.check(known_["sound.glb"], points_no_bone_holds=0, keys_a_second=(1 / 1.5, 0.01), corners_it_moves=3)
        # Places stored as whole numbers that stand for shares, whose limits are given in those numbers, and what stands still beside what moves.
        hand = Handmade()
        whole = hand.add("VEC4", 5122, [(0, 0, 0, 0), (32767, 0, 0, 0), (0, 32767, 0, 0)])
        hand.lists[whole].update(type="VEC3", normalized=True, min=[0, 0, 0], max=[32767, 32767, 0])
        hand.views[hand.lists[whole]["bufferView"]]["byteStride"] = 8
        piece(hand)["attributes"]["POSITION"] = whole
        times, still = hand.add("SCALAR", 5126, [(0,), (1.5,)], min=[0], max=[1.5]), hand.add("VEC3", 5126, [(0, 0, 0)] * 2)
        hand.told["animations"][0]["samplers"].append(dict(input=times, output=still, interpolation="STEP"))
        hand.told["animations"][0]["channels"].append(dict(sampler=1, target=dict(node=1, path="translation")))
        hand.told["buffers"][0]["byteLength"], hand.told["extensionsUsed"] = len(hand.data), ["KHR_mesh_quantization"]
        hand.write(self.work / "whole.glb")
        self.check(self.known_of("whole.glb", "--pick", "structure_faults", "keys_a_second")["whole.glb"], structure_faults=0, keys_a_second=(1 / 1.5, 0.01))
        # Three corners take 36 + 36 + 24 bytes and 3 numbers of 2, their bones 12 + 48 and two matrices of 64, and the turn 8 + 32.
        hand, whole = Handmade(), (self.work / "sound.glb").stat().st_size
        for what, size in dict(shape=102, skeleton=188, movement=40, pictures=len(hand.picture)).items():
            self.assertAlmostEqual(known["sound.glb"]["what_fills_it"]["each"][what], size / whole, places=9)

    def test_files_it_needs_are_looked_for(self):
        hand = Handmade()
        hand.told["images"] = [dict(uri="there%20it%20is.png"), dict(uri="gone.png")]
        hand.told["buffers"][0]["uri"] = "all.bin"
        (self.work / "all.bin").write_bytes(hand.data)
        (self.work / "there it is.png").write_bytes(hand.picture)
        (self.work / "apart.gltf").write_text(json.dumps(hand.told), encoding="utf-8")
        known = json.loads(self.ask("apart.gltf", "--pick", "missing_files", "structure_faults", "file", "made_with", "stored_corners", "--json"))["models"][0]["known"]
        self.assertEqual((known["missing_files"]["value"], known["missing_files"]["note"], known["missing_files"]["wrong"]), (1, "gone.png", True))
        self.check(known, made_with="a pencil", stored_corners=3)
        self.assertAlmostEqual(known["file"]["value"], sum((self.work / name).stat().st_size for name in ("apart.gltf", "all.bin", "there it is.png")) / 1e6)

    def known_of(self, *args, ok=True):
        """What is known of each file, by its name. ok: False where one of them can't be opened."""
        return {Path(one["file"]).name: one["known"] for one in json.loads(self.ask(*args, "--json", ok=ok, told="stdout"))["models"]}

    def check(self, known, **facts):
        for name, want in facts.items():
            with self.subTest(fact=name):
                self.same(known[name], want)

    def test_held_against_an_original(self):
        known = self.known_of("Stone.glb", "Stone aside.glb", "Stone tall.glb", "Stone swollen.glb", "Board.glb", "--against", "Stone.glb", "--pick", "likeness")
        same = dict(strays_from_it=0, missing_here=0, new_here=0, same_outline=1, height_against_it=1, stands_beside_it=0, triangles_against_it=1, parts_lost=0, movements_lost=NONE, colour_apart=0)
        self.check(known["Stone.glb"], **same, stays_behind=NONE, like_its_drawn_sides=NONE)
        self.check(known["Stone aside.glb"], stands_beside_it=0.5, height_against_it=1, parts_lost=1)
        self.check(known["Stone tall.glb"], height_against_it=1.5, missing_here=(0.5 / 7, 0.01))  # its top is a metre higher, and everything else is there
        self.assertAlmostEqual(known["Stone tall.glb"]["same_outline"]["each"]["the front"], 2 / 3, delta=0.01)
        self.check(known["Stone swollen.glb"], strays_from_it=(0.0508, 0.001), missing_here=1, new_here=1)  # 5 cm from the inside out, and a little more from its corners in
        self.assertEqual(self.known_of("Black.glb", "--against", "White.glb", "--pick", "colour_apart")["Black.glb"]["colour_apart"]["value"], 100)
        lost = self.known_of("Stone.glb", "Limper.glb", "--against", "Walker.glb", "--pick", "parts_lost", "movements_lost")
        self.check(lost["Stone.glb"], parts_lost=3, movements_lost=1)
        self.check(lost["Limper.glb"], parts_lost=0, movements_lost=0)
        behind = self.known_of("Box with knob.glb", "Box that left its knob.glb", "--against", "Box with knob.glb", "--pick", "stays_behind", "triangles")
        self.check(behind["Box with knob.glb"], stays_behind=0, triangles=36)
        self.check(behind["Box that left its knob.glb"], stays_behind=1, triangles=36)
        self.assertIn("Knob by", behind["Box that left its knob.glb"]["stays_behind"]["note"])

    def test_pictures_and_what_is_drawn_on_them(self):
        green, grey, red = (0, 200, 0), (231, 231, 231), (200, 30, 30)  # a model without any material is this grey
        # At a hundred dots to the metre: the stone's front, side and back, and once with a front that is a fifth too wide.
        for name, picture in dict(
            sides=png(400, 260, green, (30, 30, 100, 200, grey), (180, 30, 50, 200, grey), (280, 30, 100, 200, grey)),
            broad=png(420, 260, green, (30, 30, 120, 200, red), (200, 30, 50, 200, red), (290, 30, 120, 200, red)),
            step=png(300, 260, green, (50, 30, 100, 200, red), (150, 130, 100, 100, red)),
            cut=png(300, 260, green, (0, 60, 100, 200, red)),
            lit=png(200, 100, (90, 120, 30), (0, 0, 50, 100, (255, 255, 255)), (100, 0, 20, 100, (0, 0, 0))),
        ).items():
            (self.work / f"{name}.png").write_bytes(picture)
        (self.work / "cutout.png").write_bytes(png(200, 100, (0, 0, 0, 0), (50, 20, 100, 60, (255, 255, 255, 255))))  # white, on nothing
        known = self.known_of("sides.png", "step.png", "cut.png", "lit.png", "cutout.png", "--pick", "all")
        self.check(known["sides.png"], picture_size=[400, 260], plain_ground=1 - 250 * 200 / (400 * 260), figures=3, shows_its_sides=True, figure_height=200, cut_off=0, halves_match=1, proportions=0.5,
                   fills_its_outline=1, colours=Colours({"#e7e7e7": 1}), flat_colour=(1, 0.05), triangles=NONE, how_vivid=(0, 0.1))
        self.check(known["step.png"], figures=1, shows_its_sides=False, halves_match=0.5, fills_its_outline=0.75, proportions=1, colours=Colours({"#c81e1e": 1}))
        self.check(known["cut.png"], cut_off=2)
        self.assertEqual(known["cut.png"]["cut_off"]["note"], "at the bottom, left")
        self.check(known["lit.png"], drowned_in_white=0.25, lost_in_black=0.1, picture_size=[200, 100], detail_it_holds=UNSURE)
        self.check(known["cutout.png"], contrast=0, tint=(0, 0.1), darker_at_the_rims=NONE, bright_specks=0, jagged_edges=NONE, drowned_in_white=1, plain_ground=1 - 100 * 60 / (200 * 100), figures=1, proportions=100 / 60, colours=Colours({"#ffffff": 1}), figure_height=60)
        self.check(self.known_of("Stone.glb", "--design", "sides.png", "--pick", "likeness")["Stone.glb"], like_its_drawn_sides=(1, 0.03), wider_than_drawn=1, colours_off_the_design=(0, 0.1), strays_from_it=NONE)
        broad = self.known_of("Stone.glb", "--design", "broad.png", "--pick", "likeness")["Stone.glb"]
        self.check(broad, wider_than_drawn=1 / 1.2, colours_off_the_design=SOME)
        self.assertAlmostEqual(broad["like_its_drawn_sides"]["each"]["front"], 1 / 1.2, delta=0.02)
        self.assertAlmostEqual(broad["like_its_drawn_sides"]["each"]["side"], 1, delta=0.03)

    def test_what_was_measured_in_a_picture(self):
        straight = [[1, 0, 0], [0, 0, -1], [0, 1, 0]]  # right, down and ahead for somebody who stands in front and looks at it
        view = lambda focal: dict(art="front.png", crop=[0, 0, 200, 100], rotation=straight, shift=[0, 1, 5], focal_px=focal)
        points = dict(corner=[0.5, -0.25, 2], beside=[0.6, 0, 1], above=[0, 0, 2.3])
        (self.work / "measured.json").write_text(json.dumps(dict(views=dict(front=view(100), narrow=view(400)), points=points)), encoding="utf-8")
        known = self.known_of("Stone.glb", "--measured", "measured.json", "--pick", "measuring")["Stone.glb"]
        self.check(known, pictures_placed=2, width_of_the_lens=90, places_measured=3, off_its_measurements=(0.1, 1e-6))  # 0, 0.1 and 0.3 m
        self.assertEqual(known["pictures_placed"]["each"]["front"], "0 m, -5.00 m, 1.00 m")

    def test_a_file_that_stops_blender_does_not_take_the_others_along(self):
        for name in "Bomb.glb", "Swamp.glb":
            shutil.copy(self.work / "Stone.glb", self.work / name)
        # Blender itself, but one file makes it go off without a word, the way it does over a broken driver, and over another it would work for ever. It isn't given fifteen minutes here.
        rigged = """if True:
            import faulthandler, os, sys, time
            sys.path.insert(0, os.environ["KIT"])
            import scene, facts
            wait, begin, count = faulthandler.dump_traceback_later, scene.Subject.__init__, facts.FACTS["triangles"].find
            faulthandler.dump_traceback_later = lambda seconds, **more: wait(min(seconds, 5), **more)
            scene.Subject.__init__ = lambda self, path: os._exit(3) if path.name == "Bomb.glb" else begin(self, path)
            def triangles(m):
                while m.path.name == "Swamp.glb":
                    time.sleep(1)
                return count(m)
            facts.FACTS["triangles"] = facts.FACTS["triangles"]._replace(find=triangles)
        """
        fused = self.work / "blender"
        fused.write_text(f"#!{sys.executable}\nimport os, sys\nat = sys.argv.index('-P')\n"
                         f"os.execvp({os.environ.get('BLENDER', 'blender')!r}, ['blender', *sys.argv[1:at], '--python-expr', {rigged!r}, *sys.argv[at:]])\n", encoding="utf-8")
        fused.chmod(0o755)
        done = subprocess.run([sys.executable, KIT / "facts", "Bomb.glb", "Stone.glb", "Swamp.glb", "Bomb.glb", "Ball.glb", "--pick", "triangles", "--json"], text=True, capture_output=True, cwd=self.work,
                              env={**os.environ, "BLENDER": str(fused), "KIT": str(KIT)}, timeout=600)
        self.assertEqual(done.returncode, 1, done.stderr)
        bomb, stone, swamp, again, ball = json.loads(done.stdout)["models"]
        self.assertEqual((stone["known"]["triangles"]["value"], stone["error"], ball["error"]), (12, "", ""))
        self.assertGreater(ball["known"]["triangles"]["value"], 100)
        for one in bomb, again:
            self.assertEqual(one["known"], {})
            self.assertIn("Blender did not finish", one["error"])
        self.assertEqual((swamp["known"], swamp["error"]), ({}, "given up over triangles, which took longer than 900 s"))
        self.assertIn("error: Bomb.glb: Blender did not finish", done.stderr)

    def test_squeezed_numbers_are_not_taken_for_zeros(self):
        hand = Handmade()
        for i in PLACES, WAYS, LAYOUT, JOINTS, WEIGHTS, CORNERS:
            hand.lists[i].pop("bufferView")
        hand.told["extensionsUsed"] = hand.told["extensionsRequired"] = ["KHR_draco_mesh_compression"]
        hand.write(self.work / "squeezed.glb")
        known = self.known_of("squeezed.glb", "--pick", "loose_points", "points_no_bone_holds", "structure_faults", "stored_corners", "keys_a_second")["squeezed.glb"]
        self.check(known, loose_points=UNSURE, stored_corners=3, structure_faults=0, keys_a_second=(1 / 1.5, 0.01))

    def test_what_it_says_to_somebody_who_reads_it(self):
        first = self.ask("Stone.glb")
        self.assertIn("  triangles: 12 (good) · flat pieces", first)
        self.assertRegex(first, "– nothing to say of .*clips_that_loop")
        self.assertNotIn("it has no movements ·", first)
        self.assertLess(len(first), 12_000)
        self.assertIn("– clips_that_loop: it has no movements · ", self.ask("Stone.glb", "--pick", "clips_that_loop"))
        both = self.ask("Stone.glb", "Ball.glb", "Nested.glb", "--pick", "triangles", "size", "thinnest")
        self.assertIn("1 is Stone.glb, judged as a prop\n2 is Ball.glb", both)
        self.assertRegex(both, "  triangles: 12 \\(good\\) \\| [0-9,]+ \\(good\\) \\| 24 \\(good\\) · least 1, most 2 · ")
        apart = self.ask("Stone.glb", "Ball.glb", "--pick", "all", "--differ", "3")
        self.assertEqual(sum(line.startswith("  ") for line in apart.splitlines()), 3)

    def test_linked_pairs_keep_the_first_names_and_only_the_painted_slots(self):
        known = self.known_of("Pairs.blend", "--pick", "placed_copies", "materials_nobody_wears")["Pairs.blend"]
        self.check(known, placed_copies=6, materials_nobody_wears=1)
        self.assertEqual(known["placed_copies"]["note"], "Post 0 2 times, Post 1 2 times, Post 2 2 times, Post 3 2 times and 2 more")
        self.assertEqual(known["materials_nobody_wears"]["note"], "Spare")

    def test_interleaved_materials_keep_their_own_pictures(self):
        known = self.known_of("Swatches.blend", "--pick", "repeats", "sheet_in_use", "without_a_mark", "materials_nobody_wears")["Swatches.blend"]
        self.check(known, repeats=5, sheet_in_use=1, without_a_mark=0.5, materials_nobody_wears=1)
        self.assertEqual(known["repeats"]["each"], {"Map 0": 1, "Map 1": 2, "Map 3": 4, "Map 4": 5})

    def test_what_a_file_carries_twice_or_for_nothing(self):
        hand = Handmade()
        cloth = hand.told["materials"][0]
        hand.told["images"] += [dict(hand.told["images"][0]), dict(uri="data:image/png;base64," + base64.b64encode(png(2, 2, (1, 2, 3))).decode())]
        hand.told["textures"].append(dict(source=1))
        hand.told["materials"] += [dict(cloth, name="Cloth again"), dict(name="Spare", pbrMetallicRoughness=dict(baseColorTexture=dict(index=1)))]
        hand.write(self.work / "wasteful.glb")
        self.check(self.known_of("wasteful.glb", "--pick", "surface")["wasteful.glb"], same_picture_twice=1, pictures_nobody_wears=2, twins=1, materials_nobody_wears=2, kept_as=["PNG"], materials=1)

    def test_a_stage_that_was_left_out_is_told(self):
        known = self.known_of("Stone.glb", "--pick", "all")["Stone.glb"]
        self.assertEqual(known["faults"]["value"], 0)
        self.assertIn("nothing on it was cut open", known["layouts"]["skipped"])
        for name in "colour_map", "roughness_map", "normal_map", "ambient_occlusion_map", "printed_from_its_shape":
            self.assertTrue(known[name]["skipped"], name)
        for name, model in ("layouts", "Painted.glb"), ("colour_map", "Painted.glb"), ("colour_map", "Brushed.glb"), ("normal_map", "Leaning.glb"):
            self.assertNotIn("skipped", self.known[model][name], (model, name))
        for name in "metal_map", "triangles":
            self.assertNotIn("skipped", known[name], name)
        self.assertEqual(set(known["stages_left_out"]["each"]), {"sculpting", "uv", "baking", "colour", "roughness", "normal", "ambient_occlusion", "rigging", "animation", "lods", "collision", "sound", "testing",
                                                                 "handover", "making"})
        self.assertIn("nothing overlaps", self.known["Two layouts.glb"]["layouts"]["note"])
        self.assertIn("things overlap", self.known_of("Two that overlap.glb", "--pick", "layouts")["Two that overlap.glb"]["layouts"]["note"])

    def test_light_falls_on_a_normal_map_as_it_would_on_the_shape(self):
        known = self.known_of("Leaning.glb", "Painted.glb", "--against", "Painted.glb", "--pick", "light_apart_from_it", "strays_from_it")
        self.check(known["Leaning.glb"], light_apart_from_it=(20, 0.5), strays_from_it=0)
        self.check(known["Painted.glb"], light_apart_from_it=0)

    def test_the_time_a_model_took_is_kept_beside_it(self):
        shutil.copy(self.work / "Stone.blend", self.work / "Fox.blend")
        (self.work / "game").mkdir()
        shutil.copy(self.work / "Stone.glb", self.work / "game" / "Fox.glb")
        at = lambda hour, minute: f"2031-05-04T{hour:02}:{minute:02}:00Z"
        rows = [
            dict(at=at(8, 30), stage="planning", by="Ada"),  # half an hour, and nobody says more than the phase
            dict(at=at(9, 0), stage="reference", by="Ada"),  # 10 minutes until the next one
            dict(at=at(9, 10), stage="sculpting"),  # half an hour, the minute that look.py took, and 19 minutes more
            dict(at=at(9, 40), stage="testing", what="look.py", seconds=60, file="Fox.blend", sum="aaaa"),
            dict(at=at(10, 0), stage="uv", by="Model X", effort="high", cost=0.5, tokens=1000),  # 5 minutes and the 2 that game.py took
            dict(at=at(10, 5), stage="export", what="game.py", seconds=120, failed=True),
            dict(at=at(15, 0), stage="baking"),  # 4 h 53 min later, of which nobody can tell. 20 minutes and 10
            dict(at=at(15, 20), stage="export", what="game.py", seconds=600, file="game/Fox.glb", sum="bbbb", cost=1.25),
        ]
        (self.work / "Fox.making.jsonl").write_text("\n".join([*map(json.dumps, rows), "not a line", "{}"]) + "\n", encoding="utf-8")
        for known in self.known_of("Fox.blend", "--pick", "making")["Fox.blend"], self.known_of("game/Fox.glb", "--pick", "making")["Fox.glb"]:
            self.check(known, time_in_each_stage=1800 + 600 + 3000 + 420 + 1800, from_start_to_end=7 * 3600, time_commands_took=780, tries=2, tries_that_failed=1, cost=1.75, tokens=1000, made_by=["Ada", "Model X at high"])
            self.assertEqual(list(known["time_in_each_stage"]["each"].items()), [("planning", 1800), ("reference", 600), ("sculpting", 3000), ("uv", 420), ("baking", 1800)])
            self.assertEqual(known["time_in_each_stage"]["said"], "2 h 7 min, and 4 h 53 min nobody can tell")
            self.assertIn("Nobody wrote anything down for 4 h 53 min after uv began", known["time_in_each_stage"]["note"])
            self.assertEqual(known["made_by"]["each"], {"Ada": dict(planning=1800, reference=600, sculpting=3000, testing=0), "Model X at high": dict(uv=420, export=0, baking=1800)})
        # What somebody did by hand isn't the computer's time and not the model's before them, and how hard that model thought says nothing of them.
        rows = [dict(at=at(9, 0), stage="modelling", by="Model X", effort="max"), dict(at=at(9, 10), stage="uv", by="Ada", what="cut it open by hand", seconds=5400), dict(at=at(10, 40), stage="export", what="game.py", seconds=60)]
        (self.work / "Stone.making.jsonl").write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
        known = self.known_of("Stone.glb", "--pick", "making")["Stone.glb"]
        (self.work / "Stone.making.jsonl").unlink()
        self.check(known, time_in_each_stage=600 + 5400 + 60, time_commands_took=60, made_by=["Ada", "Model X at max"])
        self.assertEqual(known["time_in_each_stage"]["each"], dict(modelling=600, uv=5460))
        # And written by hand, before there is any model, with a word of the trade for the stage.
        self.assertIn("noted in New.making.jsonl", self.ask("New.blend", "--log", "retopo", "by=Ada", "minutes=30", "what=rings around the knee"))
        line = json.loads((self.work / "New.making.jsonl").read_text(encoding="utf-8"))
        self.assertEqual((line["stage"], line["by"], line["seconds"], line["what"]), ("retopology", "Ada", 1800, "rings around the knee"))
        self.ask("New.blend", "Newer.blend", "--log", "Ambient-occlusion")
        self.assertEqual(json.loads((self.work / "Newer.making.jsonl").read_text(encoding="utf-8"))["stage"], "ambient_occlusion")
        for wrong in ["nonsense"], ["uv", "colour=red"], ["uv", "Ada"]:
            self.assertIn("error: ", self.ask("New.blend", "--log", *wrong, ok=False))
        self.assertEqual(len((self.work / "New.making.jsonl").read_text(encoding="utf-8").splitlines()), 2)

    def test_every_command_writes_down_what_it_did(self):
        """The whole way from a picture to a film, as somebody would go it, and one step of it that breaks."""
        home = self.work / "kennel"
        home.mkdir()

        def run(*words, ok=True, at=home):
            done = subprocess.run([sys.executable, KIT / words[0], *words[1:]], text=True, capture_output=True, cwd=at, timeout=600)
            unfinished = words[0] == "look.py" and "NOT FINISHED" in done.stdout  # for which it ends with an error, and that's no fault of the look
            self.assertEqual((done.returncode == 0, done.stderr if ok else ""), (ok and not unfinished, ""), (words, done.stdout, done.stderr))

        # A box of one metre, seen by somebody who stands four metres before its middle, two to the left and one and a half up, and looks straight ahead. 500 dots across are as wide there as it is far.
        corners = {f"p{i}": (x, y, z) for i, (x, y, z) in enumerate((x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (0, 1))}
        seen = {name: (320 + 500 * (x + 2) / (y + 4), 240 - 500 * (z - 1.5) / (y + 4)) for name, (x, y, z) in corners.items()}
        (home / "design.png").write_bytes(png(640, 480, (90, 90, 90)))
        (home / "points.txt").write_text("view front = design.png\n" + "".join(f"point {name} ={x} ={y} ={z}\n" for name, (x, y, z) in corners.items())
                                         + "".join(f"front {name} {x:.1f} {y:.1f}\n" for name, (x, y) in seen.items()), encoding="utf-8")
        script = """import bpy, pathlib
for name, size, at in ("Body", 1, (0, 0, 0.5)), ("Head", 0.5, (0, -0.6, 1)):
    bpy.ops.mesh.primitive_cube_add(size=size, location=at)
    bpy.context.object.name = name
"""
        whole = script + "bpy.ops.wm.save_as_mainfile(filepath=str(pathlib.Path(__file__).with_name('Dog.blend')))\n"
        (home / "build.py").write_text(whole, encoding="utf-8")
        (home / "nod.json").write_text(json.dumps(dict(joints=dict(Head=dict(at=[0, -0.4, 0.9], parts=["Head"])), clips=dict(Nod=dict(turn=dict(Head=[[0, 0, 0, 0], [0.5, 20, 0, 0], [1, 0, 0, 0]]))))), encoding="utf-8")
        way = [
            ("sight.py", "points.txt", "-o", "measured.json"),
            ("run.py", "build.py"),
            ("look.py", "Dog.blend", "--facts"),
            ("move.py", "Dog.blend"),
            ("move.py", "Dog.blend", "nod.json"),
            ("look.py", "Dog-motion.blend", "--facts"),
            ("game.py", "Dog-motion.blend", "--name", "Dog", "--tex", "128", "--by", "Ada", "--licence", "CC BY 4.0"),
            ("look.py", "game/Dog.glb", "game/Dog_lod1.glb", "--facts"),
            ("film.py", "game/Dog.glb", "-o", "dog.png", "--time", "0", "--size", "64x64"),
        ]
        for words in way:
            run(*words)
        (home / "build.py").write_text(script + "bpy.ops.mesh.primitive_teapot_add()\n", encoding="utf-8")
        run("run.py", "build.py", ok=False)
        wrote = {place.name: [json.loads(line) for line in place.read_text(encoding="utf-8").splitlines()] for place in home.rglob("*.making.jsonl")}
        told = {name: [(line["stage"], line["what"], line.get("file"), "failed" in line) for line in lines] for name, lines in wrote.items()}
        self.assertEqual(told, {
            "measured.making.jsonl": [("measuring", "sight.py", "measured.json", False)],
            "Dog.making.jsonl": [
                ("modelling", "run.py build.py", "Dog.blend", False),
                ("testing", "look.py", None, False),
                ("animation", "move.py", None, False),
                ("animation", "move.py", "Dog-motion.blend", False),
                ("testing", "look.py", None, False),
                ("export", "game.py", "game/Dog.glb", False),
                ("testing", "look.py", None, False),
                ("testing", "look.py", None, False),  # half of the time for each of the two it looked at
                ("rendering", "film.py", "dog.png", False),
                ("modelling", "run.py build.py", None, True),
            ],
        })
        for line in sum(wrote.values(), []):
            self.assertGreater(line["seconds"], 0.2, line)
            self.assertEqual("sum" in line, "file" in line, line)
        # What the page gets to see of it: the measuring counts as well, although nothing had a name then.
        known = json.loads(self.ask(home / "game" / "Dog.glb", "--pick", "making", "licence", "--json"))["models"][0]["known"]
        spent = sum(line["seconds"] for line in sum(wrote.values(), []))
        self.check(known, time_commands_took=(spent, 0.05), tries_that_failed=1, tries=5, made_by=NONE, licence="Ada, CC BY 4.0")  # who made it isn't who did each step
        self.assertEqual(set(known["time_in_each_stage"]["each"]), {"measuring", "modelling", "testing", "animation", "export", "rendering"})
        # Whatever doesn't begin a model leaves nothing beside it.
        for words in ("look.py", "Stone.glb", "--facts"), ("film.py", "Stone.glb", "-o", "stone.png", "--time", "0", "--size", "64x64"), ("move.py", "Stone.glb"):
            run(*words, at=self.work)
        self.assertFalse((self.work / "Stone.making.jsonl").exists())
        # Where no record can be written, such as where something else has its name, everything goes on as it did.
        (home / "Dog.making.jsonl").unlink()
        (home / "Dog.making.jsonl").mkdir()
        for words in way[4], way[2]:
            run(*words)
        (home / "Dog.making.jsonl").rmdir()
        (home / "build.py").write_text(whole, encoding="utf-8")
        run("run.py", "build.py")
        self.assertFalse((home / "Dog.making.jsonl").exists())  # it was there before, and nobody can tell since when

    def test_a_record_never_stands_in_the_way(self):
        code = """if True:
            import pathlib, sys
            import record
            model = pathlib.Path(sys.argv[1])
            with record.timed(model, "export", "a command") as noted:
                noted["file"] = model
            try:
                with record.timed(model, "baking", "another"):
                    raise KeyError("it broke")
            except KeyError:
                pass
            record.fingerprint = None  # where nothing can be written, nobody reads a large file for nothing
            shut = model.parent / "Shut.glb"
            shut.with_name("Shut.making.jsonl").mkdir()
            print(record.note(shut, "uv", file=model.with_name("Stone.glb")), record.note(model.parent / "nowhere" / "Lost.blend", "uv"), record.note("L" * 300 + ".blend", "uv"))
            print(record.note(model, "uv"))  # and one beside it that nobody can read stops no other
        """
        shutil.copy(self.work / "Stone.glb", self.work / "Timed.glb")
        done = subprocess.run([sys.executable, "-c", code, self.work / "Timed.glb"], text=True, capture_output=True, cwd=KIT, check=True)
        (self.work / "Shut.making.jsonl").rmdir()
        self.assertEqual(done.stdout.split(), ["False", "False", "False", "True"])
        place = self.work / "Timed.making.jsonl"
        first, second, third = map(json.loads, place.read_text(encoding="utf-8").splitlines())
        self.assertEqual((first["what"], first["file"], len(first["sum"]), "failed" in first), ("a command", "Timed.glb", 12, False))
        self.assertEqual((second["what"], second["stage"], second["failed"]), ("another", "baking", True))
        place.write_text('{"stage": "uv"}', encoding="utf-8")  # by hand, without an end
        self.ask("Timed.glb", "--log", "uv")
        self.assertEqual(len(place.read_text(encoding="utf-8").splitlines()), 2)

    def test_two_models_of_one_name_have_a_record_each(self):
        for folder in "den", "den/robot":
            (self.work / folder).mkdir()
            shutil.copy(self.work / "Stone.glb", self.work / folder / "scene.glb")
        self.ask("den/scene.glb", "--log", "modelling", "minutes=5", "what=its walls")
        self.check(self.known_of("den/robot/scene.glb", "--pick", "time_in_each_stage")["scene.glb"], time_in_each_stage=NONE)
        self.check(self.known_of("den/scene.glb", "--pick", "time_in_each_stage")["scene.glb"], time_in_each_stage=300)

    def test_what_it_sounds_like(self):
        def heard(name, loud, silent, width=2, pace=8000):
            """A tone of one second after so much silence."""
            count = int(silent * pace)
            tone = [0] * count + [round(loud * (2 ** (8 * width - 1) - 1) * math.sin(math.tau * 1000 * i / pace)) for i in range(pace)]
            with wave.open(str(self.work / name), "wb") as out:
                out.setnchannels(1), out.setsampwidth(width), out.setframerate(pace)
                out.writeframes(b"".join(value.to_bytes(width, "little", signed=True) for value in tone))

        for name in "Bell", "Mute":
            shutil.copy(self.work / "Slider.glb", self.work / f"{name}.glb")
        heard("bell_go.wav", 0.5, 0.1)
        heard("Bell far.wav", 0.25, 0, width=3)
        heard("cargo.wav", 1, 0)  # which isn't what Go sounds like
        (self.work / "Mute.ogg").write_bytes(b"OggS")
        known = self.known_of("Bell.glb", "Mute.glb", "--pick", "sound")
        self.check(known["Bell.glb"], sounds=2, movements_without_a_sound=0, loudest_moment=(20 * math.log10(0.5), 0.02), silence_before_it=(0.1, 0.001))
        self.assertAlmostEqual(known["Bell.glb"]["loudest_moment"]["each"]["Bell far.wav"], 20 * math.log10(0.25), delta=0.02)
        self.check(known["Mute.glb"], sounds=1, movements_without_a_sound=1, loudest_moment=NONE)

    def test_how_long_the_game_waits_for_a_picture(self):
        waits = [10] * 94 + [20] * 5 + [50]  # of a hundred, six come too late for 60 a second and one takes longer than all others
        (self.work / "waits.txt").write_text("\n".join(map(str, waits)), encoding="utf-8")
        (self.work / "waits.json").write_text(json.dumps(waits), encoding="utf-8")
        (self.work / "few.csv").write_text("10 ms\n12.5 ms\n", encoding="utf-8")
        for name in "waits.txt", "waits.json":
            self.check(self.known_of("Stone.glb", "--timed", name, "--pick", "performance")["Stone.glb"], typical_frame=10, slow_frame=20, late_frames=0.06)
        self.check(self.known_of("Stone.glb", "--timed", "few.csv", "--pick", "performance")["Stone.glb"], typical_frame=11.25, slow_frame=UNSURE, late_frames=0)
        # Which column holds the time nobody can tell, and seconds aren't milliseconds.
        (self.work / "two.csv").write_text("frame,ms\n1,16.6\n2,16.7\n", encoding="utf-8")
        (self.work / "seconds.txt").write_text("0.0166\n0.0167\n", encoding="utf-8")
        for name in "two.csv", "seconds.txt":
            self.check(self.known_of("Stone.glb", "--timed", name, "--pick", "typical_frame")["Stone.glb"], typical_frame=UNSURE)

    def test_what_is_in_a_picture_of_it(self):
        dice = random.Random(5)
        side = 160

        def lay(name, dot):
            """A picture from what each dot shows, a grey or three colours."""
            rows = [[dot(x, y) for x in range(side)] for y in range(side)]
            boxes = [(x, y, 1, 1, tuple(max(0, min(255, round(v))) for v in (value if isinstance(value, tuple) else (value,) * 3))) for y, row in enumerate(rows) for x, value in enumerate(row)]
            (self.work / f"{name}.png").write_bytes(png(side, side, (0, 0, 0), *boxes))

        slope = lambda x, y: (x - 80) + 0.31 * (y - 80)  # how far a dot is from a line that slants
        lay("even", lambda x, y: 128)
        lay("grainy", lambda x, y: 128 + dice.gauss(0, 4))
        specks = {(dice.randrange(5, 155) // 6 * 6, dice.randrange(5, 155) // 6 * 6) for _ in range(9)}
        lay("grainy figure", lambda x, y: 150 + dice.gauss(0, 12) if math.hypot(x - 80, y - 80) < 60 else 200)
        lay("specks", lambda x, y: 255 if (x, y) in specks else 60)
        lay("stairs", lambda x, y: 230 if slope(x, y) > 0 else 20)
        lay("smooth", lambda x, y: 20 + 210 * max(0, min(1, slope(x, y) / 2 + 0.5)))
        lay("tinted", lambda x, y: (200, 180, 140))
        lay("rimmed", lambda x, y: 100 if max(abs(x - 80), abs(y - 80)) > 50 else 200)
        (self.work / "off.png").write_bytes(png(300, 260, (0, 200, 0), (50, 30, 100, 200, (200, 30, 30)), (150, 130, 60, 100, (200, 30, 30))))
        known = self.known_of(*(f"{name}.png" for name in ("even", "grainy", "grainy figure", "specks", "stairs", "smooth", "tinted", "rimmed", "off")), "--pick", "light")
        light = lambda grey: 116 * (((grey / 255 + 0.055) / 1.055) ** 2.4) ** (1 / 3) - 16
        red, green, blue = (((v / 255 + 0.055) / 1.055) ** 2.4 for v in (200, 180, 140))  # as the CIE has it, from amounts of light by way of X, Y and Z
        x, y, z = ((r * red + g * green + b * blue) ** (1 / 3) for r, g, b in ((0.4124 / 0.9505, 0.3576 / 0.9505, 0.1805 / 0.9505), (0.2126, 0.7152, 0.0722), (0.0193 / 1.089, 0.1192 / 1.089, 0.9505 / 1.089)))
        self.check(known["even.png"], grain=0, bright_specks=0, jagged_edges=NONE, contrast=0, tint=(0, 0.1), darker_at_the_rims=0, cameras=NONE)
        self.check(known["grainy.png"], grain=(4, 0.5))
        self.check(known["grainy figure.png"], grain=(12, 1))  # in front of a ground without any
        self.check(known["specks.png"], bright_specks=len(specks))
        self.check(known["stairs.png"], jagged_edges=1, contrast=(light(230) - light(20), 0.2))
        self.assertLess(known["smooth.png"]["jagged_edges"]["value"], 1 / 3)
        self.check(known["tinted.png"], tint=(math.hypot(500 * (x - y), 200 * (y - z)), 0.1))
        self.assertEqual(known["tinted.png"]["tint"]["note"], "toward yellow")
        self.check(known["rimmed.png"], darker_at_the_rims=(light(200) - light(100), 0.2))
        self.check(known["off.png"], fills_the_picture=200 / 260, where_it_stands_in_the_picture=[130 / 300, 0.5], room_over_it=30 / 260)

    def test_what_somebody_else_needs_to_go_on_with_it(self):
        (self.work / "given").mkdir()
        hand = Handmade()
        hand.told["asset"]["copyright"] = "Ada, CC0"
        hand.told["nodes"][1]["name"], hand.told["nodes"][2]["name"] = "Wing/left", "Flag"
        hand.write(self.work / "given" / "flag.glb")
        (self.work / "given" / "LICENSE.txt").write_text("CC0", encoding="utf-8")
        (self.work / "given" / "Tree.blend").write_bytes(b"BLENDER")  # which is no use for changing a flag
        (self.work / "given" / "torn.glb").write_bytes((self.work / "Stone.glb").read_bytes()[:700])
        known = self.known_of("given/flag.glb", "given/torn.glb", "--pick", "handover", "testing", ok=False)
        self.check(known["flag.glb"], licence="Ada, CC0", names_tools_trip_over=1, same_name_twice=1, can_be_changed=False, opens=True, faults=0)
        self.assertIn("LICENSE.txt", known["flag.glb"]["licence"]["note"])
        self.assertEqual((known["torn.glb"]["opens"]["value"], known["torn.glb"]["opens"]["wrong"]), (False, True))

    def test_a_script_in_blender_can_ask_about_what_it_has_open(self):
        script = self.work / "inside.py"
        script.write_text("""if True:
            import json, os, sys
            from pathlib import Path
            sys.path.insert(0, os.environ["KIT"])
            import facts, scene
            from facts.model import Model
            path = Path(sys.argv[-1])
            known = facts.known(Model(path, subject=scene.Subject(path)), ["triangles", "clips", "farthest_from_rest", "structure_faults"])
            told = {name: one.value for name, one in known.items()}
            from facts import everywhere
            open = lambda name: Model(path.parent / name)
            told["stretch"], told["fineness"] = (find(open("Squeezed.glb")).tolist() for find in (everywhere.stretch, everywhere.fineness))
            told["patches"] = len(set(everywhere.patch(open("Close.glb")).tolist()))
            told["open"] = everywhere.open_edges(open("Trough.glb"))[..., 2].min().item()
            told["seams"], told["hard"] = everywhere.seams(open("Loud seam.glb")).tolist(), len(everywhere.hard_edges(open("Stone.glb")))
            names, which, hard = everywhere.bone(open("Rigged.blend"))
            told["bones"] = sorted({names[int(i)] for i in which if i == i})
            path.with_suffix(".json").write_text(json.dumps(told))
        """, encoding="utf-8")
        subprocess.run([sys.executable, KIT / "run.py", script, self.work / "Slider.glb"], check=True, capture_output=True, env={**os.environ, "KIT": str(KIT)}, timeout=600)
        known = json.loads((self.work / "Slider.json").read_text(encoding="utf-8"))
        self.assertAlmostEqual(known.pop("farthest_from_rest"), 2, places=5)
        for one in known.pop("stretch"):
            self.assertAlmostEqual(one, 4, places=4)
        for one in known.pop("fineness"):
            self.assertAlmostEqual(one, 64, places=3)
        self.assertEqual(sorted(tuple(round(v, 6) for v in end) for end in known.pop("seams")[0]), [(1, 0, 0), (1, 0, 1)])
        self.assertEqual(known, dict(triangles=12, clips=1, structure_faults=0, patches=2, open=2, hard=12, bones=["Arm", "Root"]))

    @unittest.skipIf(os.name == "nt", "Windows ends a program without letting it clean up")
    def test_stopped_halfway_it_leaves_nothing_behind(self):
        """Not even where a script starts Blender, as the one does that comes as Ubuntu's snap."""
        begins = self.work / "blender-by-a-script"
        begins.write_text(f'#!/bin/sh\n"{os.environ.get("BLENDER") or shutil.which("blender")}" "$@"\nexit $?\n', encoding="utf-8")
        begins.chmod(0o755)
        for how in signal.SIGTERM, signal.SIGINT, signal.SIGHUP:
            with self.subTest(how.name):
                room = self.work / how.name
                room.mkdir()
                files = ["Ball.glb", "Smooth.glb", "Rigged.blend"] * 40  # a few minutes of work
                job = subprocess.Popen([sys.executable, KIT / "facts", *files, "--pick", "all"], cwd=self.work, env={**os.environ, "TMPDIR": str(room), "BLENDER": str(begins)}, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))  # what a shell starts in the background doesn't hear it otherwise
                until = time.monotonic() + 120
                while not list(room.glob("*/found.jsonl")) and time.monotonic() < until and job.poll() is None:  # Blender begins that once it's at work
                    time.sleep(0.02)
                self.assertIsNone(job.poll(), "it was over before it could be stopped")
                job.send_signal(how)
                job.communicate(timeout=30)
                self.assertNotEqual(job.returncode, 0)
                self.assertEqual(list(room.iterdir()), [])
                self.assertEqual(subprocess.run(["pgrep", "-f", str(room)], capture_output=True).stdout, b"", "Blender is still running")

    def test_it_begins_nothing_more_when_its_time_is_up(self):
        known = self.known_of("Stone.glb", "--pick", "triangles", "size", "--within", "0")["Stone.glb"]
        self.assertEqual({one["state"] for one in known.values()}, {"unknown"})
        self.assertIn("Ask for it by itself", known["size"]["note"])

    def test_numbers_are_said_the_way_people_read_them(self):
        said = [("megabytes", 1336.4, "1.34 GB"), ("megabytes", 999.4, "999 MB"), ("megabytes", 0.0437, "0.0437 MB"), ("square metres", 123456.7, "123,457 m²"), ("times", 1500, "1,500x"), ("seconds", 5820, "1 h 37 min"),
                ("seconds", 0.25, "0.25 s"), ("seconds", 90000, "1 day 1 h"), ("metres", 0.0004, "0.4 mm"), ("metres", 1234, "1,234 m"), ("metres", 5e7, "50,000 km"), ("share", 0.9996, "99.96%"), ("share", 0.004, "0.4%"), ("share", 1 - 1e-12, "100%"), ("share", 1 - 1e-7, "nearly all"), ("degrees", 2500, "2,500°")]
        code = "import json, sys; from facts.say import UNITS; print(json.dumps([UNITS[unit](value, False) for unit, value, _ in json.loads(sys.argv[1])]))"
        done = subprocess.run([sys.executable, "-c", code, json.dumps(said)], text=True, capture_output=True, cwd=KIT, check=True)
        self.assertEqual(json.loads(done.stdout), [words for *_, words in said])

    def test_facts_are_picked_by_name_stage_phase_and_by_what_the_trade_calls_them(self):
        def picked(*words, code=0):
            done = subprocess.run([sys.executable, "-c", "import facts, sys; print(*facts.choose(sys.argv[1:]))", *words], text=True, capture_output=True, cwd=KIT)
            self.assertEqual(done.returncode, code, done.stderr)
            return done.stdout.split() if not code else done.stderr

        self.assertEqual(picked("triangles", "size"), ["size", "triangles"])  # in the order of the stages, whatever order they're asked in
        self.assertEqual(picked("rig"), picked("rigging"))
        self.assertIn("bones", picked("rig"))
        self.assertEqual(set(picked("surface")), {name for stage in ("uv", "baking", "texturing", "material", "hair") for name in picked(stage)})
        self.assertNotIn("clips", picked("movement", "-animation"))
        self.assertEqual(picked("clips*"), ["clips", "clips_that_loop"])
        self.assertGreater(len(picked()), 20)
        self.assertIn("Did you mean sculpting", picked("sculpring", code=1))
        listed = subprocess.run([sys.executable, KIT / "facts"], text=True, capture_output=True, check=True).stdout
        for name in picked("all"):
            self.assertRegex(listed, rf"[ *~?]{name}\b")

    def test_whatever_kind_of_file_it_is_nothing_breaks(self):
        kinds = [f"Stone.{kind}" for kind in ("blend", "obj", "ply", "stl", "fbx", "usdc")] + ["Stone apart.gltf"]
        known = self.known_of(*kinds, "--pick", "all")
        for kind in kinds:
            self.check(known[kind], triangles=12, size=([1, 0.5, 2], 1e-3), parts=1, depth=(0.5, 0.005), not_closed=0, surface_area=(7, 1e-3), structure_faults=0 if "gltf" in kind else NONE, missing_files=0, opens=True)
        self.assertEqual([one for one, took in self.slow.items() if took > 60], [])  # none of these models has more than a few thousand triangles
        for model, facts in {**self.known, **known}.items():
            for name, one in facts.items():
                self.assertNotIn("couldn't be worked out", one.get("note", ""), (model, name))

    def test_older_pythons_can_read_it(self):
        """Blender 4.5 brings Python 3.11, and the list has to work from 3.9 on. Since 3.12 an f-string may hold what those can't read, and a newer one here says nothing."""
        for file in (*(KIT / "facts").glob("*.py"), KIT / "measure.py"):
            text, around = file.read_text(encoding="utf-8"), []
            ast.parse(text, feature_version=(3, 9))
            for token in tokenize.generate_tokens(io.StringIO(text).readline):
                kind, where = tokenize.tok_name[token.type], f"{file.name}, line {token.start[0]}"
                mark = token.string.lstrip("rRbBfFuU")
                if around and kind in ("STRING", "FSTRING_START"):
                    self.assertFalse(any(mark.startswith(outer) for outer in around), f"{where}: the same quotes inside")
                if around and (kind == "STRING" or kind == "FSTRING_MIDDLE" and len(around) > 1):
                    self.assertNotIn("\\", token.string, f"{where}: a backslash inside")
                if kind == "FSTRING_START":
                    around.append(mark)
                elif kind == "FSTRING_END":
                    around.pop()

    def test_the_other_side_of_a_bone_is_known_by_every_name(self):
        pairs = {"mixamorig:LeftUpLeg": "mixamorig:RightUpLeg", "Bip01 L Thigh": "Bip01 R Thigh", "J_Bip_R_UpperArm": "J_Bip_L_UpperArm", "hand.L": "hand.R", "hand_r_01": "hand_l_01", "thighL": "thighR", "foot.left": "foot.right",
                 "ARM_LEFT": "ARM_RIGHT", "leftEye": "rightEye", "Bright": "Bright", "Spine": "Spine", "Cleft": "Cleft", "Collar": "Collar", "Root": "Root"}
        code = "import json, sys; from facts.movement import _other_side; print(json.dumps([_other_side(name) for name in json.loads(sys.argv[1])]))"
        done = subprocess.run([sys.executable, "-c", code, json.dumps(list(pairs))], text=True, capture_output=True, cwd=KIT, check=True)
        self.assertEqual(dict(zip(pairs, json.loads(done.stdout))), pairs)

    def test_a_lamp_given_as_a_temperature_says_that_one(self):
        self.assertIn("2,700 K", self.known_of("Warm bulb.blend", "--pick", "colour_of_its_lamps")["Warm bulb.blend"]["colour_of_its_lamps"]["said"])

    def test_trifles_do_not_come_before_what_matters(self):
        """64 times the triangles tell two models apart far more than a tenth of a millimetre does."""
        code = "from facts.compare import _apart as a; print(a(12, 768, 'count') > 5 > 1 > a(0, 1e-4, 'metres'), a(1, 2, 'metres') > 0.99, a(-1e-4, 1e-4, 'metres') < 1, a(0, 3, 'count') == 2)"
        self.assertEqual(subprocess.run([sys.executable, "-c", code], text=True, capture_output=True, cwd=KIT, check=True).stdout.split(), ["True"] * 4)
        self.assertNotIn("clips_that_loop", self.ask("Stone.glb", "--pick", "all", "-slow"))

    def test_it_tells_flat_from_wide(self):
        notes = {name: self.known[f"{name}.glb"]["depth"].get("note", "") for name in ("Open case", "Bench", "Slim top", "Stone")}
        self.assertRegex(notes.pop("Slim top"), r"^its top third is thinner, 0\.1\d?x$")
        self.assertEqual(notes, {"Open case": "flat", "Bench": "wide, not flat", "Stone": ""})

    def test_every_fact_has_been_checked(self):
        """One that nobody ever held against a known answer can't be trusted."""
        asked = {name for stage in KNOWN for facts in stage.values() for name in facts}
        asked |= set(re.findall(r"\b([a-z]\w+)=", Path(__file__).read_text(encoding="utf-8")))
        listed = subprocess.run([sys.executable, "-c", "import facts; print(*[name for name, fact in facts.FACTS.items() if fact.find])"], text=True, capture_output=True, cwd=KIT, check=True).stdout.split()
        self.assertGreater(len(listed), 100)
        self.assertEqual([name for name in listed if name not in asked], [])

    def test_every_fact_is_what_it_is_on_paper(self):
        for model, facts in (one for stage in KNOWN for one in stage.items()):
            for name, want in facts.items():
                with self.subTest(model=model, fact=name):
                    self.same(self.known[model][name], want)

    def same(self, known, want):
        want, off = want if isinstance(want, tuple) else (want, None)
        value = known["value"]
        self.assertEqual(known["state"], {NONE: "none", UNSURE: "unknown"}.get(want if want in (NONE, UNSURE) else None, "known"), known)
        if want in (NONE, UNSURE):
            self.assertIsNone(value)
            self.assertTrue(known["note"], "it has to say why")
            return
        if want is SOME:
            self.assertGreater(value, 0, known)
            return
        if isinstance(want, Colours):
            dots = lambda name: [int(name[i : i + 2], 16) for i in (1, 3, 5)]
            for colour, part in want.items():
                near = [other for name, other in known["each"].items() if max(abs(a - b) for a, b in zip(dots(name), dots(colour))) <= 3]
                self.assertAlmostEqual(sum(near), part, delta=0.01, msg=known)
            return
        if isinstance(want, list) and all(isinstance(one, (int, float)) for one in want):
            for one, other in zip(value, want):
                self.assertAlmostEqual(one, other, delta=off or 1e-5 * max(1, abs(other)))
        elif isinstance(want, (int, float)):
            self.assertAlmostEqual(value, want, delta=off if off is not None else 1e-5 * max(1, abs(want)), msg=known)
        else:
            self.assertEqual(value, want, known)


if __name__ == "__main__":
    unittest.main()
