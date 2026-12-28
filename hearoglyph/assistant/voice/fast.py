"""Chatterbox Multilingual V3, faster: the token loop runs as one recorded CUDA graph with fixed buffers.

The model, its weights and its watermark are unchanged; only the way the loop is run is.
"""
import math, os, time
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import numpy as np
import torch, torch.nn.functional as F
import chatterbox.mtl_tts as M

MAX = 1400          # conditioning + text + speech tokens


class Loop:
    def __init__(self, t3, dtype=torch.bfloat16):
        self.t3, c = t3, t3.cfg
        self.dt, self.heads, self.dim = dtype, c.num_attention_heads, c.hidden_size // c.num_attention_heads
        self.kv, d = c.num_key_value_heads, t3.device
        self.layers = [dict(q=l.self_attn.q_proj.weight, k=l.self_attn.k_proj.weight, v=l.self_attn.v_proj.weight, o=l.self_attn.o_proj.weight,
                            g=l.mlp.gate_proj.weight, u=l.mlp.up_proj.weight, d=l.mlp.down_proj.weight,
                            n1=l.input_layernorm.weight, n2=l.post_attention_layernorm.weight) for l in t3.tfmr.layers]
        self.layers = [{k: w.detach().to(dtype).clone() for k, w in l.items()} for l in self.layers]
        self.norm, self.eps = t3.tfmr.norm.weight.detach().to(dtype).clone(), c.rms_norm_eps
        cos, sin = t3.tfmr.rotary_emb(torch.zeros(1, device=d), torch.arange(MAX, device=d)[None])
        self.cos, self.sin = cos[0].to(dtype), sin[0].to(dtype)
        shape = (len(self.layers), 2, self.kv, MAX, self.dim)
        self.K, self.V = torch.zeros(shape, device=d, dtype=dtype), torch.zeros(shape, device=d, dtype=dtype)
        self.pos = torch.zeros(1, dtype=torch.long, device=d)                   # where the next token goes
        self.n = torch.zeros(1, dtype=torch.long, device=d)                     # how many speech tokens there are
        self.tok = torch.zeros(1, 1, dtype=torch.long, device=d)
        self.mask = torch.zeros(1, 1, 1, MAX, dtype=torch.bool, device=d)
        self.seen = torch.zeros(1, t3.hp.speech_tokens_dict_size, dtype=torch.bool, device=d)
        self.set = {k: torch.zeros((), device=d) for k in ("cfg", "temp", "minp", "rep")}
        self.graph = self.tell = None

    def body(self, x, pos, mask, cause):
        def rot(t, c, s):
            a, b = t.chunk(2, -1); return t * c + torch.cat((-b, a), -1) * s
        B, S, _ = x.shape
        c, s = self.cos.index_select(0, pos), self.sin.index_select(0, pos)
        for i, l in enumerate(self.layers):
            h = F.rms_norm(x, (x.shape[-1],), l["n1"], self.eps)
            q = rot(F.linear(h, l["q"]).view(B, S, self.heads, self.dim).transpose(1, 2), c, s)
            k = rot(F.linear(h, l["k"]).view(B, S, self.kv, self.dim).transpose(1, 2), c, s)
            v = F.linear(h, l["v"]).view(B, S, self.kv, self.dim).transpose(1, 2)
            K, V = self.K[i], self.V[i]
            K.index_copy_(2, pos, k); V.index_copy_(2, pos, v)
            a = (F.scaled_dot_product_attention(q, k, v, is_causal=True) if cause else F.scaled_dot_product_attention(q, K, V, attn_mask=mask))
            x = x + F.linear(a.transpose(1, 2).reshape(B, S, -1), l["o"])
            h = F.rms_norm(x, (x.shape[-1],), l["n2"], self.eps)
            x = x + F.linear(F.silu(F.linear(h, l["g"])) * F.linear(h, l["u"]), l["d"])
        return self.t3.speech_head(F.rms_norm(x[:, -1:], (x.shape[-1],), self.norm, self.eps).float())[:, -1]

    def pick(self, two):
        s = self.set
        z = two[:1] + s["cfg"] * (two[:1] - two[1:])
        z = torch.where(self.seen, torch.where(z < 0, z * s["rep"], z / s["rep"]), z) / s["temp"]
        p = z.softmax(-1)
        z = z.masked_fill(p < s["minp"] * p.amax(-1, keepdim=True), float("-inf"))
        u = torch.rand_like(z).clamp_(1e-10, 1 - 1e-7)
        self.tok.copy_((z - (-u.log()).log()).argmax(-1, keepdim=True))
        self.seen.scatter_(1, self.tok, True)

    def step(self):
        self.mask.index_fill_(3, self.pos, True)
        self.n.add_(1)
        e = self.t3.speech_emb(self.tok) + self.t3.speech_pos_emb.emb(self.n)[None]
        two = self.body(e.expand(2, -1, -1).to(self.dt), self.pos, self.mask, False)
        self.pos.add_(1)
        self.pick(two)

    @torch.inference_mode()
    def __call__(self, *, t3_cond, text_tokens, max_new_tokens=1000, temperature=.8, cfg_weight=.5, repetition_penalty=1.2, min_p=.05, top_p=1.0, **_):
        t3, hp, d = self.t3, self.t3.hp, self.t3.device
        text = torch.atleast_2d(text_tokens).to(d, torch.long)
        start = hp.start_speech_token * torch.ones_like(text[:, :1])
        emb, _ = t3.prepare_input_embeds(t3_cond=t3_cond, text_tokens=text, speech_tokens=start, cfg_weight=cfg_weight)
        bos = t3.speech_emb(start[:1]) + t3.speech_pos_emb.get_fixed_embedding(0)
        x = torch.cat([emb, torch.cat([bos, bos])], 1).to(self.dt); S = x.shape[1]
        for k, v in (("cfg", cfg_weight), ("temp", temperature), ("minp", min_p), ("rep", repetition_penalty)): self.set[k].fill_(v)
        if self.graph is None:            # record one step, with buffers that stay where they are
            for _ in range(3): self.pos.fill_(5); self.n.zero_(); self.step()
            torch.cuda.synchronize(); g = torch.cuda.CUDAGraph(); self.pos.fill_(5); self.n.zero_()
            with torch.cuda.graph(g): self.step()
            self.graph = g
        self.seen.zero_(); self.seen[0, hp.start_speech_token] = True
        self.mask.zero_(); self.mask[..., :S] = True; self.n.zero_()
        two = self.body(x, torch.arange(S, device=d), None, True); self.first = two.clone(); self.pos.fill_(S); self.pick(two)
        out = []
        for _ in range(min(max_new_tokens, MAX - S - 1)):
            t = int(self.tok); out.append(t)
            if self.tell: self.tell(out)
            if t == hp.stop_speech_token: break
            self.graph.replay()
        return torch.tensor([out], device=d)


class Painter:
    """The second stage (tokens to sound picture): one recorded CUDA graph per length, lengths rounded up."""
    SIZES = (576, 640, 704, 768, 896, 1024, 1280, 1600, 2048)

    def __init__(self, decoder, steps=10):
        import chatterbox.models.s3gen.decoder as D
        D.add_optional_chunk_mask = lambda xs, masks, *a, **k: masks      # the same mask, without the check that waits for the card
        self.d, self.steps, self.graphs, self.pool = decoder, steps, {}, None
        g = torch.Generator("cuda").manual_seed(11)
        self.noise = torch.randn(1, 80, self.SIZES[-1], device="cuda", generator=g)   # a frame has the same noise in every piece

    @torch.inference_mode()
    def record(self, T):
        z = lambda *s: torch.zeros(*s, device="cuda")
        b = dict(x=z(2, 80, T), mask=z(2, 1, T), mu=z(2, 80, T), t=z(2), spks=z(2, 80), cond=z(2, 80, T), dt=z(()))
        b["mask"][..., :T - 8] = 1
        rate = self.d.inference_cfg_rate
        def step():
            with torch.autocast("cuda", torch.bfloat16, cache_enabled=False):
                v = self.d.estimator.forward(x=b["x"], mask=b["mask"], mu=b["mu"], t=b["t"], spks=b["spks"], cond=b["cond"]).float()
            b["x"].add_(b["dt"] * ((1 + rate) * v[:1] - rate * v[1:]))
        for _ in range(2): step()
        torch.cuda.synchronize(); g = torch.cuda.CUDAGraph()
        with torch.cuda.graph(g, pool=self.pool): step()
        self.pool = self.pool or g.pool()
        self.graphs[T] = g, b

    @torch.inference_mode()
    def __call__(self, mu, mask, n_timesteps=None, spks=None, cond=None, **_):
        n = mu.shape[2]; T = next(t for t in self.SIZES if t >= n)
        if T not in self.graphs: self.record(T)
        g, b = self.graphs[T]
        for k in ("mask", "mu", "cond", "spks"): b[k].zero_()
        b["mask"][..., :n] = 1; b["mu"][0, :, :n] = mu[0]; b["cond"][0, :, :n] = cond[0]; b["spks"][0] = spks[0]
        b["x"].copy_(self.noise[..., :T].expand(2, -1, -1))
        span = [1 - math.cos(i / self.steps * math.pi / 2) for i in range(self.steps + 1)]
        for a, c in zip(span, span[1:]):
            b["t"].fill_(a); b["dt"].fill_(c - a); g.replay()
        return b["x"][:1, :, :n].clone(), None


class Voice:
    def __init__(self, models, steps=None):
        self.m = M.ChatterboxMultilingualTTS.from_local(models, "cuda", t3_model="v3")
        self.slow = self.m.t3.inference; self.loop = Loop(self.m.t3); self.m.t3.inference = self.loop
        dec = self.m.s3gen.flow.decoder; self.paint = Painter(dec, steps or 10); dec.forward = self.paint
        self.sr = self.m.sr
    def use(self, wav): self.m.prepare_conditionals(wav, exaggeration=.5)
    def say(self, text, lang="tr"):
        if lang == "tr": text = text.replace("I", "ı").replace("İ", "i").lower()
        return self.m.generate(text, language_id=lang).squeeze(0).numpy()

    @torch.inference_mode()
    def decode(self, tokens, last):
        g = self.m.s3gen; tok = torch.tensor([tokens], device="cuda")
        mel = g.flow_inference(tok, ref_dict=self.m.conds.gen, finalize=True)
        w = g.hift_inference(mel.float(), None)[0][0].float()
        n = len(g.trim_fade); w[:n] *= g.trim_fade
        w = w.cpu().numpy()
        return w if last else w[:-4 * 960]      # the last tokens still lack what comes after them

    def stream(self, text, play, lang="tr", first=26, more=60):
        """Gives the sound to play(samples) in pieces, the first one long before the sentence is finished."""
        FADE, done = 480, 0; tail = None; self.tokens = 0
        def piece(tokens, last):
            nonlocal done, tail
            tokens = [t for t in tokens if t < 6561]
            if last: tokens = tokens[:-1] or tokens     # the last token is a short noise
            w = self.decode(tokens, last)
            end = len(w) if last else len(w) - FADE
            if end <= done: return
            y = w[done:end].copy()
            if tail is not None:
                k = min(FADE, len(y)); r = np.linspace(0, 1, FADE)[:k]; y[:k] = y[:k] * r + tail[:k] * (1 - r)
            tail = None if last else w[end:end + FADE].copy()
            done = end; self.tokens = len(tokens)
            play(self.m.watermarker.apply_watermark(y, sample_rate=self.sr))
        nxt = [first]
        def tell(out):
            if len(out) >= nxt[0] and out[-1] != self.m.t3.hp.stop_speech_token: piece(out, False); nxt[0] += more
        m = self.m
        if lang == "tr": text = text.replace("I", "ı").replace("İ", "i").lower()
        text = text[0] + M.punc_norm(text)[1:]
        t = m.tokenizer.text_to_tokens(text, language_id=lang).to("cuda"); t = torch.cat([t, t])
        t = F.pad(F.pad(t, (1, 0), value=m.t3.hp.start_text_token), (0, 1), value=m.t3.hp.stop_text_token)
        self.loop.tell = tell
        most = 45 + 2 * len(text)                 # the model sometimes misses the end and goes on
        try: out = self.loop(t3_cond=m.conds.t3, text_tokens=t, max_new_tokens=most)[0].tolist()
        finally: self.loop.tell = None
        piece(out, True); self.last = out
