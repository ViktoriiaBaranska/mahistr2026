"""Training / evaluation utilities for the food classifier (variant C). Used by notebooks 06–08.

C1  linear probe: frozen SigLIP 2 image embeddings -> multinomial logistic regression (trained head)
C2  fine-tune:    timm CNN (ConvNeXt-T / EfficientNet) trained end-to-end with AMP on a 6 GB GPU
"""
from __future__ import annotations

import csv
import json
import math
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch.utils.data import DataLoader, Dataset

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "classifier"
MODELS = ROOT / "models" / "classifier"
CACHE = ROOT / "eval" / "runs" / "cache" / "classifier"


# ---------------------------------------------------------------------------------------- data
def load_index(path: Path = DATA / "index.csv") -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def split(rows, name):
    return [r for r in rows if r["split"] == name]


class ImageList(Dataset):
    def __init__(self, rows, label_to_idx, transform):
        self.rows, self.l2i, self.tf = rows, label_to_idx, transform

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        r = self.rows[i]
        img = Image.open(DATA / r["path"]).convert("RGB")
        return self.tf(img), self.l2i[r["label"]]


# ---------------------------------------------------------------------------------------- metrics
def topk_acc(probs: np.ndarray, y: np.ndarray, k: int) -> float:
    top = np.argsort(-probs, axis=1)[:, :k]
    return float(np.mean([y[i] in top[i] for i in range(len(y))]))


def per_class_acc(pred: np.ndarray, y: np.ndarray, labels: list[str]) -> dict[str, float]:
    out = {}
    for c in np.unique(y):
        m = y == c
        out[labels[c]] = float((pred[m] == c).mean())
    return out


# ---------------------------------------------------------------------------------------- C1: SigLIP features
@torch.inference_mode()
def siglip_embeddings(rows, model_name="google/siglip2-base-patch16-224", batch=64, tag="siglip2b") -> np.ndarray:
    """L2-normalised image embeddings, cached per split on disk."""
    from transformers import AutoModel, AutoProcessor
    key = CACHE / f"{tag}_{len(rows)}_{rows[0]['path'].replace('/', '_')}.npy"
    if key.exists():
        return np.load(key)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    proc = AutoProcessor.from_pretrained(model_name)
    model = AutoModel.from_pretrained(model_name, dtype=torch.float16 if dev == "cuda" else torch.float32).to(dev).eval()
    out = []
    for i in range(0, len(rows), batch):
        imgs = [Image.open(DATA / r["path"]).convert("RGB") for r in rows[i:i + batch]]
        x = proc(images=imgs, return_tensors="pt").to(dev)
        x = {k: (v.half() if v.is_floating_point() and dev == "cuda" else v) for k, v in x.items()}
        e = model.get_image_features(**x)
        e = getattr(e, "pooler_output", e)
        out.append(torch.nn.functional.normalize(e.float(), dim=-1).cpu().numpy())
    emb = np.concatenate(out).astype(np.float32)
    key.parent.mkdir(parents=True, exist_ok=True)
    np.save(key, emb)
    del model
    torch.cuda.empty_cache()
    return emb


def train_linear_head(Xtr, ytr, Xva, yva, n_classes, epochs=60, lr=3e-3, wd=1e-4, batch=1024, seed=0):
    """Softmax regression on GPU (fast, full control, history for plots). Returns (W, b, history)."""
    torch.manual_seed(seed)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    Xt, yt = torch.tensor(Xtr, device=dev), torch.tensor(ytr, device=dev)
    Xv, yv = torch.tensor(Xva, device=dev), torch.tensor(yva, device=dev)
    head = torch.nn.Linear(Xt.shape[1], n_classes).to(dev)
    opt = torch.optim.AdamW(head.parameters(), lr=lr, weight_decay=wd)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs)
    hist, best = [], (-1, None)
    for ep in range(epochs):
        head.train()
        perm = torch.randperm(len(Xt), device=dev)
        tot = 0.0
        for i in range(0, len(Xt), batch):
            idx = perm[i:i + batch]
            loss = torch.nn.functional.cross_entropy(head(Xt[idx]) * 30, yt[idx], label_smoothing=0.05)
            opt.zero_grad(); loss.backward(); opt.step()
            tot += loss.item() * len(idx)
        sched.step()
        head.eval()
        with torch.no_grad():
            lv = head(Xv) * 30
            va_loss = torch.nn.functional.cross_entropy(lv, yv).item()
            va_acc = (lv.argmax(1) == yv).float().mean().item()
        hist.append(dict(epoch=ep + 1, train_loss=tot / len(Xt), val_loss=va_loss, val_acc=va_acc))
        if va_acc > best[0]:
            best = (va_acc, {k: v.detach().clone() for k, v in head.state_dict().items()})
    head.load_state_dict(best[1])
    return head.weight.detach().cpu().numpy() * 30, head.bias.detach().cpu().numpy() * 30, hist


def softmax(z):
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


# ---------------------------------------------------------------------------------------- C2: fine-tune
def timm_transforms(model, train: bool):
    import timm
    from timm.data import create_transform, resolve_data_config
    cfg = resolve_data_config({}, model=model)
    if train:
        return create_transform(**cfg, is_training=True, auto_augment="rand-m7-mstd0.5", re_prob=0.1)
    return create_transform(**cfg)


def finetune(model_name: str, rows_train, rows_val, labels, epochs=5, batch=48, lr=4e-4, wd=0.05,
             workers=4, log=print, out: Path | None = None):
    """End-to-end fine-tuning with AMP, cosine LR with warm-up, label smoothing. Saves the best checkpoint."""
    import timm
    dev = "cuda"
    l2i = {l: i for i, l in enumerate(labels)}
    model = timm.create_model(model_name, pretrained=True, num_classes=len(labels)).to(dev)
    tr = DataLoader(ImageList(rows_train, l2i, timm_transforms(model, True)), batch_size=batch, shuffle=True,
                    num_workers=workers, pin_memory=True, persistent_workers=workers > 0, drop_last=True)
    va = DataLoader(ImageList(rows_val, l2i, timm_transforms(model, False)), batch_size=batch * 2,
                    num_workers=workers, pin_memory=True, persistent_workers=workers > 0)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=wd)
    steps = epochs * len(tr)
    warm = max(1, int(0.05 * steps))
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: (s + 1) / warm if s < warm else 0.5 * (1 + math.cos(math.pi * (s - warm) / (steps - warm))))
    scaler = torch.amp.GradScaler()
    crit = torch.nn.CrossEntropyLoss(label_smoothing=0.1)
    hist, best = [], -1.0
    out = out or MODELS / model_name.split(".")[0]
    out.mkdir(parents=True, exist_ok=True)
    for ep in range(epochs):
        model.train()
        t0, tot, n = time.time(), 0.0, 0
        for i, (x, y) in enumerate(tr):
            x, y = x.to(dev, non_blocking=True), y.to(dev, non_blocking=True)
            with torch.autocast("cuda", dtype=torch.float16):
                loss = crit(model(x), y)
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.step(opt); scaler.update(); sched.step()
            tot += loss.item() * len(y); n += len(y)
            if i % 100 == 0:
                log(f"ep {ep+1} it {i}/{len(tr)} loss {tot/n:.3f} {n/(time.time()-t0):.0f} img/s")
        acc, vloss = evaluate_timm(model, va)
        hist.append(dict(epoch=ep + 1, train_loss=tot / n, val_loss=vloss, val_acc=acc, minutes=(time.time() - t0) / 60))
        log(f"epoch {ep+1}: train_loss {tot/n:.3f} val_acc {acc:.4f} ({hist[-1]['minutes']:.1f} min)")
        if acc > best:
            best = acc
            torch.save(model.state_dict(), out / "best.pt")
    (out / "meta.json").write_text(json.dumps({"model": model_name, "labels": labels, "history": hist,
                                               "best_val_acc": best}, ensure_ascii=False, indent=1), encoding="utf-8")
    model.load_state_dict(torch.load(out / "best.pt", map_location=dev))
    return model, hist


@torch.inference_mode()
def evaluate_timm(model, loader, return_probs=False):
    model.eval()
    probs, ys, loss, n = [], [], 0.0, 0
    for x, y in loader:
        x, y = x.cuda(non_blocking=True), y.cuda(non_blocking=True)
        with torch.autocast("cuda", dtype=torch.float16):
            lo = model(x).float()
        loss += torch.nn.functional.cross_entropy(lo, y, reduction="sum").item(); n += len(y)
        probs.append(lo.softmax(1).cpu().numpy()); ys.append(y.cpu().numpy())
    P, Y = np.concatenate(probs), np.concatenate(ys)
    acc = float((P.argmax(1) == Y).mean())
    return (acc, loss / n, P, Y) if return_probs else (acc, loss / n)


def train_zs_init_head(Xtr, ytr, Xva, yva, W0, b0, epochs=40, lr=1e-2, wd=1e-2, batch=1024, seed=0,
                       sample_weight=None):
    """C3 (R-013): linear head over ALL classes initialised with the zero-shot text classifier
    (W0 = text_embeddings * logit_scale, b0 = logit_bias) and trained as a *correction* W = W0 + D, b = b0 + d.
    Weight decay acts on D only, i.e. pulls the head back to zero-shot; classes without training images keep their
    zero-shot weights. Returns (W, b, history); the epoch with the best val accuracy is kept."""
    torch.manual_seed(seed)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    Xt, yt = torch.tensor(Xtr, device=dev), torch.tensor(ytr, device=dev)
    Xv, yv = torch.tensor(Xva, device=dev), torch.tensor(yva, device=dev)
    W0t, b0t = torch.tensor(W0, device=dev, dtype=torch.float32), torch.tensor(b0, device=dev, dtype=torch.float32)
    D = torch.zeros_like(W0t, requires_grad=True)
    d = torch.zeros_like(b0t, requires_grad=True)
    sw = torch.tensor(sample_weight, device=dev, dtype=torch.float32) if sample_weight is not None else None
    opt = torch.optim.AdamW([D, d], lr=lr, weight_decay=wd)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs)
    logits = lambda X: X @ (W0t + D).T + (b0t + d)
    with torch.no_grad():
        acc0 = (logits(Xv).argmax(1) == yv).float().mean().item()
    hist, best = [dict(epoch=0, train_loss=float("nan"), val_loss=float("nan"), val_acc=acc0)], (acc0, (D.detach().clone(), d.detach().clone()))
    for ep in range(epochs):
        perm = torch.randperm(len(Xt), device=dev)
        tot = 0.0
        for i in range(0, len(Xt), batch):
            idx = perm[i:i + batch]
            l = torch.nn.functional.cross_entropy(logits(Xt[idx]), yt[idx], reduction="none", label_smoothing=0.05)
            loss = (l * sw[idx]).sum() / sw[idx].sum() if sw is not None else l.mean()
            opt.zero_grad(); loss.backward(); opt.step()
            tot += loss.item() * len(idx)
        sched.step()
        with torch.no_grad():
            lv = logits(Xv)
            va_loss = torch.nn.functional.cross_entropy(lv, yv).item()
            va_acc = (lv.argmax(1) == yv).float().mean().item()
        hist.append(dict(epoch=ep + 1, train_loss=tot / len(Xt), val_loss=va_loss, val_acc=va_acc))
        if va_acc > best[0]:
            best = (va_acc, (D.detach().clone(), d.detach().clone()))
    Db, db = best[1]
    return (W0t + Db).cpu().numpy(), (b0t + db).cpu().numpy(), hist
