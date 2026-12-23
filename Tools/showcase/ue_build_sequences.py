"""Cameras, Level Sequences and Movie Render Queue presets for the Showcase map (media only).

Runs inside the editor (UE 5.8.4 Python) through the queue, after ue_build_scene.py:
    Tools/showcase/ue_python.bat Tools/showcase/ue_build_sequences.py
Reads Tools/showcase/shots.json. Every camera is a CineCameraActor with a location and a look-at point (keys over time for
a move). Every still and shot has a cue, keyed on the map's AGLShowcaseDirector:
  "stock"   [from, to]: X of the stock validation run's front at the start and at the end (left out: it has not run);
  "lint"    [from, to]: the same for the GameplayLint run;
  "victim"  [from, to]: radius round the ledger inside which the incremental run's new findings show;
  "sweep"   strength of the light sheet at the front (0: none);
  "span"    [from, to]: seconds of the shot between which the fronts move (left out: the whole shot).
A front past the hall (X 1800) means the run is complete.
  "stills": groups of cameras -> one SEQ_Stills_<group> each (2 frames per camera; every camera cut gets its own warm-up).
  "shots":  camera moves -> one SEQ_<name> each, 30 frames per second.
Writes the presets CFG_Preview, CFG_Sparse, CFG_Final (1440p, 8 temporal samples), CFG_Still (4K, 16 samples) and
CFG_StillPreview to /Game/Showcase/Cinematics. Output goes to <project>/Saved/MovieRenders/<sequence>/.
Adapted from UE5-SquadQuery's Showcase pipeline.
"""
import json
import math
import os

import unreal

MAP = "/Game/Showcase/Maps/Showcase"
CINE = "/Game/Showcase/Cinematics"
PROJECT = os.path.normpath(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
SHOTS = os.path.join(PROJECT, "..", "Tools", "showcase", "shots.json")
assets = unreal.EditorAssetLibrary
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()

FPS = 30
WARMUP = 64          # frames before the first one shown, in every preset: a preview shows the same moments as the final


def log(msg):
    unreal.log("SHOWCASE_SEQ " + msg)


def look_rotation(loc, look):
    dx, dy, dz = (look[i] - loc[i] for i in range(3))
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return pitch, yaw


def make_camera(name, focal, fstop, focus):
    cam = actors.spawn_actor_from_class(unreal.CineCameraActor, unreal.Vector(0, 0, 0))
    cam.set_actor_label(name)
    cam.set_folder_path("Cameras")
    comp = cam.get_cine_camera_component()
    comp.set_editor_property("current_focal_length", float(focal))
    comp.set_editor_property("current_aperture", float(fstop))
    fs = comp.get_editor_property("focus_settings")
    fs.set_editor_property("focus_method", unreal.CameraFocusMethod.MANUAL)
    fs.set_editor_property("manual_focus_distance", float(focus))
    comp.set_editor_property("focus_settings", fs)
    return cam


def find_director():
    found = [a for a in actors.get_all_level_actors() if isinstance(a, unreal.GLShowcaseDirector)]
    if len(found) != 1:
        raise RuntimeError(f"expected one GLShowcaseDirector in {MAP}, found {len(found)}")
    return found[0]


def new_sequence(name, frames, fps):
    path = f"{CINE}/{name}"
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    seq = tools.create_asset(name, CINE, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    seq.set_display_rate(unreal.FrameRate(fps, 1))
    seq.set_playback_start(0)
    seq.set_playback_end(frames)
    return seq


def add_camera_cut(seq, binding, start, end):
    tracks = seq.find_tracks_by_type(unreal.MovieSceneCameraCutTrack)
    track = tracks[0] if tracks else seq.add_track(unreal.MovieSceneCameraCutTrack)
    section = track.add_section()
    section.set_range(start, end)
    section.set_camera_binding_id(seq.get_binding_id(binding))


def key_transform(seq, binding, keys, fps, start=0):
    """keys: [(frame, loc, (pitch, yaw))]. Auto (smooth) tangents: two keys give an ease-in/ease-out move."""
    track = binding.add_track(unreal.MovieScene3DTransformTrack)
    section = track.add_section()
    # Through the frame after the last key: a still's 2 frames both lie inside its section (outside it the camera
    # would fall back to where it stands in the map, the origin).
    section.set_range(start, start + max(k[0] for k in keys) + 2)
    ch = section.get_all_channels()      # location X Y Z, rotation X(roll) Y(pitch) Z(yaw), scale X Y Z
    prev_yaw = None
    for frame, loc, (pitch, yaw) in keys:
        if prev_yaw is not None:          # unwrap, so a key pair never spins the long way round
            while yaw - prev_yaw > 180.0:
                yaw -= 360.0
            while yaw - prev_yaw < -180.0:
                yaw += 360.0
        prev_yaw = yaw
        t = unreal.FrameNumber(start + frame)
        for i in range(3):
            ch[i].add_key(t, float(loc[i]))
        ch[3].add_key(t, 0.0)
        ch[4].add_key(t, float(pitch))
        ch[5].add_key(t, float(yaw))
        for i in range(6, 9):
            ch[i].add_key(t, 1.0)


OFF = -100000.0      # a front that has passed nothing (GLShowcase::Off)


def key_cues(seq, director, cues, frames):
    """cues: [(first frame, frames, cue)]: the director's Interp properties, moving in a straight line inside a cue."""
    binding = seq.add_possessable(director)
    channels = {}
    for name in ("StockFront", "LintFront", "VictimRadius", "SweepStrength"):
        track = binding.add_track(unreal.MovieSceneFloatTrack)
        track.set_property_name_and_path(name, name)
        section = track.add_section()
        section.set_range(0, frames)
        channels[name] = section.get_all_channels()[0]
    linear = {"interpolation": unreal.MovieSceneKeyInterpolation.LINEAR}
    hold = {"interpolation": unreal.MovieSceneKeyInterpolation.CONSTANT}
    for start, count, cue in cues:
        a, b = cue.get("span", (0.0, count / FPS))
        for name, key, off in (("StockFront", "stock", OFF), ("LintFront", "lint", OFF), ("VictimRadius", "victim", 0.0)):
            values = cue.get(key)
            if values is None:
                channels[name].add_key(unreal.FrameNumber(start), off, **hold)
                continue
            if values[0] == values[1]:        # one held value: a second key would land on the next still's first frame
                channels[name].add_key(unreal.FrameNumber(start), float(values[0]), **hold)
                continue
            channels[name].add_key(unreal.FrameNumber(start + int(round(a * FPS))), float(values[0]), **linear)
            channels[name].add_key(unreal.FrameNumber(start + int(round(b * FPS))), float(values[1]), **hold)
        channels["SweepStrength"].add_key(unreal.FrameNumber(start), float(cue.get("sweep", 0.0)), **hold)


def make_config(name, width, height, spatial, temporal, step=1):
    path = f"{CINE}/{name}"
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    cfg = tools.create_asset(name, CINE, unreal.MoviePipelinePrimaryConfig, unreal.MoviePipelinePrimaryConfigFactory())
    out = cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
    out.set_editor_property("output_directory", unreal.DirectoryPath(os.path.join(PROJECT, "Saved", "MovieRenders").replace("\\", "/")))
    out.set_editor_property("output_resolution", unreal.IntPoint(width, height))
    out.set_editor_property("file_name_format", "{sequence_name}/{shot_name}.{frame_number}")
    out.set_editor_property("output_frame_step", step)
    out.set_editor_property("zero_pad_frame_numbers", 4)
    out.set_editor_property("override_existing_output", True)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    aa = cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
    aa.set_editor_property("spatial_sample_count", spatial)
    aa.set_editor_property("temporal_sample_count", temporal)
    aa.set_editor_property("engine_warm_up_count", WARMUP)
    aa.set_editor_property("render_warm_up_frames", True)
    aa.set_editor_property("use_camera_cut_for_warm_up", False)
    go = cfg.find_or_add_setting_by_class(unreal.MoviePipelineGameOverrideSetting)
    go.set_editor_property("cinematic_quality_settings", True)
    # Keep texture streaming on (the setting's default loads every texture in full, which overflowed the 8 GB GPU at 4K in
    # an earlier showcase). The pool size is set in run_mrq.py.
    go.set_editor_property("texture_streaming", unreal.MoviePipelineTextureStreamingMethod.NONE)
    assets.save_loaded_asset(cfg)


def build_stills(name, stills, director):
    seq = new_sequence(name, 2 * len(stills), FPS)
    for i, s in enumerate(stills):
        cam = make_camera("CAM_" + s["name"], s["focal"], s["fstop"], s["focus"])
        binding = seq.add_possessable(cam)
        key_transform(seq, binding, [(0, s["loc"], look_rotation(s["loc"], s["look"]))], FPS, start=2 * i)
        add_camera_cut(seq, binding, 2 * i, 2 * i + 2)
    key_cues(seq, director, [(2 * i, 2, s["cue"]) for i, s in enumerate(stills)], 2 * len(stills))
    assets.save_loaded_asset(seq)
    log(f"{name}: {len(stills)} stills")


def build_shot(s, director):
    frames = int(round(s["seconds"] * FPS))
    seq = new_sequence("SEQ_" + s["name"], frames, FPS)
    cam = make_camera("CAM_" + s["name"], s["focal"], s["fstop"], s["focus"])
    binding = seq.add_possessable(cam)
    keys = [(int(round(k["t"] * FPS)), k["loc"], look_rotation(k["loc"], k["look"])) for k in s["keys"]]
    key_transform(seq, binding, keys, FPS)
    add_camera_cut(seq, binding, 0, frames)
    key_cues(seq, director, [(0, frames, s["cue"])], frames)
    assets.save_loaded_asset(seq)
    log(f"SEQ_{s['name']}: {frames} frames")


def main():
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game"], True)
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.load_level(MAP):
        raise RuntimeError("load_level failed")
    for a in actors.get_all_level_actors():
        if str(a.get_folder_path()) == "Cameras":
            actors.destroy_actor(a)
    director = find_director()

    data = json.load(open(SHOTS, encoding="utf-8"))
    for group in data["stills"]:
        build_stills("SEQ_Stills_" + group["name"], group["cams"], director)
    for s in data["shots"]:
        build_shot(s, director)

    make_config("CFG_Preview", 1920, 1080, 1, 2)
    make_config("CFG_Sparse", 1920, 1080, 1, 4, step=20)      # a quick look at a move: every 20th frame
    make_config("CFG_Final", 2560, 1440, 1, 8)
    make_config("CFG_Still", 3840, 2160, 16, 1)
    make_config("CFG_StillPreview", 1920, 1080, 4, 1)
    if not les.save_current_level():
        raise RuntimeError("save_current_level failed")
    log("done")


main()
