"""Write each account's upload pack: upload-pack.md, one page with the profile
settings and, for every finished video, the files to pick and the caption to
paste; and upload-pack.json, the same posts shaped for Buffer's API.

    python -m tiktok.pack

Run it after `verify`. It reads only what those left in out/ and never
uploads anything."""
import json
import sys

from .config import ACCOUNTS, OUT
from .post import ai_label, caption as post_caption, privacy_problems, utf16_length

BIO_LIMIT = 80          # TikTok's limit for a profile bio, in characters

BUFFER_DOCS = {
    "create_post": "https://developers.buffer.com/examples/create-video-post.html",
    "upload_media": "https://developers.buffer.com/guides/hosting-media.html",
    "tiktok_metadata": "https://developers.buffer.com/types/TikTokPostMetadataInput.html",
}


def accounts():
    return [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(ACCOUNTS.glob("*/account.json"))]


def pack(account, others):
    folder = OUT / account["slug"]
    # probe.json is written by `verify`, so a video it has not checked stays out.
    # Drafts render into the same folder but are kept for later tests, so only
    # videos made from topics/ are packed and queued.
    topics = ACCOUNTS / account["slug"] / "topics"
    videos = sorted(p.parent for p in folder.glob("*/probe.json")
                    if (p.parent / "video.mp4").exists()
                    and (topics / f"{p.parent.name}.json").exists())
    if len(account["bio"]) > BIO_LIMIT:
        raise ValueError(f"{account['slug']}: bio is {len(account['bio'])} characters; "
                         f"TikTok allows {BIO_LIMIT}")
    lines = [
        f"# {account['brand']} upload pack",
        "",
        "Nothing here has been uploaded. Upload each video by hand on TikTok's website, "
        "or queue it through Buffer from upload-pack.json.",
        "",
        "## Profile",
        "",
        f"- Handle: {account['handle']}",
        f"- Name: {account['brand']}",
        f"- Bio: {account['bio']}",
    ]
    if account.get("youtube_handle"):
        lines.append(f"- YouTube channel: {account['youtube_handle']}, reserved for later. Nothing "
                     "posts there yet; the same video.mp4 and cover.png can go to YouTube Shorts.")
    for o in others:
        cross = f"More from us: {o['handle']}"
        lines.append(f"- Sister account: {o['brand']} ({o['handle']}). To cross-link, add "
                     f"\"{cross}\" as a second bio line if it fits, or pin it as a comment.")
    lines += ["", "## Videos", ""]
    posts = []
    for n, v in enumerate(videos, 1):
        probe = json.loads((v / "probe.json").read_text(encoding="utf-8"))
        # The caption and AI-label record are made again from the topic, so a
        # pack always follows the current rules even for a video rendered
        # before them.
        topic = json.loads((ACCOUNTS / account["slug"] / "topics" / f"{v.name}.json")
                           .read_text(encoding="utf-8"))
        caption = post_caption(topic, account)
        (v / "caption.txt").write_text(caption, encoding="utf-8")
        label = ai_label(topic, account)
        (v / "ai-label.json").write_text(json.dumps(label, indent=2), encoding="utf-8")
        posts.append(buffer_post(v, topic, caption, label, probe))
        lines += [
            f"### {n}. {v.name}",
            "",
            f"- Video: `{v.name}/video.mp4` ({probe.get('seconds', 0):.1f} s)",
            f"- Cover: `{v.name}/cover.png` (choose it as the cover when uploading)",
            f"- AI-generated content setting: {'on' if label['label_on'] else 'off'}. "
            f"{label['label_on_reason']}",
            "- Caption to paste:",
            "",
            "```",
            caption,
            "```",
            "",
        ]
    text = "\n".join(lines)
    data = json.dumps({
        "account": {"brand": account["brand"], "tiktok_handle": account["handle"],
                    "youtube_handle": account.get("youtube_handle")},
        "how_to_post": [
            "Upload each video.file to Buffer (uploads.buffer.com) and wait for status ready.",
            "Put the returned asset id in buffer_create_post.assets[0].video.id.",
            "Put this TikTok account's Buffer channel id in buffer_create_post.channelId.",
            "Send buffer_create_post as the input of Buffer's createPost mutation.",
        ],
        "buffer_docs": BUFFER_DOCS,
        "posts": posts,
    }, indent=2, ensure_ascii=False)
    found = privacy_problems({"upload pack": text, "upload pack data": data})
    if found:
        raise ValueError(f"{account['slug']}: private words in the upload pack: {found}")
    (folder / "upload-pack.md").write_text(text, encoding="utf-8")
    (folder / "upload-pack.json").write_text(data + "\n", encoding="utf-8")
    return folder / "upload-pack.md", len(videos)


def buffer_post(folder, topic, caption, label, probe):
    """One post for Buffer's createPost mutation. Buffer takes the video as
    an asset uploaded beforehand, so its id and the channel id stay null for
    the poster to fill. Buffer cannot set a separate cover picture, so
    cover.png is only for uploads made on TikTok's website."""
    video = folder / "video.mp4"
    return {
        "topic": topic["id"],
        "video": {"file": f"{folder.name}/video.mp4", "bytes": video.stat().st_size,
                  "seconds": probe.get("seconds"), "width": probe.get("width"),
                  "height": probe.get("height")},
        "cover_for_manual_upload": f"{folder.name}/cover.png",
        "text_length_utf16": utf16_length(caption),
        "hashtags": caption.split("\n\n")[-1].split(),
        "ai_generated": label["label_on"],
        "ai_generated_reason": label["label_on_reason"],
        "buffer_create_post": {
            "channelId": None,
            "text": caption,
            "schedulingType": "automatic",
            "mode": "addToQueue",
            "assets": [{"video": {"id": None}}],
            "metadata": {"tiktok": {"isAiGenerated": label["label_on"]}},
        },
    }


def main():
    accs = accounts()
    for a in accs:
        if not (OUT / a["slug"]).exists():
            continue
        path, n = pack(a, [o for o in accs if o is not a])
        print(f"{path}: {n} videos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
