"""Scripted replies, APPROVED by Debangshu for the demo.

No generated text, diagnosis, monitoring scores, transcripts or case updates.
Some topics have two versions. The phone picks one at random and avoids showing the same one twice in a row
(it remembers the last one locally; the server never knows which was shown). The reply_key names never change.
"""
REVIEW_STATUS = 'approved_by_debangshu_for_demo'
# every approved version of each reply; the first one is the main text
REPLY_VERSIONS = {
    'reply_tired': [
        "It sounds like you're really tired. Broken sleep is one of the hardest parts of these weeks. Could someone take a turn with the baby so you can rest a little?",
        "You've been running on very little sleep. Please be gentle with yourself today. Rest counts as looking after your baby too.",
    ],
    'reply_worried': [
        "It sounds like worries have been on your mind. Many new mothers feel this way in the early weeks. You don't have to carry it alone. Talking to someone you trust can help.",
        "Worrying about your baby shows how much you care. If the worry starts to feel too big, your nurse or doctor is there to listen.",
    ],
    'reply_low_mood': [
        "It sounds like today has felt heavy. You're not doing anything wrong by feeling this way. If these feelings stay for more than a couple of weeks, please tell your nurse or doctor.",
        "Thank you for being honest about how you feel. Low days happen, but you deserve support. Is there someone you could talk to today?",
    ],
    'reply_overwhelmed': [
        "It sounds like there's a lot on your plate. You don't have to do everything at once. Is there one small thing someone else could help with today?",
    ],
    'reply_alone': [
        "Feeling alone with a new baby is really hard. You matter, and you deserve support. Could you reach out to one person today, even with a short message?",
    ],
    'reply_feeding': [
        "Feeding can be tiring and confusing at times. You're doing your best. If it keeps being hard, your nurse can help.",
    ],
    'reply_physical': [
        "It sounds like your body is uncomfortable. Please mention it to your nurse or doctor, especially if it's getting worse.",
    ],
    'reply_positive': [
        "That's lovely to hear. Holding on to good moments like this can help on harder days.",
    ],
    'reply_neutral': [
        "Thank you for telling me about your day. I'm here whenever you want to talk.",
    ],
    'reply_unclear': [
        "I couldn't quite hear that. Could we try once more somewhere quiet?",
    ],
    'reply_help': [
        "If you need help right now, tap Help.",
    ],
}
REPLIES = {key: versions[0] for key, versions in REPLY_VERSIONS.items()}      # the main text of each
TOPIC_REPLIES = {name: 'reply_' + name for name in ('tired', 'worried', 'low_mood', 'overwhelmed', 'alone', 'physical', 'positive', 'neutral', 'unclear')}
TOPIC_REPLIES['baby_feeding'] = 'reply_feeding'


def reply_for(intent, gate_level):
    # A concern from either source must already have been combined by the owner.
    # This function selects copy only. It never computes or changes severity.
    if gate_level in ('EMERGENCY', 'REFER'):
        return 'reply_help'
    if gate_level not in ('ROUTINE', 'MONITOR'):
        return 'reply_unclear'
    if gate_level == 'MONITOR' and intent == 'positive':
        return 'reply_neutral'
    return TOPIC_REPLIES.get(intent, 'reply_unclear')
