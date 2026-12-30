"""Run one job at a time on the ComfyUI already open on this PC, for artwork.py.

ComfyUI is shared with its owner's own work, so a job waits until the queue is
empty, and nothing here can cancel or clear a job. The Game mode widget cannot
pause work inside ComfyUI, so a hold is checked before each job. Pictures come
back through ComfyUI's own temporary folder, which it empties when it starts;
nothing is written to its output folder.

Every model named here is Apache 2.0: FLUX.2 klein 4B, Wan 2.2 and the
lightx2v 4-step LoRAs, with their text encoders and VAEs.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from . import gamehold

URL = os.environ.get("COMFYUI_URL", "http://127.0.0.1:8188")
FOLDER = "tiktok-artwork"
POLL_SECONDS = 5.0


def _call(path, data=None, kind="application/json"):
    request = urllib.request.Request(URL + path, data, {"Content-Type": kind} if data else {})
    try:
        with urllib.request.urlopen(request, timeout=60) as reply:
            return reply.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"ComfyUI refused {path}: {e.code} {e.read().decode(errors='replace')[:1500]}") from e


def queue_empty():
    queue = json.loads(_call("/queue"))
    return not queue["queue_running"] and not queue["queue_pending"]


def wait_turn(poll=POLL_SECONDS):
    """Return once ComfyUI has nothing to do and the widget holds nothing."""
    said = False
    while True:
        gamehold.wait_while_held("a ComfyUI job")
        if queue_empty():
            return
        if not said:
            print("waiting for ComfyUI's queue to empty", file=sys.stderr, flush=True)
            said = True
        time.sleep(poll)


def upload(png):
    """Give ComfyUI a picture (PNG bytes); returns the name LoadImage takes."""
    edge = uuid.uuid4().hex
    fields = "".join(f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'
                     for k, v in (("type", "temp"), ("subfolder", FOLDER)))
    body = (f'{fields}--{edge}\r\nContent-Disposition: form-data; name="image"; filename="{uuid.uuid4().hex}.png"\r\n'
            "Content-Type: image/png\r\n\r\n").encode() + png + f"\r\n--{edge}--\r\n".encode()
    saved = json.loads(_call("/upload/image", body, f"multipart/form-data; boundary={edge}"))
    return f"{saved['subfolder']}/{saved['name']} [temp]"


def run(graph, poll=POLL_SECONDS):
    """Queue the job, wait for it, and return its pictures as PNG bytes, in order."""
    wait_turn(poll)
    job = json.loads(_call("/prompt", json.dumps({"prompt": graph, "client_id": FOLDER}).encode()))["prompt_id"]
    while job not in (history := json.loads(_call(f"/history/{job}"))):
        time.sleep(min(poll, 1.0))
    if history[job]["status"]["status_str"] != "success":
        raise RuntimeError("ComfyUI could not finish the job: " + json.dumps(history[job]["status"])[:3000])
    return [_call("/view?" + urllib.parse.urlencode({k: im[k] for k in ("filename", "subfolder", "type")}))
            for node in history[job]["outputs"].values() for im in node.get("images", [])]


def _node(kind, **inputs):
    return {"class_type": kind, "inputs": inputs}


def picture(prompt, w, h, seed, refs=()):
    """FLUX.2 klein: a picture from words or, with refs (names from upload), an
    edit of those pictures."""
    g = {
        "model": _node("UNETLoader", unet_name="flux-2-klein-4b.safetensors", weight_dtype="default"),
        "clip": _node("CLIPLoader", clip_name="qwen_3_4b.safetensors", type="flux2", device="default"),
        "vae": _node("VAELoader", vae_name="flux2-vae.safetensors"),
        "words": _node("CLIPTextEncode", text=prompt, clip=["clip", 0]),
        "none": _node("ConditioningZeroOut", conditioning=["words", 0]),
        "noise": _node("RandomNoise", noise_seed=seed),
        "euler": _node("KSamplerSelect", sampler_name="euler"),
        "steps": _node("Flux2Scheduler", steps=4, width=w, height=h),
        "empty": _node("EmptyFlux2LatentImage", width=w, height=h, batch_size=1),
    }
    yes, no = ["words", 0], ["none", 0]
    for k, name in enumerate(refs):
        g[f"ref{k}"] = _node("LoadImage", image=name)
        g[f"fit{k}"] = _node("ImageScaleToTotalPixels", image=[f"ref{k}", 0], upscale_method="lanczos",
                             megapixels=1.0, resolution_steps=16)
        g[f"code{k}"] = _node("VAEEncode", pixels=[f"fit{k}", 0], vae=["vae", 0])
        g[f"yes{k}"] = _node("ReferenceLatent", conditioning=yes, latent=[f"code{k}", 0])
        g[f"no{k}"] = _node("ReferenceLatent", conditioning=no, latent=[f"code{k}", 0])
        yes, no = [f"yes{k}", 0], [f"no{k}", 0]
    g["guide"] = _node("CFGGuider", model=["model", 0], positive=yes, negative=no, cfg=1.0)
    g["draw"] = _node("SamplerCustomAdvanced", noise=["noise", 0], guider=["guide", 0], sampler=["euler", 0],
                      sigmas=["steps", 0], latent_image=["empty", 0])
    g["decode"] = _node("VAEDecode", samples=["draw", 0], vae=["vae", 0])
    g["out"] = _node("PreviewImage", images=["decode", 0])
    return g


AVOID = ("oversaturated, overexposed, blurry details, subtitles, text, watermark, worst quality, low quality, "
         "jpeg artifacts, ugly, deformed, extra fingers, poorly drawn hands, poorly drawn face, camera shake, zoom, "
         "scene change, photorealistic")


def motion(prompt, start, w, h, frames, seed):
    """Wan 2.2: a clip that starts on the picture `start` (a name from upload)."""
    g = {
        "clip": _node("CLIPLoader", clip_name="umt5_xxl_fp8_e4m3fn_scaled.safetensors", type="wan", device="default"),
        "words": _node("CLIPTextEncode", text=prompt, clip=["clip", 0]),
        "avoid": _node("CLIPTextEncode", text=AVOID, clip=["clip", 0]),
        "vae": _node("VAELoader", vae_name="wan_2.1_vae.safetensors"),
        "start": _node("LoadImage", image=start),
        "video": _node("WanImageToVideo", positive=["words", 0], negative=["avoid", 0], vae=["vae", 0], width=w,
                       height=h, length=frames, batch_size=1, start_image=["start", 0]),
    }
    latent = ["video", 2]
    # Wan 2.2 is two models: one for the first, noisy steps and one for the last.
    for half, begin, end in (("high", 0, 2), ("low", 2, 4)):
        g[half] = _node("UNETLoader", unet_name=f"wan2.2_i2v_{half}_noise_14B_fp8_scaled.safetensors",
                        weight_dtype="default")
        g[half + "-fast"] = _node("LoraLoaderModelOnly", model=[half, 0], strength_model=1.0,
                                  lora_name=f"wan2.2_i2v_lightx2v_4steps_lora_v1_{half}_noise.safetensors")
        g[half + "-shift"] = _node("ModelSamplingSD3", model=[half + "-fast", 0], shift=5.0)
        g[half + "-draw"] = _node(
            "KSamplerAdvanced", model=[half + "-shift", 0], positive=["video", 0], negative=["video", 1],
            latent_image=latent, add_noise="enable" if begin == 0 else "disable", noise_seed=seed, steps=4, cfg=1.0,
            sampler_name="euler", scheduler="simple", start_at_step=begin, end_at_step=end,
            return_with_leftover_noise="enable" if begin == 0 else "disable")
        latent = [half + "-draw", 0]
    g["decode"] = _node("VAEDecode", samples=latent, vae=["vae", 0])
    g["out"] = _node("PreviewImage", images=["decode", 0])
    return g
