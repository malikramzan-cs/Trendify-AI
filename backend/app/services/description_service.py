"""
TrendifyAI — SEO Description Generation Service
LLM-based description generation and SEO scoring.

► Committee: Open this file to change SEO description generation logic, prompts, or scoring.
"""

import re
import json
import torch
from app import state


def build_messages(product_name: str, category: str, keywords: list[str], tone: str, word_count: int):
    """Build the chat messages for the LLM description prompt."""
    tone_instructions = {
        "Professional": "Use a formal, authoritative, business-ready tone.",
        "Friendly": "Use a warm, conversational, approachable tone.",
        "Simple": "Use short sentences, minimal jargon, direct tone.",
    }

    tone_guide = tone_instructions.get(tone, tone_instructions["Professional"])
    kw_str = ", ".join(keywords) if keywords else product_name.lower()

    messages = [
        {"role": "system", "content": "You are an expert e-commerce SEO copywriter. Write clean, well-structured product descriptions."},
        {"role": "user", "content": f"""Write an SEO product description (~{word_count} words).

Product: {product_name}
Category: {category}  
Keywords: {kw_str}
Tone: {tone} — {tone_guide}

Include: compelling headline, opening paragraph with keywords, 4-6 bullet point features, closing with call-to-action. End with "SEO Keywords: {kw_str}"."""}
    ]

    return messages


def compute_seo_score(content: str, keywords: list[str], target_word_count: int) -> dict:
    """Compute an SEO quality score for generated content."""
    content_lower = content.lower()
    words = content.split()
    word_count = len(words)
    sentences = [s.strip() for s in re.split(r'[.!?]+', content) if s.strip()]
    paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]

    scores = {}

    kw_found = sum(1 for kw in keywords if kw.lower() in content_lower)
    scores["keyword_integration"] = round(min(25, (kw_found / max(len(keywords), 1)) * 25))

    length_ratio = min(word_count / max(target_word_count, 1), 1.5)
    if 0.8 <= length_ratio <= 1.3:
        scores["content_length"] = 20
    elif length_ratio >= 0.5:
        scores["content_length"] = round(length_ratio * 15)
    else:
        scores["content_length"] = round(length_ratio * 10)

    structure_score = 0
    if '•' in content or '- ' in content or '✓' in content: structure_score += 8
    if len(paragraphs) >= 3: structure_score += 7
    if content.count('\n') >= 3: structure_score += 5
    scores["structure"] = min(20, structure_score)

    avg_sentence_len = word_count / max(len(sentences), 1)
    if 10 <= avg_sentence_len <= 20: scores["readability"] = 15
    elif 8 <= avg_sentence_len <= 25: scores["readability"] = 10
    else: scores["readability"] = 5

    cta_phrases = ["order now", "buy now", "shop now", "get yours", "add to cart",
                   "don't miss", "limited", "today", "try it", "discover", "experience"]
    scores["call_to_action"] = 10 if any(p in content_lower for p in cta_phrases) else 0

    first_sentence = sentences[0] if sentences else ""
    if 50 <= len(first_sentence) <= 160: scores["meta_quality"] = 10
    elif 30 <= len(first_sentence) <= 200: scores["meta_quality"] = 6
    else: scores["meta_quality"] = 3

    return {
        "total": min(100, sum(scores.values())),
        "breakdown": scores,
        "wordCount": word_count,
        "keywordsFound": kw_found,
        "keywordsTotal": len(keywords),
    }


def generate_description_text(product_name, category, keywords, tone, word_count):
    """Generate description text using the loaded LLM model."""
    messages = build_messages(product_name, category, keywords, tone, word_count)

    text = state.llm_tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = state.llm_tokenizer(text, return_tensors="pt").to(state.llm_model.device)

    max_new_tokens = min(512, int(word_count * 1.5) + 50)

    with torch.no_grad():
        outputs = state.llm_model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            temperature=0.7,
            top_p=0.9,
            repetition_penalty=1.1,
            do_sample=True,
        )

    new_tokens = outputs[0][inputs["input_ids"].shape[1]:]
    content = state.llm_tokenizer.decode(new_tokens, skip_special_tokens=True).strip()

    last_period = max(content.rfind('.'), content.rfind('!'), content.rfind('?'))
    if last_period > len(content) * 0.7:
        content = content[:last_period + 1]

    return content
