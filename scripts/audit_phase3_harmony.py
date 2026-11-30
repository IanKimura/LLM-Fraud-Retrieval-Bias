"""Optional local Harmony counts. Requires a locally available openai-harmony encoding."""

from collections import defaultdict
import json

from scripts.plan_paysim_phase3_developer import OUT
from scripts.run_paysim_phase3_developer import load_manifest


def main():
    from openai_harmony import (Conversation, HarmonyEncodingName, Message, ReasoningEffort,
                               Role, SystemContent, load_harmony_encoding)

    load_manifest()
    encoding = load_harmony_encoding(HarmonyEncodingName.HARMONY_GPT_OSS)
    system = Message.from_role_and_content(
        Role.SYSTEM, SystemContent.new().with_reasoning_effort(ReasoningEffort.MEDIUM))
    by_condition = defaultdict(list)
    for line in (OUT / "rendered_prompts.jsonl").open():
        record = json.loads(line)
        user = Message.from_role_and_content(Role.USER, record["prompt"])
        conversation = Conversation.from_messages([system, user])
        by_condition[record["configuration"]].append(
            len(encoding.render_conversation_for_completion(conversation, Role.ASSISTANT)))
    print(json.dumps({c: dict(prompts=len(v), min=min(v), max=max(v), mean=sum(v) / len(v))
                      for c, v in sorted(by_condition.items())}, indent=2))


if __name__ == "__main__":
    main()
