"""Single-example caches. Positions include the im_start header."""

import torch


def reposition_key(k_rot, pos_old, pos_new, rotary_emb):
    # Reproduce HF's float32 angles at BOTH positions. Computing (new-old)*freq
    # directly loses precision for long histories. Invert even rounded c,s.
    p = torch.stack(
        [
            torch.as_tensor(i, device=k_rot.device).reshape(-1)
            for i in (pos_old, pos_new)
        ]
    )
    c, s = rotary_emb(k_rot.float(), p)
    co, cn = c.double().unbind()
    so, sn = s.double().unbind()
    d = co.shape[-1]
    denom = co.square() + so.square()
    cos = (cn * co + sn * so) / denom
    sin = (sn * co - cn * so) / denom
    x = k_rot[..., :d].double()
    a, b = x.chunk(2, -1)
    y = x * cos + torch.cat((-b, a), -1) * sin
    return torch.cat((y.to(k_rot.dtype), k_rot[..., d:]), -1)


def transplant(clean, history, fa, src, dst, rope):
    """In-place on independently prefilled destination. Never copy a GDN layer."""
    assert clean is not history and len(src) == len(dst) == len(set(dst)) > 0
    assert min(src) >= 0 and max(src) < history.get_seq_length()
    assert min(dst) >= 0 and max(dst) < clean.get_seq_length()
    device = clean.layers[fa[0]].keys.device
    i, j = (torch.tensor(x, device=device) for x in (src, dst))
    for l in fa:
        a, b = clean.layers[l], history.layers[l]
        a.keys.index_copy_(2, j, reposition_key(b.keys.index_select(2, i), i, j, rope))
        a.values.index_copy_(2, j, b.values.index_select(2, i))


def observation_score(q, k, scale):
    # Last 32 causal queries, aggregate across GQA heads without expanding K.
    n = k.size(2)
    w = min(32, n)
    scores = q[:, :, -w:].float().reshape(k.size(1), -1, k.size(-1)) @ k[
        0
    ].float().transpose(1, 2)
    scores = scores.view(-1, w, n) * scale
    scores.masked_fill_(
        torch.ones(w, n, device=q.device, dtype=torch.bool).triu(n - w + 1), -torch.inf
    )
    return scores.softmax(-1).mean((0, 1))


def pack(caches, fa):
    """Left-pad FA only. Batch row i has its own logical position and GDN."""
    import copy

    lens = [c.get_seq_length() for c in caches]
    out = copy.deepcopy(caches[0])
    for l, layer in enumerate(out.layers):
        rows = [c.layers[l] for c in caches]
        if l in fa:
            for attr in ("keys", "values"):
                setattr(
                    layer,
                    attr,
                    torch.cat(
                        [
                            torch.nn.functional.pad(
                                getattr(row, attr), (0, 0, max(lens) - n, 0)
                            )
                            for n, row in zip(lens, rows)
                        ]
                    ),
                )
        else:
            for attr in ("conv_states", "recurrent_states"):
                for idx, value in getattr(layer, attr).items():
                    if value is not None:
                        getattr(layer, attr)[idx] = torch.cat(
                            [getattr(r, attr)[idx] for r in rows]
                        )
    return out, torch.tensor(lens, device=out.layers[fa[0]].keys.device)[:, None]


def gdn_tensors(cache, fa):
    for l, layer in enumerate(cache.layers):
        if l not in fa:
            for group in (layer.conv_states, layer.recurrent_states):
                yield group[0]


def check_gdn(cache, clean, fa):
    pairs = list(zip(gdn_tensors(cache, fa), gdn_tensors(clean, fa), strict=True))
    assert len(pairs) == 2 * (len(cache.layers) - len(fa))
    if pairs:
        assert torch.stack([(x == y).all() for x, y in pairs]).all().item(), "dirty GDN"
