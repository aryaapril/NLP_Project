"""
Local LLM client for the AI CEO agent (Tasks 4-6).

Loads Qwen3-8B (open-source, decoder-only transformer) onto the GPU using
HuggingFace transformers with PyTorch SDPA attention. Fully local — no paid
API is used, compliant with the exam brief.

    from llm import chat, chat_json
    print(chat("You are a strategy analyst.", "Summarize Tesla's main risk."))
"""

import re
import json

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

import config

_tok = None
_model = None

def _load():
    """Load model once (lazy); keep in GPU memory for all subsequent calls."""
    global _tok, _model
    if _model is None:
        _tok = AutoTokenizer.from_pretrained(config.LLM_MODEL)
        _model = AutoModelForCausalLM.from_pretrained(
            config.LLM_MODEL,
            dtype=torch.bfloat16,             # half precision -> ~16 GB on GPU
            attn_implementation="sdpa",       # PyTorch native attention (no flash-attn)
        ).to("cuda")
        _model.eval()
    return _tok, _model

def chat(system, user, temperature=config.LLM_TEMPERATURE, max_tokens=config.LLM_MAX_TOKENS):
    """Single-turn LLM call. Returns generated text."""
    tok, model = _load()
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": user}]
    text = tok.apply_chat_template(messages, tokenize=False,
                                   add_generation_prompt=True, enable_thinking=False)
    inputs = tok(text, return_tensors="pt").to("cuda")
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=max_tokens,
                             do_sample=temperature > 0,
                             temperature=max(temperature, 1e-5), top_p=0.9,
                             pad_token_id=tok.eos_token_id)
    gen = out[0][inputs["input_ids"].shape[1]:]
    return tok.decode(gen, skip_special_tokens=True).strip()

def chat_json(system, user, **kw):
    """Like chat() but parses a JSON object from the reply."""
    raw = chat(system, user, **kw).strip()
    raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            return json.loads(m.group(0))
        raise

if __name__ == "__main__":
    print(chat("You are a concise equity analyst.",
               "In two sentences, what is Tesla's core business?"))
