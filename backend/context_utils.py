from typing import Dict, List


def estimate_message_tokens(message: Dict[str, str]) -> int:
    """Estimate token count for a single chat message (~4 chars/token + framing)."""
    content = message.get("content", "") or ""
    return max(1, len(content) // 4) + 4


def prune_messages_to_budget(
    messages: List[Dict[str, str]],
    num_ctx: int = 8192,
    reserve_output_tokens: int = 1024,
) -> List[Dict[str, str]]:
    """
    Prune conversation history to fit comfortably within `num_ctx`.
    Always retains system messages and the most recent message, keeping newer
    turns in chronological order.
    """
    if not messages:
        return []

    system_msgs = [m for m in messages if m.get("role") == "system"]
    chat_msgs = [m for m in messages if m.get("role") != "system"]

    if not chat_msgs:
        return system_msgs

    effective_reserve = min(reserve_output_tokens, max(256, num_ctx // 4))
    total_budget = max(512, num_ctx - effective_reserve)
    system_tokens = sum(estimate_message_tokens(m) for m in system_msgs)
    remaining_budget = max(256, total_budget - system_tokens)

    kept_reversed: List[Dict[str, str]] = []
    used_tokens = 0

    for msg in reversed(chat_msgs):
        msg_tokens = estimate_message_tokens(msg)
        if not kept_reversed:
            # Always keep the latest user turn even if it exceeds remaining_budget
            kept_reversed.append(msg)
            used_tokens += msg_tokens
            continue

        if used_tokens + msg_tokens > remaining_budget:
            break

        kept_reversed.append(msg)
        used_tokens += msg_tokens

    return system_msgs + list(reversed(kept_reversed))
