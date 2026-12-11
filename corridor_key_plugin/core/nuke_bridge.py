"""
Nuke DAG Bridge: inspecting nodes, managing temporary caches, and creating Read nodes.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Optional, Dict, Any, Tuple

try:
    import nuke  # type: ignore
    HAS_NUKE = True
except ImportError:
    HAS_NUKE = False


def is_nuke_available() -> bool:
    return HAS_NUKE


def get_nuke_main_window():
    """Retrieve Nuke's main window widget for parented Qt dialogs."""
    try:
        from PySide6 import QtWidgets
    except ImportError:
        try:
            from PySide2 import QtWidgets
        except ImportError:
            return None

    for widget in QtWidgets.QApplication.topLevelWidgets():
        if widget.inherits("QMainWindow") and "Foundry::UI::DockMainWindow" in widget.metaObject().className():
            return widget
    return QtWidgets.QApplication.activeWindow()


def evaluate_knob_path(knob) -> str:
    """Evaluate knob value, resolving any TCL expressions like [value Write4.file]."""
    if not knob:
        return ""
    try:
        val = knob.evaluate()
        if val:
            return str(val).replace("\\", "/")
    except Exception:
        pass
    try:
        val = knob.value()
        if "[" in str(val) and HAS_NUKE:
            val = nuke.tcl("subst", str(val))
        return str(val).replace("\\", "/")
    except Exception:
        return ""


def resolve_single_frame_on_disk(path_str: str, frame_num: int) -> Optional[str]:
    """Resolve an image sequence or video path on disk to a specific frame path."""
    if not path_str:
        return None
    clean = path_str.replace("\\", "/")
    if "%" in clean:
        try:
            formatted = clean % frame_num
            if Path(formatted).exists():
                return formatted
        except Exception:
            pass
    if "#" in clean:
        pad_len = clean.count("#")
        formatted = re.sub(r"#+", f"{frame_num:0{pad_len}d}", clean)
        if Path(formatted).exists():
            return formatted
    if Path(clean).exists() and Path(clean).is_file():
        return clean
    parent = Path(clean).parent
    if parent.exists():
        import glob
        pattern = f"*{frame_num}*"
        matches = glob.glob(str(parent / pattern))
        if matches:
            return matches[0]
    return None


def convert_frame_to_preview_jpeg(src_path: str, dst_path: Path) -> Optional[str]:
    """Fast conversion of a single EXR/image/video frame to 8-bit sRGB JPEG."""
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
    try:
        import cv2
        import numpy as np

        if str(src_path).lower().endswith((".mp4", ".mov", ".mkv", ".avi")):
            cap = cv2.VideoCapture(str(src_path))
            ret, frame = cap.read()
            cap.release()
            if ret and frame is not None:
                cv2.imwrite(str(dst_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                return str(dst_path)
            return None

        img = cv2.imread(str(src_path), cv2.IMREAD_UNCHANGED)
        if img is None:
            return None

        if img.dtype in (np.float32, np.float16):
            linear = np.maximum(img[:, :, :3], 0.0)
            srgb = np.power(linear, 1.0 / 2.2)
            uint8_img = np.clip(srgb * 255.0, 0, 255).astype(np.uint8)
        elif img.dtype == np.uint16:
            uint8_img = (img / 256.0).astype(np.uint8)
        else:
            uint8_img = img

        cv2.imwrite(str(dst_path), uint8_img, [cv2.IMWRITE_JPEG_QUALITY, 85])
        return str(dst_path)
    except Exception:
        return None


import hashlib


def get_source_preview_frame(nuke_node, source_path_str: str, frame_num: int, cache_dir: Path, force_refresh: bool = False) -> Optional[str]:
    """
    Renders or extracts a quick sRGB JPEG preview for the source image at frame_num.
    Uses shot-specific and source-hashed subdirectories to guarantee no cross-shot cache collisions.
    """
    # 1. Compute a unique shot key based on source_path and connected Nuke input node
    key_components = []
    if source_path_str:
        key_components.append(str(source_path_str).strip().replace("\\", "/"))
    if HAS_NUKE and nuke_node and nuke_node.input(0):
        inp = nuke_node.input(0)
        key_components.append(inp.fullName())
        if "file" in inp.knobs():
            try:
                key_components.append(str(inp["file"].evaluate()))
            except Exception:
                pass

    key_str = "|".join(key_components) or "default_source"
    src_hash = hashlib.md5(key_str.encode("utf-8", errors="replace")).hexdigest()[:10]

    # Safe folder name for this specific shot/source
    raw_name = Path(source_path_str.replace("%", "").replace("#", "")).stem if source_path_str else "nuke_stream"
    clean_name = re.sub(r"[^a-zA-Z0-9_\-]", "_", raw_name)[:30] or "shot"

    shot_cache_dir = cache_dir / f"{clean_name}_{src_hash}"
    shot_cache_dir.mkdir(parents=True, exist_ok=True)

    pad = 8 if (frame_num >= 100000 or "%08d" in source_path_str) else 4
    preview_file = shot_cache_dir / f"source_preview.{frame_num:0{pad}d}.jpg"

    if not force_refresh and preview_file.exists():
        # Validate that disk source hasn't been updated since preview was cached
        resolved = resolve_single_frame_on_disk(source_path_str, frame_num)
        if resolved and Path(resolved).exists():
            try:
                if Path(resolved).stat().st_mtime <= preview_file.stat().st_mtime:
                    return str(preview_file)
            except Exception:
                return str(preview_file)
        elif not HAS_NUKE:
            return str(preview_file)

    # 2. In Nuke: render the live current frame using a temporary Write node
    if HAS_NUKE and nuke_node and nuke_node.input(0):
        try:
            write = nuke.nodes.Write()
            write["file"].setValue(str(preview_file).replace("\\", "/"))
            write["file_type"].setValue("jpeg")
            if "_jpeg_quality" in write.knobs():
                write["_jpeg_quality"].setValue(0.85)
            write.setInput(0, nuke_node.input(0))
            nuke.execute(write, frame_num, frame_num)
            nuke.delete(write)
            if preview_file.exists():
                return str(preview_file)
        except Exception:
            pass

    # 3. Direct disk resolve fallback
    try:
        resolved = resolve_single_frame_on_disk(source_path_str, frame_num)
        if resolved and Path(resolved).exists():
            return convert_frame_to_preview_jpeg(resolved, preview_file)
    except Exception:
        pass

    return None


def find_upstream_read(node) -> Optional[Any]:
    """Recursively search upstream for an uninterrupted Read node."""
    if not node:
        return None
    if node.Class() == "Read":
        return node
    # Transparent passthrough nodes
    passthrough = {"Dot", "TimeOffset", "FrameHold", "NoOp", "Switch"}
    if node.Class() in passthrough:
        for i in range(node.inputs()):
            upstream = find_upstream_read(node.input(i))
            if upstream:
                return upstream
    return None


def inspect_node(node) -> Dict[str, Any]:
    """
    Inspect the CorridorKey node and its connected inputs.
    Returns metadata about Source (Input 0) and Hint (Input 1).
    """
    info: Dict[str, Any] = {
        "node_name": node.name() if node else "CorridorKey",
        "has_source": False,
        "source_is_read": False,
        "source_path": "",
        "source_first": 1,
        "source_last": 100,
        "fps": 24.0,
        "width": 1920,
        "height": 1080,
        "has_hint": False,
        "hint_is_read": False,
        "hint_path": "",
        "hint_node_name": "",
        "hint_is_comp_stream": False,
        "is_comp_stream": False,
    }

    if not HAS_NUKE:
        return info

    try:
        root = nuke.root()
        info["fps"] = float(root["fps"].value())
        info["source_first"] = int(root["first_frame"].value())
        info["source_last"] = int(root["last_frame"].value())
        info["width"] = int(root.format().width())
        info["height"] = int(root.format().height())
    except Exception:
        pass

    if not node:
        return info

    # Inspect Source (Input 0)
    source_node = node.input(0)
    if source_node:
        info["has_source"] = True
        read_node = find_upstream_read(source_node)
        if read_node:
            info["source_is_read"] = True
            info["source_path"] = evaluate_knob_path(read_node["file"])
            try:
                info["source_first"] = int(read_node["first"].value())
                info["source_last"] = int(read_node["last"].value())
                info["width"] = int(read_node.format().width())
                info["height"] = int(read_node.format().height())
            except Exception:
                pass
        else:
            # Downstream comp stream
            info["is_comp_stream"] = True
            info["source_path"] = f"[Comp Stream from {source_node.name()}]"
            try:
                info["source_first"] = int(source_node.firstFrame())
                info["source_last"] = int(source_node.lastFrame())
                info["width"] = int(source_node.format().width())
                info["height"] = int(source_node.format().height())
            except Exception:
                pass

    # Inspect Hint (Input 1)
    hint_node = node.input(1)
    if hint_node:
        info["has_hint"] = True
        info["hint_node_name"] = hint_node.name()
        read_node = find_upstream_read(hint_node)
        if read_node:
            info["hint_is_read"] = True
            info["hint_path"] = evaluate_knob_path(read_node["file"])
        else:
            info["hint_is_comp_stream"] = True
            info["hint_path"] = f"[Nuke Hint Stream from {hint_node.name()}]"

    return info


def export_comp_to_cache(source_node, start_frame: int, end_frame: int,
                         cache_dir: Path, is_hint: bool = False) -> Path:
    """
    Renders an upstream comp stream to temporary OpenEXR sequence for AI processing.
    """
    if not HAS_NUKE:
        raise RuntimeError("Nuke is not available.")

    cache_dir.mkdir(parents=True, exist_ok=True)
    src_node_name = re.sub(r"[^a-zA-Z0-9_\-]", "_", source_node.name()) if (source_node and hasattr(source_node, "name")) else "stream"
    prefix = f"{src_node_name}_hint_cache" if is_hint else f"{src_node_name}_source_cache"
    if is_hint:
        # The model reads every hint frame in the directory in sequence.
        cache_dir = cache_dir / f"{start_frame}_{end_frame}"
    target_folder = cache_dir / prefix
    target_folder.mkdir(parents=True, exist_ok=True)

    file_pattern = target_folder / f"{prefix}.%04d.exr"

    # Create temporary Write node
    write = nuke.nodes.Write()
    matte = None
    full_frame = None
    try:
        if is_hint:
            # OpenCV cannot decode an EXR containing only an A channel.
            # Write the matte as linear gray RGB for the model's hint reader.
            matte = nuke.nodes.Shuffle(inputs=[source_node])
            for channel in ("red", "green", "blue"):
                matte[channel].setValue("alpha")
            write["raw"].setValue(True)
        # OpenCV reads the EXR data window. Keep it aligned to the display
        # window instead of letting Nuke write the input's cropped bounds.
        fmt = source_node.format()
        full_frame = nuke.nodes.Crop(inputs=[matte if matte is not None else source_node])
        full_frame["box"].fromScript(f"{fmt.x()} {fmt.y()} {fmt.r()} {fmt.t()}")
        full_frame["crop"].setValue(True)
        full_frame["intersect"].setValue(False)
        write.setInput(0, full_frame)
        write["file"].setValue(str(file_pattern).replace("\\", "/"))
        write["file_type"].setValue("exr")
        write["datatype"].setValue("16 bit half")
        write["compression"].setValue("Zip (1 scanline)")
        write["autocrop"].setValue(False)
        write["channels"].setValue("rgb")

        # Execute render
        nuke.execute(write, start_frame, end_frame)
    finally:
        nuke.delete(write)
        if full_frame is not None:
            nuke.delete(full_frame)
        if matte is not None:
            nuke.delete(matte)

    return target_folder


def create_read_nodes_from_manifest(manifest_path: str | Path, parent_node=None) -> list:
    """
    Creates or updates Read node(s) in Nuke for the generated outputs specified in nuke_manifest.json.
    Prevents duplicate nodes by reusing existing Read nodes matching the sequence or name.
    """
    if not HAS_NUKE:
        return []

    manifest_file = Path(manifest_path)
    if not manifest_file.exists():
        raise FileNotFoundError(f"Manifest not found: {manifest_file}")

    with open(manifest_file, "r") as f:
        data = json.load(f)

    outputs = data.get("outputs", {})
    start_frame = int(data.get("start_frame", 1001))
    end_frame = int(data.get("end_frame", 1001))

    created_nodes = []
    base_x = parent_node.xpos() if parent_node else 0
    base_y = parent_node.ypos() if parent_node else 0
    node_w = parent_node.screenWidth() if parent_node else 80
    node_h = parent_node.screenHeight() if parent_node else 40

    # Sort outputs: cutout, fg, checker, alpha
    order = ["cutout", "fg", "checker", "alpha"]
    sorted_names = sorted(outputs.keys(), key=lambda x: order.index(x) if x in order else 99)

    for i, name in enumerate(sorted_names):
        info = outputs[name]
        seq_pattern = info.get("pattern", "").replace("\\", "/")
        expected_name = f"CorridorKey_{name.capitalize()}"

        # Check if a Read node with this file pattern or expected name already exists in DAG
        read = None
        for n in nuke.allNodes("Read"):
            n_file = (n["file"].value() or "").replace("\\", "/")
            if n_file == seq_pattern or n.name() == expected_name:
                read = n
                break

        is_new = False
        if not read:
            read = nuke.nodes.Read()
            read.setName(expected_name)
            is_new = True

        read["file"].setValue(seq_pattern)
        read["first"].setValue(start_frame)
        read["last"].setValue(end_frame)
        read["origfirst"].setValue(start_frame)
        read["origlast"].setValue(end_frame)
        read["on_error"].setValue("nearest frame")
        read["label"].setValue(f"[basename [value file]]\n{start_frame}-{end_frame}")

        # Trigger cache reload if knob exists
        if "reload" in read.knobs():
            try:
                read["reload"].execute()
            except Exception:
                pass

        # Position below the parent CorridorKey node with horizontal offset if newly created
        if is_new:
            offset_x = (i - (len(sorted_names) - 1) / 2.0) * (node_w + 50)
            read.setXYpos(int(base_x + offset_x), int(base_y + node_h + 80))

        created_nodes.append(read)

    # Deselect all and select result nodes
    for n in nuke.allNodes():
        n.setSelected(False)
    for n in created_nodes:
        n.setSelected(True)

    return created_nodes
