"""Half helmet or full helmet? CLIP compares a close-up of the helmet with text descriptions.

No trained half/full helmet model was available. CLIP ViT-B/16 separated the two best of the
three sizes tried. One frame is often wrong, so scores are averaged per rider."""
import collections

import cv2

# Half helmets look like hard hats, cricket caps and riding helmets. These look-alikes worked
# better than the words "half helmet" / "full face helmet".
HALF_PROMPTS = ["a person wearing a hard hat", "a person wearing a cricket cap style helmet",
                "an equestrian riding helmet"]
FULL_PROMPTS = ["a person wearing a motorcycle full helmet", "a motocross helmet"]


class HelmetType:
    def __init__(self, device="cpu"):
        import clip
        import torch
        self.torch, self.device = torch, device
        self.model, self.prep = clip.load("ViT-B/16", device=device)
        with torch.no_grad():
            e = self.model.encode_text(clip.tokenize(HALF_PROMPTS + FULL_PROMPTS).to(device)).float()
        self.text = e / e.norm(dim=-1, keepdim=True)

    def score(self, crop_bgr):
        """Above 0 leans half helmet, below 0 leans full helmet."""
        from PIL import Image
        img = Image.fromarray(cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB))
        with self.torch.no_grad():
            f = self.model.encode_image(self.prep(img).unsqueeze(0).to(self.device)).float()
        f = f / f.norm(dim=-1, keepdim=True)
        s = (100.0 * f @ self.text.T)[0].cpu().numpy()
        n = len(HALF_PROMPTS)
        return float(s[:n].mean() - s[n:].mean())


def helmet_closeup(head, box):
    """Helmet plus the face below it, where a half helmet leaves ears and cheeks showing."""
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    top = int(max(0, y1 - 0.15 * h))
    crop = head[top:int(y2 + 0.8 * h), int(max(0, x1 - 0.25 * w)):int(x2 + 0.25 * w)]
    return crop[:max(10, int(1.5 * w))]


class RiderVotes:
    """Follows each rider across frames and averages their helmet scores."""

    def __init__(self, vote_len, gap):
        self.vote_len, self.gap = vote_len, gap
        self.riders = []

    def match(self, box, count):
        """The rider seen at this box a moment ago, or None."""
        self.riders = [r for r in self.riders if count - r["last"] <= self.gap]
        cx, w, h = (box[0] + box[2]) / 2, box[2] - box[0], box[3] - box[1]
        best, best_d = None, 0.6 * w  # two people on one scooter sit about a body width apart
        for r in self.riders:
            b = r["box"]
            d = abs((b[0] + b[2]) / 2 - cx) + abs(b[1] - box[1])
            if r["last"] != count and d < best_d and 0.6 <= h / (b[3] - b[1]) <= 1.7:
                best, best_d = r, d
        if best is not None:
            best["box"], best["last"] = box, count
        return best

    def add(self, box, count):
        r = {"scores": collections.deque(maxlen=self.vote_len), "seen": 0, "half": False, "box": box, "last": count}
        self.riders.append(r)
        return r


def assign_helmets(boxes, helmets):
    """Gives each rider box at most one helmet, nearest to the middle of the body first, so two
    people on one scooter don't share one. Returns {rider index: helmet detection}."""
    pairs = []
    for i, (x1, y1, x2, y2) in enumerate(boxes):
        for j, d in enumerate(helmets):
            hx1, hy1, hx2, hy2 = d["box"]
            off = abs((hx1 + hx2) / 2 - (x1 + x2) / 2) / (x2 - x1)
            if off <= 0.45 and y1 - 0.1 * (y2 - y1) <= (hy1 + hy2) / 2 <= y1 + 0.3 * (y2 - y1):
                pairs.append((off, i, j))
    out, used = {}, set()
    for _, i, j in sorted(pairs):
        if i not in out and j not in used:
            out[i] = helmets[j]
            used.add(j)
    return out
