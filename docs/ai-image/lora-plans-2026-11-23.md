# LoRA plans — one per lane

Prepared 2026-11-23 ~02:00 CST for review tomorrow. The ask: a budget, or a LoRA of Vega, for every lane — Flux, Qwen, ZIT, Krea2, Illustrious.

## The money

- **RunPod balance: $10.54.** Topped up $10 on 2026-11-23 morning (was $0.54).
- **Total for all four new LoRAs: ~$6.** About $1.50 each (setup ~20–30 min + training ~60–90 min on a Secure 4090 at $0.89/hr). The other ~$4 is buffer for a failed run or a stubborn install.
- **Flux: $0.** Its LoRA already exists.

## Shared facts

- **Dataset: the 51 picks, already captioned.** Same images and variable-only captions as the vekxa trainings. Captions transfer as-is; only the trainer config changes per model.
- **Trigger word: `vekxa` everywhere.** One word, all five models — the point is that the same keyword binds her on every lane.
- **Trainer change for three lanes.** The kohya sd-scripts we used for Flux cannot train Qwen, ZIT, or Krea 2. Kohya's newer trainer, **musubi-tuner** (same author, same CLI pattern), trains all three. Flux and Illustrious stay on sd-scripts. If musubi fights us on any lane, the fallback is **AI Toolkit** — it supports Qwen-Image-2.1, Z-Image Turbo, and Krea 2 Raw/Turbo.
- **The LoRA ban from 00:14 still stands for the refinement batches** — no LoRA inside batch work. This plan is a separate decision: nothing gets trained until you say yes tomorrow.

## 1. Flux — done, $0

- **Status:** vekxa-all (51 picks) is the LoRA. Works at 0.75–1.0, trigger binds at 1.0, keyword-only at LoRA 1.5/1.5 with guidance 2–3.
- **Plan:** no training. Next batches run the keyword-only recipe. Ahegao target is the hyena look — one eye half-closed, like she lost control. Future batches lean dynamic and in motion (surf, running in water, tubes) per your note tonight.
- **Cost:** $0.

## 2. Qwen 2.1 — train `vekxa`, ~$1.50

- **Trainer:** musubi-tuner, `qwen_image_train_network.py`, `networks.lora_qwen_image`.
- **Base:** train on Qwen-Image-2.1 base (already on disk), apply the LoRA on Turbo at inference — same train-on-full / run-on-fast shape as Krea.
- **Recipe sketch:** rank 32, ~1500 steps, ~90 min on a 4090.
- **Why:** Qwen has the best face of anything we made, and a LoRA ends the 3-reference juggling — one keyword instead of three photos plus an identity block.
- **Risk:** musubi is new to us; first install and first run may fight. Fallback is AI Toolkit.
- **Note:** Qwen is research-licence only. A LoRA doesn't change that — it stays the keeper lane, not the backbone.

## 3. ZIT — train `vekxa`, ~$1.50

- **Trainer:** musubi-tuner, `zimage_train_network.py`, `networks.lora_zimage`. Z-Image support landed in musubi v0.2.15, with a LoRA converter to ComfyUI format.
- **Base:** train on Z-Image Turbo directly (the AIO checkpoint on disk; musubi accepts ComfyUI weights).
- **Recipe sketch:** rank 4–16, LR around 1e-3 per the musubi example — the recipe differs from Flux, so the first run is a probe with checkpoints saved every epoch.
- **Why:** fixes the measured gap. The ZIT batch held everything except the purple eyes — they read dark brown on all five. A character LoRA binds eye color by keyword.
- **Risk:** newest trainer path of the three; the AIO file may need splitting into DiT/VAE/encoder first. Fallback is AI Toolkit or OneTrainer.
- **Cost:** ~$1.50.

## 4. Krea 2 — train `vekxa`, ~$1.50–1.80

- **Trainer:** musubi-tuner, `krea2_train_network.py`, `networks.lora_krea2.py`. Marked experimental by musubi.
- **Base:** train on Krea 2 **RAW**, run on Turbo. That is musubi's recommended workflow, and the two models are architecturally identical.
- **Catch:** the RAW checkpoint is **not on disk** — only Turbo is. One new download (bf16 ~26 GB, or an FP8 repack if one is verified). That download is the only new model file in this whole plan.
- **Recipe sketch:** rank 16–32, ~1500 steps, ~90 min to 2 hrs.
- **Why:** Krea already holds identity from text alone. A LoRA binds it by keyword and may fix the two Krea habits — heavy freckles and red-left/purple-right split hair.
- **Risk:** experimental support, plus the RAW download. Fallback is AI Toolkit, which trains Raw and Turbo both.
- **Cost:** ~$1.50–1.80.

## 5. Illustrious — train `vekxa`, ~$1.00

- **Trainer:** kohya sd-scripts — the same tool as Flux. No new trainer to learn.
- **Base:** train on plain SDXL 1.0, apply the LoRA on the Illustrious checkpoints at inference (novaFurryXL_ilV155 for furry, gsREALISTICSEMIREALISTIC_cinematicReality20 for human).
- **Recipe sketch:** rank 16, 1000–1500 steps, ~1 hr on a 4090.
- **Why:** branch B of the refinement chain currently runs on pixels alone — no LoRA reference at all. This gives Illustrious its own vekxa.
- **Risk:** lowest of the four. SDXL LoRA training is the most mature path that exists.
- **Cost:** ~$1.00.

## Order

Cheapest risk first: **Illustrious → Qwen → ZIT → Krea 2.**

- Illustrious is a certain win and proves nothing new.
- Qwen is the biggest payoff (best face, keyword instead of refs).
- ZIT fixes a measured gap (eyes).
- Krea 2 goes last because it needs the RAW download and the support is experimental.

Two ways to run it: **sequential** (~6 hrs wall-clock, same ~$6) or **four pods at once** (~1.5–2 hrs wall-clock, same ~$6 — RunPod bills per pod-hour, so parallel costs the same total). Parallel only makes sense if the musubi installs behave; sequential lets the first run's lessons carry into the next.

## Decisions for tomorrow

1. All four LoRAs, or a subset? (Top-up is done — $10 added, balance $10.54.)
2. Sequential or four pods at once?
3. Krea RAW download approved? (Only if Krea 2 is in.)
4. Anything in the order you want swapped?

No training, no downloads, no spend until you answer those.
