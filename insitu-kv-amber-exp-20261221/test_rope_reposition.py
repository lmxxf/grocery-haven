import torch
from pathlib import Path
from transformers import AutoConfig
from transformers.models.qwen3_5 import modeling_qwen3_5 as big
from transformers.models.qwen3 import modeling_qwen3 as small
from kv_amber_core import reposition_key


def test_rope():
    torch.manual_seed(27)
    for name, module in [("Qwen3.8-27B-FP8", big), ("Qwen3-0.6B", small)]:
        cfg = AutoConfig.from_pretrained(
            Path.home() / "work/models" / name
        ).get_text_config()
        rope = (
            big.Qwen3_5TextRotaryEmbedding
            if module is big
            else small.Qwen3RotaryEmbedding
        )(cfg)
        d = 2 * rope.inv_freq.numel()
        assert d == (64 if module is big else cfg.head_dim)
        old = torch.randint(0, 16384, (1, 1024))
        new = torch.arange(1024)[None]
        k = torch.randn(1, 4, old.numel(), cfg.head_dim)

        def apply(pos):
            return module.apply_rotary_pos_emb(k, k, *rope(k, pos))[1]

        ref = apply(new)
        out = reposition_key(apply(old), old, new, rope)
        assert torch.equal(out[..., d:], k[..., d:])
        error = (ref - out).abs().max().item()
        print(name, d, error)
        assert error < 1e-6
        bf = reposition_key(apply(old).bfloat16(), old, new, rope)
        print("BF16 cache vs FP32 ref max", (ref - bf.float()).abs().max().item())


if __name__ == "__main__":
    test_rope()


def test_isolation():
    import inspect
    from unittest.mock import patch

    with patch.object(
        big,
        "torch_chunk_gated_delta_rule",
        inspect.unwrap(big.torch_chunk_gated_delta_rule),
    ):
        isolation_impl()


def isolation_impl():
    from kv_amber_core import transplant, check_gdn, pack
    import copy

    cfg = AutoConfig.from_pretrained(
        Path.home() / "work/models/Qwen3.8-27B-FP8"
    ).get_text_config()
    cfg.num_hidden_layers = 64
    cfg.hidden_size = 32
    cfg.intermediate_size = 64
    cfg.num_attention_heads = 2
    cfg.num_key_value_heads = 1
    cfg.vocab_size = 128
    cfg.linear_num_value_heads = cfg.linear_num_key_heads = 2
    cfg.linear_key_head_dim = cfg.linear_value_head_dim = 16
    model = big.Qwen3_5ForCausalLM(cfg).eval()
    with torch.inference_mode():
        fa = list(range(3, 64, 4))

        def run(n):
            return model(
                input_ids=torch.randint(128, (1, n)), use_cache=True
            ).past_key_values

        history, clean = run(19), run(5)
        dest = copy.deepcopy(clean)
        transplant(dest, history, fa, [8, 15], [2, 4], model.model.rotary_emb)
        check_gdn(dest, clean, fa)
        for l in fa:
            assert torch.equal(
                dest.layers[l].values[:, :, [2, 4]],
                history.layers[l].values[:, :, [8, 15]],
            )
            assert torch.equal(
                dest.layers[l].keys[:, :, [0, 1, 3]],
                clean.layers[l].keys[:, :, [0, 1, 3]],
            )
        batch, lens = pack([dest, history], fa)
        ids = torch.tensor([[20, 21]])
        ref = model(input_ids=ids, past_key_values=dest).logits
        actual = model(
            input_ids=ids.expand(2, -1),
            past_key_values=batch,
            attention_mask=(torch.arange(21)[None] >= 19 - lens).long(),
            position_ids=lens + torch.arange(2),
        ).logits
        torch.testing.assert_close(actual[:1], ref, atol=1e-5, rtol=1e-5)
        print(
            "48 GDN isolated, 16 FA transplanted, batched vs solo max",
            (actual[:1] - ref).abs().max().item(),
        )


if __name__ == "__main__":
    test_isolation()


@torch.inference_mode()
def test_decode_buckets():
    """Compare each row of the custom decoder to solo native HF greedy decoding."""
    from run_amber_exp import joint
    import copy
    from types import SimpleNamespace
    import inspect
    from unittest.mock import patch

    torch.manual_seed(881)
    cfg = AutoConfig.from_pretrained(
        Path.home() / "work/models/Qwen3.8-27B-FP8"
    ).get_text_config()
    cfg.num_hidden_layers = 4
    cfg.layer_types = cfg.layer_types[:4]
    cfg.hidden_size = 32
    cfg.intermediate_size = 64
    cfg.num_attention_heads = 2
    cfg.num_key_value_heads = 1
    cfg.vocab_size = 128
    cfg.linear_num_value_heads = cfg.linear_num_key_heads = 2
    cfg.linear_key_head_dim = cfg.linear_value_head_dim = 16
    model = big.Qwen3_5ForCausalLM(cfg).eval()
    model.generation_config.eos_token_id = -1
    tok = SimpleNamespace(convert_tokens_to_ids=lambda _: -1, decode=str)
    with (
        patch.object(
            big,
            "torch_chunk_gated_delta_rule",
            inspect.unwrap(big.torch_chunk_gated_delta_rule),
        ),
        patch.object(
            big,
            "torch_recurrent_gated_delta_rule",
            inspect.unwrap(big.torch_recurrent_gated_delta_rule),
        ),
    ):
        caches = {
            i: model(
                input_ids=torch.randint(128, (1, n), device="cpu"), use_cache=True
            ).past_key_values
            for i, n in enumerate([53, 3, 11, 7])
        }
        jobs = [dict(tail=[10, 20], limit=5), dict(tail=[18, 27, 22, 16, 4], limit=8)]
        for job, rows in list(joint(model, tok, caches, [3], jobs, {})):
            for i, cache in caches.items():
                solo = copy.deepcopy(cache)
                ids = torch.tensor([job["tail"]], device="cpu")
                expected = []
                for _ in range(job["limit"]):
                    ids = (
                        model(input_ids=ids, past_key_values=solo, use_cache=True)
                        .logits[:, -1]
                        .argmax(-1, keepdim=True)
                    )
                    expected.append(ids.item())
                assert expected == rows[i]["tokens"], (i, expected, rows[i])
        print("joint vs solo greedy tokens OK")


if __name__ == "__main__":
    test_decode_buckets()
