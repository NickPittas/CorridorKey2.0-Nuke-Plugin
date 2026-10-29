#!/usr/bin/env python3
"""
Backend inference runner for CorridorKey 2.0 in Foundry Nuke.
Executed using CorridorKey's dedicated Python virtual environment.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
import tempfile
from pathlib import Path

# Fix Windows WinError 1114 DLL conflicts by stripping Nuke DLLs and prioritizing torch/lib
import ctypes
venv_root = Path(sys.executable).parent.parent
torch_lib = str((venv_root / "Lib" / "site-packages" / "torch" / "lib").resolve())

# Strip any Nuke directory from PATH to avoid loading incompatible c10_cuda / libiomp5md
clean_paths = [p for p in os.environ.get("PATH", "").split(os.pathsep) if "nuke" not in p.lower() and p.strip()]
os.environ["PATH"] = torch_lib + os.pathsep + os.pathsep.join(clean_paths)

if os.path.exists(torch_lib):
    if hasattr(os, "add_dll_directory"):
        try:
            os.add_dll_directory(torch_lib)
        except Exception:
            pass
    try:
        ctypes.windll.kernel32.SetDllDirectoryW(torch_lib)
    except Exception:
        pass

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")

import cv2
import numpy as np
import torch


def report_progress(phase: str, current: int, total: int, message: str = ""):
    """Print structured progress line for Nuke / PySide UI."""
    pct = 0.0 if total <= 0 else min(100.0, max(0.0, (current / total) * 100.0))
    data = {
        "phase": phase,
        "current": current,
        "total": total,
        "percent": round(pct, 1),
        "message": message,
    }
    print(f"PROGRESS:{json.dumps(data)}", flush=True)


class CustomExrWriter:
    """Writes OpenEXR frames, ensuring 4-channel RGBA layout with timeline start frame offset."""

    def __init__(self, dir_path: str, channels: int = 4, dtype: str = "half",
                 frame_name: str = "frame", start_frame_offset: int = 0, pad: int = 4):
        self.dir_path = Path(dir_path)
        self.channels = channels
        self.frame_name = frame_name
        self.start_frame_offset = start_frame_offset
        self.pad = pad
        self.clamp_half = dtype == "half"
        exr_type = cv2.IMWRITE_EXR_TYPE_HALF if dtype == "half" else cv2.IMWRITE_EXR_TYPE_FLOAT
        self.imwrite_params = [
            cv2.IMWRITE_EXR_TYPE, exr_type,
            cv2.IMWRITE_EXR_COMPRESSION, cv2.IMWRITE_EXR_COMPRESSION_ZIP,
        ]
        self.dir_path.mkdir(parents=True, exist_ok=True)
        self.frame_idx = 0

    def write_many(self, frames: np.ndarray):
        arr = np.ascontiguousarray(frames)
        if self.clamp_half:
            arr = np.clip(arr, -65504.0, 65504.0)

        for j in range(arr.shape[0]):
            frame_num = self.start_frame_offset + self.frame_idx + j
            out_filename = f"{self.frame_name}.{frame_num:0{self.pad}d}.exr"
            out_path = self.dir_path / out_filename

            frame = np.ascontiguousarray(arr[j])
            # Ensure always 4 channels (BGRA) for OpenEXR so Nuke maps channels to rgba.alpha
            if frame.ndim == 2:
                frame = np.repeat(frame[:, :, None], 4, axis=-1)
            elif frame.shape[-1] == 1:
                frame = np.repeat(frame, 4, axis=-1)
            elif frame.shape[-1] == 3:
                alpha = np.ones((*frame.shape[:2], 1), dtype=frame.dtype)
                frame = np.concatenate([frame, alpha], axis=-1)

            if not cv2.imwrite(str(out_path), frame, self.imwrite_params):
                raise RuntimeError(f"Failed to write EXR frame: {out_path}")

        self.frame_idx += arr.shape[0]

    def release(self):
        pass


def save_preview_frame(img_array: np.ndarray, out_path: Path, is_linear: bool = True, is_bgr: bool = False, mode: str = "rgb"):
    """Save 8-bit sRGB JPEG preview for fast Wipe tool scrubbing."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.ascontiguousarray(img_array)

    if mode == "alpha":
        # Alpha matte: single channel repeated as grayscale RGB
        if arr.ndim == 3:
            arr = arr[:, :, 0:1]
        elif arr.ndim == 2:
            arr = arr[:, :, None]
        arr = np.repeat(arr, 3, axis=-1)
        is_linear = False
        is_bgr = True

    elif mode == "cutout":
        # Cutout: premultiplied RGB composited over neutral slate dark background
        col = arr[:, :, :3]
        alpha = arr[:, :, 3:4] if arr.shape[-1] >= 4 else np.ones((*arr.shape[:2], 1), dtype=arr.dtype)
        bg = 0.12
        arr = col + bg * (1.0 - alpha)  # col is already premultiplied!
        if not is_bgr:
            arr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        is_bgr = True

    elif mode == "fg":
        # Despilled FG: straight full-frame plate WITHOUT cutout (so full plate is visible!)
        arr = arr[:, :, :3]
        if not is_bgr:
            arr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        is_bgr = True

    elif mode == "checker":
        # Checkerboard comp: ALREADY composited over checkerboard! Do NOT composite again!
        arr = arr[:, :, :3]
        if not is_bgr:
            arr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        is_bgr = True

    elif arr.ndim == 3 and arr.shape[-1] == 4:
        col = arr[:, :, :3]
        alpha = arr[:, :, 3:4]
        bg = 0.15
        arr = col * alpha + bg * (1.0 - alpha)
        if not is_bgr:
            arr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        is_bgr = True

    elif arr.ndim == 3 and arr.shape[-1] == 1:
        arr = np.repeat(arr, 3, axis=-1)
    elif arr.ndim == 2:
        arr = np.repeat(arr[:, :, None], 3, axis=-1)

    if is_linear:
        arr = np.maximum(arr, 0.0)
        arr = np.power(arr, 1.0 / 2.2)

    uint8_img = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    if not is_bgr and uint8_img.shape[-1] == 3:
        uint8_img = cv2.cvtColor(uint8_img, cv2.COLOR_RGB2BGR)
    cv2.imwrite(str(out_path), uint8_img, [cv2.IMWRITE_JPEG_QUALITY, 88])


def resolve_ffmpeg_binary() -> str:
    """Find ffmpeg binary via PATH or imageio-ffmpeg fallback."""
    import shutil
    bin_path = shutil.which("ffmpeg")
    if bin_path:
        return bin_path
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).exists():
            return exe
    except Exception:
        pass
    return "ffmpeg"


def resolve_input(input_path: str, start_frame: int | None = None, end_frame: int | None = None):
    """
    Resolves input_path (which can be a directory, a sequence pattern like %08d or ####,
    or a video file) into (resolved_input_path, is_frame_dir, clean_clip_name, filtered_frame_paths).
    """
    clean_p = input_path.replace("\\", "/")
    video_exts = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}

    if os.path.isfile(clean_p) and Path(clean_p).suffix.lower() in video_exts:
        return clean_p, False, Path(clean_p).stem, None

    is_seq_pattern = ("%" in clean_p) or ("#" in clean_p)

    if is_seq_pattern:
        parent_dir = Path(clean_p).parent
        raw_name = Path(clean_p).name
        stem_clean = re.sub(r'[\._]?(?:%\d*d|#+)\.[a-zA-Z0-9]+$', '', raw_name)
        if not stem_clean:
            stem_clean = parent_dir.name or "sequence"

        all_frames = []
        for ext in ("*.exr", "*.png", "*.jpg", "*.jpeg", "*.tif", "*.tiff"):
            all_frames.extend(glob.glob(str(parent_dir / ext)))
        all_frames = sorted(all_frames)

        matching = []
        for f in all_frames:
            fname = Path(f).name
            m = re.search(r'(\d+)\.[a-zA-Z0-9]+$', fname)
            if m:
                fnum = int(m.group(1))
                if start_frame is not None and fnum < start_frame:
                    continue
                if end_frame is not None and fnum > end_frame:
                    continue
                matching.append(f)
            else:
                matching.append(f)

        return str(parent_dir), True, stem_clean, (matching if matching else all_frames)

    elif os.path.isdir(clean_p):
        parent_dir = Path(clean_p)
        stem_clean = parent_dir.name or "sequence"
        all_frames = []
        for ext in ("*.exr", "*.png", "*.jpg", "*.jpeg", "*.tif", "*.tiff"):
            all_frames.extend(glob.glob(str(parent_dir / ext)))
        all_frames = sorted(all_frames)

        if start_frame is not None or end_frame is not None:
            matching = []
            for f in all_frames:
                fname = Path(f).name
                m = re.search(r'(\d+)\.[a-zA-Z0-9]+$', fname)
                if m:
                    fnum = int(m.group(1))
                    if start_frame is not None and fnum < start_frame:
                        continue
                    if end_frame is not None and fnum > end_frame:
                        continue
                    matching.append(f)
                else:
                    matching.append(f)
            return clean_p, True, stem_clean, (matching if matching else all_frames)

        return clean_p, True, stem_clean, None

    elif os.path.isfile(clean_p):
        parent_dir = Path(clean_p).parent
        stem_clean = re.sub(r'[\._]?\d+\.[a-zA-Z0-9]+$', '', Path(clean_p).name) or parent_dir.name
        if start_frame is not None and end_frame is not None and start_frame == end_frame:
            return str(parent_dir), True, stem_clean, [clean_p]
        return str(parent_dir), True, stem_clean, None

    return clean_p, os.path.isdir(clean_p), Path(clean_p).stem, None


def main():
    parser = argparse.ArgumentParser(description="CorridorKey 2.0 Nuke Inference Runner")
    parser.add_argument("--corridorkey_root", required=True, help="Path to CorridorKey2.0 repository root")
    parser.add_argument("--input", required=True, help="Input video or frame directory / sequence")
    parser.add_argument("--output_dir", required=True, help="Target output directory")
    parser.add_argument("--start_frame", type=int, default=None, help="Start frame number")
    parser.add_argument("--end_frame", type=int, default=None, help="End frame number")
    parser.add_argument("--outputs", default="alpha,fg,cutout", help="Comma-separated outputs")
    parser.add_argument("--output_format", choices=("exr", "video"), default="exr")
    parser.add_argument("--exr_dtype", choices=("half", "float"), default="half")
    parser.add_argument("--despill_strength", type=float, default=0.5)
    parser.add_argument("--hint_mode", choices=("none", "first_frame", "video"), default="none")
    parser.add_argument("--hint_path", default=None)
    parser.add_argument("--hint_quality", type=float, default=0.95)
    parser.add_argument("--carry_hint", action="store_true", default=True)
    parser.add_argument("--no_carry_hint", action="store_false", dest="carry_hint")
    parser.add_argument("--carry_hint_quality", type=float, default=0.95)
    parser.add_argument("--low_vram", action="store_true")
    parser.add_argument("--auto_vram", action="store_true", default=True)
    parser.add_argument("--hann_chunk", type=int, default=None)
    parser.add_argument("--hann_stride", type=int, default=None)
    parser.add_argument("--model_scale", type=float, default=1.0)
    parser.add_argument("--stage2_batch", type=int, default=1)
    parser.add_argument("--start_frame_offset", type=int, default=1001,
                        help="Timeline frame number for first frame (e.g. 1001)")
    parser.add_argument("--generate_preview", action="store_true", default=True,
                        help="Generate fast 8-bit JPEG preview for the Wipe tool")
    parser.add_argument("--frame_dir_fps", type=float, default=24.0)
    parser.add_argument("--frame_dir_linear", action="store_true", default=True,
                        help="Treat EXR frame inputs as scene-linear RGB")

    args = parser.parse_args()

    corridorkey_root = Path(args.corridorkey_root).resolve()
    if not (corridorkey_root / "corridorkey").exists():
        raise FileNotFoundError(f"corridorkey module not found inside {corridorkey_root}")

    sys.path.insert(0, str(corridorkey_root))

    from corridorkey.runtime import (
        InferenceConfig,
        RuntimePaths,
        WriterConfig,
        load_model,
        _phase1_setup,
        _phase2_setup,
        configure_low_vram_inference,
        precompute_rvm_to_memmap,
        precompute_foundations_to_memmap,
        hann_stage1_stream,
        apply_auto_vram,
        _render_predictions_exr_torch,
        _render_predictions_torch,
    )
    from corridorkey.video_io import (
        SequentialFrameDirWindowReader,
        SequentialVideoWindowReader,
        ThreadedVideoWriter,
        probe_frame_dir_meta,
        probe_video_meta,
        safe_remove,
        make_checker,
        load_initial_hint_frame,
    )

    report_progress("init", 0, 100, "Validating GPU and environment...")

    if not torch.cuda.is_available():
        raise RuntimeError("CorridorKey 2.0 requires an NVIDIA CUDA GPU.")

    paths = RuntimePaths.from_package(corridorkey_root)
    paths.validate()

    out_set = set(x.strip().lower() for x in args.outputs.split(",") if x.strip())
    allowed = {"alpha", "fg", "cutout", "checker"}
    bad = out_set - allowed
    if bad:
        raise ValueError(f"Unsupported outputs: {bad}")

    out_dir = Path(args.output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    preview_dir = out_dir / ".preview"

    # Configure inference settings (always include checker in internal outputs for Wipe preview)
    auto_vram = args.hann_chunk is None and args.hann_stride is None and not args.low_vram
    hann_chunk = args.hann_chunk if args.hann_chunk is not None else 80
    hann_stride = args.hann_stride if args.hann_stride is not None else max(1, hann_chunk // 2)

    render_outputs = set(out_set)
    # Always compute all 4 passes internally so all preview JPEGs and alpha channels are available
    render_outputs.add("cutout")
    render_outputs.add("fg")
    render_outputs.add("checker")
    render_outputs.add("alpha")

    infer_cfg = InferenceConfig(
        hann_chunk=hann_chunk,
        hann_stride=hann_stride,
        auto_vram=auto_vram,
        carry_hint=args.carry_hint,
        hint_quality=args.hint_quality,
        carry_hint_quality=args.carry_hint_quality,
        model_scale=args.model_scale,
        low_vram=args.low_vram,
        stage2_batch=args.stage2_batch,
        outputs=render_outputs,
        frame_dir_fps=args.frame_dir_fps,
        frame_dir_linear=args.frame_dir_linear,
        cutout_linear=True,
        despill_strength=args.despill_strength,
        output_format=args.output_format,
        exr_dtype=args.exr_dtype,
    )

    report_progress("model_load", 5, 100, "Loading CorridorKey neural weights...")
    model = load_model(paths, device="cuda")

    # Resolve input (handles sequences like %08d, ####, directories, or videos)
    resolved_input_path, is_dir, clip_name, custom_frame_paths = resolve_input(
        str(args.input), args.start_frame, args.end_frame
    )

    reader_kind = "frame_dir" if is_dir else "video"
    reader_cls = SequentialFrameDirWindowReader if is_dir else SequentialVideoWindowReader

    if is_dir:
        meta = probe_frame_dir_meta(
            resolved_input_path, num_frames=infer_cfg.num_frames,
            shape_quantum=infer_cfg.shape_quantum, fps=infer_cfg.frame_dir_fps,
            exr_linear=infer_cfg.frame_dir_linear, model_scale=infer_cfg.model_scale
        )
        if custom_frame_paths:
            meta["frame_paths"] = custom_frame_paths
            meta["num_frames"] = len(custom_frame_paths)
    else:
        meta = probe_video_meta(
            resolved_input_path, num_frames=infer_cfg.num_frames,
            shape_quantum=infer_cfg.shape_quantum, native_resolution=True,
            start_mode=infer_cfg.start_mode, seed=infer_cfg.seed,
            model_scale=infer_cfg.model_scale,
            linear_brightness=infer_cfg.linear_brightness,
            linear_contrast=infer_cfg.linear_contrast,
            linear_contrast_pivot=infer_cfg.linear_contrast_pivot
        )

    T_all = int(meta["num_frames"])
    H, W = meta["shape_hw"]
    if infer_cfg.auto_vram:
        apply_auto_vram(infer_cfg, (H, W), T_all)

    H_out, W_out = meta["output_hw"]
    meta["cutout_linear"] = infer_cfg.cutout_linear
    meta["despill_strength"] = infer_cfg.despill_strength
    fps = float(meta["native_fps"])
    checker = make_checker(H_out, W_out)
    checker_t = torch.from_numpy(checker)

    # Setup writers
    writers = {}
    use_exr = infer_cfg.output_format == "exr"
    output_folders = {}

    pad = 4
    m_pad = re.search(r'%0?(\d+)d', str(args.input))
    if m_pad:
        pad = int(m_pad.group(1))
    elif "#" in str(args.input):
        pad = str(args.input).count("#")
    elif (args.start_frame_offset + T_all) >= 100000:
        pad = 6

    for name in sorted(out_set):
        folder_name = f"{clip_name}_{name}"
        target_dir = out_dir / folder_name
        output_folders[name] = str(target_dir)

        if use_exr:
            writers[name] = CustomExrWriter(
                str(target_dir),
                channels=4,
                dtype=infer_cfg.exr_dtype,
                frame_name=name,
                start_frame_offset=args.start_frame_offset,
                pad=pad
            )
        else:
            ext = ".mov" if name == "cutout" else ".mp4"
            channels = 4 if name == "cutout" else 3
            wcfg = WriterConfig(ffmpeg_bin=resolve_ffmpeg_binary())
            writers[name] = ThreadedVideoWriter(
                str(target_dir / f"{clip_name}_{name}{ext}"),
                fps, (W_out, H_out), wcfg, channels=channels
            )

    # Hint setup
    initial_hint = None
    hint_video_path = None
    if args.hint_mode == "first_frame" and args.hint_path:
        initial_hint = load_initial_hint_frame(args.hint_path, (H, W))
    elif args.hint_mode == "video" and args.hint_path:
        hint_video_path = args.hint_path

    # Execution phases
    report_progress("prepass", 15, 100, f"Preparing model pipeline ({T_all} frames)...")
    _phase1_setup(model, stage1_on_gpu=not infer_cfg.low_vram)
    if infer_cfg.low_vram:
        configure_low_vram_inference(model, infer_cfg)

    # Ensure temp directory exists before creating any cache memmaps
    infer_cfg.temp_dir.mkdir(parents=True, exist_ok=True)

    rvm_path = infer_cfg.temp_dir / f"{clip_name}_rvm_feat.f16"
    baton_path = infer_cfg.temp_dir / f"{clip_name}_baton.f16"
    foundation_prefix = infer_cfg.temp_dir / f"{clip_name}_foundation"
    for p in (rvm_path, baton_path, Path(str(foundation_prefix) + "_cradio.f32"),
              Path(str(foundation_prefix) + "_moge.f32")):
        safe_remove(p)

    if model.foundations.rvm is not None:
        report_progress("rvm", 20, 100, "Computing RVM temporal features...")
        rvm_path.parent.mkdir(parents=True, exist_ok=True)
        precompute_rvm_to_memmap(
            model, resolved_input_path, meta, rvm_path,
            chunk=max(1, min(int(infer_cfg.hann_chunk), 8)),
            reader_kind=reader_kind
        )
        rvm_feat_path = rvm_path
    else:
        rvm_feat_path = None

    foundation_paths = None
    if infer_cfg.low_vram:
        report_progress("vfm", 30, 100, "Precomputing Vision Foundation Models...")
        foundation_paths = precompute_foundations_to_memmap(
            model, resolved_input_path, meta, foundation_prefix,
            chunk=max(1, int(infer_cfg.low_vram_foundation_chunk)),
            reader_kind=reader_kind
        )
        model.foundations.cpu()
        model.stage2.cpu()
        model.stage1.cuda()
        torch.cuda.empty_cache()
    else:
        model.stage2.cuda()
        model.stage2.eval()
        torch.cuda.empty_cache()

    processed_frames = [0]
    stage2_batch = max(1, int(infer_cfg.stage2_batch))

    def write_prediction_batches(items):
        device = next(model.stage2.parameters()).device
        for offset in range(0, len(items), stage2_batch):
            sub = items[offset:offset + stage2_batch]
            rgb_t = torch.stack([item[2] for item in sub], dim=0)
            rgb_t = rgb_t.unsqueeze(0).to(device, non_blocking=True)
            baton_np = np.stack([item[1] for item in sub], axis=0)
            baton_t = torch.from_numpy(baton_np).unsqueeze(0).to(device, non_blocking=True).float()
            with torch.inference_mode(), torch.autocast("cuda", dtype=torch.bfloat16):
                logits = model.stage2(rgb_t, baton_t)
                if isinstance(logits, tuple):
                    logits = logits[0]
            render_fn = _render_predictions_exr_torch if use_exr else _render_predictions_torch
            rendered = render_fn(meta, infer_cfg.outputs, checker_t, logits[0])

            # Extract 1-channel alpha matte
            alpha_matte = None
            if "alpha" in rendered:
                alpha_matte = rendered["alpha"][..., :1]
            elif "cutout" in rendered:
                alpha_matte = rendered["cutout"][..., 3:4]

            # 1. CUTOUT: PREMULTIPLIED RGBA
            # In VFX / Nuke compositing, cutout is strictly premultiplied: RGB = Despilled_RGB * Alpha
            if "cutout" in rendered and alpha_matte is not None:
                col_despill = rendered["cutout"][..., :3]
                col_premult = col_despill * alpha_matte
                rendered["cutout"] = np.concatenate([col_premult, alpha_matte], axis=-1)

            # 2. FG: STRAIGHT DESPILLED FOREGROUND (UNPREMULTIPLIED)
            # In VFX / Nuke, fg is the straight unmultiplied plate + alpha in channel 3 (when using EXR)
            if "fg" in rendered and alpha_matte is not None:
                col_straight = rendered["cutout"][..., :3] if "cutout" in rendered else rendered["fg"][..., :3]
                if use_exr:
                    rendered["fg"] = np.concatenate([col_straight, alpha_matte], axis=-1)
                else:
                    rendered["fg"] = col_straight

            # 3. CHECKER: COMPOSITED OVER CHECKERBOARD PATTERN
            # rendered["checker"] is already composited over checkerboard. For EXR, attach alpha channel.
            if "checker" in rendered and alpha_matte is not None:
                if use_exr and rendered["checker"].shape[-1] == 3:
                    rendered["checker"] = np.concatenate([rendered["checker"], alpha_matte], axis=-1)

            # 4. ALPHA: FULL MATTE
            # For EXR, duplicate alpha across all 4 channels (RGBA) so it displays in RGB & A
            if "alpha" in rendered and use_exr:
                if rendered["alpha"].shape[-1] == 1:
                    rendered["alpha"] = np.repeat(rendered["alpha"], 4, axis=-1)

            # Write to disk only requested outputs
            for name in out_set:
                if name in writers and name in rendered:
                    writers[name].write_many(rendered[name])

            # Generate lightweight preview JPEGs for Wipe tool
            if args.generate_preview:
                for b_idx in range(len(sub)):
                    f_num = args.start_frame_offset + processed_frames[0] + b_idx
                    src_rgb = sub[b_idx][2].float().cpu().numpy().transpose(1, 2, 0)
                    save_preview_frame(src_rgb, preview_dir / "source" / f"source.{f_num:0{pad}d}.jpg", is_linear=True, is_bgr=False, mode="source")

                    if "cutout" in rendered:
                        save_preview_frame(rendered["cutout"][b_idx], preview_dir / "cutout" / f"cutout.{f_num:0{pad}d}.jpg", is_linear=True, is_bgr=True, mode="cutout")
                    if "fg" in rendered:
                        save_preview_frame(rendered["fg"][b_idx], preview_dir / "fg" / f"fg.{f_num:0{pad}d}.jpg", is_linear=True, is_bgr=True, mode="fg")
                    if "checker" in rendered:
                        save_preview_frame(rendered["checker"][b_idx], preview_dir / "checker" / f"checker.{f_num:0{pad}d}.jpg", is_linear=True, is_bgr=True, mode="checker")
                    if "alpha" in rendered:
                        save_preview_frame(rendered["alpha"][b_idx], preview_dir / "alpha" / f"alpha.{f_num:0{pad}d}.jpg", mode="alpha")

            processed_frames[0] += len(sub)
            report_progress("infer", processed_frames[0], T_all, f"Processing frame {processed_frames[0]}/{T_all}")
            del logits, baton_t, rgb_t, baton_np, rendered

    report_progress("stage1", 40, 100, f"Running CorridorKey Stage 1 inference...")
    hann_stage1_stream(
        model, resolved_input_path, meta, reader_cls=reader_cls,
        reader_kind=reader_kind, chunk=infer_cfg.hann_chunk, stride=infer_cfg.hann_stride,
        baton_path=baton_path, initial_hint=initial_hint,
        initial_hint_quality=infer_cfg.hint_quality,
        full_hint_video_path=hint_video_path,
        full_hint_quality=infer_cfg.hint_quality,
        rvm_path=rvm_feat_path, foundation_paths=foundation_paths,
        carry_hint_from_aux=infer_cfg.carry_hint,
        carry_hint_quality=infer_cfg.carry_hint_quality,
        on_baton_frames=None if infer_cfg.low_vram else write_prediction_batches
    )

    if infer_cfg.low_vram:
        report_progress("stage2", 70, 100, "Running Low-VRAM Stage 2 refinement...")
        _phase2_setup(model)
        baton = np.memmap(baton_path, dtype=np.float16, mode="r",
                          shape=(T_all, model.stage1.d_16, H // 16, W // 16))
        reader = reader_cls(resolved_input_path, meta)
        try:
            for t0 in range(0, T_all, stage2_batch):
                t1 = min(T_all, t0 + stage2_batch)
                model_chunk, _display_chunk, _review_chunk = reader.window(t0, t1)
                items = [(t, np.asarray(baton[t]).copy(), model_chunk[t - t0]) for t in range(t0, t1)]
                write_prediction_batches(items)
                del model_chunk, _display_chunk, _review_chunk, items
        finally:
            reader.close()
            del baton

    for writer in writers.values():
        writer.release()

    # Clean up temp files
    safe_remove(infer_cfg.temp_dir / f"{clip_name}_rvm_feat.f16")
    safe_remove(infer_cfg.temp_dir / f"{clip_name}_baton.f16")
    safe_remove(infer_cfg.temp_dir / f"{clip_name}_foundation_cradio.f32")
    safe_remove(infer_cfg.temp_dir / f"{clip_name}_foundation_moge.f32")
    torch.cuda.empty_cache()

    pad_str = f"%0{pad}d"
    end_frame = args.start_frame_offset + T_all - 1

    manifest = {
        "clip_name": clip_name,
        "input": resolved_input_path,
        "output_dir": str(out_dir),
        "fps": fps,
        "width": W_out,
        "height": H_out,
        "pad": pad,
        "start_frame": args.start_frame_offset,
        "end_frame": end_frame,
        "total_frames": T_all,
        "outputs": {},
        "previews": {},
    }

    for name, folder in output_folders.items():
        if use_exr:
            seq_pattern = str(Path(folder) / f"{name}.{pad_str}.exr")
        else:
            ext = ".mov" if name == "cutout" else ".mp4"
            seq_pattern = str(Path(folder) / f"{clip_name}_{name}{ext}")

        manifest["outputs"][name] = {
            "folder": folder,
            "pattern": seq_pattern,
            "format": infer_cfg.output_format,
            "colorspace": "scene_linear",
        }

    # Auto-discover all generated preview passes (source, cutout, checker, alpha, fg)
    if preview_dir.exists():
        for prev_sub in preview_dir.iterdir():
            if prev_sub.is_dir():
                p_name = prev_sub.name
                manifest["previews"][p_name] = {
                    "folder": str(prev_sub),
                    "pattern": str(prev_sub / f"{p_name}.{pad_str}.jpg"),
                }

    manifest_file = out_dir / "nuke_manifest.json"
    with open(manifest_file, "w") as mf:
        json.dump(manifest, mf, indent=2)

    report_progress("done", 100, 100, f"Successfully finished rendering {T_all} frames!")
    print(f"MANIFEST:{manifest_file}", flush=True)


if __name__ == "__main__":
    main()
